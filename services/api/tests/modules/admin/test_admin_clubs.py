"""T-12.3 (#218, FR-47): yönetici kulüp oluşturur, temsilci atar ve geri alır.

Tek kaynak kulüp tablosudur: `club_representative` rolü temsilci atanınca verilir, kullanıcının
son kulübü gidince kalkar. Roller ucu bu rolü üyeliğe aykırı biçimde değiştiremez (MT-US12-07).
"""

from datetime import timedelta

import pytest
from admin_testdata import ADMIN_API, API, error

from app.modules.events import clock
from app.modules.locations.public import create_location
from app.modules.users.public import Role, create_user

CLUBS = f"{ADMIN_API}/clubs"


def _club(api, admin, name: str = "Satranç Kulübü") -> int:
    created = api.post(CLUBS, json={"name": name}, headers=admin.headers)
    assert created.status_code == 201, created.text
    return created.json()["id"]


def _rep_url(club_id: int, user_id: int) -> str:
    return f"{CLUBS}/{club_id}/representatives/{user_id}"


def _assign(api, admin, club_id: int, user_id: int):
    return api.put(_rep_url(club_id, user_id), headers=admin.headers)


def _unassign(api, admin, club_id: int, user_id: int):
    return api.delete(_rep_url(club_id, user_id), headers=admin.headers)


def _roles(api, admin, user_id: int) -> list[str]:
    return api.get(f"{ADMIN_API}/users/{user_id}", headers=admin.headers).json()["roles"]


def _rep_ids(api, admin, club_id: int, **params) -> list[int]:
    response = api.get(f"{CLUBS}/{club_id}/representatives", params=params, headers=admin.headers)
    assert response.status_code == 200, response.text
    return [user["id"] for user in response.json()["items"]]


def _set_roles(api, admin, user_id: int, *roles: str):
    return api.put(
        f"{ADMIN_API}/users/{user_id}/roles", json={"roles": list(roles)}, headers=admin.headers
    )


# ---------------------------------------------------------------------------
# Kulüp oluşturma
# ---------------------------------------------------------------------------
def test_admin_creates_a_club_everyone_sees(api, admin, sign_in) -> None:
    created = api.post(CLUBS, json={"name": "  Satranç   Kulübü "}, headers=admin.headers)

    assert created.status_code == 201, created.text
    assert created.json() == {"id": created.json()["id"], "name": "Satranç Kulübü"}
    listed = api.get(f"{API}/clubs", headers=sign_in().headers).json()["items"]
    assert [c["name"] for c in listed] == ["Satranç Kulübü"]


def test_club_name_must_be_unique(api, admin) -> None:
    _club(api, admin)

    response = api.post(CLUBS, json={"name": "Satranç Kulübü"}, headers=admin.headers)

    assert error(response) == (409, "CLUB_NAME_TAKEN")


@pytest.mark.parametrize(
    "body", [{}, {"name": ""}, {"name": "   "}, {"name": "a" * 121}, {"name": "Kulüp", "id": 3}]
)
def test_invalid_club_name_is_rejected(api, admin, body) -> None:
    assert error(api.post(CLUBS, json=body, headers=admin.headers)) == (422, "VALIDATION_ERROR")


# ---------------------------------------------------------------------------
# Temsilci atama ve geri alma
# ---------------------------------------------------------------------------
def test_assigned_representative_gets_the_role_and_can_publish(api, admin, sign_in, db) -> None:
    club_id = _club(api, admin)
    person = sign_in()

    assigned = _assign(api, admin, club_id, person.id)

    assert assigned.status_code == 204, assigned.text
    assert _roles(api, admin, person.id) == ["club_representative", "student"]
    assert _rep_ids(api, admin, club_id) == [person.id]
    # Aynı token, yeniden giriş yok: kendi kulübü adına etkinlik açabilir.
    place = create_location(
        db,
        code="kulup-test",
        name="Kulüp Test",
        category="social",
        latitude=41.1,
        longitude=29.02,
        checkin_radius_m=50,
    )
    db.commit()
    now = clock.utcnow()
    body = {
        "club_id": club_id,
        "location_id": place.id,
        "title": "Turnuva",
        "starts_at": (now + timedelta(days=1)).isoformat() + "Z",
        "ends_at": (now + timedelta(days=1, hours=2)).isoformat() + "Z",
    }
    assert api.post(f"{API}/events", json=body, headers=person.headers).status_code == 201

    assert _unassign(api, admin, club_id, person.id).status_code == 204
    assert _roles(api, admin, person.id) == ["student"]
    assert _rep_ids(api, admin, club_id) == []
    refused = api.post(f"{API}/events", json=body, headers=person.headers)
    assert error(refused) == (403, "NOT_CLUB_REPRESENTATIVE")


def test_assigning_twice_and_removing_twice_is_harmless(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    person = sign_in()

    assert _assign(api, admin, club_id, person.id).status_code == 204
    assert _assign(api, admin, club_id, person.id).status_code == 204
    assert _rep_ids(api, admin, club_id) == [person.id]
    assert _roles(api, admin, person.id) == ["club_representative", "student"]

    assert _unassign(api, admin, club_id, person.id).status_code == 204
    assert _unassign(api, admin, club_id, person.id).status_code == 204
    assert _roles(api, admin, person.id) == ["student"]


def test_role_stays_while_another_club_remains(api, admin, sign_in) -> None:
    first, second = _club(api, admin, "Birinci"), _club(api, admin, "İkinci")
    person = sign_in()
    _assign(api, admin, first, person.id)
    _assign(api, admin, second, person.id)

    _unassign(api, admin, first, person.id)
    assert _roles(api, admin, person.id) == ["club_representative", "student"]

    _unassign(api, admin, second, person.id)
    assert _roles(api, admin, person.id) == ["student"]


def test_other_roles_are_untouched(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    person = sign_in(Role.STUDENT, Role.COMMUNITY_MODERATOR)

    _assign(api, admin, club_id, person.id)
    _unassign(api, admin, club_id, person.id)

    assert _roles(api, admin, person.id) == ["community_moderator", "student"]


def test_admin_can_represent_a_club(api, admin) -> None:
    club_id = _club(api, admin)

    assert _assign(api, admin, club_id, admin.id).status_code == 204
    assert _roles(api, admin, admin.id) == ["admin", "club_representative", "student"]
    assert _unassign(api, admin, club_id, admin.id).status_code == 204
    assert _roles(api, admin, admin.id) == ["admin", "student"]


def test_unknown_club_or_user(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    person = sign_in()

    for call in (_assign, _unassign):
        assert error(call(api, admin, 999999, person.id)) == (404, "CLUB_NOT_FOUND")
        assert error(call(api, admin, club_id, 999999)) == (404, "USER_NOT_FOUND")
    response = api.get(f"{CLUBS}/999999/representatives", headers=admin.headers)
    assert error(response) == (404, "CLUB_NOT_FOUND")


def test_unverified_account_cannot_become_a_representative(api, admin, db) -> None:
    club_id = _club(api, admin)
    user = create_user(db, email="dogrulanmamis@itu.edu.tr", full_name="Yeni", password_hash="x")
    db.commit()

    assert error(_assign(api, admin, club_id, user.id)) == (409, "USER_NOT_VERIFIED")
    assert _rep_ids(api, admin, club_id) == []


def test_representatives_are_listed_page_by_page(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    people = [sign_in(name=f"Temsilci {i}") for i in range(3)]
    for person in people:
        _assign(api, admin, club_id, person.id)

    first = api.get(
        f"{CLUBS}/{club_id}/representatives", params={"limit": 2}, headers=admin.headers
    ).json()
    second = api.get(
        f"{CLUBS}/{club_id}/representatives",
        params={"limit": 2, "cursor": first["next_cursor"]},
        headers=admin.headers,
    ).json()

    listed = [u["id"] for u in first["items"] + second["items"]]
    assert listed == sorted(p.id for p in people)
    assert second["next_cursor"] is None
    assert first["items"][0]["roles"] == ["club_representative", "student"]


# ---------------------------------------------------------------------------
# Roller ucu bu rolü elle değiştiremez
# ---------------------------------------------------------------------------
def test_role_cannot_be_given_without_a_club(api, admin, sign_in) -> None:
    person = sign_in()

    response = _set_roles(api, admin, person.id, "student", "club_representative")

    assert error(response) == (409, "CLUB_ROLE_MANAGED")
    assert _roles(api, admin, person.id) == ["student"]


def test_role_cannot_be_taken_from_a_representative(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    person = sign_in()
    _assign(api, admin, club_id, person.id)

    response = _set_roles(api, admin, person.id, "student")

    assert error(response) == (409, "CLUB_ROLE_MANAGED")
    assert _roles(api, admin, person.id) == ["club_representative", "student"]


def test_other_roles_of_a_representative_can_change(api, admin, sign_in) -> None:
    club_id = _club(api, admin)
    person = sign_in()
    _assign(api, admin, club_id, person.id)

    response = _set_roles(api, admin, person.id, "club_representative", "community_moderator")

    assert response.status_code == 200, response.text
    assert response.json()["roles"] == ["club_representative", "community_moderator"]


def test_stray_role_without_a_club_can_be_cleaned_up(api, admin, sign_in) -> None:
    """Rolü #218'den önce elle verilmiş, kulübü olmayan hesap: rol kaldırılabilir."""
    person = sign_in(Role.STUDENT, Role.CLUB_REPRESENTATIVE)

    response = _set_roles(api, admin, person.id, "student")

    assert response.status_code == 200, response.text
    assert response.json()["roles"] == ["student"]


def test_stray_role_can_stay_while_other_roles_change(api, admin, sign_in) -> None:
    person = sign_in(Role.STUDENT, Role.CLUB_REPRESENTATIVE)

    response = _set_roles(api, admin, person.id, "student", "club_representative", "admin")

    assert response.status_code == 200, response.text
