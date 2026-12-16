"""Auth uçları için istek sınırı (#86, NFR-01, NFR-09).

Kayan pencere: her (kural, anahtar) çifti için penceredeki istek zamanları tutulur. Anahtar
normalize edilmiş e-posta adresi veya istemci IP'sidir.

**Sayaçlar bellekte.** Prod tek süreçtir (Railway'de 1 replica, `--workers` yok; ADR-0012).
Deploy ve yeniden başlatmada sıfırlanır; amaç kötüye kullanımı yavaşlatmaktır. Replica veya
worker sayısı artarsa her süreç kendi sayacını tutar ve sınırlar o kadar gevşer: o zaman
sayaçlar MySQL'e taşınmalıdır.

Sınırlayıcı uygulama nesnesine bağlıdır (`app.state`), her `create_app()` kendi sayaçlarıyla
başlar; testler bu sayede birbirini etkilemez. Kilit yalnızca bu bellek içi sözlüğü korur
(FastAPI senkron uçları thread havuzunda çalıştırır); DB eşzamanlılığıyla ilgisi yoktur.
"""

import logging
import math
import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import Request

from app.core.errors import AppError

from . import clock

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    window: timedelta


# Sayılar #86'nın plan yorumunda onaylandı. IP sınırları bilerek geniş: kampüste (eduroam,
# yurt) çok öğrenci aynı NAT IP'sinden çıkar. Kaba kuvveti e-posta başına sınır durdurur.
LOGIN_FAILURES_PER_EMAIL = Rule("login_email", 10, timedelta(minutes=15))
LOGIN_PER_IP = Rule("login_ip", 50, timedelta(minutes=5))
REGISTER_PER_EMAIL = Rule("register_email", 3, timedelta(hours=1))
REGISTER_PER_IP = Rule("register_ip", 20, timedelta(hours=1))
RESEND_PER_EMAIL = Rule("resend_email", 3, timedelta(hours=1))
RESEND_PER_IP = Rule("resend_ip", 20, timedelta(hours=1))
VERIFY_PER_IP = Rule("verify_ip", 30, timedelta(minutes=15))

MAX_KEYS = 10_000

Hit = tuple[Rule, str]


class RateLimitedError(AppError):
    status_code = 429
    default_code = "TOO_MANY_REQUESTS"
    default_message = "Çok fazla deneme yapıldı. Lütfen biraz sonra tekrar deneyin."

    def __init__(self, retry_after_seconds: int) -> None:
        minutes = max(1, math.ceil(retry_after_seconds / 60))
        super().__init__(
            message=f"Çok fazla deneme yapıldı. {minutes} dakika sonra tekrar deneyin.",
            details={"retry_after_seconds": retry_after_seconds},
            headers={"Retry-After": str(retry_after_seconds)},
        )


class RateLimiter:
    """Kayan pencere sayacı. Anahtar başına en fazla `limit` kayıt tutulur; toplam anahtar
    sayısı `max_keys` ile sınırlıdır."""

    def __init__(self, max_keys: int = MAX_KEYS) -> None:
        self._max_keys = max_keys
        self._hits: dict[tuple[str, str], tuple[Rule, deque[datetime]]] = {}
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._hits)

    def check(self, *hits: Hit) -> None:
        """Dolu bir anahtar varsa 429 fırlatır; saymaz."""
        with self._lock:
            self._check(hits, clock.utcnow())

    def record(self, *hits: Hit) -> None:
        with self._lock:
            self._record(hits, clock.utcnow())

    def hit(self, *hits: Hit) -> None:
        """Hepsi açıksa hepsini sayar; biri doluysa hiçbirini saymadan 429 fırlatır."""
        with self._lock:
            now = clock.utcnow()
            self._check(hits, now)
            self._record(hits, now)

    def reset(self, rule: Rule, key: str) -> None:
        with self._lock:
            self._hits.pop((rule.name, key), None)

    # --- iç ---
    def _window(self, rule: Rule, key: str, now: datetime) -> deque[datetime] | None:
        entry = self._hits.get((rule.name, key))
        if entry is None:
            return None
        times = entry[1]
        while times and now - times[0] >= rule.window:
            times.popleft()
        return times

    def _check(self, hits: tuple[Hit, ...], now: datetime) -> None:
        for rule, key in hits:
            times = self._window(rule, key, now)
            if times is not None and len(times) >= rule.limit:
                retry = math.ceil((times[0] + rule.window - now).total_seconds())
                # IP ve e-posta loglanmaz; yalnızca hangi kuralın dolduğu.
                logger.warning("İstek sınırı aşıldı: %s", rule.name)
                raise RateLimitedError(max(1, retry))

    def _record(self, hits: tuple[Hit, ...], now: datetime) -> None:
        for rule, key in hits:
            times = self._window(rule, key, now)
            if times is None:
                self._make_room(now)
                times = deque(maxlen=rule.limit)
                self._hits[(rule.name, key)] = (rule, times)
            times.append(now)

    def _make_room(self, now: datetime) -> None:
        if len(self._hits) < self._max_keys:
            return
        # Önce süresi dolmuş anahtarlar; yetmezse en eski eklenenler.
        for name_key, (rule, times) in list(self._hits.items()):
            if not times or now - times[-1] >= rule.window:
                del self._hits[name_key]
        while len(self._hits) >= self._max_keys:
            del self._hits[next(iter(self._hits))]


_create_lock = threading.Lock()


def get_rate_limiter(request: Request) -> RateLimiter:
    state = request.app.state
    limiter = getattr(state, "auth_rate_limiter", None)
    if limiter is None:
        with _create_lock:
            limiter = getattr(state, "auth_rate_limiter", None)
            if limiter is None:
                limiter = state.auth_rate_limiter = RateLimiter()
    return limiter


# IPv6 metni en fazla 45 karakter; daha uzun bir başlık anahtarı şişirmesin.
MAX_IP_LENGTH = 64


def client_ip(request: Request) -> str:
    """Railway proxy'si istemcinin IP'sini `X-Real-IP` ile iletir (ADR-0012). Başlık yoksa
    (yerel geliştirme, testler) bağlantının adresi kullanılır."""
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip:
        return real_ip[:MAX_IP_LENGTH]
    return request.client.host if request.client else "unknown"
