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
    # Kullanıcının girişteki `session_version` değeri; askıya alınınca eşleşmez (FR-43).
    session_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UsedRefreshToken(Base):
    """Bir oturumun yerine yenisi verilmiş refresh token'ları (#66).

    Bu token'lardan biri, yerine yenisi verildikten (`replaced_at`) tolerans süresi sonra
    tekrar gelirse token çalınmış sayılır ve oturum kapatılır. Oturum silinince satırlar da
    silinir (CASCADE).
    """

    __tablename__ = "auth_used_refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("auth_sessions.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    replaced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EmailVerification(Base):
    __tablename__ = "auth_email_verifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuthHandoffCode(Base):
    """Mobil oturumu gömülü WebView'a aktaran tek kullanımlık kısa ömürlü kod (ADR-0003, #10).

    Kodun kendisi saklanmaz; yalnızca SHA-256 hash'i tutulur. Kaynak oturum veya kullanıcı
    silinince satırlar CASCADE ile silinir.
    """

    __tablename__ = "auth_handoff_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("auth_sessions.id", ondelete="CASCADE"), index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
