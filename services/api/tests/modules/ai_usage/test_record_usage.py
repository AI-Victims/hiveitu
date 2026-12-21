"""AI kullanım kaydı (#124, NFR-12).

`record_usage` satırı ekler ama commit etmez; çağıran commit eder. Ekleme hatası fırlatılmaz.
`monthly_usage` UTC takvim ayındaki çağrıları modül, sağlayıcı ve modele göre toplar.
"""

import logging
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult
from app.modules.ai_usage import service
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.ai_usage.public import (
    UsageTotal,
    budget_exhausted,
    monthly_usage,
    record_usage,
)

SECRET = "kullanıcının gizli sorusu ve cevabı"
RESULT = LLMResult(
    text=SECRET, provider="anthropic", model="claude-haiku-5-5", input_tokens=120, output_tokens=45
)


def _rows(db: Session) -> list[AIUsageRecord]:
    db.expire_all()
    return list(db.scalars(select(AIUsageRecord).order_by(AIUsageRecord.id)))


def _at(monkeypatch: pytest.MonkeyPatch, moment: datetime) -> None:
    monkeypatch.setattr(service, "_now", lambda: moment)


def test_record_usage_writes_one_row(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _at(monkeypatch, datetime(2026, 12, 13, 18, 30, 5))

    record_usage(
        db, RESULT, module="slides", operation="answer", subject_type="document", subject_id=42
    )
    db.commit()

    (row,) = _rows(db)
    assert row.module == "slides"
    assert row.operation == "answer"
    assert row.provider == "anthropic"
    assert row.model == "claude-haiku-5-5"
    assert row.input_tokens == 120
    assert row.output_tokens == 45
    assert row.subject_type == "document"
    assert row.subject_id == 42
    assert row.created_at.replace(tzinfo=None) == datetime(2026, 12, 13, 18, 30, 5)


def test_subject_is_optional(db: Session) -> None:
    record_usage(db, RESULT, module="moderation", operation="check")
    db.commit()

    (row,) = _rows(db)
    assert row.subject_type is None
    assert row.subject_id is None
    assert row.user_id is None


def test_no_prompt_or_answer_is_stored() -> None:
    """Kullanıcı #364'ten beri saklanır (kullanıcı başına günlük sınır); metinler hâlâ saklanmaz."""
    columns = {column.name for column in AIUsageRecord.__table__.columns}

    assert columns == {
        "id",
        "created_at",
        "module",
        "operation",
        "provider",
        "model",
        "input_tokens",
        "output_tokens",
        "subject_type",
        "subject_id",
        "user_id",
    }


def test_record_usage_does_not_commit(db: Session) -> None:
    record_usage(db, RESULT, module="slides", operation="answer")

    db.rollback()

    assert _rows(db) == []


def test_failed_insert_is_logged_not_raised(db: Session, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.ERROR, logger="app.modules.ai_usage")

    record_usage(db, RESULT, module="slides", operation="x" * 200)  # sütundan uzun: DB hatası

    assert _rows(db) == []
    (record,) = [r for r in caplog.records if "AI kullanım kaydı yazılamadı" in r.getMessage()]
    assert "module=slides" in record.getMessage()
    assert SECRET not in caplog.text
    # Oturum bozulmaz: sonraki kayıt yazılır.
    record_usage(db, RESULT, module="slides", operation="answer")
    db.commit()
    assert [row.operation for row in _rows(db)] == ["answer"]


def test_callers_pending_error_is_raised_not_logged_as_usage_failure(
    db: Session, caplog: pytest.LogCaptureFixture
) -> None:
    # Çağıranın flush edilmemiş hatalı işi kendi hatasıdır: yutulmaz, kayıt hatası diye loglanmaz.
    caplog.set_level(logging.ERROR, logger="app.modules.ai_usage")
    db.add(
        AIUsageRecord(
            created_at=datetime(2026, 12, 13),
            module="caller",
            operation="x" * 200,  # sütundan uzun: DB hatası
            provider="p",
            model="m",
            input_tokens=0,
            output_tokens=0,
        )
    )

    with pytest.raises(DBAPIError):
        record_usage(db, RESULT, module="slides", operation="answer")

    assert "AI kullanım kaydı yazılamadı" not in caplog.text
    db.rollback()


# --- monthly_usage --------------------------------------------------------------------------------
def _record(db: Session, monkeypatch, moment: datetime, result: LLMResult, module: str) -> None:
    _at(monkeypatch, moment)
    record_usage(db, result, module=module, operation="op")
    db.commit()


def _result(provider: str, model: str, input_tokens: int, output_tokens: int) -> LLMResult:
    return LLMResult(
        text="",
        provider=provider,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


def test_monthly_usage_sums_one_utc_month_by_module_provider_and_model(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    haiku = ("anthropic", "claude-haiku-5-5")
    _record(
        db, monkeypatch, datetime(2026, 11, 30, 23, 59, 59), _result(*haiku, 1000, 1000), "slides"
    )
    _record(db, monkeypatch, datetime(2026, 12, 1, 0, 0, 0), _result(*haiku, 100, 10), "slides")
    _record(db, monkeypatch, datetime(2026, 12, 15, 9, 0, 0), _result(*haiku, 200, 20), "slides")
    _record(
        db,
        monkeypatch,
        datetime(2026, 12, 20, 9, 0, 0),
        _result("gemini", "gemini-x", 5, 1),
        "slides",
    )
    _record(
        db, monkeypatch, datetime(2026, 12, 31, 23, 59, 59), _result(*haiku, 7, 3), "moderation"
    )
    _record(db, monkeypatch, datetime(2027, 1, 1, 0, 0, 0), _result(*haiku, 1000, 1000), "slides")

    totals = monthly_usage(db, year=2026, month=12)

    assert totals == [
        UsageTotal(
            module="moderation",
            provider="anthropic",
            model="claude-haiku-5-5",
            calls=1,
            input_tokens=7,
            output_tokens=3,
        ),
        UsageTotal(
            module="slides",
            provider="anthropic",
            model="claude-haiku-5-5",
            calls=2,
            input_tokens=300,
            output_tokens=30,
        ),
        UsageTotal(
            module="slides",
            provider="gemini",
            model="gemini-x",
            calls=1,
            input_tokens=5,
            output_tokens=1,
        ),
    ]


def test_last_half_second_of_a_month_stays_in_that_month(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    # MySQL DATETIME saniyeye yuvarlar; kesir silinmezse 23:59:59.6 sonraki aya geçerdi.
    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 31, 23, 59, 59, 600000, tzinfo=tz)

    monkeypatch.setattr(service, "datetime", _Clock)
    record_usage(db, RESULT, module="slides", operation="answer")
    db.commit()

    assert [t.calls for t in monthly_usage(db, year=2026, month=12)] == [1]
    assert monthly_usage(db, year=2027, month=1) == []


def test_monthly_usage_of_a_month_without_calls_is_empty(db: Session) -> None:
    assert monthly_usage(db, year=2026, month=2) == []


@pytest.mark.parametrize("month", [0, 13])
def test_monthly_usage_rejects_an_invalid_month(db: Session, month: int) -> None:
    with pytest.raises(ValueError):
        monthly_usage(db, year=2026, month=month)


# --- budget_exhausted (NFR-12, ADR-0013 §3) -------------------------------------------------------
NOW = datetime(2026, 12, 15, 12, 0, 0)


@pytest.mark.parametrize(
    ("budget", "exhausted"), [(None, False), (101, False), (100, True), (99, True)]
)
def test_budget_counts_the_tokens_of_every_module(
    db: Session, monkeypatch: pytest.MonkeyPatch, budget: int | None, exhausted: bool
) -> None:
    monkeypatch.setattr(get_settings(), "ai_monthly_token_budget", budget)
    _record(db, monkeypatch, NOW, _result("anthropic", "claude-haiku-5-5", 40, 10), "slides")
    _record(db, monkeypatch, NOW, _result("gemini", "gemini-x", 20, 30), "moderation")

    assert budget_exhausted(db) is exhausted


def test_fake_provider_does_not_use_the_budget(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_monthly_token_budget", 100)
    _record(db, monkeypatch, NOW, _result("fake", "fake-1", 500, 500), "moderation")
    assert budget_exhausted(db) is False

    _record(db, monkeypatch, NOW, _result("anthropic", "claude-haiku-5-5", 100, 0), "slides")
    assert budget_exhausted(db) is True


def test_budget_starts_again_with_the_next_utc_month(
    db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_monthly_token_budget", 100)
    last_second = datetime(2026, 12, 31, 23, 59, 59)
    _record(db, monkeypatch, last_second, _result("anthropic", "m", 100, 0), "slides")
    assert budget_exhausted(db) is True

    _at(monkeypatch, datetime(2027, 1, 1, 0, 0, 0))
    assert budget_exhausted(db) is False
