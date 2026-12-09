"""Dönem, ders ve şube tabloları (ADR-0011, Requirements Analysis veri modeli).

Dersler dönem bazlıdır: her dönemin CSV'si kendi `courses_courses` satırlarını oluşturur.
Yeni yüklemede olmayan ders ve şubeler silinmez, `is_active = False` olur; talepler (#91)
ve topluluklar (#15) bu satırlara bağlı kaldığı için.
"""

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

TERM_CODE_MAX = 32
TERM_NAME_MAX = 64
COURSE_CODE_MAX = 16
COURSE_NAME_MAX = 200
CRN_MAX = 10
INSTRUCTOR_MAX = 120


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Term(Base):
    __tablename__ = "courses_terms"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(TERM_CODE_MAX), unique=True)
    name: Mapped[str] = mapped_column(String(TERM_NAME_MAX))
    # Aynı anda en fazla bir dönem güncel olur (`service.set_current_term`).
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Course(Base):
    __tablename__ = "courses_courses"
    __table_args__ = (UniqueConstraint("term_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    term_id: Mapped[int] = mapped_column(ForeignKey("courses_terms.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(COURSE_CODE_MAX))
    name: Mapped[str] = mapped_column(String(COURSE_NAME_MAX))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    term: Mapped[Term] = relationship(lazy="joined")
    sections: Mapped[list["Section"]] = relationship(
        back_populates="course", lazy="selectin", order_by="Section.crn"
    )


class Section(Base):
    __tablename__ = "courses_sections"
    __table_args__ = (UniqueConstraint("term_id", "crn"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # Dönem şubede de tutulur: CRN dönem içinde tekildir (ADR-0011 §3.1).
    term_id: Mapped[int] = mapped_column(ForeignKey("courses_terms.id", ondelete="CASCADE"))
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses_courses.id", ondelete="CASCADE"), index=True
    )
    crn: Mapped[str] = mapped_column(String(CRN_MAX))
    instructor: Mapped[str] = mapped_column(String(INSTRUCTOR_MAX))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    course: Mapped[Course] = relationship(back_populates="sections")


class CourseDemand(Base):
    """Öğrencinin "almak istiyorum" listesindeki ders (FR-07, #91).

    Öğrenci başına ders başına tek satır (unique): eşzamanlı eklemeler de tek satır bırakır.
    `section_id` isteğe bağlı eğitmen tercihidir; sayım eğitmen adına göre yapılır (FR-08).
    Sayaç sütunu yoktur, sayılar `COUNT` ile hesaplanır. Ders veya şube pasifleşince talep
    silinmez (ADR-0011 §3.2); şube satırı silinirse yalnızca tercih boşalır.
    """

    __tablename__ = "courses_demands"
    __table_args__ = (UniqueConstraint("user_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses_courses.id", ondelete="CASCADE"), index=True
    )
    section_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses_sections.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    course: Mapped[Course] = relationship(lazy="joined")
    section: Mapped[Section | None] = relationship(lazy="joined")
