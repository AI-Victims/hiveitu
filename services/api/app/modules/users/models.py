"""Kullanıcılar ve rolleri (T-01, FR-04).

Zaman alanları UTC'dir ve naive `datetime` olarak tutulur (MySQL `DATETIME` saat dilimi
saklamaz). API'ye çıkarken UTC olarak işaretlenir.
"""

import logging
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

logger = logging.getLogger(__name__)


class Role(StrEnum):
    """FR-04'teki dört rol. Bir kullanıcının birden fazla rolü olabilir."""

    STUDENT = "student"
    COMMUNITY_MODERATOR = "community_moderator"
    CLUB_REPRESENTATIVE = "club_representative"
    ADMIN = "admin"


class UserStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(
        String(16), default=UserStatus.ACTIVE.value, server_default=UserStatus.ACTIVE.value
    )
    # Askıya alınınca artar; daha önce açılmış oturumlar geçersiz olur (FR-43).
    session_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Admin'in işaretlediği demo hesabı: konumsuz check-in yapabilir (FR-35, ADR-0010 §4).
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def role_set(self) -> frozenset[Role]:
        # Bilinmeyen bir rol (ör. o rolü ekleyen sürüm geri alındı) her isteği 500'e
        # çevirmesin: hiçbir yetki vermez ve loglanır.
        roles = set()
        for row in self.roles:
            try:
                roles.add(Role(row.role))
            except ValueError:
                logger.warning("Bilinmeyen rol yok sayıldı: user_id=%s role=%r", self.id, row.role)
        return frozenset(roles)

    @property
    def is_suspended(self) -> bool:
        return self.status == UserStatus.SUSPENDED


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(32), primary_key=True)

    user: Mapped[User] = relationship(back_populates="roles")
