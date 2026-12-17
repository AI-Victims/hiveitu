"""T-12.1 (#34): kullanıcı listesi, roller ve askıya alma (FR-43; ADR-0007 §4, ADR-0008 §3)."""

import pytest
from admin_testdata import ADMIN_API, API, error
from sqlalchemy.orm import Session

from app.modules.users.public import Role, create_user

USERS = f"{ADMIN_API}/users"


def _get(api, admin, path: str = "", **params):
    return api.get(f"{USERS}{path}", params=params, headers=admin.headers)


def _set_roles(api, admin, user_id: int, *roles: str):
    return api.put(f"{USERS}/{user_id}/roles", json={"roles": list(roles)}, headers=admin.headers)


def _set_status(api, admin, user_id: int, status: str | None):
    return api.put(f"{USERS}/{user_id}/status", json={"status": status}, headers=admin.headers)


def _me(api, person):
    return api.get(f"{API}/users/me", headers=person.headers)


# --- Liste ve tek kullanıcı --------------------------------------------------------------------
def test_list_shows_the_documented_fields(api, admin, sign_in) -> None:
    student = sign_in(name="Zehra Listede")

    response = _get(api, admin, q=student.email)

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {
                "id": student.id,
                "email": student.email,
                "full_name": "Zehra Listede",
                "roles": ["student"],
                "status": "active",
                "email_verified": True,
                "is_demo": False,
            }
        ],
        "next_cursor": None,
    }


def test_search_matches_email_or_name_in_any_case(api, admin, sign_in) -> None:
    by_name = sign_in(name="Quentin Arama")
    by_email = sign_in(name="Başka Biri")

    def found(q: str) -> list[int]:
        return [u["id"] for u in _get(api, admin, q=q).json()["items"]]

    assert found("  quentin   ARAMA ") == [by_name.id]
    assert found(by_email.email.upper()) == [by_email.id]
    assert found("eslesmeyen-metin") == []


@pytest.mark.parametrize("q", ["ışık", "Işık", "IŞIK", "isik", "yildiz"])
def test_search_treats_dotless_i_as_i(api, admin, sign_in, q: str) -> None:
    """MySQL harmanlaması `ı`'yı `i` saymaz (#301); arama iki tarafı da `ı` → `i` çevirir."""
    target = sign_in(name="Işık Yıldız")
    sign_in(name="Ilgın Demir")

    assert [u["id"] for u in _get(api, admin, q=q).json()["items"]] == [target.id]


@pytest.mark.parametrize("wildcard", ["%", "_", "!"])
def test_search_does_not_treat_input_as_a_pattern(api, admin, sign_in, wildcard) -> None:
    sign_in(name="Joker Yok")
    literal = sign_in(name=f"Joker{wildcard}Var")

    found = _get(api, admin, q=f"Joker{wildcard}").json()["items"]

    assert [u["id"] for u in found] == [literal.id]


def test_pages_cover_every_user_once(api, admin, sign_in) -> None:
    people = [sign_in(name=f"Sayfali Kisi {i}") for i in range(5)]
    seen: list[int] = []
    cursor = None
    while True:
        params = {"q": "Sayfali Kisi", "limit": 2} | ({"cursor": cursor} if cursor else {})
        page = _get(api, admin, **params).json()
        assert len(page["items"]) <= 2
        seen += [u["id"] for u in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break

    assert seen == [p.id for p in reversed(people)]  # en yeni kayıt önce (ADR-0008 §3.3)


def test_list_rejects_bad_parameters(api, admin) -> None:
    assert error(_get(api, admin, limit=0)) == (422, "VALIDATION_ERROR")
    assert error(_get(api, admin, q="x" * 101)) == (422, "VALIDATION_ERROR")
    assert error(_get(api, admin, cursor="bozuk")) == (400, "INVALID_CURSOR")


def test_get_one_user(api, admin, sign_in) -> None:
    moderator = sign_in(Role.STUDENT, Role.COMMUNITY_MODERATOR)

    body = _get(api, admin, f"/{moderator.id}").json()

    assert (body["id"], body["roles"]) == (moderator.id, ["community_moderator", "student"])


def test_unknown_user_is_not_found(api, admin) -> None:
    missing = 2_000_000_000
    assert error(_get(api, admin, f"/{missing}")) == (404, "USER_NOT_FOUND")
    assert error(_set_roles(api, admin, missing, "student")) == (404, "USER_NOT_FOUND")
    assert error(_set_status(api, admin, missing, "suspended")) == (404, "USER_NOT_FOUND")


# --- Roller ------------------------------------------------------------------------------------
def test_role_change_applies_at_the_next_request(api, admin, sign_in) -> None:
    student = sign_in()
    assert error(_get(api, student)) == (403, "FORBIDDEN")

    granted = _set_roles(api, admin, student.id, "student", "admin")

    assert granted.status_code == 200
    assert granted.json()["roles"] == ["admin", "student"]
    assert _get(api, student).status_code == 200  # aynı token, yeniden giriş yok

    assert _set_roles(api, admin, student.id, "student").json()["roles"] == ["student"]
    assert error(_get(api, student)) == (403, "FORBIDDEN")


def test_roles_are_replaced_not_added(api, admin, sign_in) -> None:
    student = sign_in()

    changed = _set_roles(api, admin, student.id, "club_representative", "club_representative")

    assert changed.json()["roles"] == ["club_representative"]


@pytest.mark.parametrize("roles", [[], ["superhero"], ["student", "superhero"], None, "student"])
def test_invalid_roles_are_rejected(api, admin, sign_in, roles) -> None:
    student = sign_in()

    response = api.put(f"{USERS}/{student.id}/roles", json={"roles": roles}, headers=admin.headers)

    assert error(response) == (422, "VALIDATION_ERROR")
    assert _me(api, student).json()["roles"] == ["student"]


def test_unverified_account_gets_no_role(api, admin, db: Session) -> None:
    """`scripts/manage_users.py` ile aynı kural: adresin sahibinin açtığı bilinmiyor."""
    user = create_user(
        db, email="dogrulanmamis-admin@itu.edu.tr", full_name="Doğrulanmamış", password_hash="x"
    )
    db.commit()

    assert error(_set_roles(api, admin, user.id, "admin")) == (409, "USER_NOT_VERIFIED")
    assert _get(api, admin, f"/{user.id}").json()["roles"] == ["student"]


def test_admin_cannot_drop_their_own_admin_role(api, admin) -> None:
    """Sistem adminsiz kalmasın (ADR-0007, sonuçlar)."""
    assert error(_set_roles(api, admin, admin.id, "student")) == (409, "ADMIN_SELF_DEMOTION")
    assert _me(api, admin).json()["roles"] == ["admin", "student"]


def test_admin_can_change_their_other_roles(api, admin) -> None:
    changed = _set_roles(api, admin, admin.id, "admin", "community_moderator")

    assert changed.status_code == 200
    assert changed.json()["roles"] == ["admin", "community_moderator"]


# --- Askıya alma ---------------------------------------------------------------------------------
def test_suspending_closes_open_sessions_at_once(api, admin, sign_in) -> None:
    student = sign_in()
    assert _me(api, student).status_code == 200

    suspended = _set_status(api, admin, student.id, "suspended")

    assert suspended.status_code == 200
    assert suspended.json()["status"] == "suspended"
    assert error(_me(api, student)) == (403, "ACCOUNT_SUSPENDED")


def test_old_sessions_stay_closed_after_reactivation(api, admin, sign_in) -> None:
    student = sign_in()
    _set_status(api, admin, student.id, "suspended")

    assert _set_status(api, admin, student.id, "active").json()["status"] == "active"

    assert error(_me(api, student)) == (401, "SESSION_EXPIRED")
    refreshed = api.post(f"{API}/auth/refresh", json={"refresh_token": student.refresh_token})
    assert error(refreshed) == (401, "SESSION_EXPIRED")


@pytest.mark.parametrize("status", ["deleted", "", None])
def test_invalid_status_is_rejected(api, admin, sign_in, status) -> None:
    student = sign_in()

    assert error(_set_status(api, admin, student.id, status)) == (422, "VALIDATION_ERROR")
    assert _me(api, student).status_code == 200


def test_admin_cannot_suspend_themselves(api, admin) -> None:
    assert error(_set_status(api, admin, admin.id, "suspended")) == (409, "ADMIN_SELF_SUSPENSION")
    assert _me(api, admin).status_code == 200
    assert _set_status(api, admin, admin.id, "active").status_code == 200
