"""`notifications.public.notify` / `notify_many` (T-10.1, FR-36, ADR-0009 §2).

Diğer modüller bildirimi kendi işlemlerini commit ettikten sonra bu fonksiyonlarla üretir.
Bildirim hatası asıl işlemi bozmamalı: fonksiyon hata fırlatmaz, loglar (ADR-0009 §2.2).
"""

import logging

import pytest
from notifications_testdata import T0, MakeUser
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.notifications.models import Notification
from app.modules.notifications.public import (
    NotificationEvent,
    NotificationTarget,
    clear_target_title,
    notify,
    notify_many,
)
from app.modules.users.public import User

pytestmark = pytest.mark.usefixtures("clock")


def _rows(db: Session, user: User) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification).where(Notification.user_id == user.id).order_by(Notification.id)
        )
    )


def _count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Notification)) or 0


# ---------------------------------------------------------------------------
# notify
# ---------------------------------------------------------------------------
def test_notify_creates_one_unread_notification_for_the_user(
    db: Session, alice: User, bob: User
) -> None:
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.LISTING_JOINED,
        target_type=NotificationTarget.LISTING,
        target_id=42,
        actor_id=bob.id,
        target_title="Akşam futbolu",
    )

    [row] = _rows(db, alice)
    assert row.event_type == NotificationEvent.LISTING_JOINED
    assert row.target_type == NotificationTarget.LISTING
    assert row.target_id == 42
    assert row.actor_id == bob.id
    assert row.target_title == "Akşam futbolu"
    assert row.created_at == T0
    assert row.read_at is None
    assert _rows(db, bob) == []


def test_notify_without_actor_or_title(db: Session, alice: User) -> None:
    """Rozet kazanma (g) gibi olayların yapan kişisi yoktur."""
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=7,
    )

    [row] = _rows(db, alice)
    assert row.actor_id is None
    assert row.target_title is None


def test_notify_skips_own_action(db: Session, alice: User) -> None:
    """Kendi başlığına yorum yazan kişiye bildirim gitmez."""
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.THREAD_REPLY,
        target_type=NotificationTarget.THREAD,
        target_id=1,
        actor_id=alice.id,
    )

    assert _count(db) == 0


def test_notify_commits(db: Session, alice: User) -> None:
    """Çağıran commit ettikten sonra çağırır; bildirim ayrıca commit gerektirmez."""
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.CONTENT_REMOVED,
        target_type=NotificationTarget.COMMENT,
        target_id=3,
    )
    db.rollback()  # notify kendi işini commit ettiyse bu bir şey geri almaz

    assert len(_rows(db, alice)) == 1


def test_long_title_is_shortened(db: Session, alice: User) -> None:
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.LISTING_UPDATED,
        target_type=NotificationTarget.LISTING,
        target_id=1,
        target_title="x" * 500,
    )

    [row] = _rows(db, alice)
    assert row.target_title is not None
    assert len(row.target_title) == 200


@pytest.mark.parametrize("event", list(NotificationEvent))
def test_every_fr36_event_type_is_stored(
    db: Session, alice: User, event: NotificationEvent
) -> None:
    notify(db, user_id=alice.id, event=event, target_type=NotificationTarget.THREAD, target_id=1)

    [row] = _rows(db, alice)
    assert row.event_type == event


def test_event_types_cover_fr36() -> None:
    """FR-36 (a)–(g): her madde için en az bir tür; liste değişirse istemciler etkilenir."""
    assert {e.value for e in NotificationEvent} == {
        "thread_reply",  # (a)
        "group_invitation",  # (b)
        "group_join_request",  # (b)
        "group_request_decision",  # (b) eski kayıtlar; artık üretilmez (#128)
        "group_request_accepted",  # (b)
        "group_request_rejected",  # (b)
        "group_removed",  # (c)
        "petition_community_created",  # (d)
        "content_removed",  # (e)
        "listing_joined",  # (f)
        "listing_left",  # (f)
        "listing_updated",  # (f)
        "listing_cancelled",  # (f)
        "badge_earned",  # (g)
    }
    assert {t.value for t in NotificationTarget} == {
        "thread",
        "comment",
        "answer",
        "study_group",
        "community",
        "listing",
        "badge",
    }


@pytest.mark.parametrize(
    ("event", "target_type"),
    [("not_an_event", NotificationTarget.THREAD), (NotificationEvent.THREAD_REPLY, "nope")],
)
def test_unknown_event_or_target_is_a_programming_error(
    db: Session, alice: User, event: str, target_type: str
) -> None:
    """Yanlış tür bir kod hatasıdır (çağrı noktası testinde yakalanmalı), sessizce yutulmaz."""
    with pytest.raises(ValueError):
        notify(db, user_id=alice.id, event=event, target_type=target_type, target_id=1)  # type: ignore[arg-type]

    assert _count(db) == 0


# ---------------------------------------------------------------------------
# Hata asıl işlemi bozmaz (ADR-0009 §2.2, NFR-09 tarzı)
# ---------------------------------------------------------------------------
def test_db_error_is_logged_not_raised(
    db: Session, alice: User, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR, logger="app.modules.notifications")

    notify(  # olmayan kullanıcı: yabancı anahtar hatası
        db,
        user_id=alice.id + 10_000,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
        target_title="gizli başlık",
    )

    assert _count(db) == 0
    assert any(r.levelno == logging.ERROR for r in caplog.records)
    # Kullanıcı içeriği loglanmaz (services/api/AGENTS.md: kullanıcı girdisi loglanmaz).
    assert "gizli başlık" not in caplog.text


def test_db_error_keeps_the_callers_committed_work_and_session_usable(
    db: Session, make_user: MakeUser, alice: User
) -> None:
    committed = make_user(name="Önceden Kaydedilen")  # çağıranın commit ettiği iş

    notify(
        db,
        user_id=alice.id + 10_000,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )

    assert db.get(User, committed.id) is not None
    notify(  # oturum hâlâ kullanılabilir
        db,
        user_id=alice.id,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )
    assert len(_rows(db, alice)) == 1


# ---------------------------------------------------------------------------
# notify_many (ör. (d) imzalayanların hepsi)
# ---------------------------------------------------------------------------
def test_notify_many_creates_one_per_recipient(
    db: Session, make_user: MakeUser, alice: User, bob: User
) -> None:
    carol = make_user(name="Cem Üçüncü")

    notify_many(
        db,
        user_ids=[alice.id, bob.id, carol.id, alice.id],  # tekrar eden alıcı bir kez
        event=NotificationEvent.PETITION_COMMUNITY_CREATED,
        target_type=NotificationTarget.COMMUNITY,
        target_id=9,
        actor_id=bob.id,  # yapan kişi alıcılardaysa atlanır
        target_title="BLG 999E",
    )

    assert len(_rows(db, alice)) == 1
    assert len(_rows(db, carol)) == 1
    assert _rows(db, bob) == []
    assert _count(db) == 2


def test_notify_many_with_no_recipients_does_nothing(db: Session) -> None:
    notify_many(
        db,
        user_ids=[],
        event=NotificationEvent.PETITION_COMMUNITY_CREATED,
        target_type=NotificationTarget.COMMUNITY,
        target_id=9,
    )

    assert _count(db) == 0


def test_notify_many_error_creates_none_and_does_not_raise(
    db: Session, alice: User, caplog: pytest.LogCaptureFixture
) -> None:
    """Tek bir hatalı alıcı hepsini geri alır: yarım liste yerine hiç bildirim (log'da görünür)."""
    caplog.set_level(logging.ERROR, logger="app.modules.notifications")

    notify_many(
        db,
        user_ids=[alice.id, alice.id + 10_000],
        event=NotificationEvent.PETITION_COMMUNITY_CREATED,
        target_type=NotificationTarget.COMMUNITY,
        target_id=9,
    )

    assert _count(db) == 0
    assert any(r.levelno == logging.ERROR for r in caplog.records)


def test_commit_error_is_rolled_back_and_not_raised(
    db: Session, alice: User, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Commit anındaki hata (ör. bağlantı koptu) da asıl işlemi bozmaz."""
    caplog.set_level(logging.ERROR, logger="app.modules.notifications")
    real_commit = db.commit

    def failing_commit() -> None:
        raise RuntimeError("bağlantı koptu")

    monkeypatch.setattr(db, "commit", failing_commit)
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )
    monkeypatch.setattr(db, "commit", real_commit)

    assert _count(db) == 0
    assert "RuntimeError" in caplog.text
    assert "hata_kodu=-" in caplog.text  # veritabanı hatası değil: kod yok


# ---------------------------------------------------------------------------
# clear_target_title: moderatör içeriği kaldırınca başlık kopyası da gider (FR-42)
# ---------------------------------------------------------------------------
def test_clear_target_title_removes_the_copy_for_every_recipient(
    db: Session, alice: User, bob: User
) -> None:
    notify_many(
        db,
        user_ids=[alice.id, bob.id],
        event=NotificationEvent.LISTING_UPDATED,
        target_type=NotificationTarget.LISTING,
        target_id=5,
        target_title="Uygunsuz başlık",
    )
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.LISTING_UPDATED,
        target_type=NotificationTarget.LISTING,
        target_id=6,  # başka ilan: dokunulmaz
        target_title="Başka ilan",
    )
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.THREAD_REPLY,
        target_type=NotificationTarget.THREAD,
        target_id=5,  # aynı id, başka tür: dokunulmaz
        target_title="Başlık 5",
    )

    clear_target_title(db, target_type=NotificationTarget.LISTING, target_id=5)
    db.commit()  # moderasyon kendi işlemiyle birlikte commit eder
    db.expire_all()

    titles = {
        (r.target_type, r.target_id, r.user_id): r.target_title
        for r in db.scalars(select(Notification))
    }
    assert titles == {
        ("listing", 5, alice.id): None,
        ("listing", 5, bob.id): None,
        ("listing", 6, alice.id): "Başka ilan",
        ("thread", 5, alice.id): "Başlık 5",
    }


def test_clear_target_title_does_not_commit(db: Session, alice: User) -> None:
    """Kaldırma ile aynı transaction'da kalır: çağıran geri alırsa başlık da geri gelir."""
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.LISTING_CANCELLED,
        target_type=NotificationTarget.LISTING,
        target_id=1,
        target_title="İlan",
    )

    clear_target_title(db, target_type=NotificationTarget.LISTING, target_id=1)
    db.rollback()
    db.expire_all()

    [row] = _rows(db, alice)
    assert row.target_title == "İlan"


def test_clear_target_title_rejects_unknown_target(db: Session) -> None:
    with pytest.raises(ValueError):
        clear_target_title(db, target_type="nope", target_id=1)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# "Önce commit et" kuralı (ADR-0009 §2.2)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("change", ["new", "dirty", "deleted"])
def test_notify_refuses_uncommitted_caller_work(
    db: Session, alice: User, bob: User, change: str
) -> None:
    """Commit edilmemiş iş varken `notify` onu kendi commit'iyle yarıda commit etmez."""
    if change == "new":
        db.add(User(email="yarim@itu.edu.tr", full_name="Yarım", password_hash="x"))
    elif change == "dirty":
        bob.full_name = "Değişti"
    else:
        db.delete(bob)

    with pytest.raises(RuntimeError, match="commit"):
        notify(
            db,
            user_id=alice.id,
            event=NotificationEvent.BADGE_EARNED,
            target_type=NotificationTarget.BADGE,
            target_id=1,
        )

    db.rollback()
    db.expire_all()
    assert _count(db) == 0
    assert db.get(User, bob.id).full_name == "Bora Yapan"  # type: ignore[union-attr]


def test_error_log_has_the_mysql_error_code(
    db: Session, alice: User, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.ERROR, logger="app.modules.notifications")

    notify(
        db,
        user_id=alice.id + 10_000,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )

    assert "hata_kodu=1452" in caplog.text  # yabancı anahtar


# ---------------------------------------------------------------------------
# Kullanıcı silinince (yabancı anahtar kuralları)
# ---------------------------------------------------------------------------
def test_deleting_the_actor_keeps_the_notification(db: Session, alice: User, bob: User) -> None:
    """`actor_id` SET NULL: bildirim kalır, yapan kişi boşalır (liste `actor: null` döner)."""
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.LISTING_JOINED,
        target_type=NotificationTarget.LISTING,
        target_id=1,
        actor_id=bob.id,
    )

    db.delete(bob)
    db.commit()
    db.expire_all()

    [row] = _rows(db, alice)
    assert row.actor_id is None
    assert row.actor is None


def test_deleting_the_recipient_deletes_their_notifications(
    db: Session, alice: User, bob: User
) -> None:
    """`user_id` CASCADE: alıcının bildirimleri onunla birlikte silinir."""
    for user in (alice, bob):
        notify(
            db,
            user_id=user.id,
            event=NotificationEvent.BADGE_EARNED,
            target_type=NotificationTarget.BADGE,
            target_id=1,
        )

    db.delete(alice)
    db.commit()
    db.expire_all()

    assert _count(db) == 1
    assert len(_rows(db, bob)) == 1


def _notify_alice(db: Session, alice: User) -> None:
    notify(
        db,
        user_id=alice.id,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )


@pytest.mark.parametrize("write", ["flushed", "core_update", "clear_target_title"])
def test_notify_refuses_flushed_and_core_writes(
    db: Session, alice: User, bob: User, write: str
) -> None:
    """Flush edilmiş ya da `db.execute` ile yazılmış iş de commit edilmemiş sayılır (#105
    incelemesi, M-05): #17 `ensure_community_for_course`'tan, #34 `clear_target_title`'dan sonra
    commit etmeden `notify` derse hata alır; iş yarıda commit edilmez."""
    if write == "flushed":
        db.add(User(email="yarim@itu.edu.tr", full_name="Yarım", password_hash="x"))
        db.flush()
    elif write == "core_update":
        db.execute(update(User).where(User.id == bob.id).values(full_name="Değişti"))
    else:
        clear_target_title(db, target_type=NotificationTarget.LISTING, target_id=1)

    with pytest.raises(RuntimeError, match="commit"):
        _notify_alice(db, alice)

    db.rollback()
    db.expire_all()
    assert _count(db) == 0
    assert db.scalar(select(func.count()).where(User.email == "yarim@itu.edu.tr")) == 0
    assert db.get(User, bob.id).full_name == "Bora Yapan"  # type: ignore[union-attr]


@pytest.mark.parametrize("end", ["commit", "rollback"])
def test_notify_accepts_writes_after_commit_or_rollback(
    db: Session, alice: User, bob: User, end: str
) -> None:
    db.execute(update(User).where(User.id == bob.id).values(full_name="Değişti"))
    getattr(db, end)()

    _notify_alice(db, alice)

    assert len(_rows(db, alice)) == 1


def test_rolled_back_savepoint_does_not_hide_earlier_writes(
    db: Session, alice: User, bob: User
) -> None:
    """Savepoint'in geri alınması (ör. unique'e takılan ekleme) dıştaki işi geri almaz."""
    db.execute(update(User).where(User.id == bob.id).values(full_name="Değişti"))
    with pytest.raises(ZeroDivisionError), db.begin_nested():
        1 / 0  # noqa: B018

    with pytest.raises(RuntimeError, match="commit"):
        _notify_alice(db, alice)


def test_failed_notify_leaves_no_open_transaction(db: Session, alice: User) -> None:
    """Ekleme hatasında yalnızca bildirim geri alınır ve oturumda açık transaction kalmaz."""
    notify(
        db,
        user_id=alice.id + 10_000,
        event=NotificationEvent.BADGE_EARNED,
        target_type=NotificationTarget.BADGE,
        target_id=1,
    )

    assert not db.in_transaction()
