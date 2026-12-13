"""Aynı anda check-in'ler (ADR-0014 §4; ADR-0010 §3.4–3.5).

Check-in, kullanıcının `badges_progress` satırını upsert + `FOR UPDATE` ile kilitler; aynı
kullanıcının check-in'leri sırayla sayılır:

- İki farklı yeni lokasyon aynı anda: sayaç ikisini de sayar, eşik rozeti bir kez verilir.
- Aynı yeni lokasyon aynı anda: tek satır, tek lokasyon rozeti; ikincisi tekrar sayılır.

Lokasyon `FOR SHARE` ile okunur: kaldırma noktayı kilitlediyse check-in bekler ve 404 alır.

Gerçek MySQL, ayrı bağlantı ve thread'ler. Testler DB'ye gerçekten yazar ve sonunda kendi
satırlarını siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from badges_testdata import north_of
from sqlalchemy import Engine, delete, event, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth.public import CurrentUser
from app.modules.badges import service
from app.modules.badges.models import BadgeKind, BadgeProgress, CheckIn, UserBadge
from app.modules.badges.schemas import CheckInIn
from app.modules.locations.models import CampusLocation
from app.modules.locations.public import remove_location
from app.modules.notifications.models import Notification
from app.modules.users.public import Role, User, create_user, mark_email_verified

_LOCKS = ("FOR UPDATE", "FOR SHARE", "LOCK IN SHARE MODE")
_LAT, _LON = 41.105, 29.025


@dataclass
class World:
    user: CurrentUser
    location_ids: list[int]


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    """Altı lokasyon ve dört farklı lokasyonda rozeti olan bir öğrenci (sıradaki eşik 5)."""
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        places = [
            CampusLocation(
                code=f"rozet-yaris-{tag}-{n}",
                name=f"Rozet Yarış {tag} {n}",
                category="social",
                latitude=_LAT,
                longitude=_LON,
                checkin_radius_m=50,
            )
            for n in range(6)
        ]
        user = create_user(
            setup, email=f"rozet-yaris-{tag}@itu.edu.tr", full_name="Rozet", password_hash="x"
        )
        mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.add_all(places)
        setup.flush()
        earned = datetime(2027, 3, 1, 9, 0)
        setup.add_all(
            [
                UserBadge(user_id=user.id, kind=BadgeKind.LOCATION, ref=p.id, earned_at=earned)
                for p in places[:4]
            ]
            + [UserBadge(user_id=user.id, kind=BadgeKind.ACTIVITY, ref=1, earned_at=earned)]
        )
        setup.add(BadgeProgress(user_id=user.id, visited_count=4))
        setup.commit()
        made = World(
            user=CurrentUser(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                roles=frozenset({Role.STUDENT}),
                session_id=1,
            ),
            location_ids=[p.id for p in places],
        )
    yield made
    with Session(db_engine) as cleanup:
        uid = made.user.id
        cleanup.execute(delete(Notification).where(Notification.user_id == uid))
        cleanup.execute(delete(CheckIn).where(CheckIn.user_id == uid))
        cleanup.execute(delete(UserBadge).where(UserBadge.user_id == uid))
        cleanup.execute(delete(BadgeProgress).where(BadgeProgress.user_id == uid))
        cleanup.execute(delete(CampusLocation).where(CampusLocation.id.in_(made.location_ids)))
        cleanup.execute(delete(User).where(User.id == uid))
        cleanup.commit()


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


def _payload(location_id: int) -> CheckInIn:
    return CheckInIn(location_id=location_id, latitude=north_of(_LAT, 5), longitude=_LON)


def _outcome(result: object) -> object:
    if isinstance(result, AppError):
        return result.code
    if isinstance(result, BaseException):
        return repr(result)
    if isinstance(result, str):
        return result
    new = sorted(b.threshold if b.kind == "activity" else b.location_id for b in result.new_badges)
    return ("repeat" if result.is_repeat else "new", new)


def _run_pair(
    db_engine: Engine,
    first: Callable[[Session], object],
    second: Callable[[Session], object],
    lock_table: str,
) -> dict[str, object]:
    """`first` `lock_table`'da kilidi alınca durur; `second` başlar ve beklediği görülür."""
    locked, release = threading.Event(), threading.Event()
    outcomes: dict[str, object] = {}

    def run(name: str, work: Callable[[Session], object], pause: bool) -> None:
        try:
            with Session(db_engine) as session:
                if pause:

                    def hold() -> None:
                        locked.set()
                        release.wait(30)

                    _after_lock_on(session, lock_table, hold)
                outcomes[name] = work(session)
        except BaseException as exc:  # noqa: BLE001 - sonuç olarak kaydedilir
            outcomes[name] = exc
        finally:
            locked.set()

    one = threading.Thread(target=run, args=("first", first, True))
    two = threading.Thread(target=run, args=("second", second, False))
    try:
        one.start()
        assert locked.wait(30), outcomes
        two.start()
        time.sleep(0.5)
        assert two.is_alive(), {k: _outcome(v) for k, v in outcomes.items()}
        release.set()
    finally:
        release.set()
        _join_started(one, two)
    assert not one.is_alive() and not two.is_alive(), outcomes
    return {k: _outcome(v) for k, v in outcomes.items()}


def _check_in(location_id: int, user: CurrentUser) -> Callable[[Session], object]:
    return lambda session: service.check_in(session, user, _payload(location_id))


def _state(db_engine: Engine, user_id: int) -> tuple[int, list[tuple[str, int]], int]:
    with Session(db_engine) as check:
        progress = check.get(BadgeProgress, user_id).visited_count
        badges = sorted(
            check.execute(select(UserBadge.kind, UserBadge.ref).where(UserBadge.user_id == user_id))
        )
        rows = check.scalar(
            select(func.count()).select_from(CheckIn).where(CheckIn.user_id == user_id)
        )
        return progress, badges, rows


def test_two_new_locations_at_once_count_both_and_award_the_threshold_once(
    db_engine: Engine, world: World
) -> None:
    fifth, sixth = world.location_ids[4], world.location_ids[5]

    outcomes = _run_pair(
        db_engine,
        _check_in(fifth, world.user),
        _check_in(sixth, world.user),
        "badges_progress",
    )

    assert outcomes == {"first": ("new", [5, fifth]), "second": ("new", [sixth])}, outcomes
    progress, badges, rows = _state(db_engine, world.user.id)
    assert progress == 6
    assert [ref for kind, ref in badges if kind == "activity"] == [1, 5]
    assert sorted(ref for kind, ref in badges if kind == "location") == world.location_ids
    assert rows == 2


def test_same_new_location_at_once_is_one_row_and_one_badge(
    db_engine: Engine, world: World
) -> None:
    fifth = world.location_ids[4]

    outcomes = _run_pair(
        db_engine, _check_in(fifth, world.user), _check_in(fifth, world.user), "badges_progress"
    )

    assert outcomes == {"first": ("new", [5, fifth]), "second": ("repeat", [])}, outcomes
    progress, badges, rows = _state(db_engine, world.user.id)
    assert progress == 5
    assert [ref for kind, ref in badges if kind == "location"].count(fifth) == 1
    assert rows == 1


def test_check_in_waits_for_a_removal_and_is_404(db_engine: Engine, world: World) -> None:
    fifth = world.location_ids[4]

    def remove(session: Session) -> str:
        remove_location(session, fifth)
        session.commit()
        return "removed"

    outcomes = _run_pair(
        db_engine, remove, _check_in(fifth, world.user), "locations_campus_locations"
    )

    assert outcomes == {"first": "removed", "second": "LOCATION_NOT_FOUND"}, outcomes
    progress, badges, rows = _state(db_engine, world.user.id)
    assert (progress, len(badges), rows) == (4, 5, 0)


def test_removal_waits_for_a_check_in_in_progress(db_engine: Engine, world: World) -> None:
    """Check-in noktayı `FOR SHARE` ile tutarken kaldırma bekler; check-in tamamlanır."""
    fifth = world.location_ids[4]

    def remove(session: Session) -> str:
        remove_location(session, fifth)
        session.commit()
        return "removed"

    outcomes = _run_pair(
        db_engine, _check_in(fifth, world.user), remove, "locations_campus_locations"
    )

    assert outcomes == {"first": ("new", [5, fifth]), "second": "removed"}, outcomes
    progress, badges, rows = _state(db_engine, world.user.id)
    assert (progress, rows) == (5, 1)
