"""#424: duyuru (FR-10) ve tartışma (FR-11) sabitleme.

Yarışlar `test_communities_pin_races.py`'de."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.pagination import encode_cursor
from app.modules.communities import service
from app.modules.communities.models import CommunityThread
from app.modules.communities.public import remove_thread

API = "/api/v1/communities"
KINDS = ("announcements", "threads")
NOT_FOUND = {"announcements": "ANNOUNCEMENT_NOT_FOUND", "threads": "THREAD_NOT_FOUND"}

both_kinds = pytest.mark.parametrize("kind", KINDS)


@pytest.fixture
def community_id(as_admin, courses) -> int:
    return as_admin.get(f"{API}/courses/{courses['BLG 101E']}").json()["id"]


@pytest.fixture
def other_id(as_admin, courses) -> int:
    return as_admin.get(f"{API}/courses/{courses['MAT 103E']}").json()["id"]


def _add(client: TestClient, community_id: int, kind: str, title: str = "Öğe") -> int:
    response = client.post(f"{API}/{community_id}/{kind}", json={"title": title, "body": "Metin"})
    assert response.status_code == 201, response.text
    assert response.json()["is_pinned"] is False
    return response.json()["id"]


def _pin(client: TestClient, community_id: int, kind: str, item_id: int, method: str = "put"):
    return getattr(client, method)(f"{API}/{community_id}/{kind}/{item_id}/pin")


def _pinned(client: TestClient, community_id: int, kind: str, *item_ids: int) -> None:
    for item_id in item_ids:
        response = _pin(client, community_id, kind, item_id)
        assert response.status_code == 204, response.text


def _items(client: TestClient, community_id: int, kind: str, **params) -> list[dict]:
    response = client.get(f"{API}/{community_id}/{kind}", params=params)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _pinned_ids(client: TestClient, community_id: int, kind: str) -> set[int]:
    return {i["id"] for i in _items(client, community_id, kind) if i["is_pinned"]}


def _code(response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


# --- Yetki -------------------------------------------------------------------------------------
@both_kinds
def test_assigned_moderator_and_admin_pin_and_unpin(
    as_admin, as_moderator, moderator, community_id, kind
) -> None:
    as_admin.put(f"{API}/{community_id}/moderators/{moderator.id}")
    item = _add(as_admin, community_id, kind)
    for client in (as_moderator, as_admin):  # ikisi de topluluğa üye değil
        assert _pin(client, community_id, kind, item).status_code == 204
        assert _pinned_ids(client, community_id, kind) == {item}
        assert _pin(client, community_id, kind, item, "delete").status_code == 204
        assert _pinned_ids(client, community_id, kind) == set()


@both_kinds
@pytest.mark.parametrize("method", ["put", "delete"])
def test_members_and_moderators_of_another_community_are_forbidden(
    as_admin, as_student, as_moderator, moderator, community_id, other_id, kind, method
) -> None:
    as_admin.put(f"{API}/{other_id}/moderators/{moderator.id}")
    as_student.put(f"{API}/{community_id}/membership")
    item, pinned = (_add(as_admin, community_id, kind) for _ in range(2))
    _pinned(as_admin, community_id, kind, pinned)

    for client in (as_student, as_moderator):
        for target in (item, pinned):
            assert _code(_pin(client, community_id, kind, target, method)) == (403, "FORBIDDEN")
    assert _pinned_ids(as_admin, community_id, kind) == {pinned}


@both_kinds
@pytest.mark.parametrize("method", ["put", "delete"])
def test_pinning_requires_login(client, db, kind, method) -> None:
    assert _pin(client, 1, kind, 1, method).status_code == 401


@both_kinds
@pytest.mark.parametrize("method", ["put", "delete"])
def test_unknown_item_or_item_of_another_community_is_not_found(
    as_admin, community_id, other_id, kind, method
) -> None:
    foreign = _add(as_admin, other_id, kind)
    _pinned(as_admin, other_id, kind, foreign)

    for item_id in (999_999, foreign):
        response = _pin(as_admin, community_id, kind, item_id, method)
        assert _code(response) == (404, NOT_FOUND[kind])
    assert _code(_pin(as_admin, 999_999, kind, foreign, method)) == (404, "COMMUNITY_NOT_FOUND")
    assert _pinned_ids(as_admin, other_id, kind) == {foreign}


@both_kinds
def test_invalid_id_is_rejected(as_admin, community_id, kind) -> None:
    assert as_admin.put(f"{API}/{community_id}/{kind}/abc/pin").status_code == 422


# --- Sınır -------------------------------------------------------------------------------------
@both_kinds
def test_a_fourth_pin_is_rejected_until_one_is_removed(as_admin, community_id, kind) -> None:
    first, second, third, fourth = (_add(as_admin, community_id, kind) for _ in range(4))
    _pinned(as_admin, community_id, kind, first, second, third)

    response = _pin(as_admin, community_id, kind, fourth)
    assert _code(response) == (409, "PIN_LIMIT_REACHED")
    noun = {"announcements": "duyuru", "threads": "tartışma"}[kind]
    assert response.json()["error"]["message"] == (
        f"En fazla 3 {noun} sabitlenebilir. Önce birinin sabitlemesini kaldırın."
    )
    # Zaten sabit olan, sınır doluyken de değişmeden kabul edilir.
    assert _pin(as_admin, community_id, kind, first).status_code == 204
    assert _pinned_ids(as_admin, community_id, kind) == {first, second, third}

    assert _pin(as_admin, community_id, kind, second, "delete").status_code == 204
    assert _pin(as_admin, community_id, kind, second, "delete").status_code == 204
    _pinned(as_admin, community_id, kind, fourth)
    assert _pinned_ids(as_admin, community_id, kind) == {first, third, fourth}


def test_limits_are_separate_per_kind_and_community(as_admin, community_id, other_id) -> None:
    for community, kind in [(community_id, k) for k in KINDS] + [(other_id, k) for k in KINDS]:
        _pinned(as_admin, community, kind, *(_add(as_admin, community, kind) for _ in range(3)))
        assert len(_pinned_ids(as_admin, community, kind)) == 3


# --- Sıra ve sayfalama -------------------------------------------------------------------------
@both_kinds
def test_pinned_items_come_first_and_pages_skip_nothing(as_admin, community_id, kind) -> None:
    ids = [_add(as_admin, community_id, kind, f"Öğe {i}") for i in range(7)]
    newest_first = ids[::-1]
    assert [i["id"] for i in _items(as_admin, community_id, kind)] == newest_first
    # Sabitlenme sırası değil, bugünkü sıra geçerlidir.
    _pinned(as_admin, community_id, kind, ids[3], ids[0], ids[1])

    seen: list[int] = []
    params: dict = {"limit": 2}
    while True:
        page = as_admin.get(f"{API}/{community_id}/{kind}", params=params).json()
        seen += [i["id"] for i in page["items"]]
        if page["next_cursor"] is None:
            break
        params["cursor"] = page["next_cursor"]

    assert seen == [ids[3], ids[1], ids[0], ids[6], ids[5], ids[4], ids[2]]


@both_kinds
def test_cursor_from_before_pinning_is_rejected(as_admin, community_id, kind) -> None:
    old = encode_cursor([datetime(2026, 12, 1), 5])
    response = as_admin.get(f"{API}/{community_id}/{kind}", params={"cursor": old})
    assert _code(response) == (400, "INVALID_CURSOR")


def test_pinning_does_not_count_as_activity(as_admin, community_id, db, monkeypatch) -> None:
    thread_id = _add(as_admin, community_id, "threads")
    before = as_admin.get(f"{API}/threads/{thread_id}").json()
    later = datetime(2030, 1, 1)
    monkeypatch.setattr(service, "_now", lambda: later)

    _pinned(as_admin, community_id, "threads", thread_id)

    after = as_admin.get(f"{API}/threads/{thread_id}").json()
    assert after == {**before, "is_pinned": True}
    row = db.get(CommunityThread, thread_id, populate_existing=True)
    assert (row.pinned_at, row.updated_at) == (later, later)


# --- Kaldırılan tartışma -----------------------------------------------------------------------
def test_removed_thread_loses_its_pin_and_frees_the_place(
    as_admin, community_id, db: Session
) -> None:
    ids = [_add(as_admin, community_id, "threads") for _ in range(4)]
    _pinned(as_admin, community_id, "threads", *ids[:3])

    remove_thread(db, ids[0])
    db.commit()

    assert _pinned_ids(as_admin, community_id, "threads") == {ids[1], ids[2]}
    assert db.get(CommunityThread, ids[0], populate_existing=True).pinned_at is None
    _pinned(as_admin, community_id, "threads", ids[3])


def test_removed_thread_cannot_be_pinned(as_admin, community_id, db: Session) -> None:
    thread_id = _add(as_admin, community_id, "threads")
    remove_thread(db, thread_id)
    db.commit()

    response = _pin(as_admin, community_id, "threads", thread_id)

    assert _code(response) == (409, "THREAD_REMOVED")
    assert response.json()["error"]["message"] == "Bu başlık kaldırıldı; sabitlenemez."
    assert _pin(as_admin, community_id, "threads", thread_id, "delete").status_code == 204


def test_pin_left_on_a_removed_thread_does_not_count(as_admin, community_id, db: Session) -> None:
    """Deploy sırasında eski sürüm başlığı sabitlemeyi düşürmeden kaldırabilir."""
    ids = [_add(as_admin, community_id, "threads") for _ in range(4)]
    _pinned(as_admin, community_id, "threads", *ids[:3])
    row = db.get(CommunityThread, ids[2], populate_existing=True)
    row.removed_at = datetime(2026, 12, 22)
    db.commit()

    _pinned(as_admin, community_id, "threads", ids[3])

    items = _items(as_admin, community_id, "threads")
    assert [i["id"] for i in items] == [ids[3], ids[1], ids[0], ids[2]]
    assert [i["is_pinned"] for i in items] == [True, True, True, False]
