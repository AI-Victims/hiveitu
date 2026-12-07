"""add courses demands table (#91)

Revision ID: 1001d845885f
Revises: 80a5940289ed
Create Date: 2026-12-07 10:03:01.055882

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "1001d845885f"
down_revision: str | None = "80a5940289ed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # T-02.3 (WBS-2.2): "almak istiyorum" listesi. Öğrenci başına ders başına tek talep (unique);
    # eğitmen tercihi isteğe bağlı şube. Sayaç sütunu yok, sayılar COUNT ile (#91).
    op.create_table(
        "courses_demands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("section_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses_courses.id"],
            name=op.f("fk_courses_demands_course_id_courses_courses"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["section_id"],
            ["courses_sections.id"],
            name=op.f("fk_courses_demands_section_id_courses_sections"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_courses_demands_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses_demands")),
        sa.UniqueConstraint(
            "user_id", "course_id", name=op.f("uq_courses_demands_user_id_course_id")
        ),
    )
    op.create_index(
        op.f("ix_courses_demands_course_id"), "courses_demands", ["course_id"], unique=False
    )
    op.create_index(
        op.f("ix_courses_demands_section_id"), "courses_demands", ["section_id"], unique=False
    )


def downgrade() -> None:
    # Index'ler tabloyla birlikte silinir. FK'nin kullandığı index MySQL'de ayrıca silinemez.
    op.drop_table("courses_demands")
