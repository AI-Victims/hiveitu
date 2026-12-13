"""#34: bildirme, kaldırma ve reddetmenin yarışları (ADR-0014 §4; gerçek MySQL, ayrı bağlantılar).

Kalıp (a): ilk istek commit'ten hemen önce durdurulur ve öğe satırının kilidini tutar; ikincinin
gerçekten beklediği (`is_alive`) görüldükten sonra ilki serbest bırakılır.

Testler DB'ye gerçekten yazar ve sonunda topluluğu (başlık, kuyruk öğesi ve raporlar onunla
silinir), bildirimleri ve kullanıcıları siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, event, func, select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth.public import CurrentUser
from app.modules.communities.models import CommunityThread
from app.modules.communities.public import ensure_community_for_course
from app.modules.moderation import service
from app.modules.moderation.models import ItemType, ModerationItem, ModerationReport
from app.modules.moderation.schemas import ReportIn
from app.modules.notifications.models import Notification
from app.modules.users.public import Role, User, create_user, mark_email_verified

NAMES = ("yazar", "bir", "iki", "yonetici")
WAIT = 1.0  # ikinci isteğin kilide ulaşması için süre

Action = Callable[[Session], object]


class Hold:
    """Commit'ten önce `release` gelene kadar bekler; serbest kaldıktan sonra bekletmez."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def __call__(self, _session: Session) -> None:
        self.entered.set()
        assert self.release.wait(30), "ilk istek serbest bırakılmadı"


@dataclass
class World:
    engine: Engine
    users: dict[str, CurrentUser]
    thread_id: int
    outcome: dict[str, object] = field(default_factory=dict)

    def report(self, name: str) -> Action:
        payload = ReportIn(item_type=ItemType.THREAD, item_id=self.thread_id, reason=name)
        return lambda db: service.report_item(db, self.users[name], payload)

    def report_now(self, name: str) -> None:
        with Session(self.engine) as db:
            self.report(name)(db)

    def _queued_id(self) -> int:
        with Session(self.engine) as db:
            return db.scalars(
                select(ModerationItem.id).where(ModerationItem.item_id == self.thread_id)
            ).one()

    def remove(self) -> Action:
        item_id = self._queued_id()
        return lambda db: service.remove_item(db, self.users["yonetici"], item_id)

    def dismiss(self) -> Action:
        item_id = self._queued_id()
        return lambda db: service.dismiss_item(db, self.users["yonetici"], item_id)

    def _start(self, key: str, action: Action, hold: Hold | None = None) -> threading.Thread:
        """`action`'ı ayrı bağlantı ve thread'de çalıştırır; sonucu `outcome[key]`'e koyar."""

        def run() -> None:
            with Session(self.engine, autoflush=False, expire_on_commit=False) as own:
                if hold is not None:
                    event.listen(own, "before_commit", hold)
                try:
                    action(own)
                    self.outcome[key] = "ok"
                except AppError as exc:
                    self.outcome[key] = exc.code
                except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                    self.outcome[key] = exc

        thread = threading.Thread(target=run)
        thread.start()
        return thread

    def race(self, first: Action, second: Action) -> None:
        """`first` commit'ten önce dururken `second` başlar ve kilitte beklemelidir."""
        hold = Hold()
        threads = [self._start("ilk", first, hold)]
        try:
            assert hold.entered.wait(30), self.outcome
            threads.append(self._start("ikinci", second))
            time.sleep(WAIT)
            assert threads[1].is_alive(), self.outcome
        finally:
            hold.release.set()
            for thread in threads:
                thread.join(30)
        assert not any(thread.is_alive() for thread in threads), self.outcome

    def items(self) -> list[tuple[str, int]]:
        with Session(self.engine) as check:
            rows = check.execute(
                select(ModerationItem.state, ModerationItem.report_count).where(
                    ModerationItem.item_id == self.thread_id
                )
            )
            return [tuple(row) for row in rows]

    def report_rows(self) -> int:
        with Session(self.engine) as check:
            return check.scalar(
                select(func.count())
                .select_from(ModerationReport)
                .where(ModerationReport.item_id == self.thread_id)
            )


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        rows = {
            name: create_user(
                setup, email=f"mod-{tag}-{name}@itu.edu.tr", full_name=name, password_hash="x"
            )
            for name in NAMES
        }
        for user in rows.values():
            mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.flush()
        users = {
            name: CurrentUser(
                id=user.id,
                email=user.email,
                full_name=name,
                roles=frozenset({Role.ADMIN if name == "yonetici" else Role.STUDENT}),
                session_id=1,
            )
            for name, user in rows.items()
        }
        ids = [user.id for user in users.values()]
        community_id = ensure_community_for_course(
            setup, code=f"MD{tag[:6]}", name="Moderasyon yarışı", member_ids=ids
        ).id
        thread = CommunityThread(
            community_id=community_id, author_id=users["yazar"].id, title="Yarış", body="Gövde"
        )
        setup.add(thread)
        setup.commit()
        thread_id = thread.id
    try:
        yield World(engine=db_engine, users=users, thread_id=thread_id)
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(Notification).where(Notification.user_id.in_(ids)))
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_(ids)))
            cleanup.commit()


def test_two_first_reports_share_one_item(world: World) -> None:
    world.race(world.report("bir"), world.report("iki"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 2)]
    assert world.report_rows() == 2


def test_two_reports_on_an_existing_item_are_both_counted(world: World) -> None:
    world.report_now("yonetici")

    world.race(world.report("bir"), world.report("iki"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 3)]
    assert world.report_rows() == 3


def test_double_report_of_one_user_counts_once(world: World) -> None:
    world.race(world.report("bir"), world.report("bir"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ALREADY_REPORTED"}
    assert world.items() == [("open", 1)]
    assert world.report_rows() == 1


def test_report_during_an_uncommitted_removal_is_rejected(world: World) -> None:
    """Bildirim, kaldırmadan önceki anlık görüntüyü okumuş olsa da öğeyi yeniden açmaz."""
    world.report_now("bir")

    world.race(world.remove(), world.report("iki"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ITEM_REMOVED"}
    assert world.items() == [("removed", 1)]
    assert world.report_rows() == 1


def test_report_during_an_uncommitted_dismissal_reopens_the_item(world: World) -> None:
    """Moderatörün görmediği bildirim reddetmeyle kapanmaz (ADR-0013 §6.6)."""
    world.report_now("bir")

    world.race(world.dismiss(), world.report("iki"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 2)]
    assert world.report_rows() == 2


def test_two_removals_send_one_notice(world: World) -> None:
    world.report_now("bir")

    world.race(world.remove(), world.remove())

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    with Session(world.engine) as check:
        notices = check.scalars(
            select(Notification.user_id).where(
                Notification.target_id == world.thread_id,
                Notification.event_type == "content_removed",
            )
        ).all()
    assert notices == [world.users["yazar"].id]
