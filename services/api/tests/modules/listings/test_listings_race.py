"""#23: kapasite yarışları (FR-29, ADR-0014 §2.2 ve §4).

Gerçek MySQL, ayrı bağlantı ve thread'lerle (`test_study_groups_invitation_race.py` kalıbı). İlk
bağlantı ilk isteğin yaptığını yapar ve commit etmez: ilan satırını kilitler ve değiştirir. Bu
sırada ikinci istek aynı ilanı servis üzerinden değiştirmeye çalışır ve kilitte beklemelidir; ilki
commit edince güncel satırı görür ve sıralı bir isteğin alacağı sonucu alır.

İnceleyen için mutasyonlar (her biri en az bir testi kırmızıya çevirir): servisteki ilan kilidini
kaldır; kilitten sonra durum/zaman kontrolünü kaldır; `CAPACITY_BELOW_PARTICIPANTS` kontrolünü
kaldır; dolu kontrolünde `>=` yerine `>` yaz; katılmada eklemeden önce katılımcı satırını
`FOR SHARE` ile oku (farklı ilanlara katılma testi).

Testler DB'ye gerçekten yazar ve sonunda ilanları, kontrol satırlarını ve kullanıcıları siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from listings_testdata import T0
from sqlalchemy import Engine, delete, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth.public import CurrentUser
from app.modules.listings import service
from app.modules.listings.models import Listing, ListingParticipant, ListingStatus
from app.modules.listings.schemas import ListingCreate, ListingUpdate
from app.modules.moderation.models import ModerationCheck
from app.modules.notifications.models import Notification
from app.modules.users.public import Role, User, create_user, mark_email_verified

_NAMES = ("acan", "bir", "iki")


@dataclass
class Setup:
    ids: dict[str, int]
    tag: str

    def user(self, name: str) -> CurrentUser:
        return CurrentUser(
            id=self.ids[name],
            email=f"ilan-{self.tag}-{name}@itu.edu.tr",
            full_name=name,
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )


@pytest.fixture
def people(db_engine: Engine) -> Iterator[Setup]:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = [
            create_user(
                setup, email=f"ilan-{tag}-{name}@itu.edu.tr", full_name=name, password_hash="x"
            )
            for name in _NAMES
        ]
        for user in users:
            mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.commit()
        ids = {name: user.id for name, user in zip(_NAMES, users, strict=True)}
    try:
        yield Setup(ids=ids, tag=tag)
    finally:
        with Session(db_engine) as cleanup:
            listing_ids = select(Listing.id).where(Listing.author_id == ids["acan"])
            cleanup.execute(
                delete(ModerationCheck).where(
                    ModerationCheck.item_type == "listing",
                    ModerationCheck.item_id.in_(listing_ids.scalar_subquery()),
                )
            )
            cleanup.execute(delete(Listing).where(Listing.author_id == ids["acan"]))
            cleanup.execute(delete(User).where(User.id.in_(list(ids.values()))))
            cleanup.commit()


def _open_listing(db_engine: Engine, people: Setup, *, capacity: int, joined: int = 0) -> int:
    """İlanı açar; `joined` kadar kişi (`bir`, `iki` sırasıyla) önceden katılır."""
    with Session(db_engine) as setup:
        listing_id = service.create_listing(
            setup,
            people.user("acan"),
            ListingCreate(
                category="sport",
                title="Yarış",
                place="Halı saha",
                starts_at=(T0 + timedelta(days=1)).replace(tzinfo=UTC),
                capacity=capacity,
            ),
        ).id
        for name in _NAMES[1 : 1 + joined]:
            service.join(setup, people.user(name), listing_id)
    return listing_id


def _race(
    db_engine: Engine,
    listing_id: int,
    hold: Callable[[Session], None],
    second: Callable[[Session], object],
) -> object:
    """`hold` ilk bağlantıda ilanı kilitleyip değiştirir (commit yok); `second` beklemelidir.

    `second`'ın sonucunu ya da fırlattığı hatayı döner.
    """
    outcome: dict[str, object] = {}

    def run() -> None:
        with Session(db_engine) as own:
            try:
                outcome["second"] = second(own)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["second"] = exc

    thread = threading.Thread(target=run)
    try:
        with Session(db_engine) as first:
            first.execute(
                select(Listing.id).where(Listing.id == listing_id).with_for_update()
            ).one()
            hold(first)
            first.flush()
            thread.start()
            time.sleep(1.0)  # ikinci istek kilidi beklesin
            # Hâlâ bekliyor olmalı; yoksa ikinci istek kilidi almadan bitmiş, yarış sınanmamıştır.
            assert thread.is_alive(), outcome
            first.commit()
        thread.join(30)
        # Takılan thread KeyError yerine burada, toplanan sonuçla görünsün (ADR-0014 §4.2).
        assert not thread.is_alive(), outcome
    finally:
        if thread.ident is not None:
            thread.join(30)  # temizlik, ikinci istek DB'yi kullanırken çalışmasın
    return outcome["second"]


def _hold_join(user_id: int, listing_id: int) -> Callable[[Session], None]:
    def hold(first: Session) -> None:
        first.add(ListingParticipant(listing_id=listing_id, user_id=user_id, joined_at=T0))
        first.execute(
            update(Listing)
            .where(Listing.id == listing_id)
            .values(participant_count=Listing.participant_count + 1)
        )

    return hold


def _state(db_engine: Engine, listing_id: int) -> tuple[Listing, int]:
    with Session(db_engine) as check:
        listing = check.get(Listing, listing_id)
        assert listing is not None
        rows = check.scalar(
            select(func.count())
            .select_from(ListingParticipant)
            .where(ListingParticipant.listing_id == listing_id)
        )
        check.expunge(listing)
        return listing, rows


def _error(result: object, code: str) -> None:
    assert isinstance(result, AppError), result
    assert result.code == code, result.code


def test_last_seat_goes_to_one_of_two_joiners(db_engine: Engine, people: Setup) -> None:
    listing_id = _open_listing(db_engine, people, capacity=1)

    result = _race(
        db_engine,
        listing_id,
        _hold_join(people.ids["bir"], listing_id),
        lambda own: service.join(own, people.user("iki"), listing_id),
    )

    _error(result, "LISTING_FULL")
    listing, rows = _state(db_engine, listing_id)
    assert listing.participant_count == rows == 1


def test_double_join_by_one_user_counts_once(db_engine: Engine, people: Setup) -> None:
    listing_id = _open_listing(db_engine, people, capacity=2)

    result = _race(
        db_engine,
        listing_id,
        _hold_join(people.ids["bir"], listing_id),
        lambda own: service.join(own, people.user("bir"), listing_id),
    )

    assert not isinstance(result, Exception), result
    listing, rows = _state(db_engine, listing_id)
    assert listing.participant_count == rows == 1


def test_join_waits_for_a_cancel_and_is_rejected(db_engine: Engine, people: Setup) -> None:
    listing_id = _open_listing(db_engine, people, capacity=2)

    def cancel(first: Session) -> None:
        first.execute(
            update(Listing).where(Listing.id == listing_id).values(status=ListingStatus.CANCELLED)
        )

    result = _race(
        db_engine, listing_id, cancel, lambda own: service.join(own, people.user("bir"), listing_id)
    )

    _error(result, "LISTING_CANCELLED")
    listing, rows = _state(db_engine, listing_id)
    assert listing.participant_count == rows == 0


def test_join_waits_for_a_lowered_capacity_and_is_rejected(
    db_engine: Engine, people: Setup
) -> None:
    listing_id = _open_listing(db_engine, people, capacity=2, joined=1)

    def lower(first: Session) -> None:
        first.execute(update(Listing).where(Listing.id == listing_id).values(capacity=1))

    result = _race(
        db_engine, listing_id, lower, lambda own: service.join(own, people.user("iki"), listing_id)
    )

    _error(result, "LISTING_FULL")
    listing, rows = _state(db_engine, listing_id)
    assert (listing.capacity, listing.participant_count, rows) == (1, 1, 1)


def test_lowering_capacity_waits_for_a_join_and_is_rejected(
    db_engine: Engine, people: Setup
) -> None:
    listing_id = _open_listing(db_engine, people, capacity=2, joined=1)

    result = _race(
        db_engine,
        listing_id,
        _hold_join(people.ids["iki"], listing_id),
        lambda own: service.update_listing(
            own, people.user("acan"), listing_id, ListingUpdate(capacity=1)
        ),
    )

    _error(result, "CAPACITY_BELOW_PARTICIPANTS")
    listing, rows = _state(db_engine, listing_id)
    assert (listing.capacity, listing.participant_count, rows) == (2, 2, 2)


def test_joins_to_two_listings_without_participants_both_succeed(
    db_engine: Engine, people: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hamza'nın #269 incelemesi: katılımcısı olmayan iki ilan unique index'te aynı aralığa
    düşer. Katılma, eklemeden önce o aralığı kilitleyen bir okuma yaparsa iki istek birbirinin
    `INSERT`'ini bekler ve MySQL birini geri alır (deadlock, 500). Bariyer, iki isteği de eklemenin
    hemen önüne getirir: o ana kadar yaptıkları her şey yapılmış olur."""
    first_id = _open_listing(db_engine, people, capacity=2)
    second_id = _open_listing(db_engine, people, capacity=2)
    barrier = threading.Barrier(2, timeout=10)
    insert_once = service._insert_once
    calls: list[int] = []

    def insert_together(db: Session, row: object) -> bool:
        calls.append(1)
        barrier.wait()
        return insert_once(db, row)

    monkeypatch.setattr(service, "_insert_once", insert_together)
    outcome: dict[str, object] = {}

    def join(name: str, listing_id: int) -> None:
        with Session(db_engine) as own:
            try:
                outcome[name] = service.join(own, people.user(name), listing_id)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome[name] = exc

    threads = [
        threading.Thread(target=join, args=("bir", first_id)),
        threading.Thread(target=join, args=("iki", second_id)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(30)
    assert not any(thread.is_alive() for thread in threads), outcome

    # İki istek de bariyerden geçmeli; yoksa yarış sınanmadan geçer (join `_insert_once`'u
    # bırakırsa bu test de güncellenmeli).
    assert len(calls) == 2, outcome
    for name in ("bir", "iki"):
        assert not isinstance(outcome[name], Exception), outcome[name]
    for listing_id in (first_id, second_id):
        listing, rows = _state(db_engine, listing_id)
        assert (listing.participant_count, rows) == (1, 1)


def test_full_listing_leaves_no_row_in_the_callers_transaction(
    db_engine: Engine, people: Setup
) -> None:
    """Katılma satırı önce ekler; ilan doluysa eklediğini kendisi geri alır. Çağıran sonra commit
    etse de satır yazılmaz."""
    listing_id = _open_listing(db_engine, people, capacity=1, joined=1)

    with Session(db_engine) as own:
        with pytest.raises(AppError) as error:
            service.join(own, people.user("iki"), listing_id)
        own.commit()

    assert error.value.code == "LISTING_FULL"
    listing, rows = _state(db_engine, listing_id)
    assert (listing.participant_count, rows) == (1, 1)


@pytest.mark.parametrize(
    ("event", "change"),
    [
        (
            "listing_cancelled",
            lambda db, user, listing_id: service.cancel_listing(db, user, listing_id),
        ),
        (
            "listing_updated",
            lambda db, user, listing_id: service.update_listing(
                db, user, listing_id, ListingUpdate(capacity=3)
            ),
        ),
    ],
    ids=["cancel", "edit"],
)
def test_participant_who_joins_while_the_author_waits_is_notified(
    db_engine: Engine,
    people: Setup,
    event: str,
    change: Callable[[Session, CurrentUser, int], object],
) -> None:
    """Hamza'nın #273 incelemesi: istek, görüntüsünü kimlik doğrulamadaki ilk okumada sabitler.
    O andan sonra commit edilen katılım düz okumada görünmez; katılımcılar commit'ten sonra
    okunmazsa yeni katılan iptal ya da düzenleme bildirimini almaz."""
    listing_id = _open_listing(db_engine, people, capacity=2, joined=1)

    with Session(db_engine) as authors:
        authors.execute(select(User.id).where(User.id == people.ids["acan"])).one()  # kimlik
        with Session(db_engine) as joining:
            service.join(joining, people.user("iki"), listing_id)
        change(authors, people.user("acan"), listing_id)

    with Session(db_engine) as check:
        received = {
            user_id: check.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.user_id == user_id,
                    Notification.event_type == event,
                    Notification.target_id == listing_id,
                )
            )
            for user_id in (people.ids["bir"], people.ids["iki"])
        }
    assert received == {people.ids["bir"]: 1, people.ids["iki"]: 1}
