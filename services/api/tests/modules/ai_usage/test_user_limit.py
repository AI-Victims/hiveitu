"""Kullanıcı başına günlük AI token sınırı (#364; ADR-0013 §3.4; NFR-12).

Bir kullanıcının bir UTC günündeki slayt cevabı ve dilekçe taslağı kayıtlarının input + output
token toplamı `AI_USER_DAILY_TOKEN_LIMIT`'e ulaşınca 429 `AI_USER_LIMIT_REACHED`. Moderasyon ve
`fake` sağlayıcı sayılmaz; yöneticiler sınırsızdır. Ayar boşsa sınır yoktur.
"""

from datetime import datetime
from itertools import count

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult
from app.modules.ai_usage import service
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.ai_usage.public import (
    AIUserLimitReachedError,
    ensure_within_user_limit,
    record_usage,
    user_daily_usage,
)
from app.modules.users.models import User
from app.modules.users.public import Role, create_user

NOW = datetime(2026, 12, 15, 12, 0, 0)
LIMIT_MESSAGE = (
    "Bugünkü AI kullanım hakkınız doldu. Hakkınız her gün saat 03:00'te (Türkiye saati) yenilenir."
)
STUDENT = frozenset({Role.STUDENT})
_emails = count(1)


def _user(db: Session) -> int:
    user = create_user(
        db, email=f"aisinir{next(_emails)}@itu.edu.tr", full_name="Öğrenci", password_hash="x"
    )
    db.commit()
    return user.id


def _at(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(service, "_now", lambda: moment)


def _limit(monkeypatch: pytest.MonkeyPatch, value: int | None) -> None:
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", value)


def _spend(
    db: Session,
    user_id: int | None,
    tokens: tuple[int, int],
    *,
    module: str = "slides",
    provider: str = "anthropic",
) -> None:
    result = LLMResult(
        "", provider, "claude-haiku-5-5", input_tokens=tokens[0], output_tokens=tokens[1]
    )
    record_usage(db, result, module=module, operation="op", user_id=user_id)
    db.commit()


@pytest.fixture
def user_id(db: Session, monkeypatch: pytest.MonkeyPatch) -> int:
    _at(monkeypatch, NOW)
    return _user(db)


# --- record_usage ---------------------------------------------------------------------------------
def test_record_usage_writes_the_user(db: Session, user_id: int) -> None:
    _spend(db, user_id, (1, 2))

    assert db.scalars(select(AIUsageRecord.user_id)).all() == [user_id]


def test_record_of_a_deleted_user_stays_without_the_user(db: Session, user_id: int) -> None:
    """Kayıt silinmez: aylık bütçe toplamı kullanıcı silinince düşmemeli."""
    _spend(db, user_id, (1, 2))

    db.execute(delete(User).where(User.id == user_id))
    db.commit()

    db.expire_all()
    (row,) = db.scalars(select(AIUsageRecord))
    assert (row.user_id, row.input_tokens) == (None, 1)


# --- user_daily_usage -----------------------------------------------------------------------------
def test_daily_usage_sums_slides_and_petitions_of_one_user(db: Session, user_id: int) -> None:
    other = _user(db)
    _spend(db, user_id, (40, 10), module="slides")
    _spend(db, user_id, (20, 20), module="petitions")
    _spend(db, user_id, (500, 500), module="moderation")  # içerik sahibi; sayılmaz
    _spend(db, user_id, (500, 500), provider="fake")  # ücretsiz; sayılmaz
    _spend(db, other, (300, 300))  # başka kullanıcı
    _spend(db, None, (300, 300))  # kullanıcısız eski kayıt

    assert user_daily_usage(db, user_id, day=NOW.date()) == 90


def test_daily_usage_is_one_utc_day(db: Session, user_id: int, monkeypatch) -> None:
    for moment in (
        datetime(2026, 12, 14, 23, 59, 59),
        datetime(2026, 12, 15, 0, 0, 0),
        datetime(2026, 12, 15, 23, 59, 59),
        datetime(2026, 12, 16, 0, 0, 0),
    ):
        _at(monkeypatch, moment)
        _spend(db, user_id, (moment.day, 0))

    assert user_daily_usage(db, user_id, day=NOW.date()) == 30
    assert user_daily_usage(db, user_id, day=datetime(2026, 12, 13).date()) == 0


# --- ensure_within_user_limit ---------------------------------------------------------------------
@pytest.mark.parametrize(
    ("limit", "allowed"), [(None, True), (101, True), (100, False), (99, False)]
)
def test_limit_below_at_and_above(
    db: Session, user_id: int, monkeypatch: pytest.MonkeyPatch, limit: int | None, allowed: bool
) -> None:
    _limit(monkeypatch, limit)
    _spend(db, user_id, (60, 20), module="slides")
    _spend(db, user_id, (15, 5), module="petitions")

    if allowed:
        ensure_within_user_limit(db, user_id, STUDENT)
    else:
        with pytest.raises(AIUserLimitReachedError):
            ensure_within_user_limit(db, user_id, STUDENT)


def test_a_user_without_records_is_within_the_limit(db: Session, user_id: int, monkeypatch) -> None:
    _limit(monkeypatch, 1)

    ensure_within_user_limit(db, user_id, STUDENT)


def test_others_moderation_and_fake_records_do_not_use_the_limit(
    db: Session, user_id: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    _limit(monkeypatch, 100)
    _spend(db, _user(db), (100, 0))
    _spend(db, user_id, (100, 0), module="moderation")
    _spend(db, user_id, (100, 0), provider="fake")

    ensure_within_user_limit(db, user_id, STUDENT)


def test_only_admins_are_exempt(db: Session, user_id: int, monkeypatch) -> None:
    _limit(monkeypatch, 10)
    _spend(db, user_id, (10, 0))

    ensure_within_user_limit(db, user_id, frozenset({Role.STUDENT, Role.ADMIN}))
    ensure_within_user_limit(db, user_id, frozenset({Role.ADMIN}))
    for roles in (
        STUDENT,
        frozenset({Role.STUDENT, Role.COMMUNITY_MODERATOR}),
        frozenset({Role.CLUB_REPRESENTATIVE}),
        frozenset(),
    ):
        with pytest.raises(AIUserLimitReachedError):
            ensure_within_user_limit(db, user_id, roles)


def test_limit_starts_again_with_the_next_utc_day(
    db: Session, user_id: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    _limit(monkeypatch, 10)
    _at(monkeypatch, datetime(2026, 12, 15, 23, 59, 59))
    _spend(db, user_id, (10, 0))
    with pytest.raises(AIUserLimitReachedError):
        ensure_within_user_limit(db, user_id, STUDENT)

    _at(monkeypatch, datetime(2026, 12, 16, 0, 0, 0))
    ensure_within_user_limit(db, user_id, STUDENT)


@pytest.mark.parametrize(
    ("moment", "seconds"),
    [
        (datetime(2026, 12, 15, 0, 0, 0), 86400),
        (datetime(2026, 12, 15, 23, 0, 0), 3600),
        (datetime(2026, 12, 15, 23, 59, 59), 1),
        (datetime(2026, 12, 31, 23, 30, 0), 1800),  # ay ve yıl dönümü
    ],
)
def test_error_says_when_the_next_utc_day_starts(
    db: Session,
    user_id: int,
    monkeypatch: pytest.MonkeyPatch,
    moment: datetime,
    seconds: int,
) -> None:
    _limit(monkeypatch, 1)
    _at(monkeypatch, moment)
    _spend(db, user_id, (1, 0))

    with pytest.raises(AIUserLimitReachedError) as caught:
        ensure_within_user_limit(db, user_id, STUDENT)

    error = caught.value
    assert (error.status_code, error.code) == (429, "AI_USER_LIMIT_REACHED")
    assert error.details == {"retry_after_seconds": seconds}
    assert error.headers == {"Retry-After": str(seconds)}
    assert error.message == LIMIT_MESSAGE
