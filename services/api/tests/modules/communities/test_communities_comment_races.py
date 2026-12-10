"""#133: başlığa yorum yazmanın eşzamanlılık davranışı (gerçek MySQL, ayrı bağlantılar).

- Kaldırma ile aynı anda gelen yorum kaldırılmış başlığa yazılmaz: kaldırmanın commit'ini bekler
  ve 409 `THREAD_REMOVED` alır.
- Aynı başlığa aynı anda gelen iki yorum birbirini kilitlemez (deadlock yok); ikisi de yazılır.
- Son etkinlik zamanı (`last_activity_at`) eşzamanlı yorumlarda geri gitmez (GREATEST).

Testler DB'ye gerçekten yazar ve sonunda topluluğu (başlık ve yorumlar onunla silinir),
bildirimleri ve kullanıcıları siler.
"""

import contextlib
import threading
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, delete, event, func, select, text, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.auth.public import CurrentUser
from app.modules.communities import service
from app.modules.communities.models import CommunityThread, ThreadComment
from app.modules.communities.public import ensure_community_for_course, remove_thread
from app.modules.communities.schemas import CommentCreate, ThreadCreate
from app.modules.users.public import Role, User, create_user, mark_email_verified

NAMES = ("yazar", "ilk", "ikinci")


@dataclass
class World:
    engine: Engine
    ids: dict[str, int]
    emails: dict[str, str]
    thread_id: int

    def user(self, name: str) -> CurrentUser:
        return CurrentUser(
            id=self.ids[name],
            email=self.emails[name],
            full_name=name,
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )

    def comment_in_thread(self, name: str, outcome: dict[str, object]) -> threading.Thread:
        """`name` adına yorumu ayrı bir bağlantı ve thread'de yazar; sonucu `outcome`a koyar."""

        def run() -> None:
            with Session(self.engine) as own:
                try:
                    service.create_comment(
                        own, self.user(name), self.thread_id, CommentCreate(body=f"{name} yorumu")
                    )
                    outcome[name] = "ok"
                except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                    own.rollback()
                    outcome[name] = exc

        thread = threading.Thread(target=run)
        thread.start()
        return thread

    def comment_count(self) -> int:
        with Session(self.engine) as check:
            return check.scalar(
                select(func.count())
                .select_from(ThreadComment)
                .where(ThreadComment.thread_id == self.thread_id)
            )


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = {
            name: create_user(
                setup, email=f"yaris-{tag}-{name}@itu.edu.tr", full_name=name, password_hash="x"
            )
            for name in NAMES
        }
        for user in users.values():
            mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.flush()
        ids = {name: user.id for name, user in users.items()}
        emails = {name: user.email for name, user in users.items()}
        community = ensure_community_for_course(
            setup, code=f"YR{tag[:6]}", name="Yarış", member_ids=list(ids.values())
        )
        setup.commit()
        community_id = community.id
    world = World(engine=db_engine, ids=ids, emails=emails, thread_id=0)
    try:
        with Session(db_engine) as setup:
            world.thread_id = service.create_thread(
                setup, world.user("yazar"), community_id, ThreadCreate(title="Yarış", body="Soru")
            ).id
        yield world
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(
                text("DELETE FROM notifications_notifications WHERE user_id IN :ids").bindparams(
                    ids=tuple(ids.values())
                )
            )
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_(list(ids.values()))))
            cleanup.commit()


def _hold_then_commit(first: Session, waiter: threading.Thread, outcome: dict) -> None:
    """İkinci bağlantı kilitte beklerken ilk bağlantıyı commit eder."""
    time.sleep(1.0)  # yorum kilide ulaşsın
    # Hâlâ bekliyor olmalı; yoksa yorum commit'ten önce bitmiş, yarış sınanmamıştır.
    assert waiter.is_alive(), outcome
    first.commit()
    waiter.join(30)
    assert not waiter.is_alive(), outcome  # takılırsa KeyError yerine anlaşılır mesaj


def test_comment_during_an_uncommitted_removal_is_rejected(world: World) -> None:
    outcome: dict[str, object] = {}
    with Session(world.engine) as first:
        remove_thread(first, world.thread_id)  # yalnızca flush: kaldırma bu bağlantıda bekliyor
        waiter = world.comment_in_thread("ilk", outcome)
        _hold_then_commit(first, waiter, outcome)

    assert isinstance(outcome["ilk"], ConflictError), outcome
    assert outcome["ilk"].code == "THREAD_REMOVED"
    assert world.comment_count() == 0
    with Session(world.engine) as check:  # 409'un nedeni gerçekten commit edilen kaldırma
        assert check.get(CommunityThread, world.thread_id).removed_at is not None


@pytest.fixture
def inserts_meet(db_engine: Engine) -> Iterator[None]:
    """İki yorumun INSERT'i, ikisi de yapılana kadar (en çok 1 sn) birbirini bekler.

    Böylece eski sıradaki (önce INSERT, sonra UPDATE) kilitlenme her seferinde oluşur. Bir yorum
    INSERT'e hiç ulaşamıyorsa (başlık kilidinde bekliyorsa) bekleme süresi dolar ve devam edilir.
    """
    meeting = threading.Barrier(2, timeout=1)

    def after_execute(_conn, _cursor, statement: str, *_args) -> None:
        if statement.startswith(f"INSERT INTO {ThreadComment.__tablename__}"):
            with contextlib.suppress(threading.BrokenBarrierError):
                meeting.wait()

    event.listen(db_engine, "after_cursor_execute", after_execute)
    try:
        yield
    finally:
        event.remove(db_engine, "after_cursor_execute", after_execute)


@pytest.mark.usefixtures("inserts_meet")
def test_concurrent_comments_on_one_thread_are_both_written(world: World) -> None:
    outcome: dict[str, object] = {}
    waiters = [world.comment_in_thread(name, outcome) for name in ("ilk", "ikinci")]
    for waiter in waiters:
        waiter.join(30)
    assert not any(waiter.is_alive() for waiter in waiters), outcome

    assert outcome == {"ilk": "ok", "ikinci": "ok"}
    assert world.comment_count() == 2


def test_last_activity_never_goes_back_across_connections(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """İlk bağlantı daha yeni bir son etkinlik yazar, commit etmez. Bu sırada eski saatli yorum
    gelir ve kilitte bekler; ilki commit edince son etkinlik geri gitmemelidir."""
    with Session(world.engine) as read:
        created = read.get(CommunityThread, world.thread_id).last_activity_at
    later = created + timedelta(minutes=10)
    monkeypatch.setattr(service, "_now", lambda: created + timedelta(minutes=5))
    outcome: dict[str, object] = {}

    with Session(world.engine) as first:
        first.execute(
            update(CommunityThread)
            .where(CommunityThread.id == world.thread_id)
            .values(last_activity_at=later)
        )  # commit yok: kilit burada
        waiter = world.comment_in_thread("ilk", outcome)
        _hold_then_commit(first, waiter, outcome)

    assert outcome == {"ilk": "ok"}
    with Session(world.engine) as check:
        assert check.get(CommunityThread, world.thread_id).last_activity_at == later
