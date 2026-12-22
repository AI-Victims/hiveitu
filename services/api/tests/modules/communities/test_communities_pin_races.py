"""#424: sabitlemenin eşzamanlılık davranışı (gerçek MySQL, ayrı bağlantılar; ADR-0014 §4).

- Aynı anda gelen iki "üçüncü" sabitlemeden yalnızca biri kabul edilir.
- Sabitleme önce topluluğu, sonra öğeleri kilitler. Aynı topluluğa yorum, başlık ve duyuru yazan
  istekler de önce topluluğu kilitler ("parent first"); yoksa `1213` alınırdı.
- Sabitleme başka topluluğun satırlarını kilitlemez.
- Kaldırma ile sabitleme çakışınca başlık kaldırılmış ve sabitlenmemiş kalır. Moderasyon kaldırırken
  kuyruk satırını da günceller ve bu, topluluğu kilitler: kaldırma da önce topluluğu kilitler.

Testler DB'ye gerçekten yazar ve sonunda toplulukları (satırları onlarla silinir) ve kullanıcıyı
siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, event, func, insert, select, text
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.auth.public import CurrentUser
from app.modules.communities import service
from app.modules.communities.models import Announcement, Community, CommunityThread, ThreadComment
from app.modules.communities.public import ensure_community_for_course, remove_thread
from app.modules.communities.schemas import AnnouncementCreate, CommentCreate, ThreadCreate
from app.modules.moderation.models import ItemState, ModerationItem
from app.modules.moderation.service import remove_item
from app.modules.users.public import Role, User, create_user, mark_email_verified

MODELS = {"announcement": Announcement, "thread": CommunityThread}
both_kinds = pytest.mark.parametrize("kind", list(MODELS))

COMMUNITY_LOCK = ("FROM communities_communities", "FOR UPDATE")


@dataclass
class World:
    engine: Engine
    user: CurrentUser
    community_id: int
    other_id: int

    def add(self, kind: str, count: int = 1, *, pinned: bool = False, other: bool = False):
        """`count` satır ekler ve id'lerini döner."""
        now = datetime(2026, 12, 22, 10)
        row = {
            "community_id": self.other_id if other else self.community_id,
            "author_id": self.user.id,
            "title": "Yarış",
            "body": "x" * 500,
            "pinned_at": now if pinned else None,
        }
        model = MODELS[kind]
        with Session(self.engine) as setup:
            last = setup.scalar(select(func.max(model.id))) or 0
            setup.execute(insert(model), [row] * count)
            setup.commit()
            return list(setup.scalars(select(model.id).where(model.id > last).order_by(model.id)))

    def pin(self, kind: str, item_id: int) -> Callable[[Session], object]:
        pin = getattr(service, f"pin_{kind}")
        return lambda db: pin(db, self.user, self.community_id, item_id)

    def writer(self, name: str) -> Callable[[Session], object]:
        if name == "comment":
            (thread_id,) = self.add("thread")
            payload = CommentCreate(body="Yorum")
            return lambda db: service.create_comment(db, self.user, thread_id, payload)
        if name == "thread":
            thread = ThreadCreate(title="Yeni", body="Metin")
            return lambda db: service.create_thread(db, self.user, self.community_id, thread)
        announcement = AnnouncementCreate(title="Yeni", body="Metin")
        return lambda db: service.publish_announcement(
            db, self.user, self.community_id, announcement
        )

    def reported(self, item_type: str, thread_id: int) -> int:
        """Başlığı ya da ona yazılmış yeni bir yorumu kuyruğa koyar; kuyruk satırının id'si."""
        now = datetime(2026, 12, 22, 10)
        with Session(self.engine) as setup:
            item_id = thread_id
            if item_type == "comment":
                comment = ThreadComment(
                    thread_id=thread_id,
                    author_id=self.user.id,
                    body="Yorum",
                    created_at=now,
                    updated_at=now,
                )
                setup.add(comment)
                setup.flush()
                item_id = comment.id
            item = ModerationItem(
                item_type=item_type,
                item_id=item_id,
                community_id=self.community_id,
                state=ItemState.OPEN,
                report_count=1,
                last_reported_at=now,
            )
            setup.add(item)
            setup.commit()
            return item.id

    def start(self, name: str, action: Callable[[Session], object], outcome: dict):
        """`action`'ı ayrı bir bağlantı ve thread'de çalıştırır; sonucu `outcome`a koyar."""

        def run() -> None:
            with Session(self.engine) as own:
                try:
                    action(own)
                    outcome[name] = "ok"
                except ConflictError as exc:
                    own.rollback()
                    outcome[name] = exc.code
                except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                    own.rollback()
                    outcome[name] = exc

        thread = threading.Thread(target=run)
        thread.start()
        return thread

    def pinned(self, kind: str) -> int:
        model = MODELS[kind]
        with Session(self.engine) as check:
            return check.scalar(
                select(func.count())
                .select_from(model)
                .where(model.community_id == self.community_id, model.pinned_at.is_not(None))
            )


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        user = create_user(
            setup, email=f"sabit-{tag}@itu.edu.tr", full_name="Yönetici", password_hash="x"
        )
        mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.flush()
        ids = [
            ensure_community_for_course(setup, code=f"{prefix}{tag[:6]}", name="Yarış").id
            for prefix in ("SA", "SB")
        ]
        setup.commit()
        current = CurrentUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=frozenset({Role.ADMIN}),
            session_id=1,
        )
    try:
        yield World(db_engine, current, *ids)
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(Community).where(Community.id.in_(ids)))
            cleanup.execute(delete(User).where(User.id == current.id))
            cleanup.commit()


@contextmanager
def _paused_after(engine: Engine, *parts: str) -> Iterator[tuple[threading.Event, threading.Event]]:
    """`parts`'ı içeren ilk ifadeyi çalıştıran bağlantı, `resume` verilene kadar orada bekler."""
    reached, resume = threading.Event(), threading.Event()

    def after_execute(_conn, _cursor, statement: str, *_args) -> None:
        if not reached.is_set() and all(part in statement for part in parts):
            reached.set()
            resume.wait(20)

    event.listen(engine, "after_cursor_execute", after_execute)
    try:
        yield reached, resume
    finally:
        resume.set()
        event.remove(engine, "after_cursor_execute", after_execute)


def _run_second_while_first_is_paused(
    world: World,
    pause: tuple[str, ...],
    first: Callable[[Session], object],
    second: Callable[[Session], object],
) -> dict[str, object]:
    """İkinci istek, `pause` ifadesinden sonra duran birincinin kilidini bekler."""
    outcome: dict[str, object] = {}
    with _paused_after(world.engine, *pause) as (reached, resume):
        threads = [world.start("first", first, outcome)]
        assert reached.wait(10), outcome
        threads.append(world.start("second", second, outcome))
        time.sleep(0.7)  # ikinci istek kilide ulaşsın
        assert threads[1].is_alive(), outcome  # gerçekten bekliyor
        resume.set()
        for thread in threads:
            thread.join(30)
    assert not any(thread.is_alive() for thread in threads), outcome
    return outcome


# --- Sınır -------------------------------------------------------------------------------------
@both_kinds
def test_two_concurrent_third_pins_keep_the_limit(world: World, kind: str) -> None:
    world.add(kind, 2, pinned=True)
    third, fourth = world.add(kind, 2)

    outcome = _run_second_while_first_is_paused(
        world,
        (f"UPDATE communities_{kind}s", "pinned_at"),
        world.pin(kind, third),
        world.pin(kind, fourth),
    )

    assert outcome == {"first": "ok", "second": "PIN_LIMIT_REACHED"}
    assert world.pinned(kind) == 3


@both_kinds
def test_two_concurrent_pins_do_not_deadlock(world: World, kind: str) -> None:
    """Birincisi kendi öğesini kilitlemiş, henüz saymamışken ikincisi gelir. Topluluk kilidi
    olmasa ikincisi de kendi öğesini kilitler ve sayarken ikisi birbirini beklerdi."""
    one, two = world.add(kind, 2)

    outcome = _run_second_while_first_is_paused(
        world,
        (f"FROM communities_{kind}s", "FOR UPDATE"),
        world.pin(kind, one),
        world.pin(kind, two),
    )

    assert outcome == {"first": "ok", "second": "ok"}
    assert world.pinned(kind) == 2


# --- Kilit sırası ------------------------------------------------------------------------------
WRITERS = {
    "comment": ("thread", ("UPDATE communities_threads",)),
    "thread": ("thread", ("INSERT INTO communities_threads",)),
    "announcement": ("announcement", ("INSERT INTO communities_announcements",)),
}
all_writers = pytest.mark.parametrize("writer", list(WRITERS))


@all_writers
def test_writing_while_a_pin_holds_the_community(world: World, writer: str) -> None:
    kind, _ = WRITERS[writer]
    write = world.writer(writer)
    (item,) = world.add(kind)

    outcome = _run_second_while_first_is_paused(world, COMMUNITY_LOCK, world.pin(kind, item), write)

    assert outcome == {"first": "ok", "second": "ok"}
    assert world.pinned(kind) == 1


@all_writers
def test_pinning_while_a_write_is_not_committed(world: World, writer: str) -> None:
    kind, statement = WRITERS[writer]
    write = world.writer(writer)
    (item,) = world.add(kind)

    outcome = _run_second_while_first_is_paused(world, statement, write, world.pin(kind, item))

    assert outcome == {"first": "ok", "second": "ok"}
    assert world.pinned(kind) == 1


@all_writers
def test_writers_lock_the_community_before_their_own_row(world: World, writer: str) -> None:
    """Topluluğu tutan işlem tablonun tamamını tarasa da (index kullanılmasa) kilitlenme olmaz:
    yazan istek, topluluğu beklerken kilitli bir satır tutmaz."""
    kind, _ = WRITERS[writer]
    model = MODELS[kind]
    outcome: dict[str, object] = {}
    write = world.writer(writer)
    with Session(world.engine) as holder:
        holder.execute(
            select(Community.id).where(Community.id == world.community_id).with_for_update()
        ).all()
        waiter = world.start("writer", write, outcome)
        time.sleep(0.7)
        assert waiter.is_alive(), outcome
        holder.execute(
            select(model.id)
            .with_hint(model, f"IGNORE INDEX ({_list_index(model)})")
            .where(model.community_id == world.community_id)
            .with_for_update()
        ).all()
        holder.commit()
        waiter.join(30)
    assert not waiter.is_alive(), outcome
    assert outcome == {"writer": "ok"}


def _list_index(model: type) -> str:
    """Listenin `(community_id, …)` index'i."""
    (index,) = (i for i in model.__table__.indexes if i.columns[0].name == "community_id")
    return index.name


@both_kinds
def test_pinning_locks_only_its_own_community(world: World, kind: str) -> None:
    """Topluluk tablonun çoğunu oluşturunca MySQL tam taramayı seçer ve her satırı kilitlerdi."""
    (foreign,) = world.add(kind, other=True)
    item = world.add(kind, 400)[0]
    model = MODELS[kind]
    with world.engine.connect() as analyze:
        analyze.execute(text(f"ANALYZE TABLE {model.__tablename__}")).all()
    outcome: dict[str, object] = {}

    with _paused_after(world.engine, f"UPDATE {model.__tablename__}", "pinned_at") as (
        reached,
        resume,
    ):
        pin = world.start("pin", world.pin(kind, item), outcome)
        assert reached.wait(10), outcome
        with Session(world.engine) as other:  # NOWAIT: satır kilitliyse hemen hata verir
            locked = other.scalars(
                select(model.id).where(model.id == foreign).with_for_update(nowait=True)
            ).all()
        resume.set()
        pin.join(30)
    assert not pin.is_alive(), outcome
    assert (locked, outcome) == ([foreign], {"pin": "ok"})


# --- Kaldırma ----------------------------------------------------------------------------------
def test_removal_drops_a_pin_committed_after_its_snapshot(world: World) -> None:
    (thread_id,) = world.add("thread")
    with Session(world.engine) as removing:
        assert removing.get(CommunityThread, thread_id).pinned_at is None  # görüntü sabitlendi
        with Session(world.engine) as pinning:
            world.pin("thread", thread_id)(pinning)
        assert world.pinned("thread") == 1
        remove_thread(removing, thread_id)
        removing.commit()

    assert world.pinned("thread") == 0


def test_pinning_during_an_uncommitted_removal_is_rejected(world: World) -> None:
    (thread_id,) = world.add("thread")

    def remove(db: Session) -> None:
        remove_thread(db, thread_id)
        db.commit()

    outcome = _run_second_while_first_is_paused(
        world,
        ("UPDATE communities_threads", "removed_at"),
        remove,
        world.pin("thread", thread_id),
    )

    assert outcome == {"first": "ok", "second": "THREAD_REMOVED"}
    assert world.pinned("thread") == 0


removals = pytest.mark.parametrize("item_type", ["thread", "comment"])
targets = pytest.mark.parametrize("same_thread", [True, False], ids=["same", "other"])


def _removal_and_pin(world: World, item_type: str, same_thread: bool):
    """Moderasyonun kaldırması (kuyruk satırıyla birlikte) ve aynı toplulukta bir sabitleme."""
    removed, other = world.add("thread", 2)
    item_id = world.reported(item_type, removed)
    return (
        lambda db: remove_item(db, world.user, item_id),
        world.pin("thread", removed if same_thread else other),
    )


@removals
@targets
def test_moderation_removal_while_a_pin_holds_the_community(
    world: World, item_type: str, same_thread: bool
) -> None:
    remove, pin = _removal_and_pin(world, item_type, same_thread)

    outcome = _run_second_while_first_is_paused(world, COMMUNITY_LOCK, pin, remove)

    assert outcome == {"first": "ok", "second": "ok"}
    # Sabitlenen başlık ardından kaldırıldıysa sabitlemesi düşmüştür.
    assert world.pinned("thread") == (0 if item_type == "thread" and same_thread else 1)


@removals
@targets
def test_pinning_while_a_moderation_removal_is_not_committed(
    world: World, item_type: str, same_thread: bool
) -> None:
    remove, pin = _removal_and_pin(world, item_type, same_thread)

    outcome = _run_second_while_first_is_paused(
        world, (f"UPDATE communities_{item_type}s", "removed_at"), remove, pin
    )

    rejected = item_type == "thread" and same_thread
    assert outcome == {"first": "ok", "second": "THREAD_REMOVED" if rejected else "ok"}
    assert world.pinned("thread") == (0 if rejected else 1)
