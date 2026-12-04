"""Şifre hash'i, rastgele token'lar ve access token (JWT).

- Şifreler stdlib `hashlib.scrypt` + kullanıcıya özel salt ile saklanır (NFR-02). Yeni
  bağımlılık gerektirmez. Biçim: `scrypt$<n>$<r>$<p>$<salt>$<hash>` (base64url).
  Parametreler hash'in içinde durduğu için maliyet artırılsa da eski hash'ler doğrulanır.
- Şifre hash'lenmeden önce NFKC ile normalize edilir: Türkçe harfler cihazdan cihaza farklı
  Unicode biçimlerinde gelebilir.
- Refresh ve doğrulama token'ları rastgeledir; DB'de yalnızca SHA-256 hash'leri tutulur.
- Access token kısa ömürlü bir HS256 JWT'dir: `sub` (kullanıcı), `sid` (oturum), `exp`.
  Süre kontrolü auth saatine (`clock`) göre yapılır, böylece testler saati dondurabilir.
"""

import base64
import hashlib
import hmac
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError

ACCESS_TOKEN_TTL = timedelta(minutes=get_settings().jwt_access_ttl_minutes)


@dataclass(frozen=True)
class ScryptParams:
    n: int
    r: int
    p: int


# OWASP Password Storage Cheat Sheet: N=2^14 (16 MiB bellek), r=8 için p=5.
PASSWORD_HASH_PARAMS = ScryptParams(n=2**14, r=8, p=5)
_SCRYPT_DKLEN = 32
_JWT_ALGORITHM = "HS256"
_BEARER = {"WWW-Authenticate": "Bearer"}


# --- Şifreler -----------------------------------------------------------------
def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        unicodedata.normalize("NFKC", password).encode(),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=_SCRYPT_DKLEN,
        maxmem=64 * 1024 * 1024,
    )


def hash_password(password: str) -> str:
    params = PASSWORD_HASH_PARAMS
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, params.n, params.r, params.p)
    return f"scrypt${params.n}${params.r}${params.p}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, n, r, p, salt, digest = stored.split("$")
        if algorithm != "scrypt":
            return False
        expected = _unb64(digest)
        actual = _scrypt(password, _unb64(salt), int(n), int(r), int(p))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


# --- Rastgele token'lar ---------------------------------------------------------
def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- Access token (JWT) ---------------------------------------------------------
@dataclass(frozen=True)
class AccessClaims:
    user_id: int
    session_id: int
    expires_at: datetime


def _timestamp(moment: datetime) -> int:
    return int(moment.replace(tzinfo=UTC).timestamp())


def create_access_token(*, user_id: int, session_id: int, now: datetime) -> str:
    payload = {
        "sub": str(user_id),
        "sid": session_id,
        "typ": "access",
        "iat": _timestamp(now),
        "exp": _timestamp(now + ACCESS_TOKEN_TTL),
    }
    return jwt.encode(payload, get_settings().jwt_secret, algorithm=_JWT_ALGORITHM)


def decode_access_token(token: str, *, now: datetime) -> AccessClaims:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_JWT_ALGORITHM],
            # Süre aşağıda auth saatine göre kontrol edilir.
            options={"verify_exp": False, "verify_iat": False, "require": ["sub", "sid", "exp"]},
        )
        if payload.get("typ") != "access":
            raise ValueError("access token değil")
        claims = AccessClaims(
            user_id=int(payload["sub"]),
            session_id=int(payload["sid"]),
            expires_at=datetime.fromtimestamp(int(payload["exp"]), UTC).replace(tzinfo=None),
        )
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError(
            "INVALID_TOKEN", "Oturum bilgisi geçersiz. Lütfen yeniden giriş yapın.", headers=_BEARER
        ) from exc
    if now >= claims.expires_at:
        raise UnauthorizedError(
            "TOKEN_EXPIRED", "Erişim anahtarının süresi doldu. Oturumu yenileyin.", headers=_BEARER
        )
    return claims
