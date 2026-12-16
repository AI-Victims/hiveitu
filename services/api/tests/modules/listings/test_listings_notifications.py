"""#23 PR 3: ilan olaylarının uygulama içi bildirimleri (FR-36 f, ADR-0009).

- Katılma ve ayrılma ilanı açana, düzenleme ve iptal katılımcılara tam olarak bir bildirim üretir.
  Olayı yapan kişi kendine bildirim almaz; başlık olay anındaki başlıktır.
- Bir şey değiştirmeyen istekler (tekrar katılma, dolu ilan, katılmadan ayrılma, aynı değerlerle
  düzenleme, ikinci iptal) bildirim üretmez. İptal edilmiş ya da kaldırılmış ilandan ayrılma da
  üretmez.
- İlan kaldırılınca (FR-42) ilanın bildirimlerindeki başlık silinir.

Bildirimler alıcının `GET /notifications` ucundan okunur (modül sınırı: yalnızca API).
"""

import pytest
from fastapi.testclient import TestClient
from listings_testdata import API, create_listing, error_code, later, ok
from sqlalchemy.orm import Session

from app.modules.listings import service
from app.modules.users.public import User

NOTIFICATIONS_API = "/api/v1/notifications"
TITLE = "Akşam halı saha"

Row = tuple[str, str, int, int | None, str | None]


def _notifications(client: TestClient) -> list[Row]:
    """(olay, hedef türü, hedef, olayı yapan, başlık); en yeni üstte."""
    response = client.get(NOTIFICATIONS_API)
    assert response.status_code == 200, response.text
    return [
        (
            n["event_type"],
            n["target_type"],
            n["target_id"],
            n["actor"]["id"] if n["actor"] else None,
            n["target_title"],
        )
        for n in response.json()["items"]
    ]


def _join(client: TestClient, listing_id: int) -> None:
    ok(client.post(f"{API}/{listing_id}/join"))


def _leave(client: TestClient, listing_id: int) -> None:
    ok(client.post(f"{API}/{listing_id}/leave"))


def _remove(db: Session, listing_id: int) -> None:
    """Admin kaldırması: moderasyon `remove_listing`'i kendi transaction'ında çağırır."""
    service.remove_listing(db, listing_id)
    db.commit()


# --- Katılma ve ayrılma: ilanı açana ---------------------------------------------------------
def test_author_is_notified_once_when_someone_joins(
    as_author: TestClient, as_joiner: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author)

    _join(as_joiner, listing["id"])
    _join(as_joiner, listing["id"])  # tekrar katılma: bir şey değişmez

    assert _notifications(as_author) == [
        ("listing_joined", "listing", listing["id"], joiner.id, TITLE)
    ]
    assert _notifications(as_joiner) == []


def test_joining_a_full_listing_does_not_notify(
    as_author: TestClient, as_joiner: TestClient, as_other: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author, capacity=1)
    _join(as_joiner, listing["id"])

    assert error_code(as_other.post(f"{API}/{listing['id']}/join"), 409) == "LISTING_FULL"

    assert _notifications(as_author) == [
        ("listing_joined", "listing", listing["id"], joiner.id, TITLE)
    ]


def test_author_is_notified_once_when_a_participant_leaves(
    as_author: TestClient, as_joiner: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])

    _leave(as_joiner, listing["id"])
    _leave(as_joiner, listing["id"])  # artık katılımcı değil

    assert _notifications(as_author) == [
        ("listing_left", "listing", listing["id"], joiner.id, TITLE),
        ("listing_joined", "listing", listing["id"], joiner.id, TITLE),
    ]


def test_leaving_without_joining_does_not_notify(
    as_author: TestClient, as_other: TestClient
) -> None:
    listing = create_listing(as_author)

    _leave(as_other, listing["id"])

    assert _notifications(as_author) == []


def test_leaving_a_cancelled_listing_does_not_notify_the_author(
    as_author: TestClient, as_joiner: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    _leave(as_joiner, listing["id"])

    assert _notifications(as_author) == [
        ("listing_joined", "listing", listing["id"], joiner.id, TITLE)
    ]


def test_leaving_a_removed_listing_does_not_notify_the_author(
    db: Session, as_author: TestClient, as_joiner: TestClient, joiner: User
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])
    _remove(db, listing["id"])

    _leave(as_joiner, listing["id"])

    assert _notifications(as_author) == [
        ("listing_joined", "listing", listing["id"], joiner.id, None)
    ]


# --- Düzenleme ve iptal: katılımcılara --------------------------------------------------------
@pytest.mark.parametrize(
    "change",
    [
        {"title": "Yeni başlık"},
        {"place": "Kapalı spor salonu"},
        {"description": "Bir kişi eksiğiz."},
        {"starts_at": later(48)},
        {"capacity": 3},
        {"category": "game"},
    ],
    ids=["title", "place", "description", "starts_at", "capacity", "category"],
)
def test_participants_are_notified_once_of_an_edit(
    change: dict,
    as_author: TestClient,
    as_joiner: TestClient,
    as_other: TestClient,
    author: User,
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])
    _join(as_other, listing["id"])

    ok(as_author.patch(f"{API}/{listing['id']}", json=change))

    title = change.get("title", TITLE)
    expected = [("listing_updated", "listing", listing["id"], author.id, title)]
    assert _notifications(as_joiner) == expected
    assert _notifications(as_other) == expected
    assert [row[0] for row in _notifications(as_author)] == ["listing_joined", "listing_joined"]


@pytest.mark.parametrize("body", [{}, {"title": TITLE, "capacity": 2}], ids=["empty", "same"])
def test_edit_that_changes_nothing_does_not_notify(
    body: dict, as_author: TestClient, as_joiner: TestClient
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])

    ok(as_author.patch(f"{API}/{listing['id']}", json=body))

    assert _notifications(as_joiner) == []


def test_participants_are_notified_once_of_a_cancellation(
    as_author: TestClient, as_joiner: TestClient, author: User
) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])

    ok(as_author.post(f"{API}/{listing['id']}/cancel"))
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))  # zaten iptal edildi

    assert _notifications(as_joiner) == [
        ("listing_cancelled", "listing", listing["id"], author.id, TITLE)
    ]


def test_former_participant_is_not_notified(as_author: TestClient, as_joiner: TestClient) -> None:
    listing = create_listing(as_author)
    _join(as_joiner, listing["id"])
    _leave(as_joiner, listing["id"])

    ok(as_author.patch(f"{API}/{listing['id']}", json={"title": "Yeni başlık"}))
    ok(as_author.post(f"{API}/{listing['id']}/cancel"))

    assert _notifications(as_joiner) == []


# --- Kaldırma ---------------------------------------------------------------------------------
def test_removing_a_listing_clears_its_title_in_notifications(
    db: Session, as_author: TestClient, as_joiner: TestClient, author: User, joiner: User
) -> None:
    listing = create_listing(as_author)
    other_listing = create_listing(as_author, title="Satranç")
    _join(as_joiner, listing["id"])
    _join(as_joiner, other_listing["id"])
    ok(as_author.patch(f"{API}/{listing['id']}", json={"place": "Kapalı spor salonu"}))

    _remove(db, listing["id"])

    assert _notifications(as_author) == [
        ("listing_joined", "listing", other_listing["id"], joiner.id, "Satranç"),
        ("listing_joined", "listing", listing["id"], joiner.id, None),
    ]
    assert _notifications(as_joiner) == [
        ("listing_updated", "listing", listing["id"], author.id, None)
    ]
