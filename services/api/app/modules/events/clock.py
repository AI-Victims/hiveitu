"""Events modülünün saati ("şu an" filtresi, yaklaşan etkinlik kontrolü).

Testler `monkeypatch.setattr(clock, "utcnow", ...)` ile saati dondurur; bu yüzden çağıranlar
`from .clock import utcnow` değil, `clock.utcnow()` kullanır. Saat istemciden değil sunucudan
gelir (FR-32). Dönen değer naive UTC'dir (MySQL `DATETIME` ile tutarlı).
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)
