"""`ai_usage` modülünün diğer modüllere açık arayüzü (#124, NFR-12).

- LLM'i çağıran her modül (`slides`; ileride `moderation`, `petitions`) çağrıdan sonra
  `record_usage(db, result, module=..., operation=...)` çağırır ve hemen commit eder.
- `monthly_usage(db, year=..., month=...)`: UTC takvim ayının toplamları (bütçe kontrolü,
  ADR-0013 §3).
- `budget_exhausted(db)`: bu ayın bütçesi doldu mu? Ücretli AI çağrısı yapan her modül çağrıdan
  önce sorar; doluysa çağırmaz (#216, karar A): moderasyon `unchecked` olur, dilekçe taslağı ve
  saklı cevabı olmayan slayt sorusu 503 alır.
"""

from .service import UsageTotal, budget_exhausted, monthly_usage, record_usage

__all__ = ["UsageTotal", "budget_exhausted", "monthly_usage", "record_usage"]
