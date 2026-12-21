"""AI kullanım kaydı, aylık toplam (#124, NFR-12) ve kullanıcı başına günlük sınır (#364).

`record_usage` satırı bir savepoint içinde ekler ve **commit etmez**: kendi commit'i çağıranın
yarım işini de commit ederdi. Çağıran, LLM çağrısından hemen sonra commit eder; böylece sonraki
bir hata (ör. cevap saklanırken doküman kaldırıldı) kaydı geri almaz. Ekleme hatası loglanır ve
fırlatılmaz: kayıt yazılamadı diye kullanıcının isteği bozulmaz.

Kullanıcı sınırı (#364, ADR-0013 §3.4): slayt cevabı ve dilekçe taslağı tek bir günlük havuzu
paylaşır. Kontrol AI çağrısından önce yapılır ve kilit tutmaz: aynı kullanıcının eşzamanlı iki
isteği sınırı en fazla bir cevap kadar aşabilir (bilerek kabul edildi; AI çağrısı sırasında
veritabanı bağlantısı tutulmaz, ADR-0014 §3).
"""

import logging
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.llm import LLMResult
from app.modules.users.public import Role

from .models import AIUsageRecord

logger = logging.getLogger(__name__)

_FAKE_PROVIDER = "fake"
# Kullanıcının günlük sınırına sayılan modüller (#364). Moderasyon sayılmaz: kullanıcı istemiyor.
USER_LIMITED_MODULES = ("slides", "petitions")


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
    user_id: int | None = None,
) -> None:
    """Bir LLM çağrısının kullanımını ekler; commit etmez (modül açıklamasına bakın).

    `user_id`: kimin için (soruyu soran, taslağı isteyen ya da içeriğin sahibi; #364).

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
                    user_id=user_id,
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


# --- Kullanıcı başına günlük sınır (#364, ADR-0013 §3.4) ------------------------------------------
class AIUserLimitReachedError(AppError):
    """429: kullanıcının bugünkü (UTC) AI hakkı doldu. `Retry-After`: sonraki UTC gününe kalan
    saniye."""

    status_code = 429
    default_code = "AI_USER_LIMIT_REACHED"
    # Sınır UTC gece yarısı yenilenir; Türkiye yıl boyu UTC+3 olduğu için bu saat 03:00'tür.
    default_message = (
        "Bugünkü AI kullanım hakkınız doldu. Hakkınız her gün saat 03:00'te (Türkiye saati) "
        "yenilenir."
    )

    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__(
            details={"retry_after_seconds": retry_after_seconds},
            headers={"Retry-After": str(retry_after_seconds)},
        )


def user_daily_usage(db: Session, user_id: int, *, day: date) -> int:
    """Kullanıcının o UTC günündeki slayt cevabı ve dilekçe taslağı token'ları (input + output).

    Moderasyon ve sahte sağlayıcının kayıtları sayılmaz.
    """
    start = datetime(day.year, day.month, day.day)
    used = db.scalar(
        select(func.sum(AIUsageRecord.input_tokens + AIUsageRecord.output_tokens)).where(
            AIUsageRecord.user_id == user_id,
            AIUsageRecord.created_at >= start,
            AIUsageRecord.created_at < start + timedelta(days=1),
            AIUsageRecord.module.in_(USER_LIMITED_MODULES),
            AIUsageRecord.provider != _FAKE_PROVIDER,
        )
    )
    return int(used or 0)


def user_daily_limit(db: Session) -> int | None:  # noqa: ARG001
    """Geçerli günlük sınır; `None`: sınır yok.

    Bugün yalnızca `AI_USER_DAILY_TOKEN_LIMIT`. Admin panelinden ayar gelince (freeze sonrası)
    `petitions_settings` gibi bir satır okunur; satır yoksa ortam değeri geçerli kalır. `db` bunun
    için şimdiden alınıyor.
    """
    # 0'ı Settings zaten `None` yapar; burada yine de "sınır yok" sayılır (savunma).
    return get_settings().ai_user_daily_token_limit or None


@dataclass(frozen=True)
class DailyQuota:
    """Kullanıcının bugünkü (UTC) hakkı (#403). `limit`/`remaining` `None`: sınır yok."""

    limit: int | None
    used: int
    remaining: int | None
    resets_at: datetime  # bir sonraki UTC gece yarısı, `tzinfo=UTC`


def user_daily_quota(db: Session, user_id: int, roles: Collection[Role]) -> DailyQuota:
    """Bugünkü kullanım, sınır ve kalan hak; sınır kontrolü de bunu kullanır (iki yer aynı sayıyı
    verir). Sınır tanımsızsa ya da kullanıcı yöneticiyse `limit` ve `remaining` `None`'dır.
    """
    now = _now()
    limit = None if Role.ADMIN in roles else user_daily_limit(db)
    used = user_daily_usage(db, user_id, day=now.date())
    next_day = datetime(now.year, now.month, now.day) + timedelta(days=1)
    return DailyQuota(
        limit=limit,
        used=used,
        remaining=None if limit is None else max(limit - used, 0),
        resets_at=next_day.replace(tzinfo=UTC),
    )


def ensure_within_user_limit(db: Session, user_id: int, roles: Collection[Role]) -> None:
    """Kullanıcının bugünkü hakkı dolduysa `AIUserLimitReachedError` (429). Yöneticiler sınırsız.

    AI çağrısından önce, istek hataları (404/403/422) ve aylık bütçeden sonra çağrılır. Okuma
    transaction'ını çağıran bitirir. Tam sınırda dolu sayılır (`budget_exhausted` gibi).
    """
    if Role.ADMIN in roles or user_daily_limit(db) is None:
        return  # sorgusuz kısa yol; `user_daily_quota` da burada `remaining=None` verir
    quota = user_daily_quota(db, user_id, roles)
    if quota.remaining is None or quota.remaining > 0:
        return
    now = _now().replace(tzinfo=UTC)
    raise AIUserLimitReachedError(int((quota.resets_at - now).total_seconds()))
