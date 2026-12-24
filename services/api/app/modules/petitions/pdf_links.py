"""Tarayıcıda açılan kısa ömürlü PDF bağlantısı (FR-16, #499).

Yeni sekme ve telefonun tarayıcısı `Authorization` başlığı gönderemez. Access token URL'de taşınmaz
(ADR-0003); bunun yerine yalnızca bir kullanıcının bir dilekçesinin PDF'ini açan, `typ` alanı farklı
bir JWT verilir: access token yerine geçmez, access token da burada geçmez.
Tek kullanımlık değildir: PDF görüntüleyicisi indirirken aynı adresi yeniden isteyebilir.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError

PDF_LINK_TTL = timedelta(minutes=5)
_ALGORITHM = "HS256"
_TYPE = "petition_pdf"


@dataclass(frozen=True)
class PdfLinkClaims:
    user_id: int
    petition_id: int


def create_pdf_token(*, user_id: int, petition_id: int, expires_at: datetime) -> str:
    payload = {"sub": str(user_id), "pid": petition_id, "typ": _TYPE, "exp": expires_at}
    return jwt.encode(payload, get_settings().jwt_secret, algorithm=_ALGORITHM)


def read_pdf_token(token: str, *, now: datetime) -> PdfLinkClaims:
    try:
        payload = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=[_ALGORITHM],
            # Süre aşağıda servisin saatine göre kontrol edilir.
            options={"verify_exp": False, "require": ["sub", "pid", "typ", "exp"]},
        )
        if payload["typ"] != _TYPE:
            raise ValueError("PDF bağlantısı değil")
        if now >= datetime.fromtimestamp(int(payload["exp"]), UTC):
            raise ValueError("süresi doldu")
        return PdfLinkClaims(user_id=int(payload["sub"]), petition_id=int(payload["pid"]))
    except (jwt.PyJWTError, TypeError, ValueError) as exc:
        raise UnauthorizedError(
            "PDF_LINK_INVALID",
            "PDF bağlantısı geçersiz ya da süresi dolmuş. Dilekçe sayfasından yeniden açın.",
        ) from exc
