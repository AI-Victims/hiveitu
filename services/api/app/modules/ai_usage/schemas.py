"""`ai_usage` uç şemaları (#403)."""

from datetime import datetime

from pydantic import BaseModel, Field


class DailyQuotaOut(BaseModel):
    """Kullanıcının bugünkü (UTC) AI hakkı: slayt cevabı ve dilekçe taslağı ortak havuz."""

    limit: int | None = Field(
        description="Günlük token sınırı; `null`: sınır yok (ayar boş ya da kullanıcı yönetici)."
    )
    used: int = Field(ge=0, description="Bugün kullanılan token (input + output).")
    remaining: int | None = Field(
        ge=0, description="Kalan token; sınır doluysa 0, sınır yoksa `null`."
    )
    resets_at: datetime = Field(
        description="Hakkın yenileneceği an: bir sonraki UTC gece yarısı (Türkiye saatiyle 03:00)."
    )
