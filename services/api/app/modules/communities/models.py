"""Topluluk, üyelik, moderatör, duyuru, başlık ve yorum tabloları (T-03.1, FR-09–FR-12).

Topluluk ders satırına (`courses_courses.id`) bağlıdır; dersler dönem bazlı olduğu için her
dönemin dersi kendi topluluğunu alır (ADR-0011). Açılmayan bir dersin topluluğunun (FR-17)
ders satırı yoktur: `course_id` boştur, kod ve ad toplulukta tutulur.
"""

from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    and_,
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql.elements import ColumnElement

from app.db.base import Base
from app.modules.users.public import User

CODE_MAX = 16
NAME_MAX = 200
TITLE_MAX = 200
BODY_MAX = 5000


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Community(Base):
    __tablename__ = "communities_communities"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Unique: aynı dersin topluluğu eşzamanlı ilk erişimde bile bir kez oluşur. MySQL'de
    # birden çok NULL unique'i bozmaz (ders satırı olmayan topluluklar).
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses_courses.id"), unique=True, nullable=True
    )
    code: Mapped[str] = mapped_column(String(CODE_MAX))
    name: Mapped[str] = mapped_column(String(NAME_MAX))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CommunityMember(Base):
    __tablename__ = "communities_members"
    __table_args__ = (UniqueConstraint("community_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    community_id: Mapped[int] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class CommunityModerator(Base):
    """Topluluk bazında moderatör ataması. Yetki için kullanıcının rolü de gerekir."""

    __tablename__ = "communities_moderators"
    __table_args__ = (UniqueConstraint("community_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    community_id: Mapped[int] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Announcement(Base):
    __tablename__ = "communities_announcements"
    # Liste topluluğa göre süzülür ve (created_at, id) ile sıralanır; InnoDB `id`'yi index'e
    # kendisi ekler. Bu index community_id FK'sinin index'i olarak da kullanılır.
    __table_args__ = (Index(None, "community_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    community_id: Mapped[int] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Moderatör sabitlediyse dolu (#424).
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    author: Mapped[User] = relationship(lazy="joined")

    @hybrid_property
    def pin_rank(self) -> int:
        """Liste sırası: sabitlenenler (1) önce."""
        return int(self.pinned_at is not None)

    @pin_rank.inplace.expression
    @classmethod
    def _pin_rank_expression(cls) -> ColumnElement[int]:
        return cls.pinned_at.is_not(None).cast(Integer)


class CommunityThread(Base):
    """Topluluk başlığı (FR-11). Yalnızca üyeler, topluluğun moderatörleri ve adminler görür."""

    __tablename__ = "communities_threads"
    # Liste topluluğa göre süzülür ve son etkinliğe göre sıralanır (id'yi InnoDB ekler).
    __table_args__ = (Index(None, "community_id", "last_activity_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    community_id: Mapped[int] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="CASCADE")
    )
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Başlıkta her değişiklikte (ör. kaldırma) güncellenir (ADR-0009).
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Açılış ya da son yorum zamanı: liste bununla sıralanır.
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Moderatör kaldırdıysa dolu (FR-42); içerik yanıtta gizlenir.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Moderatör sabitlediyse dolu (#424); kaldırılınca boşalır.
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    author: Mapped[User] = relationship(lazy="joined")

    # `removed_at` koşulu: deploy sırasında eski sürüm, sabitlemeyi düşürmeden kaldırabilir.
    @hybrid_property
    def pin_rank(self) -> int:
        """Liste sırası: sabitlenenler (1) önce."""
        return int(self.pinned_at is not None and self.removed_at is None)

    @pin_rank.inplace.expression
    @classmethod
    def _pin_rank_expression(cls) -> ColumnElement[int]:
        return and_(cls.pinned_at.is_not(None), cls.removed_at.is_(None)).cast(Integer)


class ThreadComment(Base):
    """Başlık yorumu (FR-12). `?since=` polling'i `(updated_at, id)` ile çalışır (ADR-0009)."""

    __tablename__ = "communities_comments"
    # ADR-0009 Consequences: her polling tablosunda `(parent_id, updated_at, id)` index'i.
    # Son sayfa ve eski sayfalar başlık içinde `id`'ye göre sıralanır: `thread_id` index'ine
    # InnoDB `id`'yi kendisi ekler, böylece sıralama bellekte yapılmaz.
    __table_args__ = (
        Index(None, "thread_id", "updated_at", "id"),
        Index(None, "thread_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    thread_id: Mapped[int] = mapped_column(ForeignKey("communities_threads.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    author: Mapped[User] = relationship(lazy="joined")
