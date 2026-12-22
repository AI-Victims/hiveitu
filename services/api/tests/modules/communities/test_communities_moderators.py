"""#407: topluluğun moderatörleri (`GET /communities/{id}/moderators`).

`/members`'tan farkı: üyelik şartı yok. Topluluktan ayrılan ya da hiç katılmamış bir moderatör
burada görünür, `/members`'ta görünmez (çalışma grubu daveti o listeyi kullanır, #297).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.modules.communities.models import CommunityModerator
from app.modules.users.models import UserRole
from app.modules.users.public import (
    Role,
    User,
    UserStatus,
    create_user,
    set_user_roles,
    set_user_status,
)

API = "/api/v1/communities"


def _community_id(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _join(client: TestClient, community_id: int) -> None:
    response = client.put(f"{API}/{community_id}/membership")
    assert response.status_code == 200, response.text


def _assign(admin: TestClient, community_id: int, user: User) -> None:
    response = admin.put(f"{API}/{community_id}/moderators/{user.id}")
    assert response.status_code == 204, response.text


def _names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["full_name"] for item in response.json()["items"]]


@pytest.fixture
def community_id(as_student, courses) -> int:
    community_id = _community_id(as_student, courses["BLG 101E"])
    _join(as_student, community_id)
    return community_id


@pytest.fixture
def outsider(make_user, as_admin, community_id) -> User:
    """Bu topluluğun moderatörü, ama üyesi değil."""
    user = make_user(name="Zeynep Asistan")
    _assign(as_admin, community_id, user)
    return user


def test_member_sees_a_moderator_who_is_not_a_member(as_student, community_id, outsider) -> None:
    response = as_student.get(f"{API}/{community_id}/moderators")

    assert response.status_code == 200, response.text
    assert response.json() == {
        "items": [{"id": outsider.id, "full_name": "Zeynep Asistan", "is_moderator": True}],
        "next_cursor": None,
    }
    assert "Zeynep Asistan" not in _names(as_student.get(f"{API}/{community_id}/members"))


def test_moderator_who_left_the_community_stays_listed(
    as_student, student, as_admin, community_id
) -> None:
    _assign(as_admin, community_id, student)

    assert as_student.delete(f"{API}/{community_id}/membership").status_code == 204

    assert _names(as_admin.get(f"{API}/{community_id}/moderators")) == ["Mert Öğrenci"]


def test_only_active_moderators_of_this_community_are_listed(
    make_user, as_admin, as_student, courses, community_id, outsider, db: Session
) -> None:
    other = _community_id(as_student, courses["MAT 103E"])
    lost_role, suspended, elsewhere = (
        make_user(name=name) for name in ("Rolü Alınmış", "Askıda", "Başka Topluluk")
    )
    _assign(as_admin, community_id, lost_role)
    set_user_roles(db, lost_role.id, [Role.STUDENT])
    _assign(as_admin, community_id, suspended)
    set_user_status(db, suspended.id, UserStatus.SUSPENDED)
    _assign(as_admin, other, elsewhere)
    unverified = create_user(
        db, email="dogrulanmamis@itu.edu.tr", full_name="Doğrulanmamış", password_hash="x"
    )
    db.add(UserRole(user_id=unverified.id, role=Role.COMMUNITY_MODERATOR.value))
    db.add(CommunityModerator(community_id=community_id, user_id=unverified.id))
    db.commit()

    assert _names(as_student.get(f"{API}/{community_id}/moderators")) == ["Zeynep Asistan"]


def test_moderators_are_paginated_by_name_then_id(
    make_user, as_admin, as_student, community_id
) -> None:
    people = [make_user(name=name) for name in ("Can Aydın", "Can Aydın", "Ali Demir")]
    for user in reversed(people):
        _assign(as_admin, community_id, user)
    url = f"{API}/{community_id}/moderators"

    first = as_student.get(url, params={"limit": 2}).json()
    second = as_student.get(url, params={"limit": 2, "cursor": first["next_cursor"]}).json()

    ids = [item["id"] for item in first["items"] + second["items"]]
    assert ids == [people[2].id, *sorted([people[0].id, people[1].id])]
    assert len(first["items"]) == 2
    assert second["next_cursor"] is None


def test_listing_moderators_reads_no_private_columns(
    as_student, community_id, outsider, db: Session, db_engine: Engine
) -> None:
    db.expunge_all()  # İstekteki gibi taze nesneler; testte oluşturulanlar zaten yüklü.
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args) -> None:
        statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        response = as_student.get(f"{API}/{community_id}/moderators")
    finally:
        event.remove(db_engine, "before_cursor_execute", record)

    assert _names(response) == ["Zeynep Asistan"]
    assert len([s for s in statements if "user_roles" in s]) == 1, statements
    assert not [s for s in statements if "password_hash" in s or "users.email," in s], statements


# --- Yetki ve hata durumları ------------------------------------------------------------------
def test_admin_and_the_moderator_can_list(client_for, as_admin, community_id, outsider, db) -> None:
    db.refresh(outsider)
    for client in (as_admin, client_for(outsider)):
        assert _names(client.get(f"{API}/{community_id}/moderators")) == ["Zeynep Asistan"]


def test_non_member_cannot_list_moderators(make_user, client_for, community_id, outsider) -> None:
    response = client_for(make_user(name="Üye Değil")).get(f"{API}/{community_id}/moderators")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_listing_moderators_requires_login(client, db) -> None:
    assert client.get(f"{API}/1/moderators").status_code == 401


def test_moderators_of_an_unknown_community_are_not_found(as_student, courses) -> None:
    response = as_student.get(f"{API}/999999/moderators")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


@pytest.mark.parametrize(("params", "status"), [({"cursor": "bozuk"}, 400), ({"limit": 0}, 422)])
def test_invalid_paging_is_rejected(as_student, community_id, params, status: int) -> None:
    response = as_student.get(f"{API}/{community_id}/moderators", params=params)

    assert response.status_code == status
