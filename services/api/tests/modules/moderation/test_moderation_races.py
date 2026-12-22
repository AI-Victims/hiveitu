"""#34: bildirme, kaldırma, reddetme ve AI işaretlemesinin yarışları (ADR-0014 §4; gerçek MySQL,
ayrı bağlantılar).

Kalıp (a): ilk istek commit'ten hemen önce durdurulur ve öğe satırının kilidini tutar; ikincinin
gerçekten beklediği (`is_alive`) görüldükten sonra ilki serbest bırakılır.

Testler DB'ye gerçekten yazar ve sonunda topluluğu (başlık, kontrol, kuyruk öğesi ve raporlar
onunla silinir), bildirimleri ve kullanıcıları siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest
from moderation_testdata import CheckLLM, verdict
from sqlalchemy import Engine, delete, event, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.errors import AppError
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.auth.public import CurrentUser
from app.modules.communities.models import CommunityThread
from app.modules.communities.public import ensure_community_for_course
from app.modules.moderation import checks, service
from app.modules.moderation.models import (
    ItemType,
    ModerationCheck,
    ModerationItem,
    ModerationReport,
)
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
    community_id: int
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

    def flag(self) -> Action:
        """AI sonucunu yazar ve öğeyi işaretler; `check_and_flag_content`'in son transaction'ı."""
        found = checks.parse_verdict(verdict(0.9))
        return lambda db: checks._save(
            db,
            ItemType.THREAD,
            self.thread_id,
            content_version=1,
            community_id=self.community_id,
            text="Yarış\n\nGövde",
            verdict=found,
        )

    def check(self) -> tuple[str, float | None]:
        with Session(self.engine) as db:
            return tuple(
                db.execute(
                    select(ModerationCheck.check_status, ModerationCheck.score).filter_by(
                        item_type=ItemType.THREAD, item_id=self.thread_id
                    )
                ).one()
            )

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

    def new_reports(self) -> int:
        """Son reddetmeden sonraki bildirimler (#422)."""
        with Session(self.engine) as check:
            return check.scalar(
                select(ModerationItem.report_count - ModerationItem.dismissed_report_count).where(
                    ModerationItem.item_id == self.thread_id
                )
            )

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
        setup.flush()
        checks.register_check(setup, ItemType.THREAD, thread.id, community_id)
        setup.commit()
        thread_id = thread.id
    try:
        yield World(engine=db_engine, users=users, thread_id=thread_id, community_id=community_id)
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(
                delete(AIUsageRecord).where(
                    AIUsageRecord.module == "moderation", AIUsageRecord.subject_id == thread_id
                )
            )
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
    assert world.new_reports() == 1


def test_dismissal_during_an_uncommitted_report_counts_it_as_seen(world: World) -> None:
    """Reddetme bildirimi bekler ve güncel toplamı yazar; eski sayıyı yazsaydı reddedilmiş öğede
    yeni bildirim kalırdı (#422)."""
    world.report_now("bir")

    world.race(world.report("iki"), world.dismiss())

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("dismissed", 2)]
    assert world.report_rows() == 2
    assert world.new_reports() == 0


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


# --- AI işaretlemesi (FR-41) ---------------------------------------------------------------------
def test_removal_waits_for_an_uncommitted_flag(world: World) -> None:
    """İşaretleme yalnızca kontrol ve öğe satırını kilitler: kaldırmayla deadlock olmaz
    (ADR-0014 §3.1)."""
    world.report_now("bir")

    world.race(world.flag(), world.remove())

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("removed", 1)]
    assert world.check() == ("checked", 0.9)


def test_flag_during_an_uncommitted_removal_does_not_reopen_the_item(world: World) -> None:
    world.report_now("bir")

    world.race(world.remove(), world.flag())

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("removed", 1)]
    assert world.check() == ("checked", 0.9)


def test_first_report_during_an_uncommitted_flag_uses_the_same_item(world: World) -> None:
    world.race(world.flag(), world.report("bir"))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 1)]
    assert world.report_rows() == 1


def test_flag_during_an_uncommitted_first_report_keeps_the_count(world: World) -> None:
    world.race(world.report("bir"), world.flag())

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 1)]
    assert world.check() == ("checked", 0.9)


def test_only_one_of_two_checks_writes_its_result(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kalıp (b): ilk kontrol AI'ı beklerken ikincisi biter; ilkinin UPDATE'i satır bulamaz."""
    slow, fast = CheckLLM(verdict(0.9)), CheckLLM(verdict(0.1, "none", "Sorun yok"))
    hold = Hold()
    slow.before_reply = lambda: hold(None)
    services = iter([slow, fast])
    monkeypatch.setattr(checks, "get_llm_service", lambda: next(services))
    monkeypatch.setattr(
        checks, "get_sessionmaker", lambda: sessionmaker(bind=world.engine, autoflush=False)
    )

    def run() -> None:
        checks.check_and_flag_content(ItemType.THREAD, world.thread_id)

    thread = threading.Thread(target=run)
    thread.start()
    try:
        assert hold.entered.wait(30)
        run()
        assert world.check() == ("checked", 0.1)
    finally:
        hold.release.set()
        thread.join(30)

    assert not thread.is_alive()
    assert world.check() == ("checked", 0.1)
    assert world.items() == []


def test_flag_holds_no_lock_the_removal_needs(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kalıp (b): işaretleme öğe satırını kilitlemeden hemen önce durur; kaldırma beklemeden biter.

    İşaretleme bu noktada başlığı kilitlemiş olsaydı kaldırma (öğe → başlık) onu, o da kaldırmayı
    beklerdi: deadlock (#186 incelemesi).
    """
    world.report_now("bir")
    hold = Hold()
    lock_item = service._lock_or_create_item

    def paused(db: Session, **kwargs: object) -> ModerationItem:
        hold(db)
        return lock_item(db, **kwargs)

    monkeypatch.setattr(service, "_lock_or_create_item", paused)
    threads = [world._start("isaretleme", world.flag())]
    try:
        assert hold.entered.wait(30), world.outcome
        threads.append(world._start("kaldirma", world.remove()))
        threads[1].join(10)
        assert world.outcome == {"kaldirma": "ok"}
    finally:
        hold.release.set()
        for thread in threads:
            thread.join(30)

    assert not any(thread.is_alive() for thread in threads), world.outcome
    assert world.outcome == {"isaretleme": "ok", "kaldirma": "ok"}
    assert world.items() == [("removed", 1)]
    assert world.check() == ("checked", 0.9)


# --- Yeniden deneme ve kuyruğa alma (PR 3b) -------------------------------------------------------
def _make_unchecked(world: World) -> int:
    """Kontrolü `unchecked` yapar; eski tarih onu ilk aday yapar. Kontrolün kimliğini döner."""
    with Session(world.engine) as db:
        check = db.scalars(
            select(ModerationCheck).filter_by(item_type=ItemType.THREAD, item_id=world.thread_id)
        ).one()
        check.check_status = "unchecked"
        check.check_started_at = datetime(2000, 1, 1)
        db.commit()
        return check.id


def test_two_retry_runs_send_the_item_to_the_ai_once(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0013 §3.5: iki tur da öğeyi aday görür; sahiplenmeyi kaybeden AI'ı çağırmaz."""
    _make_unchecked(world)
    llm = CheckLLM(verdict(0.9))
    both_selected = threading.Barrier(2)
    claim = checks._claim

    def claim_together(*args: object, **kwargs: object) -> bool:
        both_selected.wait(30)
        return claim(*args, **kwargs)

    monkeypatch.setattr(checks, "_claim", claim_together)
    monkeypatch.setattr(checks, "get_llm_service", lambda: llm)
    monkeypatch.setattr(get_settings(), "moderation_retry_batch_size", 1)
    monkeypatch.setattr(
        checks, "get_sessionmaker", lambda: sessionmaker(bind=world.engine, autoflush=False)
    )
    counts: list[int] = []
    threads = [
        threading.Thread(target=lambda: counts.append(checks.retry_checks_once())) for _ in range(2)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)

    assert not any(thread.is_alive() for thread in threads), counts
    assert sorted(counts) == [0, 1]
    assert len(llm.prompts) == 1
    assert world.check() == ("checked", 0.9)


def test_claim_waits_for_an_uncommitted_claim_and_loses(world: World) -> None:
    check_id = _make_unchecked(world)
    won: list[bool] = []

    def claim(db: Session) -> None:
        won.append(checks._claim(db, check_id, stuck_before=datetime(2020, 1, 1)))

    world.race(claim, claim)

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert sorted(won) == [False, True]


def test_two_moderators_queue_an_unchecked_item_once(world: World) -> None:
    check_id = _make_unchecked(world)

    def queue(db: Session) -> object:
        return service.queue_unchecked(db, world.users["yonetici"], check_id)

    world.race(queue, queue)

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 0)]


def test_report_during_an_uncommitted_queueing_uses_the_same_item(world: World) -> None:
    check_id = _make_unchecked(world)

    world.race(
        lambda db: service.queue_unchecked(db, world.users["yonetici"], check_id),
        world.report("bir"),
    )

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.items() == [("open", 1)]


# --- Ücreti ödenen yanıt sınırı (#227) ------------------------------------------------------------
LONG_AGO = datetime(2000, 1, 1)
STUCK_BEFORE = datetime(2020, 1, 1)


def _make_stuck(world: World, paid_answers: int) -> int:
    """Kontrol uzun süredir `pending`; bu kadar yanıtın ücreti ödendi. Kontrolün kimliğini döner."""
    with Session(world.engine) as db:
        check = db.scalars(
            select(ModerationCheck).filter_by(item_type=ItemType.THREAD, item_id=world.thread_id)
        ).one()
        check.check_started_at = LONG_AGO
        check.paid_answers = paid_answers
        db.commit()
        return check.id


def _paid(world: World) -> int:
    with Session(world.engine) as db:
        return db.scalars(
            select(ModerationCheck.paid_answers).filter_by(
                item_type=ItemType.THREAD, item_id=world.thread_id
            )
        ).one()


def _count(world: World) -> Action:
    def count(db: Session) -> None:
        checks._count_paid_answer(db, ItemType.THREAD, world.thread_id, content_version=1)
        db.commit()

    return count


def test_two_paid_answers_at_once_are_both_counted(world: World) -> None:
    _make_stuck(world, paid_answers=0)

    world.race(_count(world), _count(world))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert _paid(world) == 2


def test_claim_during_the_uncommitted_fifth_count_loses(world: World) -> None:
    """Öbür API kopyası beşinci yanıtı sayarken yeniden deneme altıncı çağrıyı başlatmaz."""
    check_id = _make_stuck(world, paid_answers=4)
    won: list[bool] = []

    world.race(
        _count(world),
        lambda db: won.append(checks._claim(db, check_id, stuck_before=STUCK_BEFORE)),
    )

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert won == [False]
    assert _paid(world) == 5


def test_giving_up_during_an_uncommitted_result_keeps_the_result(world: World) -> None:
    check_id = _make_stuck(world, paid_answers=5)

    world.race(world.flag(), lambda db: checks._give_up(db, check_id, stuck_before=STUCK_BEFORE))

    assert world.outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.check() == ("checked", 0.9)
    assert world.items() == [("open", 0)]
