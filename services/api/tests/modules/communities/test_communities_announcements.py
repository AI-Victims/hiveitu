"""T-03.1 (#15): duyurular (FR-10) ve topluluk bazında moderatör ataması."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.communities.models import Announcement, CommunityModerator
from app.modules.users.public import (
    Role,
    UserStatus,
    create_user,
    set_user_roles,
    set_user_status,
)

API = "/api/v1/communities"
ANNOUNCEMENT = {"title": "Ara sınav tarihi", "body": "Ara sınav 20 Aralık'ta 10.00'da."}


def _community_id(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _assign(admin: TestClient, community_id: int, user_id: int) -> None:
    response = admin.put(f"{API}/{community_id}/moderators/{user_id}")
    assert response.status_code == 204, response.text


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


# --- Moderatör ataması (yalnızca admin) --------------------------------------------------------
def test_admin_assigns_a_moderator_who_can_then_moderate(
    as_admin, as_moderator, moderator, courses
) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])
    assert as_moderator.get(f"{API}/{community_id}").json()["can_moderate"] is False

    _assign(as_admin, community_id, moderator.id)

    assert as_moderator.get(f"{API}/{community_id}").json()["can_moderate"] is True


def test_assigning_twice_keeps_one_row(as_admin, moderator, courses, db) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    _assign(as_admin, community_id, moderator.id)
    _assign(as_admin, community_id, moderator.id)

    assert _count(db, CommunityModerator) == 1


def test_admin_removes_a_moderator(as_admin, as_moderator, moderator, courses) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, moderator.id)

    removed = as_admin.delete(f"{API}/{community_id}/moderators/{moderator.id}")
    again = as_admin.delete(f"{API}/{community_id}/moderators/{moderator.id}")

    assert removed.status_code == 204
    assert again.status_code == 204
    assert as_moderator.get(f"{API}/{community_id}").json()["can_moderate"] is False


def test_assigning_gives_the_moderator_role_to_a_user_without_it(
    as_admin, student, client_for, courses, db
) -> None:
    """#407: rol önceden verilmek zorunda değil; atama rolü de verir ve kişi moderasyon yapar."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    other_id = _community_id(as_admin, courses["MAT 103E"])

    _assign(as_admin, community_id, student.id)

    db.refresh(student)
    assert student.role_set == {Role.STUDENT, Role.COMMUNITY_MODERATOR}
    as_new_moderator = client_for(student)
    published = as_new_moderator.post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)
    elsewhere = as_new_moderator.post(f"{API}/{other_id}/announcements", json=ANNOUNCEMENT)
    assert published.status_code == 201, published.text
    assert elsewhere.status_code == 403


def test_removing_a_moderator_keeps_the_role(as_admin, student, courses, db) -> None:
    """Rol kaldırılınca atama silinmediği gibi, atama kaldırılınca da rol kalır (#407)."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, student.id)

    removed = as_admin.delete(f"{API}/{community_id}/moderators/{student.id}")

    assert removed.status_code == 204
    assert _count(db, CommunityModerator) == 0
    db.refresh(student)
    assert Role.COMMUNITY_MODERATOR in student.role_set


def test_unverified_account_cannot_be_assigned(as_admin, courses, db) -> None:
    """`/admin` uçlarıyla aynı kural: hesabı adresin sahibi açmamış olabilir."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    unverified = create_user(
        db, email="dogrulanmamis@itu.edu.tr", full_name="Doğrulanmamış", password_hash="x"
    )
    db.commit()

    response = as_admin.put(f"{API}/{community_id}/moderators/{unverified.id}")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "USER_NOT_VERIFIED"
    assert _count(db, CommunityModerator) == 0
    db.refresh(unverified)
    assert unverified.role_set == {Role.STUDENT}


def test_suspended_account_can_be_assigned(as_admin, student, courses, db) -> None:
    """`/admin` rol uçları gibi: askıdaki hesap giriş yapamaz, atama askı kalkınca işe yarar."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    set_user_status(db, student.id, UserStatus.SUSPENDED)

    _assign(as_admin, community_id, student.id)

    assert _count(db, CommunityModerator) == 1


def test_assigning_an_unknown_user_or_community_returns_404(as_admin, courses) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    unknown_user = as_admin.put(f"{API}/{community_id}/moderators/999999")
    unknown_community = as_admin.put(f"{API}/999999/moderators/1")

    assert unknown_user.status_code == 404
    assert unknown_user.json()["error"]["code"] == "USER_NOT_FOUND"
    assert unknown_community.status_code == 404
    assert unknown_community.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


@pytest.mark.parametrize("method", ["put", "delete"])
def test_moderators_of_an_unknown_community_return_404(
    as_admin, moderator, courses, method: str
) -> None:
    response = getattr(as_admin, method)(f"{API}/999999/moderators/{moderator.id}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


def test_removing_an_unknown_user_returns_404(as_admin, courses) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    response = as_admin.delete(f"{API}/{community_id}/moderators/999999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "USER_NOT_FOUND"


@pytest.mark.parametrize("method", ["put", "delete"])
def test_students_cannot_assign_moderators(as_student, student, courses, db, method: str) -> None:
    community_id = _community_id(as_student, courses["BLG 101E"])

    response = getattr(as_student, method)(f"{API}/{community_id}/moderators/{student.id}")

    assert response.status_code == 403
    assert _count(db, CommunityModerator) == 0


@pytest.mark.parametrize("method", ["put", "delete"])
def test_only_admins_assign_moderators(
    as_moderator, moderator, as_admin, courses, method: str
) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    response = getattr(as_moderator, method)(f"{API}/{community_id}/moderators/{moderator.id}")

    assert response.status_code == 403


def test_losing_the_moderator_role_ends_moderation(
    as_admin, moderator, client_for, courses, db
) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, moderator.id)

    set_user_roles(db, moderator.id, [Role.STUDENT])
    db.refresh(moderator)

    assert client_for(moderator).get(f"{API}/{community_id}").json()["can_moderate"] is False


def test_moderator_without_the_role_cannot_publish(
    as_admin, moderator, client_for, courses, db
) -> None:
    """Asıl yetki yolu: rolü alınan moderatörün duyurusu 403 alır ve yazılmaz (#101 incelemesi)."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, moderator.id)
    set_user_roles(db, moderator.id, [Role.STUDENT])
    db.refresh(moderator)

    response = client_for(moderator).post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert _count(db, Announcement) == 0


def test_restoring_the_role_makes_the_old_assignment_valid_again(
    as_admin, moderator, client_for, courses, db
) -> None:
    """Rol alınınca atama satırı kalır; rol geri verilirse atama yeniden geçerli (Varsayımlar)."""
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, moderator.id)
    set_user_roles(db, moderator.id, [Role.STUDENT])
    set_user_roles(db, moderator.id, [Role.STUDENT, Role.COMMUNITY_MODERATOR])
    db.refresh(moderator)

    response = client_for(moderator).post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)

    assert response.status_code == 201, response.text


# --- Duyuru yayımlama --------------------------------------------------------------------------
def test_assigned_moderator_publishes_an_announcement(
    as_admin, as_moderator, moderator, courses
) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])
    _assign(as_admin, community_id, moderator.id)

    response = as_moderator.post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == ANNOUNCEMENT["title"]
    assert body["body"] == ANNOUNCEMENT["body"]
    assert body["community_id"] == community_id
    assert body["author"] == {"id": moderator.id, "full_name": "Zeynep Moderatör"}
    assert body["created_at"]


def test_admin_publishes_in_any_community(as_admin, admin, courses) -> None:
    for code in ("BLG 101E", "MAT 103E"):
        community_id = _community_id(as_admin, courses[code])

        response = as_admin.post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)

        assert response.status_code == 201, response.text
        assert response.json()["author"]["id"] == admin.id


def test_moderator_of_another_community_cannot_publish(
    as_admin, as_moderator, moderator, courses, db
) -> None:
    blg = _community_id(as_admin, courses["BLG 101E"])
    mat = _community_id(as_admin, courses["MAT 103E"])
    _assign(as_admin, blg, moderator.id)

    response = as_moderator.post(f"{API}/{mat}/announcements", json=ANNOUNCEMENT)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert _count(db, Announcement) == 0


def test_unassigned_moderator_and_members_cannot_publish(
    as_student, as_moderator, courses, db
) -> None:
    community_id = _community_id(as_student, courses["BLG 101E"])
    as_student.put(f"{API}/{community_id}/membership")

    for client in (as_student, as_moderator):
        response = client.post(f"{API}/{community_id}/announcements", json=ANNOUNCEMENT)
        assert response.status_code == 403

    assert _count(db, Announcement) == 0


@pytest.mark.parametrize(
    "body",
    [
        {"title": "", "body": "Metin"},
        {"title": "Başlık", "body": ""},
        {"title": "   ", "body": "Metin"},
        {"title": "Başlık", "body": " \n\t "},
        {"title": "B" * 201, "body": "Metin"},
        {"title": "Başlık", "body": "M" * 5001},
        {"title": "Başlık"},
    ],
)
def test_invalid_announcement_is_rejected(as_admin, courses, db, body: dict) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    response = as_admin.post(f"{API}/{community_id}/announcements", json=body)

    assert response.status_code == 422
    assert _count(db, Announcement) == 0


def test_text_is_stored_without_surrounding_whitespace(as_admin, courses) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    response = as_admin.post(
        f"{API}/{community_id}/announcements",
        json={"title": "  Ara sınav  ", "body": "\n Salon değişti. \n"},
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Ara sınav"
    assert response.json()["body"] == "Salon değişti."


def test_unknown_fields_are_ignored(as_admin, courses) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])

    response = as_admin.post(
        f"{API}/{community_id}/announcements", json={**ANNOUNCEMENT, "pinned": True}
    )

    assert response.status_code == 201
    assert "pinned" not in response.json()


def test_publishing_in_an_unknown_community_returns_404(as_admin, courses) -> None:
    response = as_admin.post(f"{API}/999999/announcements", json=ANNOUNCEMENT)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


# --- Duyuruları okuma (herkese açık, en yeni üstte) --------------------------------------------
def test_announcements_are_visible_to_non_members_newest_first(
    as_admin, make_user, client_for, courses
) -> None:
    community_id = _community_id(as_admin, courses["BLG 101E"])
    for i in range(3):
        as_admin.post(
            f"{API}/{community_id}/announcements", json={"title": f"Duyuru {i}", "body": "Metin"}
        )
    outsider = client_for(make_user())

    response = outsider.get(f"{API}/{community_id}/announcements")

    assert response.status_code == 200, response.text
    assert [a["title"] for a in response.json()["items"]] == ["Duyuru 2", "Duyuru 1", "Duyuru 0"]


def test_announcements_are_paginated_and_per_community(as_admin, courses) -> None:
    blg = _community_id(as_admin, courses["BLG 101E"])
    mat = _community_id(as_admin, courses["MAT 103E"])
    for i in range(3):
        as_admin.post(f"{API}/{blg}/announcements", json={"title": f"BLG {i}", "body": "Metin"})
    as_admin.post(f"{API}/{mat}/announcements", json={"title": "MAT", "body": "Metin"})

    first = as_admin.get(f"{API}/{blg}/announcements", params={"limit": 2}).json()
    second = as_admin.get(
        f"{API}/{blg}/announcements", params={"limit": 2, "cursor": first["next_cursor"]}
    ).json()

    titles = [a["title"] for a in first["items"] + second["items"]]
    assert titles == ["BLG 2", "BLG 1", "BLG 0"]
    assert second["next_cursor"] is None


def test_announcements_of_an_unknown_community_return_404(as_student, courses) -> None:
    response = as_student.get(f"{API}/999999/announcements")

    assert response.status_code == 404


def test_invalid_cursor_is_rejected(as_student, courses) -> None:
    community_id = _community_id(as_student, courses["BLG 101E"])

    response = as_student.get(f"{API}/{community_id}/announcements", params={"cursor": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", f"{API}/1/announcements"),
        ("post", f"{API}/1/announcements"),
        ("put", f"{API}/1/moderators/1"),
        ("delete", f"{API}/1/moderators/1"),
    ],
)
def test_announcement_and_moderator_endpoints_require_login(
    client, db, method: str, path: str
) -> None:
    kwargs = {"json": ANNOUNCEMENT} if method == "post" else {}

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401
