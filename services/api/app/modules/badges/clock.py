"""Badges modülünün saati (check-in zamanı ve günü).

Testler `monkeypatch.setattr(clock, "utcnow", ...)` ile saati dondurur; bu yüzden çağıranlar
`from .clock import utcnow` değil, `clock.utcnow()` kullanır. Dönen değer naive UTC'dir (MySQL
`DATETIME` ile tutarlı), saniyeye kesilmiştir.
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)
