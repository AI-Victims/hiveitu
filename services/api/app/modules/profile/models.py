"""#31 profil ayarları (FR-48)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ProfileSettings(Base):
    """Kullanıcının profil tercihleri. Satır yoksa varsayılanlar geçerlidir."""

    __tablename__ = "profile_settings"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # Lokasyon rozetleri başka kullanıcılara gösterilmez (FR-48, ADR-0010 §5).
    hide_location_badges: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
