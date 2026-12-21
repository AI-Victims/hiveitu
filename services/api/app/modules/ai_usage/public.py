"""`ai_usage` modülünün diğer modüllere açık arayüzü (#124, NFR-12).

- LLM'i çağıran her modül (`slides`; ileride `moderation`, `petitions`) çağrıdan sonra
  `record_usage(db, result, module=..., operation=...)` çağırır ve hemen commit eder.
- `monthly_usage(db, year=..., month=...)`: UTC takvim ayının toplamları (bütçe kontrolü,
  ADR-0013 §3).
- `budget_exhausted(db)`: bu ayın bütçesi doldu mu? Ücretli AI çağrısı yapan her modül çağrıdan
  önce sorar; doluysa çağırmaz (#216, karar A): moderasyon `unchecked` olur, dilekçe taslağı ve
  saklı cevabı olmayan slayt sorusu 503 alır.
- `ensure_within_user_limit(db, user_id, roles)`: kullanıcının bugünkü (UTC) hakkı doldu mu? Slayt
  cevabı ve dilekçe taslağı AI'ı çağırmadan önce, bütçe kontrolünden sonra sorar; doluysa
  `AIUserLimitReachedError` (429 `AI_USER_LIMIT_REACHED`). Yöneticiler sınırsız (#364).
- `user_daily_quota(db, user_id, roles)`: bugünkü sınır, kullanım, kalan hak ve yenilenme anı
  (`DailyQuota`); `GET /api/v1/ai-usage/me` ve sınır kontrolü aynı hesabı kullanır (#403).
- `record_usage(..., user_id=...)`: kimin için; moderasyon içeriğin sahibini yazar ama sınıra
  sayılmaz.
"""

from .service import (
    AIUserLimitReachedError,
    DailyQuota,
    UsageTotal,
    budget_exhausted,
    ensure_within_user_limit,
    monthly_usage,
    record_usage,
    user_daily_quota,
    user_daily_usage,
)

__all__ = [
    "AIUserLimitReachedError",
    "DailyQuota",
    "UsageTotal",
    "budget_exhausted",
    "ensure_within_user_limit",
    "monthly_usage",
    "record_usage",
    "user_daily_quota",
    "user_daily_usage",
]
