"""Oturumlar ve e-posta doğrulama linkleri.

Token'ların kendisi saklanmaz; yalnızca SHA-256 hash'leri tutulur. Zamanlar naive UTC.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ClientType(StrEnum):
    WEB = "web"
    MOBILE = "mobile"


class AuthSession(Base):
    """Bir giriş = bir oturum. Süresi girişte sabitlenir, yenileme ile uzamaz (NFR-02)."""

    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    client: Mapped[str] = mapped_column(String(16))
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    # Son yenilemeden önceki token'ın hash'i ve yenileme zamanı. Bu token tolerans süresinden
    # sonra tekrar gelirse token çalınmış sayılır ve oturum kapatılır (#66).
    previous_refresh_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Kullanıcının girişteki `session_version` değeri; askıya alınınca eşleşmez (FR-43).
    session_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmailVerification(Base):
    __tablename__ = "auth_email_verifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
