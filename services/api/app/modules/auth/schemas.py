from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.users.public import UserOut

from .models import ClientType

EmailIn = Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)]


class RegisterIn(BaseModel):
    email: Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$"),
    ] = Field(examples=["ayse.yilmaz@itu.edu.tr"])
    password: str = Field(min_length=8, max_length=128)
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]


class RegisterOut(BaseModel):
    user: UserOut
    # False ise hesap açıldı ama e-posta gönderilemedi; link sonra yeniden istenebilir (NFR-09).
    verification_email_sent: bool


class VerifyEmailIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)
    # Linki açan kişinin hesabın şifresini bildiğini kanıtlar: başkasının şifresiyle önceden
    # açılmış bir hesap, adresin gerçek sahibi tarafından yanlışlıkla doğrulanamaz.
    password: str = Field(min_length=1, max_length=128)


class VerifyEmailOut(BaseModel):
    user: UserOut


class ResendVerificationIn(BaseModel):
    email: EmailIn


class MessageOut(BaseModel):
    message: str


class LoginIn(BaseModel):
    email: EmailIn
    password: str = Field(min_length=1, max_length=128)
    client: ClientType = Field(description="Oturum süresi: web 1 gün, mobil 30 gün (NFR-02).")


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=200)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth2 token türü, sır değil
    expires_in: int = Field(description="Access token'ın geçerlilik süresi (saniye).")
    session_expires_at: datetime = Field(
        description="Oturumun kesin bitiş zamanı (UTC); sonrasında yeniden giriş gerekir."
    )


class HandoffOut(BaseModel):
    handoff_code: str
    expires_in: int = Field(description="Handoff kodunun geçerlilik süresi (saniye).")
    expires_at: datetime = Field(
        description="Handoff kodunun kesin bitiş zamanı (UTC); tek kullanımlıktır."
    )


class HandoffExchangeIn(BaseModel):
    code: str = Field(min_length=1, max_length=200)
