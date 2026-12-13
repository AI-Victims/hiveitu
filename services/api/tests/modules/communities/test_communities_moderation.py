"""#34: moderasyonun kullandığı `communities.public` okuma fonksiyonları (ADR-0013 §5–§7).

Bildirilen başlık ve yorumun metni, yazarı, topluluğu ve kaldırılma durumu ile bir kullanıcının
yönettiği topluluklar.
"""

import pytest
from sqlalchemy.orm import Session

from app.modules.communities.public import (
    ReportableContent,
    ensure_community_for_course,
    get_reportable_comments,
    get_reportable_threads,
    moderated_community_ids,
    remove_comment,
    remove_thread,
)
from app.modules.users.public import Role, set_user_roles

API = "/api/v1/communities"


@pytest.fixture
def community_id(as_student, courses) -> int:
    community_id = as_student.get(f"{API}/courses/{courses['BLG 101E']}").json()["id"]
    assert as_student.put(f"{API}/{community_id}/membership").status_code == 200
    return community_id


@pytest.fixture
def thread_id(as_student, community_id) -> int:
    response = as_student.post(
        f"{API}/{community_id}/threads", json={"title": "Ödev 2", "body": "n kaç olmalı?"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def comment_id(as_student, thread_id) -> int:
    response = as_student.post(f"{API}/threads/{thread_id}/comments", json={"body": "n = 10"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_reportable_thread_has_title_and_body(db, student, community_id, thread_id) -> None:
    assert get_reportable_threads(db, [thread_id, 999_999]) == {
        thread_id: ReportableContent(
            id=thread_id,
            community_id=community_id,
            author_id=student.id,
            text="Ödev 2\n\nn kaç olmalı?",
            is_removed=False,
        )
    }


def test_reportable_comment_has_the_community_of_its_thread(
    db, student, community_id, comment_id
) -> None:
    assert get_reportable_comments(db, [comment_id, 999_999]) == {
        comment_id: ReportableContent(
            id=comment_id,
            community_id=community_id,
            author_id=student.id,
            text="n = 10",
            is_removed=False,
        )
    }


def test_removed_content_keeps_its_text_for_the_moderation_record(
    db, thread_id, comment_id
) -> None:
    """Kaldırma commit edilmeden de okunur: moderasyon kopyayı aynı transaction'da alır."""
    remove_comment(db, comment_id)
    comment = get_reportable_comments(db, [comment_id])[comment_id]
    assert (comment.text, comment.is_removed) == ("n = 10", True)

    remove_thread(db, thread_id)
    thread = get_reportable_threads(db, [thread_id])[thread_id]
    assert (thread.text, thread.is_removed) == ("Ödev 2\n\nn kaç olmalı?", True)


def test_comment_of_a_removed_thread_counts_as_removed(db, thread_id, comment_id) -> None:
    """Gövdesi artık kimseye görünmez; bildirilecek bir şey kalmamıştır."""
    remove_thread(db, thread_id)

    assert get_reportable_comments(db, [comment_id])[comment_id].is_removed is True


def test_no_ids_give_no_content(db: Session) -> None:
    assert get_reportable_threads(db, []) == {}
    assert get_reportable_comments(db, []) == {}


def test_moderated_community_ids_are_the_assigned_ones(
    as_admin, moderator, community_id, db
) -> None:
    ensure_community_for_course(db, code="BLG 499E", name="Açılmayan Ders")
    assert moderated_community_ids(db, moderator.id) == set()

    as_admin.put(f"{API}/{community_id}/moderators/{moderator.id}")
    assert moderated_community_ids(db, moderator.id) == {community_id}

    # Atama dursa da yetki rolle birlikte biter (`can_moderate` ile aynı kural).
    set_user_roles(db, moderator.id, [Role.STUDENT])
    assert moderated_community_ids(db, moderator.id) == set()


def test_moderated_community_ids_of_an_unknown_user_are_empty(db: Session) -> None:
    assert moderated_community_ids(db, 999_999) == set()
