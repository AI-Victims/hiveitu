"""Lokasyon kaldırma ile etkinlik açma aynı anda (FR-45, ADR-0014 §4).

Yönetici bir noktayı kaldırırken (#34, `remove_location_unless_upcoming`) bir temsilci aynı
noktada etkinlik açıyor. Kaldırma lokasyon satırını `FOR UPDATE`, etkinlik açma `FOR SHARE` ile
kilitler; ikisi sırayla çalışmalı:

- Önce kaldırma kilitlerse etkinlik açma bekler ve kaldırılmış noktayı görüp 422 alır.
- Önce etkinlik açma kilitlerse kaldırma bekler, yeni etkinliği görür ve 409 alır. Kaldırma
  isteği eski bir anlık görüntüyle (istek başındaki okuma) başlasa bile etkinliği görmeli;
  bu yüzden etkinlik kontrolü kilitli okumadır.

Gerçek MySQL, ayrı bağlantı ve thread'ler. Testler DB'ye gerçekten yazar ve sonunda kendi
satırlarını siler.
"""

import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from events_testdata import at
from sqlalchemy import Engine, delete, event, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth.public import CurrentUser
from app.modules.events import service
from app.modules.events.models import Club, ClubRepresentative, Event
from app.modules.events.public import remove_location_unless_upcoming
from app.modules.events.schemas import EventCreate, EventUpdate
from app.modules.locations.models import CampusLocation
from app.modules.users.public import Role, User, create_user, mark_email_verified

_LOCKS = ("FOR UPDATE", "FOR SHARE", "LOCK IN SHARE MODE")


@dataclass
class World:
    location_id: int
    club_id: int
    user: CurrentUser


@pytest.fixture
def world(db_engine: Engine) -> World:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        place = CampusLocation(
            code=f"yaris-{tag}",
            name=f"Yarış Noktası {tag}",
            category="social",
            latitude=41.1,
            longitude=29.02,
            checkin_radius_m=50,
        )
        club = Club(name=f"Yarış Kulübü {tag}", created_at=datetime.now(UTC))
        user = create_user(
            setup, email=f"yaris-{tag}@itu.edu.tr", full_name="Yarış Temsilcisi", password_hash="x"
        )
        mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.add_all([place, club])
        setup.flush()
        setup.add(ClubRepresentative(club_id=club.id, user_id=user.id))
        setup.commit()
        made = World(
            location_id=place.id,
            club_id=club.id,
            user=CurrentUser(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                roles=frozenset({Role.STUDENT}),
                session_id=1,
            ),
        )
    yield made
    with Session(db_engine) as cleanup:
        cleanup.execute(delete(Event).where(Event.location_id == made.location_id))
        cleanup.execute(
            delete(ClubRepresentative).where(ClubRepresentative.club_id == made.club_id)
        )
        cleanup.execute(delete(Club).where(Club.id == made.club_id))
        cleanup.execute(delete(CampusLocation).where(CampusLocation.id == made.location_id))
        cleanup.execute(delete(User).where(User.id == made.user.id))
        cleanup.commit()


def _payload(w: World) -> EventCreate:
    return EventCreate(
        club_id=w.club_id,
        location_id=w.location_id,
        title="Yarış etkinliği",
        starts_at=at(2).replace(tzinfo=UTC),
        ends_at=at(4).replace(tzinfo=UTC),
    )


def _after_lock_on(session: Session, table: str, callback: Callable[[], None]) -> None:
    """Bu bağlantıda `table` üzerindeki ilk kilitli okuma bitince `callback` çalışır."""
    fired = False

    def after(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        nonlocal fired
        if not fired and table in statement and any(lock in statement for lock in _LOCKS):
            fired = True
            callback()

    event.listen(session.connection(), "after_cursor_execute", after)


def _join_started(*threads: threading.Thread) -> None:
    for thread in threads:
        if thread.ident is not None:
            thread.join(30)


def _events_at(db_engine: Engine, location_id: int) -> int:
    with Session(db_engine) as check:
        return check.scalar(
            select(func.count()).select_from(Event).where(Event.location_id == location_id)
        )


def _removed(db_engine: Engine, location_id: int) -> bool:
    with Session(db_engine) as check:
        return check.get(CampusLocation, location_id).removed_at is not None


def _code(outcome: object) -> object:
    return outcome.code if isinstance(outcome, AppError) else outcome


def test_event_waits_for_the_removal_and_is_rejected(db_engine: Engine, world: World) -> None:
    """Kaldırma lokasyonu kilitledi; etkinlik açma beklemeli ve sonra 422 almalı."""
    locked = threading.Event()
    started = threading.Event()
    release = threading.Event()
    outcomes: dict[str, object] = {}

    def remove() -> None:
        with Session(db_engine) as own:

            def on_lock() -> None:
                locked.set()
                release.wait(10)

            _after_lock_on(own, "locations_campus_locations", on_lock)
            try:
                remove_location_unless_upcoming(own, world.location_id)
                own.commit()
                outcomes["remove"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes["remove"] = exc

    def create() -> None:
        with Session(db_engine) as own:
            started.set()
            try:
                service.create_event(own, world.user, _payload(world))
                outcomes["create"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes["create"] = exc

    remover = threading.Thread(target=remove)
    creator = threading.Thread(target=create)
    try:
        remover.start()
        assert locked.wait(10), outcomes
        creator.start()
        assert started.wait(10), outcomes
        time.sleep(1.0)
        # Etkinlik açma lokasyon kilidinde beklemeli; beklemeden yazdıysa sıra yoktur.
        assert creator.is_alive(), outcomes
        release.set()
        remover.join(30)
        creator.join(30)
        assert not remover.is_alive() and not creator.is_alive(), outcomes

        assert outcomes["remove"] == "ok"
        assert _code(outcomes["create"]) == "LOCATION_NOT_FOUND"
        assert _events_at(db_engine, world.location_id) == 0
        assert _removed(db_engine, world.location_id)
    finally:
        release.set()
        _join_started(remover, creator)


def test_removal_waits_for_a_new_event_and_refuses(db_engine: Engine, world: World) -> None:
    """Etkinlik açma lokasyonu kilitledi; kaldırma beklemeli, yeni etkinliği görüp 409 almalı.

    Kaldırma, etkinlik henüz commit edilmemişken bir okuma yapar (istek başında kullanıcının
    yüklenmesi gibi). REPEATABLE READ'de bu okuma anlık görüntüyü sabitler; etkinlik kontrolü
    düz bir okuma olsaydı yeni etkinliği görmez ve noktayı kaldırırdı.
    """
    locked = threading.Event()
    snapshot_taken = threading.Event()
    release = threading.Event()
    outcomes: dict[str, object] = {}

    def create() -> None:
        with Session(db_engine) as own:

            def on_lock() -> None:
                locked.set()
                release.wait(10)

            _after_lock_on(own, "locations_campus_locations", on_lock)
            try:
                service.create_event(own, world.user, _payload(world))
                outcomes["create"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes["create"] = exc

    def remove() -> None:
        with Session(db_engine) as own:
            own.scalar(select(func.count()).select_from(Event))  # anlık görüntü burada başlar
            snapshot_taken.set()
            try:
                remove_location_unless_upcoming(own, world.location_id)
                own.commit()
                outcomes["remove"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes["remove"] = exc

    creator = threading.Thread(target=create)
    remover = threading.Thread(target=remove)
    try:
        creator.start()
        assert locked.wait(10), outcomes
        remover.start()
        assert snapshot_taken.wait(10), outcomes
        time.sleep(1.0)
        # Kaldırma lokasyon kilidinde beklemeli.
        assert remover.is_alive(), outcomes
        release.set()
        creator.join(30)
        remover.join(30)
        assert not creator.is_alive() and not remover.is_alive(), outcomes

        assert outcomes["create"] == "ok"
        assert _code(outcomes["remove"]) == "LOCATION_HAS_UPCOMING_EVENTS"
        assert _events_at(db_engine, world.location_id) == 1
        assert not _removed(db_engine, world.location_id)
    finally:
        release.set()
        _join_started(creator, remover)


@pytest.fixture
def held_event(db_engine: Engine, world: World) -> int:
    """`world` noktasında yaklaşan bir etkinlik (temizliği `world` yapar)."""
    with Session(db_engine) as setup:
        row = Event(
            club_id=world.club_id,
            location_id=world.location_id,
            title="Mevcut etkinlik",
            description="",
            starts_at=at(2),
            ends_at=at(4),
            created_by=world.user.id,
            created_at=at(0),
            updated_at=at(0),
        )
        setup.add(row)
        setup.commit()
        return row.id


def _edit_or_cancel(world: World, event_id: int, action: str, own: Session) -> None:
    if action == "edit":
        service.update_event(
            own, world.user, event_id, EventUpdate(title="Yeni ad", location_id=world.location_id)
        )
    else:
        service.cancel_event(own, world.user, event_id)


@pytest.mark.parametrize("action", ["edit", "cancel"])
def test_edit_or_cancel_does_not_wait_for_a_removal_of_its_location(
    db_engine: Engine, world: World, held_event: int, action: str
) -> None:
    """Kaldırma lokasyonu kilitledi (#182 incelemesi, M-03).

    Etkinliği düzenleme (aynı `location_id` tekrar gönderilse de) ve iptal yalnızca etkinlik
    satırını kilitler; lokasyonu beklemeden biter. Etkinlik satırını kilitleyip lokasyonu
    bekleyen kod, kaldırma etkinliği okumaya geldiğinde deadlock (1213) olur: `FOR UPDATE`'in
    JOIN'deki lokasyonu da kilitlemesi ya da değişmeyen lokasyonun yeniden okunması.
    """
    locked = threading.Event()
    release = threading.Event()
    outcomes: dict[str, object] = {}

    def remove() -> None:
        with Session(db_engine) as own:

            def on_lock() -> None:
                locked.set()
                release.wait(10)

            _after_lock_on(own, "locations_campus_locations", on_lock)
            try:
                remove_location_unless_upcoming(own, world.location_id)
                own.commit()
                outcomes["remove"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes["remove"] = exc

    def change() -> None:
        with Session(db_engine) as own:
            try:
                _edit_or_cancel(world, held_event, action, own)
                outcomes[action] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes[action] = exc

    remover = threading.Thread(target=remove)
    changer = threading.Thread(target=change)
    try:
        remover.start()
        assert locked.wait(10), outcomes
        changer.start()
        changer.join(5)
        # Kaldırma hâlâ kilidi tutarken düzenleme/iptal bitmiş olmalı.
        assert not changer.is_alive(), outcomes
        release.set()
        remover.join(30)
        assert not remover.is_alive(), outcomes

        assert outcomes[action] == "ok"
        if action == "edit":
            # Etkinlik hâlâ yaklaşan: kaldırma 409.
            assert _code(outcomes["remove"]) == "LOCATION_HAS_UPCOMING_EVENTS"
            assert not _removed(db_engine, world.location_id)
        else:
            # Tek etkinlik iptal edildi: nokta kaldırılır.
            assert outcomes["remove"] == "ok"
            assert _removed(db_engine, world.location_id)
    finally:
        release.set()
        _join_started(remover, changer)


def test_removal_waits_for_an_edit_that_keeps_the_location(
    db_engine: Engine, world: World, held_event: int
) -> None:
    """Düzenleme etkinliği kilitledi; kaldırma etkinliği okurken beklemeli, sonra 409 almalı.

    Düzenleme aynı `location_id`'yi gönderir. Lokasyonu yeniden kontrol etseydi kaldırmanın
    lokasyon kilidini bekler, kaldırma da etkinliği beklerdi: deadlock (#182 incelemesi, M-03).
    """
    locked = threading.Event()
    started = threading.Event()
    release = threading.Event()
    outcomes: dict[str, object] = {}

    def edit() -> None:
        with Session(db_engine) as own:

            def on_lock() -> None:
                locked.set()
                release.wait(10)

            _after_lock_on(own, "events_events", on_lock)
            try:
                _edit_or_cancel(world, held_event, "edit", own)
                outcomes["edit"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes["edit"] = exc

    def remove() -> None:
        with Session(db_engine) as own:
            started.set()
            try:
                remove_location_unless_upcoming(own, world.location_id)
                own.commit()
                outcomes["remove"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcomes["remove"] = exc

    editor = threading.Thread(target=edit)
    remover = threading.Thread(target=remove)
    try:
        editor.start()
        assert locked.wait(10), outcomes
        remover.start()
        assert started.wait(10), outcomes
        time.sleep(1.0)
        # Kaldırma, düzenlemenin kilitlediği etkinliği okumak için beklemeli.
        assert remover.is_alive(), outcomes
        release.set()
        editor.join(30)
        remover.join(30)
        assert not editor.is_alive() and not remover.is_alive(), outcomes

        assert outcomes["edit"] == "ok"
        assert _code(outcomes["remove"]) == "LOCATION_HAS_UPCOMING_EVENTS"
        assert not _removed(db_engine, world.location_id)
    finally:
        release.set()
        _join_started(editor, remover)
