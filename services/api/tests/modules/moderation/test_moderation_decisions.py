"""#34: kaldırma ve reddetme (FR-42, FR-36 e, ADR-0013 §5.7, §6.4, §6.6)."""

import pytest
from moderation_testdata import API, Target, act, code, dismissed, queue, removed, reported, row_of
from sqlalchemy import event, select

from app.modules.moderation import service
from app.modules.moderation.models import ModerationItem
from app.modules.notifications.models import Notification
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify
from app.modules.slides.models import DocumentQA

ACTIONS = ("remove", "dismiss")


@pytest.fixture
def target(request) -> Target:
    return request.getfixturevalue(request.param)


def _removal_notices(db) -> list[Notification]:
    return list(
        db.scalars(select(Notification).where(Notification.event_type == "content_removed"))
    )


# --- Kaldırma ------------------------------------------------------------------------------------
def test_removed_thread_is_shown_as_removed(
    as_reporter, as_author, as_moderator, moderator, thread, clock
) -> None:
    reported(as_reporter, thread)
    clock.at(90)

    row = removed(as_moderator, thread)

    assert row["state"] == "removed"
    assert row["removed_by"] == {"id": moderator.id, "full_name": "BLG Moderatörü"}
    assert row["removed_at"] == "2026-12-13T10:01:30Z"
    assert row["removed_text"] == "Kötü başlık\n\nGövde"
    assert row["current_text"] is None
    assert row == row_of(as_moderator, thread)
    shown = as_author.get(f"{API}/communities/threads/{thread.item_id}").json()
    assert (shown["title"], shown["body"], shown["is_removed"]) == (None, None, True)


def test_removed_comment_is_shown_as_removed(
    as_reporter, as_author, as_moderator, thread, comment
) -> None:
    reported(as_reporter, comment)

    assert removed(as_moderator, comment)["removed_text"] == "Kötü yorum"

    path = f"{API}/communities/threads/{thread.item_id}/comments"
    (shown,) = as_author.get(path).json()["items"]
    assert (shown["body"], shown["is_removed"]) == (None, True)


def test_removed_answer_is_marked_and_its_vector_deleted_after_the_commit(
    db, as_reporter, as_moderator, answer, courses, monkeypatch
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(
        service, "delete_answer_vector", lambda course_id, qa_id: calls.append((course_id, qa_id))
    )
    reported(as_reporter, answer)

    def on_commit(_session) -> None:
        calls.append("commit")

    event.listen(db, "after_commit", on_commit)
    try:
        row = removed(as_moderator, answer)
    finally:
        event.remove(db, "after_commit", on_commit)

    assert "Cevap: İlk cevap" in row["removed_text"]
    assert db.scalars(select(DocumentQA.is_removed)).one() is True
    assert calls == ["commit", (courses["BLG 101E"], answer.item_id)]
    assert _removal_notices(db) == []  # cevabın yazarı yok


@pytest.mark.parametrize("target", ["thread", "comment"], indirect=True)
def test_author_gets_one_notice_without_the_reporter(
    db, as_reporter, reporter, as_author, author, as_moderator, target
) -> None:
    reported(as_reporter, target, "Gizli gerekçe")
    removed(as_moderator, target)
    removed(as_moderator, target)  # ikinci kez: değişiklik ve yeni bildirim yok

    (notice,) = _removal_notices(db)
    assert (notice.user_id, notice.target_type, notice.target_id) == (
        author.id,
        target.item_type,
        target.item_id,
    )
    assert (notice.actor_id, notice.target_title) == (None, None)
    shown = as_author.get(f"{API}/notifications").text
    assert "content_removed" in shown
    for secret in (reporter.full_name, reporter.email, "Gizli gerekçe"):
        assert secret not in shown


def test_reporter_is_never_shown_to_the_author(
    as_reporter, reporter, as_author, thread, comment
) -> None:
    reported(as_reporter, thread)
    reported(as_reporter, comment)

    base = f"{API}/communities/threads/{thread.item_id}"
    for path in (base, f"{base}/comments", f"{API}/notifications"):
        response = as_author.get(path)
        assert response.status_code == 200
        assert reporter.full_name not in response.text
    assert as_author.get(f"{API}/moderation/queue").status_code == 403


def test_notice_is_sent_after_the_commit(
    db, as_reporter, as_moderator, thread, monkeypatch
) -> None:
    """ADR-0009 §2.2: önce kaldırma commit edilir, sonra bildirim yazılır."""
    reported(as_reporter, thread)
    calls: list[str] = []

    def spy(*args, **kwargs) -> None:
        calls.append("notify")
        notify(*args, **kwargs)

    def on_commit(_session) -> None:
        calls.append("commit")

    monkeypatch.setattr(service, "notify", spy)
    event.listen(db, "after_commit", on_commit)
    try:
        removed(as_moderator, thread)
    finally:
        event.remove(db, "after_commit", on_commit)

    assert calls[:2] == ["commit", "notify"]


def test_admin_can_remove_their_own_item_and_gets_no_notice(
    db, as_reporter, as_admin, community_id, make_thread
) -> None:
    """Admin son mercidir: kendi içeriği hakkında da karar verir."""
    own = make_thread(as_admin, community_id)
    reported(as_reporter, own)

    assert removed(as_admin, own)["state"] == "removed"

    assert _removal_notices(db) == []


def test_title_copy_written_during_the_removal_is_cleared(
    db, as_reporter, author, as_moderator, thread, monkeypatch
) -> None:
    """#131 notu: kaldırma commit edilirken yazılan bir yorum bildirimi başlık adını taşıyabilir;
    commit'ten sonra ad bir kez daha silinir."""
    reported(as_reporter, thread)

    def late_reply(*args, **kwargs) -> None:
        notify(
            db,
            user_id=author.id,
            event=NotificationEvent.THREAD_REPLY,
            target_type=NotificationTarget.THREAD,
            target_id=thread.item_id,
            target_title="Kötü başlık",
        )
        notify(*args, **kwargs)

    monkeypatch.setattr(service, "notify", late_reply)
    removed(as_moderator, thread)

    assert db.scalars(select(Notification.target_title)).all() == [None, None]


def test_dismissed_item_can_still_be_removed(as_reporter, as_moderator, thread) -> None:
    reported(as_reporter, thread)
    dismissed(as_moderator, thread)

    assert removed(as_moderator, thread)["state"] == "removed"


# --- Reddetme ------------------------------------------------------------------------------------
def test_dismiss_keeps_the_item_visible(db, as_reporter, as_author, as_moderator, thread) -> None:
    reported(as_reporter, thread)

    assert dismissed(as_moderator, thread)["state"] == "dismissed"
    assert dismissed(as_moderator, thread)["state"] == "dismissed"  # ikinci kez: değişiklik yok

    assert queue(as_moderator, state="open")["items"] == []
    shown = as_author.get(f"{API}/communities/threads/{thread.item_id}").json()
    assert (shown["title"], shown["is_removed"]) == ("Kötü başlık", False)
    assert _removal_notices(db) == []


def test_removed_item_cannot_be_dismissed(as_reporter, as_moderator, thread) -> None:
    reported(as_reporter, thread)
    item_id = removed(as_moderator, thread)["id"]

    response = act(as_moderator, item_id, "dismiss")

    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")
    assert row_of(as_moderator, thread)["state"] == "removed"


# --- Moderatörün kendi içeriği -------------------------------------------------------------------
@pytest.fixture
def own_thread(as_moderator, community_id, make_thread, as_reporter) -> Target:
    """Moderatörün kendi yazdığı, bildirilmiş başlık."""
    own = make_thread(as_moderator, community_id)
    reported(as_reporter, own)
    return own


def _assert_own_item(response) -> None:
    assert (response.status_code, code(response)) == (403, "CANNOT_MODERATE_OWN_ITEM")


@pytest.mark.parametrize("action", ACTIONS)
def test_moderator_cannot_decide_on_their_own_thread(
    db, as_moderator, as_author, own_thread, action
) -> None:
    row = row_of(as_moderator, own_thread)  # kuyrukta görmeye devam eder

    _assert_own_item(act(as_moderator, row["id"], action))

    assert row_of(as_moderator, own_thread) == row
    assert row["state"] == "open"
    shown = as_author.get(f"{API}/communities/threads/{own_thread.item_id}").json()
    assert (shown["title"], shown["is_removed"]) == ("Kötü başlık", False)
    assert _removal_notices(db) == []


def test_moderator_cannot_remove_their_own_comment(as_moderator, as_reporter, thread) -> None:
    path = f"{API}/communities/threads/{thread.item_id}/comments"
    own = Target("comment", as_moderator.post(path, json={"body": "Yorumum"}).json()["id"])
    reported(as_reporter, own)

    _assert_own_item(act(as_moderator, row_of(as_moderator, own)["id"], "remove"))

    assert row_of(as_moderator, own)["state"] == "open"
    (shown,) = as_reporter.get(path).json()["items"]
    assert (shown["body"], shown["is_removed"]) == ("Yorumum", False)


def test_another_moderator_decides_and_the_author_still_cannot(
    client_for, make_moderator, community_id, as_moderator, own_thread
) -> None:
    other = client_for(make_moderator(community_id, "İkinci BLG Moderatörü"))
    item_id = removed(other, own_thread)["id"]

    # Zaten kaldırılmış öğede de 200 (değişiklik yok) değil 403.
    _assert_own_item(act(as_moderator, item_id, "remove"))


# --- Yetki ve doğrulama (iki uç için) -------------------------------------------------------------
@pytest.mark.parametrize("action", ACTIONS)
def test_only_the_community_moderator_or_an_admin_decides(
    db,
    client,
    as_reporter,
    as_author,
    as_moderator,
    as_other_moderator,
    as_admin,
    thread,
    action,
) -> None:
    reported(as_reporter, thread)
    item_id = db.scalars(select(ModerationItem.id)).one()

    assert act(client, item_id, action).status_code == 401
    for outsider in (as_reporter, as_author, as_other_moderator):
        response = act(outsider, item_id, action)
        assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    assert row_of(as_moderator, thread)["state"] == "open"

    assert act(as_admin, item_id, action).status_code == 200


@pytest.mark.parametrize("action", ACTIONS)
def test_unknown_or_invalid_item(as_moderator, action) -> None:
    response = act(as_moderator, 999_999, action)
    assert (response.status_code, code(response)) == (404, "MODERATION_ITEM_NOT_FOUND")
    assert as_moderator.post(f"{API}/moderation/items/abc/{action}").status_code == 422
