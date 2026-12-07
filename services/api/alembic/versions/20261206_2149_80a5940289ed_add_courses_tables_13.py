"""add courses tables (#13)

Revision ID: 80a5940289ed
Revises: c7448dbe16bf
Create Date: 2026-12-06 21:49:44.300754

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "80a5940289ed"
down_revision: str | None = "c7448dbe16bf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # T-02.1 (WBS-2.1): dönem, ders ve şube tabloları (ADR-0011). Dersler dönem bazlıdır.
    op.create_table(
        "courses_terms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("is_current", sa.Boolean(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses_terms")),
        sa.UniqueConstraint("code", name=op.f("uq_courses_terms_code")),
    )
    op.create_table(
        "courses_courses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("term_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["courses_terms.id"],
            name=op.f("fk_courses_courses_term_id_courses_terms"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses_courses")),
        sa.UniqueConstraint("term_id", "code", name=op.f("uq_courses_courses_term_id_code")),
    )
    op.create_table(
        "courses_sections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("term_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("crn", sa.String(length=10), nullable=False),
        sa.Column("instructor", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses_courses.id"],
            name=op.f("fk_courses_sections_course_id_courses_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["term_id"],
            ["courses_terms.id"],
            name=op.f("fk_courses_sections_term_id_courses_terms"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses_sections")),
        sa.UniqueConstraint("term_id", "crn", name=op.f("uq_courses_sections_term_id_crn")),
    )
    op.create_index(
        op.f("ix_courses_sections_course_id"), "courses_sections", ["course_id"], unique=False
    )


def downgrade() -> None:
    # Index'ler tabloyla birlikte silinir. FK'nin kullandığı index MySQL'de ayrıca silinemez.
    op.drop_table("courses_sections")
    op.drop_table("courses_courses")
    op.drop_table("courses_terms")
