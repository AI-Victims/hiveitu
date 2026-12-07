"""Topluluk, üyelik, moderatör ve duyuru tabloları (T-03.1, FR-09, FR-10).

Topluluk ders satırına (`courses_courses.id`) bağlıdır; dersler dönem bazlı olduğu için her
dönemin dersi kendi topluluğunu alır (ADR-0011). Açılmayan bir dersin topluluğunun (FR-17)
ders satırı yoktur: `course_id` boştur, kod ve ad toplulukta tutulur.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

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

    author: Mapped[User] = relationship(lazy="joined")
