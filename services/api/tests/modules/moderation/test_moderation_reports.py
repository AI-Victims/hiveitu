"""#34: `POST /api/v1/reports` (FR-40, ADR-0013 §5)."""

import pytest
from moderation_testdata import (
    API,
    REASON,
    Target,
    code,
    dismissed,
    queue,
    removed,
    report,
    reported,
    row_of,
)
from sqlalchemy import func, select

from app.modules.communities.models import Community
from app.modules.communities.public import remove_thread
from app.modules.moderation.models import ModerationItem, ModerationReport

TARGETS = ("thread", "comment", "answer")


@pytest.fixture
def target(request) -> Target:
    return request.getfixturevalue(request.param)


def _counts(db) -> tuple[int, int]:
    return tuple(
        db.scalar(select(func.count()).select_from(m)) for m in (ModerationItem, ModerationReport)
    )


@pytest.mark.parametrize("target", TARGETS, indirect=True)
def test_member_reports_an_item(db, as_reporter, reporter, community_id, target, clock) -> None:
    response = report(as_reporter, target, "  Hakaret içeriyor ")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body.pop("id") > 0
    assert body == {
        "item_type": target.item_type,
        "item_id": target.item_id,
        "answer_version": target.answer_version,
        "reason": "Hakaret içeriyor",
        "created_at": "2026-12-13T10:00:00Z",
    }
    item = db.scalars(select(ModerationItem)).one()
    assert (item.community_id, item.state, item.report_count) == (community_id, "open", 1)
    row = db.scalars(select(ModerationReport)).one()
    assert (row.moderation_item_id, row.user_id, row.content_version) == (item.id, reporter.id, 1)


def test_reports_of_two_users_share_one_item(db, as_reporter, as_second, thread, clock) -> None:
    reported(as_reporter, thread)
    first = db.scalars(select(ModerationItem.last_reported_at)).one()
    clock.at(30)
    reported(as_second, thread, "Spam")

    assert _counts(db) == (1, 2)
    item = db.scalars(select(ModerationItem)).one()
    assert item.report_count == 2
    assert (item.last_reported_at - first).total_seconds() == 30


def test_second_report_of_the_same_item_is_rejected(db, as_reporter, thread) -> None:
    reported(as_reporter, thread)

    response = report(as_reporter, thread, "Yine")

    assert (response.status_code, code(response)) == (409, "ALREADY_REPORTED")
    assert _counts(db) == (1, 1)
    assert db.scalars(select(ModerationItem.report_count)).one() == 1


@pytest.mark.parametrize("target", TARGETS, indirect=True)
def test_queue_row_can_be_reported_as_it_is(as_reporter, as_moderator, target) -> None:
    """Kuyruktaki kimlik `POST /reports`'a olduğu gibi verilebilir; `answer_version` 422 vermez."""
    reported(as_reporter, target)
    (row,) = queue(as_moderator)["items"]
    identity = {name: row[name] for name in ("item_type", "item_id", "answer_version")}

    again = as_reporter.post(f"{API}/reports", json={**identity, "reason": REASON})
    assert (again.status_code, code(again)) == (409, "ALREADY_REPORTED")

    other = as_moderator.post(f"{API}/reports", json={**identity, "reason": REASON})
    assert other.status_code == 201, other.text


@pytest.mark.parametrize("target", ["thread", "comment"], indirect=True)
def test_own_item_cannot_be_reported(db, as_author, target) -> None:
    response = report(as_author, target)

    assert (response.status_code, code(response)) == (409, "CANNOT_REPORT_OWN_ITEM")
    assert _counts(db) == (0, 0)


def test_the_student_who_asked_can_report_the_answer(as_author, answer) -> None:
    """Asistan cevabının yazarı yoktur: soruyu soran da bildirebilir."""
    assert report(as_author, answer).status_code == 201


def test_reporting_an_answer_creates_the_community_of_the_course(
    db, as_admin, courses, answer_without_community
) -> None:
    """Topluluğu olmayan derse admin doküman yükleyebilir; öğe yeni topluluğun kuyruğuna girer."""
    assert db.scalar(select(func.count()).select_from(Community)) == 0

    reported(as_admin, answer_without_community)

    community = db.scalars(select(Community)).one()
    assert community.course_id == courses["MAT 103E"]
    assert row_of(as_admin, answer_without_community)["community_id"] == community.id


def test_rejected_report_leaves_no_community(db, as_outsider, answer_without_community) -> None:
    response = report(as_outsider, answer_without_community)

    assert (response.status_code, code(response)) == (403, "COMMUNITY_MEMBERS_ONLY")
    db.rollback()  # istek oturumu commit edilmeden kapanır
    assert db.scalar(select(func.count()).select_from(Community)) == 0


@pytest.mark.parametrize("target", TARGETS, indirect=True)
def test_non_member_cannot_report(db, as_outsider, as_other_moderator, target) -> None:
    for client in (as_outsider, as_other_moderator):
        response = report(client, target)
        assert (response.status_code, code(response)) == (403, "COMMUNITY_MEMBERS_ONLY")
    assert _counts(db) == (0, 0)


def test_moderator_and_admin_can_report_without_membership(as_moderator, as_admin, thread) -> None:
    assert report(as_moderator, thread).status_code == 201
    assert report(as_admin, thread).status_code == 201


@pytest.mark.parametrize(
    "missing", [Target("thread", 999_999), Target("comment", 999_999), Target("answer", 999_999, 1)]
)
def test_unknown_item_is_not_found(as_reporter, missing) -> None:
    response = report(as_reporter, missing)

    assert (response.status_code, code(response)) == (404, "ITEM_NOT_FOUND")


@pytest.mark.parametrize("target", TARGETS, indirect=True)
def test_removed_item_cannot_be_reported(as_reporter, as_second, as_moderator, target) -> None:
    reported(as_reporter, target)
    removed(as_moderator, target)

    response = report(as_second, target)

    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")


def test_comment_of_a_removed_thread_cannot_be_reported(db, as_reporter, thread, comment) -> None:
    """Gövdesi artık kimseye görünmez."""
    remove_thread(db, thread.item_id)
    db.commit()

    response = report(as_reporter, comment)

    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")


@pytest.mark.parametrize("version", [2, 99])
def test_only_the_current_answer_version_can_be_reported(as_reporter, answer, version) -> None:
    response = report(as_reporter, Target("answer", answer.item_id, version))

    assert (response.status_code, code(response)) == (409, "ANSWER_VERSION_OUTDATED")


def test_regenerated_answer_is_a_new_item(
    as_reporter, as_author, as_moderator, answer, ask, fake_llm
) -> None:
    """ADR-0013 §5.5: eski bildirimler yeni cevaba uygulanmaz; aynı kişi yeniden bildirebilir."""
    reported(as_reporter, answer)
    removed(as_moderator, answer)
    fake_llm.reply = "Yeni cevap [Slayt #2]."
    body = ask(as_author)
    assert body["answer_text"] == "Yeni cevap [Slayt #2]."  # önbellekteki eski cevap kullanılmaz
    assert fake_llm.calls == 2
    regenerated = Target("answer", body["qa_id"], body["answer_version"])
    assert regenerated.key == ("answer", answer.item_id, 2)

    old = report(as_reporter, answer)
    assert (old.status_code, code(old)) == (409, "ANSWER_VERSION_OUTDATED")
    reported(as_reporter, regenerated)

    first, new = row_of(as_moderator, answer), row_of(as_moderator, regenerated)
    assert first["id"] != new["id"]
    assert (first["state"], first["report_count"]) == ("removed", 1)
    assert "İlk cevap" in first["removed_text"]
    assert first["current_text"] is None
    assert (new["state"], new["report_count"]) == ("open", 1)
    assert "Yeni cevap" in new["current_text"]


def test_new_report_reopens_a_dismissed_item(as_reporter, as_second, as_moderator, thread) -> None:
    reported(as_reporter, thread)
    assert dismissed(as_moderator, thread)["state"] == "dismissed"

    again = report(as_reporter, thread)  # aynı kişi yeniden açamaz
    assert (again.status_code, code(again)) == (409, "ALREADY_REPORTED")
    assert row_of(as_moderator, thread)["state"] == "dismissed"

    reported(as_second, thread)
    row = row_of(as_moderator, thread)
    assert (row["state"], row["report_count"]) == ("open", 2)


def test_report_does_not_hide_the_item(as_reporter, as_second, as_author, thread) -> None:
    """ADR-0013 §5.2: kaç bildirim olursa olsun içerik görünür kalır."""
    reported(as_reporter, thread)
    reported(as_second, thread)

    body = as_author.get(f"{API}/communities/threads/{thread.item_id}").json()
    assert (body["title"], body["is_removed"]) == ("Kötü başlık", False)


def test_report_needs_a_login(client, db) -> None:
    assert report(client, Target("thread", 1)).status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"item_type": "thread", "item_id": 1},
        {"item_type": "thread", "item_id": 1, "reason": "   "},
        {"item_type": "thread", "item_id": 1, "reason": "x" * 501},
        {"item_type": "listing", "item_id": 1, "reason": REASON},  # #23 ile gelecek
        {"item_type": "thread", "item_id": 0, "reason": REASON},
        {"item_type": "thread", "item_id": 2**31, "reason": REASON},
        {"item_type": "answer", "item_id": 1, "reason": REASON},
        {"item_type": "answer", "item_id": 1, "answer_version": 0, "reason": REASON},
        {"item_type": "thread", "item_id": 1, "answer_version": 1, "reason": REASON},
    ],
)
def test_invalid_report_is_rejected(db, as_reporter, payload) -> None:
    response = as_reporter.post(f"{API}/reports", json=payload)

    assert (response.status_code, code(response)) == (422, "VALIDATION_ERROR")
    assert _counts(db) == (0, 0)
