"""Dilekçe ve imza tabloları (T-04.1, FR-13, FR-14, FR-17).

Katalog dilekçeleri (kontenjan artırma, yeni şube) `course_id` ile derse bağlıdır; kod ve ad
dersten okunur. Açılmayan ders dilekçesi kodu (normalize) ve adı kendisi tutar. `course_code`
unique: aynı kod için ikinci açılmayan ders dilekçesi açılamaz (#17 karar 4); katalog
dilekçelerinde boştur (MySQL'de birden çok NULL unique'i bozmaz).
`signature_count` imza satırlarının sayısıdır; servis onu yalnızca dilekçe satırı kilitliyken
değiştirir.
`petitions_settings` yöneticinin belirlediği imza eşiğini tutar (FR-46, #34): en fazla tek satır.
`community_id` eşiğe ulaşılınca dolar ve bir daha boşalmaz (topluluk silinirse NULL olur).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.public import User

TYPE_MAX = 24
CODE_MAX = 16
COURSE_NAME_MAX = 200
TITLE_MAX = 200
BODY_MAX = 5000
SETTINGS_ID = 1


class PetitionType(StrEnum):
    QUOTA_INCREASE = "quota_increase"
    NEW_SECTION = "new_section"
    UNOFFERED_COURSE = "unoffered_course"


class Petition(Base):
    __tablename__ = "petitions_petitions"
    # Topluluk görünümü derse göre süzer, en yeni üstte (`id`'yi InnoDB ekler).
    __table_args__ = (Index(None, "course_id"), UniqueConstraint("course_code"))

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(TYPE_MAX))
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses_courses.id", ondelete="CASCADE")
    )
    course_code: Mapped[str | None] = mapped_column(String(CODE_MAX))
    course_name: Mapped[str | None] = mapped_column(String(COURSE_NAME_MAX))
    title: Mapped[str] = mapped_column(String(TITLE_MAX))
    body: Mapped[str] = mapped_column(Text)
    signature_count: Mapped[int] = mapped_column(default=0)
    community_id: Mapped[int | None] = mapped_column(
        ForeignKey("communities_communities.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    creator: Mapped[User] = relationship(lazy="joined")


class PetitionSignature(Base):
    __tablename__ = "petitions_signatures"
    __table_args__ = (UniqueConstraint("petition_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    petition_id: Mapped[int] = mapped_column(
        ForeignKey("petitions_petitions.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PetitionSettings(Base):
    """Tek satır (`id = SETTINGS_ID`). Satır yoksa `PETITION_SIGNATURE_THRESHOLD` geçerlidir."""

    __tablename__ = "petitions_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    signature_threshold: Mapped[int]
