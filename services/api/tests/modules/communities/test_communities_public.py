"""T-03.1 (#15): `communities.public` arayüzü.

Kullananlar: #21 slaytlar (`can_moderate`, `is_member`), #17 dilekçeler (FR-17,
`ensure_community_for_course`), #31 profil (FR-38, `list_user_communities`), #19 çalışma
grupları (FR-18, `get_community_ref`, `is_community_member`).
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.communities.models import Community, CommunityMember
from app.modules.communities.public import (
    CommunityRef,
    can_moderate,
    ensure_community_for_course,
    get_community_ref,
    is_community_member,
    is_member,
    list_user_communities,
)
from app.modules.users.public import Role, set_user_roles

API = "/api/v1/communities"


def _community_id(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


# --- is_member ---------------------------------------------------------------------------------
def test_is_member_follows_joining_and_leaving(as_student, student, courses, db) -> None:
    course_id = courses["BLG 101E"]
    community_id = _community_id(as_student, course_id)
    assert is_member(db, student.id, course_id) is False

    as_student.put(f"{API}/{community_id}/membership")
    assert is_member(db, student.id, course_id) is True

    as_student.delete(f"{API}/{community_id}/membership")
    assert is_member(db, student.id, course_id) is False


def test_is_member_is_false_without_a_community(student, courses, db) -> None:
    assert is_member(db, student.id, courses["MAT 103E"]) is False
    assert is_member(db, student.id, 999_999) is False


# --- get_community_ref / is_community_member (#19) ---------------------------------------------
def test_get_community_ref_returns_a_reference_by_id(as_student, courses, db) -> None:
    community_id = _community_id(as_student, courses["BLG 101E"])

    ref = get_community_ref(db, community_id)

    assert isinstance(ref, CommunityRef)
    assert (ref.id, ref.course_id, ref.code) == (community_id, courses["BLG 101E"], "BLG 101E")


def test_get_community_ref_finds_a_community_without_a_course(student, db) -> None:
    created = ensure_community_for_course(db, code="BLG 499E", name="Açılmayan Ders")

    assert get_community_ref(db, created.id) == created


def test_get_community_ref_is_none_for_an_unknown_id(db) -> None:
    assert get_community_ref(db, 999_999) is None


def test_is_community_member_follows_joining_and_leaving(as_student, student, courses, db) -> None:
    community_id = _community_id(as_student, courses["BLG 101E"])
    assert is_community_member(db, student.id, community_id) is False

    as_student.put(f"{API}/{community_id}/membership")
    assert is_community_member(db, student.id, community_id) is True

    as_student.delete(f"{API}/{community_id}/membership")
    assert is_community_member(db, student.id, community_id) is False


def test_is_community_member_works_without_a_course(make_user, db) -> None:
    member, other = make_user(Role.STUDENT), make_user(Role.STUDENT)
    created = ensure_community_for_course(
        db, code="BLG 499E", name="Açılmayan Ders", member_ids=[member.id]
    )

    assert is_community_member(db, member.id, created.id) is True
    assert is_community_member(db, other.id, created.id) is False


def test_is_community_member_is_false_for_an_unknown_community(student, db) -> None:
    assert is_community_member(db, student.id, 999_999) is False


# --- can_moderate ------------------------------------------------------------------------------
def test_admin_can_moderate_every_course(admin, courses, db) -> None:
    assert can_moderate(db, admin.id, courses["BLG 101E"]) is True
    assert can_moderate(db, admin.id, courses["MAT 103E"]) is True


def test_moderator_can_moderate_only_the_assigned_course(
    as_admin, moderator, student, courses, db
) -> None:
    blg = _community_id(as_admin, courses["BLG 101E"])
    as_admin.put(f"{API}/{blg}/moderators/{moderator.id}")

    assert can_moderate(db, moderator.id, courses["BLG 101E"]) is True
    assert can_moderate(db, moderator.id, courses["MAT 103E"]) is False
    assert can_moderate(db, student.id, courses["BLG 101E"]) is False


def test_moderation_ends_with_the_role(as_admin, moderator, courses, db) -> None:
    blg = _community_id(as_admin, courses["BLG 101E"])
    as_admin.put(f"{API}/{blg}/moderators/{moderator.id}")

    set_user_roles(db, moderator.id, [Role.STUDENT])

    assert can_moderate(db, moderator.id, courses["BLG 101E"]) is False


def test_unknown_user_cannot_moderate(courses, db) -> None:
    assert can_moderate(db, 999_999, courses["BLG 101E"]) is False


# --- ensure_community_for_course ---------------------------------------------------------------
def test_ensure_creates_the_course_community_with_members(make_user, courses, db) -> None:
    signers = [make_user(), make_user()]

    ref = ensure_community_for_course(
        db, course_id=courses["MAT 103E"], member_ids=[u.id for u in signers]
    )
    db.commit()

    assert ref == CommunityRef(
        id=ref.id, course_id=courses["MAT 103E"], code="MAT 103E", name="Matematik I"
    )
    assert all(is_member(db, u.id, courses["MAT 103E"]) for u in signers)


def test_ensure_reuses_the_community_and_does_not_duplicate_members(
    as_student, student, make_user, courses, db
) -> None:
    existing = _community_id(as_student, courses["BLG 101E"])
    as_student.put(f"{API}/{existing}/membership")
    other = make_user()

    ref = ensure_community_for_course(
        db, course_id=courses["BLG 101E"], member_ids=[student.id, other.id, other.id]
    )
    db.commit()

    assert ref.id == existing
    assert _count(db, Community) == 1
    assert _count(db, CommunityMember) == 2


def test_ensure_creates_a_community_for_a_course_not_offered(student, courses, db) -> None:
    """FR-17: açılmayan dersin dilekçesi topluluğu ders satırı olmadan kurar."""
    ref = ensure_community_for_course(
        db, code="BLG 499E", name="Bitirme Projesi", member_ids=[student.id]
    )
    again = ensure_community_for_course(db, code="BLG 499E", name="Bitirme Projesi")
    db.commit()

    assert ref.course_id is None
    assert (ref.code, ref.name) == ("BLG 499E", "Bitirme Projesi")
    assert again.id == ref.id
    assert [c.id for c in list_user_communities(db, student.id)] == [ref.id]


def test_ensure_does_not_hide_an_unknown_member(student, courses, db) -> None:
    """Yalnızca "zaten üye" (unique) yutulur; olmayan kullanıcı (FK) çağırana hata olarak döner."""
    with pytest.raises(IntegrityError):
        ensure_community_for_course(
            db, course_id=courses["BLG 101E"], member_ids=[student.id, 999_999]
        )


def test_ensure_rejects_an_unknown_course(courses, db) -> None:
    with pytest.raises(NotFoundError):
        ensure_community_for_course(db, course_id=999_999)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"code": "BLG 499E"},
        {"name": "Bitirme Projesi"},
        {"code": " ", "name": "Bitirme"},
        {"code": "B" * 17, "name": "Bitirme Projesi"},
        {"code": "BLG 499E", "name": "B" * 201},
    ],
)
def test_ensure_needs_a_course_or_a_valid_code_and_name(courses, db, kwargs: dict) -> None:
    with pytest.raises(ValueError):
        ensure_community_for_course(db, **kwargs)


# --- list_user_communities ---------------------------------------------------------------------
def test_list_user_communities_returns_joined_ones_by_name(
    as_student, student, make_user, client_for, courses, db
) -> None:
    for code in ("MAT 103E", "BLG 101E"):
        as_student.put(f"{API}/{_community_id(as_student, courses[code])}/membership")
    client_for(make_user()).put(
        f"{API}/{_community_id(as_student, courses['BLG 101E'])}/membership"
    )

    refs = list_user_communities(db, student.id)

    assert [r.code for r in refs] == ["BLG 101E", "MAT 103E"]
    assert list_user_communities(db, 999_999) == []
