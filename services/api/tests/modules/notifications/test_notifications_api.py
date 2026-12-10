"""Bildirim merkezi uçları (T-10.1, FR-37, UC-14, ADR-0009 §2.3).

Her kullanıcı yalnızca kendi bildirimlerini görür ve okundu yapar. Rol kısıtı yok: giriş yapmış
her kullanıcının (admin dahil) bildirim merkezi vardır; bu yüzden "yasak rol" testi yerine
"başkasının bildirimi" testleri var.
"""

import pytest
from fastapi.testclient import TestClient
from notifications_testdata import API, T0, ClientFor, Clock
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify
from app.modules.users.public import User


def _notify(db: Session, user: User, target_id: int = 1, *, actor: User | None = None) -> None:
    notify(
        db,
        user_id=user.id,
        event=NotificationEvent.LISTING_JOINED,
        target_type=NotificationTarget.LISTING,
        target_id=target_id,
        actor_id=actor.id if actor else None,
        target_title=f"İlan {target_id}",
    )


def _ids(body: dict) -> list[int]:
    return [item["target_id"] for item in body["items"]]


def _unread(client: TestClient) -> int:
    response = client.get(f"{API}/unread-count")
    assert response.status_code == 200, response.text
    return response.json()["count"]


def _first_id(db: Session, user: User) -> int:
    return db.scalars(
        select(Notification.id).where(Notification.user_id == user.id).order_by(Notification.id)
    ).first()  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Kimliksiz istek
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", ""),
        ("get", "/unread-count"),
        ("post", "/1/read"),
        ("post", "/read-all"),
    ],
)
def test_requires_login(db: Session, client: TestClient, method: str, path: str) -> None:
    response = client.request(method.upper(), f"{API}{path}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


# ---------------------------------------------------------------------------
# Liste (UC-14 adım 2)
# ---------------------------------------------------------------------------
def test_list_shows_own_notifications_newest_first(
    db: Session, clock: Clock, as_alice: TestClient, alice: User, bob: User
) -> None:
    _notify(db, alice, 1, actor=bob)
    clock.advance()
    _notify(db, alice, 2, actor=bob)
    _notify(db, bob, 99)  # başkasının bildirimi listede yok

    response = as_alice.get(API)

    assert response.status_code == 200, response.text
    body = response.json()
    assert _ids(body) == [2, 1]
    assert body["next_cursor"] is None
    assert body["items"][0] == {
        "id": body["items"][0]["id"],
        "event_type": "listing_joined",
        "target_type": "listing",
        "target_id": 2,
        "target_title": "İlan 2",
        "actor": {"id": bob.id, "full_name": "Bora Yapan"},
        "created_at": "2026-12-07T10:00:01Z",
        "is_read": False,
    }


def test_list_without_actor(db: Session, clock: Clock, as_alice: TestClient, alice: User) -> None:
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=5,
    )

    [item] = as_alice.get(API).json()["items"]

    assert item["actor"] is None
    assert item["target_title"] is None


def test_legacy_group_request_decision_is_still_listed(
    db: Session, as_alice: TestClient, alice: User
) -> None:
    """#128'den önce yazılmış `group_request_decision` satırları listede dönmeye devam eder."""
    notify(
        db,
        user_id=alice.id,
        event="group_request_decision",  # type: ignore[arg-type]
        target_type=NotificationTarget.STUDY_GROUP,
        target_id=7,
    )

    [item] = as_alice.get(API).json()["items"]

    assert item["event_type"] == "group_request_decision"


def test_empty_list(db: Session, as_alice: TestClient) -> None:
    assert as_alice.get(API).json() == {"items": [], "next_cursor": None}


def test_same_second_notifications_are_ordered_by_id(
    db: Session, clock: Clock, as_alice: TestClient, alice: User
) -> None:
    for target_id in (1, 2, 3):
        _notify(db, alice, target_id)  # saat ilerlemiyor: aynı saniye

    assert _ids(as_alice.get(API).json()) == [3, 2, 1]


def test_pagination_returns_every_notification_once(
    db: Session, clock: Clock, as_alice: TestClient, alice: User
) -> None:
    for target_id in range(1, 6):
        _notify(db, alice, target_id)
        if target_id % 2:
            clock.advance()  # sayfa sınırında aynı saniyeli satırlar da olsun

    first = as_alice.get(API, params={"limit": 2}).json()
    second = as_alice.get(API, params={"limit": 2, "cursor": first["next_cursor"]}).json()
    third = as_alice.get(API, params={"limit": 2, "cursor": second["next_cursor"]}).json()

    assert _ids(first) + _ids(second) + _ids(third) == [5, 4, 3, 2, 1]
    assert third["next_cursor"] is None


def test_invalid_cursor(db: Session, as_alice: TestClient) -> None:
    response = as_alice.get(API, params={"cursor": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


@pytest.mark.parametrize("limit", [0, 101, "x"])
def test_invalid_limit(db: Session, as_alice: TestClient, limit: object) -> None:
    response = as_alice.get(API, params={"limit": limit})

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Okunmamış sayısı ve okundu yapma (FR-37)
# ---------------------------------------------------------------------------
def test_unread_count_counts_only_own_unread(
    db: Session, as_alice: TestClient, alice: User, bob: User
) -> None:
    assert _unread(as_alice) == 0

    _notify(db, alice, 1)
    _notify(db, alice, 2)
    _notify(db, bob, 3)

    assert _unread(as_alice) == 2


def test_mark_one_read_lowers_unread_count(
    db: Session, clock: Clock, as_alice: TestClient, alice: User
) -> None:
    """FR-37 kabul ölçütü: okununca okunmamış sayısı düşer."""
    _notify(db, alice, 1)
    _notify(db, alice, 2)
    first = _first_id(db, alice)

    response = as_alice.post(f"{API}/{first}/read")

    assert response.status_code == 204
    assert response.content == b""
    assert _unread(as_alice) == 1
    items = {i["id"]: i["is_read"] for i in as_alice.get(API).json()["items"]}
    assert items[first] is True
    assert list(items.values()).count(False) == 1


def test_mark_read_twice_keeps_first_read_time(
    db: Session, clock: Clock, as_alice: TestClient, alice: User
) -> None:
    _notify(db, alice)
    notification_id = _first_id(db, alice)
    clock.advance(10)
    as_alice.post(f"{API}/{notification_id}/read")
    first_read = db.get(Notification, notification_id).read_at  # type: ignore[union-attr]

    clock.advance(10)
    response = as_alice.post(f"{API}/{notification_id}/read")

    assert response.status_code == 204
    db.expire_all()
    assert db.get(Notification, notification_id).read_at == first_read == T0.replace(second=10)  # type: ignore[union-attr]


def test_cannot_mark_someone_elses_notification(
    db: Session, as_alice: TestClient, bob: User
) -> None:
    _notify(db, bob)
    bobs = _first_id(db, bob)

    response = as_alice.post(f"{API}/{bobs}/read")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOTIFICATION_NOT_FOUND"
    db.expire_all()
    assert db.get(Notification, bobs).read_at is None  # type: ignore[union-attr]


def test_mark_unknown_notification(db: Session, as_alice: TestClient) -> None:
    response = as_alice.post(f"{API}/999999/read")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOTIFICATION_NOT_FOUND"


def test_mark_read_with_invalid_id(db: Session, as_alice: TestClient) -> None:
    response = as_alice.post(f"{API}/abc/read")

    assert response.status_code == 422


def test_mark_all_read_affects_only_own(
    db: Session, client_for: ClientFor, as_alice: TestClient, alice: User, bob: User
) -> None:
    """UC-14 A1: tümünü okundu yap."""
    _notify(db, alice, 1)
    _notify(db, alice, 2)
    _notify(db, bob, 3)

    response = as_alice.post(f"{API}/read-all")

    assert response.status_code == 204
    assert _unread(as_alice) == 0
    assert all(i["is_read"] for i in as_alice.get(API).json()["items"])
    assert _unread(client_for(bob)) == 1


def test_mark_all_read_keeps_earlier_read_times(
    db: Session, clock: Clock, as_alice: TestClient, alice: User
) -> None:
    _notify(db, alice, 1)
    _notify(db, alice, 2)
    first = _first_id(db, alice)
    as_alice.post(f"{API}/{first}/read")
    read_before = db.get(Notification, first).read_at  # type: ignore[union-attr]

    clock.advance(60)
    as_alice.post(f"{API}/read-all")

    db.expire_all()
    assert db.get(Notification, first).read_at == read_before  # type: ignore[union-attr]


def test_mark_all_read_with_nothing_unread(db: Session, as_alice: TestClient) -> None:
    assert as_alice.post(f"{API}/read-all").status_code == 204
