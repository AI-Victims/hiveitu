"""Auth modülünün saati.

Tüm süre hesapları (oturum, access token, doğrulama linki) buradan okunur; testler
`monkeypatch.setattr(clock, "utcnow", ...)` ile saati dondurur. Bu yüzden çağıranlar
`from .clock import utcnow` değil, `clock.utcnow()` kullanır.

Dönen değer naive UTC'dir (MySQL `DATETIME` ile tutarlı).
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
