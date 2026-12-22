"""#34: `GET /api/v1/moderation/queue` (FR-40, FR-42, ADR-0013 §6)."""

from datetime import datetime

import pytest
from moderation_testdata import (
    API,
    QUESTION,
    QUEUE,
    act,
    code,
    dismissed,
    keys,
    queue,
    removed,
    reported,
    row_of,
)
from sqlalchemy import func, select, update

from app.modules.communities.models import Community, CommunityThread
from app.modules.moderation.models import ItemState, ModerationItem
from app.modules.users.public import Role


def test_row_shows_the_item_its_reports_and_texts(
    as_reporter, reporter, as_second, second, as_moderator, author, community_id, thread, clock
) -> None:
    reported(as_reporter, thread, "Hakaret")
    clock.at(60)
    reported(as_second, thread, "Spam")

    (row,) = queue(as_moderator)["items"]

    assert row.pop("id") > 0
    assert row == {
        "item_type": "thread",
        "item_id": thread.item_id,
        "answer_version": None,
        "community_id": community_id,
        "author": {"id": author.id, "full_name": "Yazar Öğrenci", "email": None},
        "state": "open",
        "report_count": 2,
        "new_report_count": 2,
        "last_reported_at": "2026-12-13T10:01:00Z",
        "dismissed_at": None,
        "reports": [
            {
                "reporter": {"id": reporter.id, "full_name": "Raportör Bir"},
                "reason": "Hakaret",
                "content_version": 1,
                "created_at": "2026-12-13T10:00:00Z",
            },
            {
                "reporter": {"id": second.id, "full_name": "Raportör İki"},
                "reason": "Spam",
                "content_version": 1,
                "created_at": "2026-12-13T10:01:00Z",
            },
        ],
        "reported_texts": [{"content_version": 1, "text": "Kötü başlık\n\nGövde"}],
        "current_text": "Kötü başlık\n\nGövde",
        "removed_by": None,
        "removed_at": None,
        "removed_text": None,
        "ai_score": None,
        "ai_category": None,
        "ai_reason": None,
        "ai_flags": [],
    }


def test_reported_text_stays_next_to_the_current_text(
    db, as_reporter, as_moderator, thread
) -> None:
    """ADR-0013 §6.2: yazar, içeriği değiştirerek bildirileni gizleyemez."""
    reported(as_reporter, thread)
    db.execute(
        update(CommunityThread)
        .where(CommunityThread.id == thread.item_id)
        .values(title="Masum", body="Başlık")
    )
    db.commit()

    row = row_of(as_moderator, thread)

    assert [t["text"] for t in row["reported_texts"]] == ["Kötü başlık\n\nGövde"]
    assert row["current_text"] == "Masum\n\nBaşlık"


def test_answer_row_has_the_question_and_the_answer(as_reporter, as_moderator, answer) -> None:
    reported(as_reporter, answer)

    text = f"Soru: {QUESTION}\n\nCevap: İlk cevap [Slayt #2]."
    row = row_of(as_moderator, answer)
    assert row["reported_texts"] == [{"content_version": 1, "text": text}]
    assert row["current_text"] == text


def test_answer_of_a_removed_document_stays_in_the_queue(
    as_reporter, as_moderator, as_admin, answer, document_id
) -> None:
    """Dokümanla birlikte cevabın satırı silinir (ADR-0006 §5); kayıt okunabilir kalır ve
    moderatör karar verebilir."""
    reported(as_reporter, answer)
    assert as_admin.delete(f"{API}/slides/documents/{document_id}").status_code == 204

    row = row_of(as_moderator, answer)
    assert row["current_text"] is None
    assert "İlk cevap" in row["reported_texts"][0]["text"]

    after = removed(as_moderator, answer)
    assert after["state"] == "removed"
    assert after["removed_text"] == row["reported_texts"][0]["text"]


def test_queue_and_decisions_do_not_create_a_community(
    db, as_admin, answer_without_community
) -> None:
    """Topluluğu yalnızca bildirme oluşturur. Topluluksuz öğeyi (§6.3) yalnızca admin görür."""
    item = ModerationItem(
        item_type=answer_without_community.item_type,
        item_id=answer_without_community.item_id,
        answer_version=answer_without_community.answer_version,
        community_id=None,
        state=ItemState.OPEN,
        report_count=0,
        last_reported_at=datetime(2026, 12, 13),
    )
    db.add(item)
    db.commit()

    (row,) = queue(as_admin)["items"]
    assert "İlk cevap" in row["current_text"]
    for action in ("dismiss", "remove"):
        response = act(as_admin, item.id, action)
        assert response.status_code == 200, response.text
        assert response.json()["community_id"] is None
    assert db.scalar(select(func.count()).select_from(Community)) == 0


def test_moderator_sees_only_the_assigned_community(
    as_reporter, as_admin, as_moderator, as_other_moderator, thread, other_thread
) -> None:
    reported(as_reporter, thread)
    reported(as_admin, other_thread)

    assert keys(queue(as_moderator)) == [thread.key]
    assert keys(queue(as_other_moderator)) == [other_thread.key]
    assert set(keys(queue(as_admin))) == {thread.key, other_thread.key}


def test_community_filter(
    as_reporter, as_admin, as_moderator, community_id, other_community_id, thread, other_thread
) -> None:
    reported(as_reporter, thread)
    reported(as_admin, other_thread)

    assert keys(queue(as_admin, community_id=other_community_id)) == [other_thread.key]
    assert keys(queue(as_moderator, community_id=community_id)) == [thread.key]
    response = as_moderator.get(QUEUE, params={"community_id": other_community_id})
    assert (response.status_code, code(response)) == (403, "FORBIDDEN")


def test_open_items_come_first_then_the_latest_report(
    as_author, as_reporter, as_moderator, community_id, make_thread, clock
) -> None:
    threads = [make_thread(as_author, community_id, f"Başlık {i}") for i in range(5)]
    for i, target in enumerate(threads):
        clock.at(i)
        reported(as_reporter, target)
    removed(as_moderator, threads[4])
    dismissed(as_moderator, threads[3])
    expected = [threads[i].key for i in (2, 1, 0, 4, 3)]

    assert keys(queue(as_moderator)) == expected

    # Aynı sıra küçük sayfalarla da gelir (cursor, ADR-0008).
    seen, params = [], {"limit": 2}
    for _ in range(3):
        page = queue(as_moderator, **params)
        seen += keys(page)
        params["cursor"] = page["next_cursor"]
    assert seen == expected
    assert params["cursor"] is None


def test_state_filter(as_author, as_reporter, as_moderator, community_id, make_thread) -> None:
    targets = {
        state: make_thread(as_author, community_id, state)
        for state in ("open", "dismissed", "removed")
    }
    for target in targets.values():
        reported(as_reporter, target)
    dismissed(as_moderator, targets["dismissed"])
    removed(as_moderator, targets["removed"])

    for state, target in targets.items():
        assert keys(queue(as_moderator, state=state)) == [target.key]


def test_queue_access(client, db, as_reporter, client_for, make_user) -> None:
    assert client.get(QUEUE).status_code == 401
    response = as_reporter.get(QUEUE)
    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    # Rolü olan ama hiçbir topluluğa atanmamış moderatör: boş kuyruk.
    unassigned = client_for(make_user(Role.COMMUNITY_MODERATOR))
    assert queue(unassigned) == {"items": [], "next_cursor": None}


@pytest.mark.parametrize("params", [{"state": "hidden"}, {"community_id": "x"}, {"limit": 0}])
def test_invalid_filter_is_rejected(as_moderator, params) -> None:
    assert as_moderator.get(QUEUE, params=params).status_code == 422


def test_invalid_cursor_is_rejected(as_moderator) -> None:
    response = as_moderator.get(QUEUE, params={"cursor": "bozuk"})
    assert (response.status_code, code(response)) == (400, "INVALID_CURSOR")
