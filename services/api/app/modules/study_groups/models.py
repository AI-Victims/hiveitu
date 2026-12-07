"""Çalışma grubu, üye, davet, katılma isteği ve mesaj tabloları (T-05.1, FR-18–FR-21).

Zaman damgalarını servis yazar (`service._now`, testler saati değiştirir). Grup bir topluluğa
bağlıdır (`communities_communities.id`); ders satırı olmayan topluluklar
(FR-17) da dahil. Davet ve katılma istekleri yalnızca bekleyenler için tutulur: kabul, ret ya
da onay satırı siler. Sahibin çıkardığı üye ayrıca kaydedilir. Grubun başlığı (FR-21)
mesajlardan oluşur; `since` polling'i `(updated_at, id)` ile çalışır (ADR-0009).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.public import User

NAME_MAX = 100
DESCRIPTION_MAX = 1000
BODY_MAX = 5000
VISIBILITY_MAX = 16


class Visibility(StrEnum):
    PUBLIC = "public"
    PRIVATE = "private"


class StudyGroup(Base):
    __tablename__ = "study_groups_groups"
    # Topluluğun grup listesi topluluğa göre süzülür, en yeni üstte (`id`'yi InnoDB ekler).
    __table_args__ = (Index(None, "community_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    community_id: Mapped[int] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(NAME_MAX))
    description: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(VISIBILITY_MAX))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User] = relationship(lazy="joined")


class GroupMember(Base):
    __tablename__ = "study_groups_members"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("study_groups_groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")


class GroupInvitation(Base):
    """Bekleyen davet (FR-20). Kabul ya da ret satırı siler."""

    __tablename__ = "study_groups_invitations"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("study_groups_groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    invited_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    invited_by: Mapped[User] = relationship(lazy="joined", foreign_keys=[invited_by_id])


class JoinRequest(Base):
    """Özel gruba bekleyen katılma isteği (FR-19). Onay ya da ret satırı siler."""

    __tablename__ = "study_groups_join_requests"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("study_groups_groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(lazy="joined")


class GroupRemoval(Base):
    """Sahibin çıkardığı üye (FR-20, A4): açık gruba kendisi geri katılamaz. Sahip onu yeniden
    üye yaparsa (davet ya da istek kabulü) satır silinir."""

    __tablename__ = "study_groups_removals"
    __table_args__ = (UniqueConstraint("group_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("study_groups_groups.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    removed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class GroupMessage(Base):
    """Grubun başlığındaki mesaj (FR-21). `?since=` polling'i `(updated_at, id)` ile (ADR-0009)."""

    __tablename__ = "study_groups_messages"
    # ADR-0009: polling tablosunda `(parent_id, updated_at, id)` index'i. Son sayfa ve eski
    # sayfalar grup içinde `id`'ye göre sıralanır: `group_id` index'ine InnoDB `id`'yi ekler.
    __table_args__ = (
        Index(None, "group_id", "updated_at", "id"),
        Index(None, "group_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("study_groups_groups.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Her değişiklikte (ör. kaldırma) güncellenir; polling bununla çalışır.
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Moderatör kaldırdıysa dolu (FR-42, #34); içerik yanıtta gizlenir.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    author: Mapped[User] = relationship(lazy="joined")
