"""AI kullanım kaydı ve aylık toplam (#124, NFR-12).

`record_usage` satırı bir savepoint içinde ekler ve **commit etmez**: kendi commit'i çağıranın
yarım işini de commit ederdi. Çağıran, LLM çağrısından hemen sonra commit eder; böylece sonraki
bir hata (ör. cevap saklanırken doküman kaldırıldı) kaydı geri almaz. Ekleme hatası loglanır ve
fırlatılmaz: kayıt yazılamadı diye kullanıcının isteği bozulmaz.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult

from .models import AIUsageRecord

logger = logging.getLogger(__name__)

_FAKE_PROVIDER = "fake"


def _now() -> datetime:
    """Naive UTC, saniye hassasiyeti (MySQL DATETIME kesri yuvarlar). Testler bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


@dataclass(frozen=True)
class UsageTotal:
    """Bir ayda bir modülün bir sağlayıcı ve modelle yaptığı çağrıların toplamı."""

    module: str
    provider: str
    model: str
    calls: int
    input_tokens: int
    output_tokens: int


def record_usage(
    db: Session,
    result: LLMResult,
    *,
    module: str,
    operation: str,
    subject_type: str | None = None,
    subject_id: int | None = None,
) -> None:
    """Bir LLM çağrısının kullanımını ekler; commit etmez (modül açıklamasına bakın).

    Çağıranın bekleyen işi önce flush edilir: onun hatası çağırana fırlar, burada yutulmaz.
    """
    db.flush()
    try:
        with db.begin_nested():
            db.add(
                AIUsageRecord(
                    created_at=_now(),
                    module=module,
                    operation=operation,
                    provider=result.provider,
                    model=result.model,
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    subject_type=subject_type,
                    subject_id=subject_id,
                )
            )
    except Exception as exc:
        # Yalnızca bağlam ve hata türü: istisna mesajı değerleri içerebilir.
        logger.error(
            "AI kullanım kaydı yazılamadı: module=%s provider=%s model=%s input_tokens=%d "
            "output_tokens=%d error=%s",
            module,
            result.provider,
            result.model,
            result.input_tokens,
            result.output_tokens,
            type(exc).__name__,
        )


def monthly_usage(db: Session, *, year: int, month: int) -> list[UsageTotal]:
    """UTC takvim ayındaki çağrılar; modül, sağlayıcı ve modele göre sıralı toplamlar.

    Geçersiz ay (`month` 1–12 dışında): `ValueError`.
    """
    start = datetime(year, month, 1)
    end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    key = (AIUsageRecord.module, AIUsageRecord.provider, AIUsageRecord.model)
    rows = db.execute(
        select(
            *key,
            func.count(),
            func.sum(AIUsageRecord.input_tokens),
            func.sum(AIUsageRecord.output_tokens),
        )
        .where(AIUsageRecord.created_at >= start, AIUsageRecord.created_at < end)
        .group_by(*key)
        .order_by(*key)
    ).all()
    return [
        UsageTotal(
            module=module,
            provider=provider,
            model=model,
            calls=calls,
            input_tokens=int(input_tokens),
            output_tokens=int(output_tokens),
        )
        for module, provider, model, calls, input_tokens, output_tokens in rows
    ]


def budget_exhausted(db: Session) -> bool:
    """Bu UTC ayında bütün modüllerin token toplamı `AI_MONTHLY_TOKEN_BUDGET`'a ulaştı mı?

    Sahte sağlayıcının kayıtları sayılmaz: ücretsizdir. Ayar boşsa sınır yoktur.
    """
    budget = get_settings().ai_monthly_token_budget
    if budget is None:
        return False
    now = _now()
    used = sum(
        total.input_tokens + total.output_tokens
        for total in monthly_usage(db, year=now.year, month=now.month)
        if total.provider != _FAKE_PROVIDER
    )
    return used >= budget
