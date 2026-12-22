"""#34 PR 3b: kontrol edilemeyen içeriğin listesi ve kuyruğa alınması (ADR-0013 §6.3, §6.7).

Sahte AI'ın varsayılan yanıtı geçersizdir: yeni içerik `unchecked` olur.
"""

import pytest
from moderation_testdata import (
    API,
    Target,
    code,
    dismissed,
    queue,
    removed,
    reported,
    row_of,
    verdict,
)
from sqlalchemy import func, select, update

from app.modules.moderation import checks
from app.modules.moderation.models import ItemType, ModerationCheck, ModerationItem

UNCHECKED = f"{API}/moderation/unchecked"


@pytest.fixture(autouse=True)
def _fixed_clock(clock) -> None:
    """Her testte kontrolün saati T0'dır."""


@pytest.fixture
def set_status(db, check_of):
    """Kontrolün durumunu değiştirir ve kimliğini döner."""

    def _set(target: Target, status: str) -> int:
        db.execute(
            update(ModerationCheck)
            .filter_by(item_type=target.item_type, item_id=target.item_id)
            .values(check_status=status)
        )
        db.commit()
        return check_of(target).id

    return _set


def listed(client, **params: object) -> dict:
    response = client.get(UNCHECKED, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def ids(page: dict) -> list[tuple[str, int]]:
    return [(i["item_type"], i["item_id"]) for i in page["items"]]


def key(target: Target) -> tuple[str, int]:
    return (target.item_type, target.item_id)


def put_in_queue(client, check_id: int):
    return client.post(f"{UNCHECKED}/{check_id}/queue")


# --- Liste ---------------------------------------------------------------------------------------
def test_unchecked_content_is_listed_with_its_text(
    as_moderator, author, thread, community_id, check_of
) -> None:
    assert listed(as_moderator) == {
        "items": [
            {
                "id": check_of(thread).id,
                "item_type": "thread",
                "item_id": thread.item_id,
                "community_id": community_id,
                "author": {"id": author.id, "full_name": "Yazar Öğrenci", "email": None},
                "current_text": "Kötü başlık\n\nGövde",
                "check_started_at": "2026-12-13T10:00:00Z",
                "invalid_answers": 1,
            }
        ],
        "next_cursor": None,
    }


@pytest.mark.parametrize("status", ["pending", "checked", "skipped"])
def test_other_checks_are_not_listed(as_moderator, thread, set_status, status) -> None:
    set_status(thread, status)

    assert listed(as_moderator)["items"] == []


def test_item_given_up_after_five_answers_stays_listed(db, as_moderator, thread) -> None:
    db.execute(update(ModerationCheck).values(invalid_answers=5))
    db.commit()

    assert [i["invalid_answers"] for i in listed(as_moderator)["items"]] == [5]


@pytest.mark.parametrize("decide", [None, removed, dismissed])
def test_item_already_in_the_queue_is_not_listed(as_moderator, as_reporter, thread, decide) -> None:
    reported(as_reporter, thread)
    if decide:
        decide(as_moderator, thread)

    assert listed(as_moderator)["items"] == []


def test_only_the_queued_item_is_left_out(
    db, as_moderator, as_reporter, thread, comment, check_of
) -> None:
    """Öğe (tür, id) ile eşleşir: aynı id'li başlık kuyruktaysa yorum yine listelenir."""
    reported(as_reporter, thread)
    db.execute(
        update(ModerationCheck).filter_by(item_type="comment").values(item_id=thread.item_id)
    )
    db.commit()

    assert ids(listed(as_moderator)) == [("comment", thread.item_id)]


def test_text_is_empty_when_the_thread_of_the_comment_is_removed(
    as_moderator, as_reporter, thread, comment
) -> None:
    reported(as_reporter, thread)
    removed(as_moderator, thread)

    (row,) = listed(as_moderator)["items"]

    assert (row["item_type"], row["current_text"]) == ("comment", None)


def test_oldest_content_first_in_pages(
    db, as_moderator, as_author, community_id, make_thread, clock
) -> None:
    threads = [make_thread(as_author, community_id, f"B{n}") for n in range(3)]
    # Son deneme zamanı sırayı değiştirmez.
    clock.at(60)
    db.execute(
        update(ModerationCheck)
        .filter_by(item_id=threads[0].item_id)
        .values(check_started_at=clock.now)
    )
    db.commit()

    first = listed(as_moderator, limit=2)
    second = listed(as_moderator, limit=2, cursor=first["next_cursor"])

    assert ids(first) + ids(second) == [key(t) for t in threads]
    assert second["next_cursor"] is None


def test_invalid_cursor(as_moderator) -> None:
    response = as_moderator.get(UNCHECKED, params={"cursor": "bozuk"})

    assert (response.status_code, code(response)) == (400, "INVALID_CURSOR")


# --- Görünürlük ----------------------------------------------------------------------------------
def test_moderator_sees_only_assigned_communities(
    as_moderator, as_other_moderator, as_admin, thread, other_thread
) -> None:
    assert ids(listed(as_moderator)) == [key(thread)]
    assert ids(listed(as_other_moderator)) == [key(other_thread)]
    assert ids(listed(as_admin)) == [key(thread), key(other_thread)]


def test_community_filter(
    as_moderator, as_admin, thread, other_thread, community_id, other_community_id
) -> None:
    assert ids(listed(as_admin, community_id=other_community_id)) == [key(other_thread)]
    assert ids(listed(as_moderator, community_id=community_id)) == [key(thread)]

    response = as_moderator.get(UNCHECKED, params={"community_id": other_community_id})

    assert response.status_code == 403


def test_item_without_a_community_is_for_admins_only(
    db, as_admin, as_moderator, thread, check_of
) -> None:
    db.execute(update(ModerationCheck).values(community_id=None))
    db.commit()

    assert ids(listed(as_admin)) == [key(thread)]
    assert listed(as_moderator)["items"] == []
    assert put_in_queue(as_moderator, check_of(thread).id).status_code == 403
    assert put_in_queue(as_admin, check_of(thread).id).status_code == 200


@pytest.mark.parametrize(("method", "path"), [("GET", UNCHECKED), ("POST", f"{UNCHECKED}/1/queue")])
def test_login_and_moderator_role_are_required(client, db, as_author, method, path) -> None:
    assert client.request(method, path).status_code == 401
    assert as_author.request(method, path).status_code == 403


# --- Kuyruğa alma --------------------------------------------------------------------------------
def test_moderator_puts_an_unchecked_item_in_the_queue(
    as_moderator, thread, community_id, check_of, clock
) -> None:
    clock.at(90)

    response = put_in_queue(as_moderator, check_of(thread).id)

    assert response.status_code == 200, response.text
    row = response.json()
    assert (row["item_type"], row["item_id"]) == key(thread)
    assert (row["state"], row["report_count"], row["reports"]) == ("open", 0, [])
    assert (row["community_id"], row["answer_version"]) == (community_id, None)
    assert row["last_reported_at"] == "2026-12-13T10:01:30Z"
    assert (row["current_text"], row["ai_score"]) == ("Kötü başlık\n\nGövde", None)
    assert queue(as_moderator)["items"] == [row]
    assert listed(as_moderator)["items"] == []
    assert removed(as_moderator, thread)["state"] == "removed"


def test_moderator_of_another_community_cannot_queue(
    db, as_other_moderator, thread, check_of
) -> None:
    assert put_in_queue(as_other_moderator, check_of(thread).id).status_code == 403
    assert db.scalar(select(func.count()).select_from(ModerationItem)) == 0


def test_unknown_check(as_admin) -> None:
    response = put_in_queue(as_admin, 2**31 - 1)

    assert (response.status_code, code(response)) == (404, "CHECK_NOT_FOUND")


@pytest.mark.parametrize(
    ("decide", "state"), [(None, "open"), (removed, "removed"), (dismissed, "dismissed")]
)
def test_existing_queue_row_is_returned_unchanged(
    as_moderator, as_reporter, thread, check_of, clock, decide, state
) -> None:
    reported(as_reporter, thread)
    if decide:
        decide(as_moderator, thread)
    before = row_of(as_moderator, thread)
    clock.at(60)

    response = put_in_queue(as_moderator, check_of(thread).id)

    assert response.status_code == 200
    assert response.json() == before
    assert (before["state"], before["report_count"]) == (state, 1)


@pytest.mark.parametrize("status", ["checked", "skipped"])
def test_finished_check_cannot_be_queued(db, as_moderator, thread, set_status, status) -> None:
    response = put_in_queue(as_moderator, set_status(thread, status))

    assert (response.status_code, code(response)) == (409, "CHECK_NOT_UNCHECKED")
    assert db.scalar(select(func.count()).select_from(ModerationItem)) == 0


def test_item_being_retried_can_be_queued(as_moderator, thread, set_status) -> None:
    """Moderatör listeye bakarken yeniden deneme öğeyi almış olabilir."""
    response = put_in_queue(as_moderator, set_status(thread, "pending"))

    assert (response.status_code, response.json()["state"]) == (200, "open")


def test_removed_content_cannot_be_queued(
    as_moderator, as_reporter, thread, comment, check_of
) -> None:
    reported(as_reporter, thread)
    removed(as_moderator, thread)

    response = put_in_queue(as_moderator, check_of(comment).id)

    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")


def test_missing_content_cannot_be_queued(db, as_admin, check_of) -> None:
    missing = Target("thread", 2**31 - 1)
    checks.register_check(db, ItemType.THREAD, missing.item_id, None)
    db.commit()

    response = put_in_queue(as_admin, check_of(missing).id)

    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")


def test_score_of_a_later_retry_is_shown_on_the_queued_item(
    as_moderator, thread, check_of, check_llm
) -> None:
    assert put_in_queue(as_moderator, check_of(thread).id).status_code == 200
    check_llm.reply = verdict(0.1, "none", "Sorun yok")

    assert checks.retry_checks_once() == 1

    row = row_of(as_moderator, thread)
    assert (row["state"], row["ai_score"]) == ("open", 0.1)


# --- Sözleşme ------------------------------------------------------------------------------------
def test_endpoints_are_in_the_contract(openapi_schema) -> None:
    paths = openapi_schema["paths"]

    assert paths[UNCHECKED]["get"]["operationId"] == "moderation_list_unchecked"
    queue_path = paths[f"{UNCHECKED}/{{check_id}}/queue"]["post"]
    assert queue_path["operationId"] == "moderation_queue_unchecked_item"
    assert {"401", "403", "404", "409", "422"} <= set(queue_path["responses"])
