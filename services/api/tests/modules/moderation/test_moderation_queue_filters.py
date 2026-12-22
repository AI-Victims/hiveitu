"""#422: kuyruğun sıralaması ve filtreleri, reddetmeden sonraki yeni bildirimler (FR-42)."""

import importlib.util
from datetime import timedelta
from pathlib import Path

import pytest
from moderation_testdata import (
    QUEUE,
    Target,
    act,
    code,
    dismissed,
    keys,
    queue,
    removed,
    reported,
    row_of,
)
from sqlalchemy import event, func, select, update

from app.main import create_app
from app.modules.moderation import service
from app.modules.moderation.models import ItemType, ModerationFlag, ModerationItem
from app.modules.users.public import Role

SORTS = ("newest", "reports", "ai_score")


@pytest.fixture
def add_item(db, community_id, clock):
    """Kuyruğa doğrudan öğe ekler; `scores`: AI'ın işaretlediği sürümlerin puanları."""

    def _add(
        item_id: int,
        *,
        item_type: str = "thread",
        state: str = "open",
        reports: int = 0,
        seen: int = 0,
        dismissed_before: bool = False,
        scores: tuple[float, ...] = (),
        at: int = 0,
        community: int | None = community_id,
    ) -> int:
        when = clock.now + timedelta(seconds=at)
        item = ModerationItem(
            item_type=item_type,
            item_id=item_id,
            community_id=community,
            state=state,
            report_count=reports,
            dismissed_report_count=seen,
            dismissed_at=when if dismissed_before else None,
            last_reported_at=when,
        )
        db.add(item)
        for version, score in enumerate(scores, start=1):
            db.add(
                ModerationFlag(
                    item_type=item_type,
                    item_id=item_id,
                    content_version=version,
                    text="Metin",
                    score=score,
                    category="spam",
                    reason="Reklam",
                    flagged_at=when,
                )
            )
        db.commit()
        return item.id

    return _add


@pytest.fixture
def report_times(client_for, make_user, join, community_id):
    """Öğeyi her seferinde başka bir üye bildirir."""

    def _report(target: Target, times: int) -> None:
        for _ in range(times):
            reported(join(make_user(), community_id), target)

    return _report


def found(client, **params: object) -> list[int]:
    return [item["item_id"] for item in queue(client, **params)["items"]]


def all_pages(client, **params: object) -> list[int]:
    seen: list[int] = []
    while True:
        page = queue(client, **params)
        seen += [item["item_id"] for item in page["items"]]
        if page["next_cursor"] is None:
            return seen
        params["cursor"] = page["next_cursor"]


# --- Yeni bildirim sayısı ------------------------------------------------------------------------
def test_only_reports_after_the_dismissal_are_new(
    as_moderator, thread, report_times, clock
) -> None:
    report_times(thread, 5)
    row = row_of(as_moderator, thread)
    assert (row["report_count"], row["new_report_count"], row["dismissed_at"]) == (5, 5, None)

    clock.at(60)
    row = dismissed(as_moderator, thread)
    assert (row["report_count"], row["new_report_count"]) == (5, 0)
    assert row["dismissed_at"] == "2026-12-13T10:01:00Z"

    clock.at(90)
    report_times(thread, 1)
    row = row_of(as_moderator, thread)
    assert (row["state"], row["report_count"], row["new_report_count"]) == ("open", 6, 1)
    assert row["dismissed_at"] == "2026-12-13T10:01:00Z"
    assert keys(queue(as_moderator, min_reports=3)) == []

    report_times(thread, 1)
    assert keys(queue(as_moderator, min_reports=3)) == []
    report_times(thread, 1)
    assert keys(queue(as_moderator, min_reports=3)) == [thread.key]


def test_the_last_of_two_dismissals_counts(as_moderator, thread, report_times, clock) -> None:
    report_times(thread, 2)
    dismissed(as_moderator, thread)
    report_times(thread, 3)
    clock.at(120)

    row = dismissed(as_moderator, thread)
    assert (row["report_count"], row["new_report_count"]) == (5, 0)
    assert row["dismissed_at"] == "2026-12-13T10:02:00Z"

    report_times(thread, 1)
    assert row_of(as_moderator, thread)["new_report_count"] == 1


def test_dismissing_a_dismissed_item_keeps_the_first_time(
    as_moderator, thread, report_times, clock
) -> None:
    report_times(thread, 1)
    clock.at(60)
    first = dismissed(as_moderator, thread)
    clock.at(120)

    assert dismissed(as_moderator, thread) == first
    assert row_of(as_moderator, thread)["dismissed_at"] == "2026-12-13T10:01:00Z"


def test_removed_item_keeps_its_new_reports_and_dismissal(
    as_moderator, thread, report_times
) -> None:
    report_times(thread, 1)
    dismissed(as_moderator, thread)
    report_times(thread, 2)

    row = removed(as_moderator, thread)

    assert (row["report_count"], row["new_report_count"]) == (3, 2)
    assert row["dismissed_at"] is not None


# --- Yeniden bildirilenler -----------------------------------------------------------------------
def test_reopened_lists_only_open_items_reported_after_a_dismissal(as_moderator, add_item) -> None:
    add_item(1, reports=4)  # hiç reddedilmedi
    add_item(2, reports=3, seen=3, dismissed_before=True, state="dismissed")
    add_item(3, reports=3, seen=3, dismissed_before=True)  # AI yeniden açtı, yeni bildirim yok
    add_item(4, reports=4, seen=3, dismissed_before=True)
    add_item(5, reports=4, seen=3)  # migration'dan önce reddedildi: zamanı bilinmiyor
    add_item(6, reports=1, seen=0, dismissed_before=True)  # bildirimsiz reddedilmişti
    add_item(7, reports=4, seen=3, dismissed_before=True, state="removed")

    assert sorted(found(as_moderator, reopened=True)) == [4, 5, 6]
    everything = [1, 2, 3, 4, 5, 6, 7]
    assert sorted(found(as_moderator, reopened=False)) == everything
    assert sorted(found(as_moderator)) == everything


def test_item_reopened_by_the_ai_has_no_new_reports(
    db, as_moderator, thread, report_times, clock
) -> None:
    report_times(thread, 2)
    dismissed(as_moderator, thread)
    service._reopen_if_dismissed(db, ItemType.THREAD, thread.item_id, now=clock.now)
    db.commit()
    db.expire_all()

    row = row_of(as_moderator, thread)
    assert (row["state"], row["report_count"], row["new_report_count"]) == ("open", 2, 0)
    assert found(as_moderator, reopened=True) == []

    report_times(thread, 1)
    assert found(as_moderator, reopened=True) == [thread.item_id]


# --- Filtreler -----------------------------------------------------------------------------------
def test_item_type_filter(as_moderator, add_item) -> None:
    for item_type in ("thread", "comment", "answer", "listing"):
        add_item(1, item_type=item_type, reports=1)

    for item_type in ("thread", "comment", "answer", "listing"):
        assert keys(queue(as_moderator, item_type=item_type)) == [
            (item_type, 1, None),
        ]


def test_source_filter(as_moderator, add_item) -> None:
    add_item(1, reports=1)
    add_item(2, scores=(0.6,))
    add_item(3, reports=1, scores=(0.6,))
    add_item(4)  # moderatör kuyruğa aldı: ikisi de değil
    add_item(5, reports=2, seen=2, dismissed_before=True, state="dismissed")
    add_item(2, item_type="comment", reports=1)  # aynı numara, başka tür: işaret onun değil

    assert sorted(keys(queue(as_moderator, source="reported"))) == [
        ("comment", 2, None),
        ("thread", 1, None),
        ("thread", 3, None),
        ("thread", 5, None),
    ]
    assert sorted(keys(queue(as_moderator, source="ai"))) == [
        ("thread", 2, None),
        ("thread", 3, None),
    ]


def test_min_reports_boundary(as_moderator, add_item) -> None:
    add_item(1, reports=2)
    add_item(2, reports=3)
    add_item(3, reports=9, seen=7, dismissed_before=True)
    add_item(4, reports=9, seen=6, dismissed_before=True)
    add_item(5, reports=9, seen=9, dismissed_before=True, state="dismissed")
    add_item(6, reports=3, state="removed")

    assert sorted(found(as_moderator, min_reports=3)) == [2, 4, 6]
    assert found(as_moderator, min_reports=4) == []


@pytest.mark.parametrize("score", [0.5, 0.75, 0.9, 0.7001, 1])
def test_min_ai_score_includes_the_boundary(as_moderator, add_item, score) -> None:
    add_item(1, scores=(score,))
    add_item(2, scores=(round(score - 0.0001, 4),))
    add_item(3, reports=1)

    assert found(as_moderator, min_ai_score=score) == [1]
    assert sorted(found(as_moderator, min_ai_score=0)) == [1, 2, 3]


def test_ai_score_is_the_highest_flag_in_every_state(as_moderator, add_item) -> None:
    """Yazar metni düzenleyerek, moderatör reddederek puanı düşüremez."""
    add_item(1, scores=(0.95, 0.5))
    add_item(2, scores=(0.95, 0.5), state="dismissed")
    add_item(3, scores=(0.95, 0.5), state="removed")
    add_item(4, scores=(0.5, 0.6))

    assert sorted(found(as_moderator, min_ai_score=0.9)) == [1, 2, 3]


def test_filters_work_together(as_moderator, add_item) -> None:
    match = {"reports": 6, "seen": 3, "dismissed_before": True, "scores": (0.9,)}
    add_item(1, **match)
    add_item(1, item_type="comment", **match)
    add_item(2, **{**match, "seen": 4})
    add_item(3, **{**match, "scores": (0.7,)})
    add_item(4, **{**match, "seen": 0, "dismissed_before": False})
    add_item(5, **{**match, "state": "removed"})

    params = {
        "state": "open",
        "item_type": "thread",
        "source": "ai",
        "min_reports": 3,
        "min_ai_score": 0.9,
        "reopened": True,
    }
    for sort in SORTS:
        assert found(as_moderator, sort=sort, **params) == [1]


# --- Sıralama ve sayfalama -----------------------------------------------------------------------
def test_each_sort_puts_open_items_first(as_moderator, add_item) -> None:
    add_item(1, reports=9, seen=8, dismissed_before=True, scores=(0.6,), at=1)
    add_item(2, reports=3, at=2)
    add_item(3, reports=2, scores=(0.5, 0.9), at=3)
    add_item(4, scores=(0.6,), at=4)
    add_item(5, reports=99, scores=(1,), state="removed", at=99)

    assert found(as_moderator) == [4, 3, 2, 1, 5]
    assert found(as_moderator, sort="newest") == [4, 3, 2, 1, 5]
    assert found(as_moderator, sort="reports") == [2, 3, 1, 4, 5]
    assert found(as_moderator, sort="ai_score") == [3, 4, 1, 2, 5]


@pytest.mark.parametrize("sort", SORTS)
def test_pages_neither_skip_nor_repeat_equal_values(as_moderator, add_item, sort) -> None:
    for i in range(1, 25):
        add_item(
            i,
            reports=i % 2,
            scores=((0.7001,), (0.9,), ())[i % 3],
            at=i % 2,
            state="open" if i % 5 else "removed",
        )
    whole = found(as_moderator, sort=sort, limit=100)
    assert sorted(whole) == list(range(1, 25))

    for limit in (1, 5, 7):
        assert all_pages(as_moderator, sort=sort, limit=limit) == whole


@pytest.mark.parametrize("sort", SORTS)
@pytest.mark.parametrize("other", SORTS)
def test_cursor_belongs_to_its_sort(as_moderator, add_item, sort, other) -> None:
    for i in (1, 2, 3):
        add_item(i, reports=1, scores=(0.9,))
    cursor = queue(as_moderator, sort=sort, limit=1)["next_cursor"]

    response = as_moderator.get(QUEUE, params={"sort": other, "limit": 1, "cursor": cursor})

    if sort == other:
        assert (response.status_code, len(response.json()["items"])) == (200, 1)
    else:
        assert (response.status_code, code(response)) == (400, "INVALID_CURSOR")


@pytest.mark.parametrize("cursor", ["reports.", "reports.bozuk", "ai_score.", ".", "x.y"])
def test_broken_cursor_is_rejected(as_moderator, cursor) -> None:
    response = as_moderator.get(QUEUE, params={"sort": "reports", "cursor": cursor})
    assert (response.status_code, code(response)) == (400, "INVALID_CURSOR")


@pytest.mark.parametrize("sort", SORTS)
def test_number_of_queries_does_not_grow_with_the_page(db, as_moderator, add_item, sort) -> None:
    for i in range(1, 9):
        add_item(i, reports=1, scores=(0.9,))
    db.expire_all()
    seen: list[str] = []

    def record(_conn, _cursor, statement, *_rest) -> None:
        if statement.startswith("SELECT"):
            seen.append(statement)

    connection = db.connection()
    event.listen(connection, "before_cursor_execute", record)
    try:
        counts = []
        for limit in (1, 7):
            seen.clear()
            db.expunge_all()
            assert len(found(as_moderator, sort=sort, min_ai_score=0.5, limit=limit)) == limit
            counts.append(len(seen))
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert counts[0] == counts[1]


# --- Yetki ve doğrulama --------------------------------------------------------------------------
ALL_FILTERS = {
    "sort": "ai_score",
    "item_type": "thread",
    "source": "ai",
    "min_reports": 1,
    "min_ai_score": 0.5,
    "reopened": True,
}


def test_filters_never_widen_what_a_moderator_sees(
    as_admin, as_moderator, add_item, other_community_id
) -> None:
    item = {"reports": 2, "seen": 1, "dismissed_before": True, "scores": (0.9,)}
    add_item(1, **item)
    add_item(2, community=other_community_id, **item)
    add_item(3, community=None, **item)

    assert found(as_moderator, **ALL_FILTERS) == [1]
    assert sorted(found(as_admin, **ALL_FILTERS)) == [1, 2, 3]
    response = as_moderator.get(QUEUE, params={**ALL_FILTERS, "community_id": other_community_id})
    assert (response.status_code, code(response)) == (403, "FORBIDDEN")


def test_filtered_queue_access(client, as_reporter, client_for, make_user) -> None:
    assert client.get(QUEUE, params=ALL_FILTERS).status_code == 401
    response = as_reporter.get(QUEUE, params=ALL_FILTERS)
    assert (response.status_code, code(response)) == (403, "FORBIDDEN")
    unassigned = client_for(make_user(Role.COMMUNITY_MODERATOR))
    assert found(unassigned, **ALL_FILTERS) == []


@pytest.mark.parametrize(
    "params",
    [
        {"sort": "oldest"},
        {"item_type": "user"},
        {"source": "x"},
        {"min_reports": 0},
        {"min_reports": 2**31},
        {"min_reports": "x"},
        {"min_ai_score": -0.1},
        {"min_ai_score": 1.0001},
        {"min_ai_score": "nan"},
        {"min_ai_score": "inf"},
        {"reopened": "belki"},
    ],
)
def test_invalid_value_is_rejected(as_moderator, params) -> None:
    assert as_moderator.get(QUEUE, params=params).status_code == 422


# --- Sözleşme ve migration -----------------------------------------------------------------------
def test_new_fields_are_required_and_parameters_optional() -> None:
    """Sunucu alanları her zaman döner; TS istemcisinde `?` olmasın (`ai_flags` gibi)."""
    spec = create_app().openapi()

    schema = spec["components"]["schemas"]["QueueItemOut"]
    assert {"new_report_count", "dismissed_at"} <= set(schema["required"])
    parameters = spec["paths"][QUEUE]["get"]["parameters"]
    assert set(ALL_FILTERS) <= {p["name"] for p in parameters}
    assert not any(p["required"] for p in parameters)


def test_migration_counts_the_reports_of_dismissed_items_as_seen(db, add_item) -> None:
    (path,) = (Path(__file__).parents[3] / "alembic" / "versions").glob("*_422.py")
    module_spec = importlib.util.spec_from_file_location("migration_422", path)
    migration = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(migration)
    ids = {
        state: add_item(i, state=state, reports=4)
        for i, state in enumerate(("open", "dismissed", "removed"), start=1)
    }
    db.execute(update(ModerationItem).values(dismissed_report_count=0))

    db.execute(migration.BACKFILL)

    counts = dict(
        db.execute(select(ModerationItem.id, ModerationItem.dismissed_report_count)).tuples().all()
    )
    assert counts == {ids["open"]: 0, ids["dismissed"]: 4, ids["removed"]: 0}
    assert db.scalar(select(func.count(ModerationItem.dismissed_at))) == 0


def test_removed_item_still_cannot_be_dismissed(db, as_moderator, add_item) -> None:
    item_id = add_item(1, state="removed", reports=2)

    assert code(act(as_moderator, item_id, "dismiss")) == "ITEM_REMOVED"
    count = db.scalar(select(ModerationItem.dismissed_report_count).filter_by(id=item_id))
    assert count == 0
