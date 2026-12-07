"""add community threads and comments (#15)

Revision ID: 235abb2ebd8a
Revises: 15cfaeb2ee75
Create Date: 2026-12-07 18:51:00.000000

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "235abb2ebd8a"
down_revision: str | None = "15cfaeb2ee75"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # T-03.1 (WBS-3.1) PR B: başlıklar (FR-11) ve yorumlar (FR-12). Yorumlarda ADR-0009'un
    # polling index'i `(thread_id, updated_at, id)`.
    op.create_table(
        "communities_threads",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("community_id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name=op.f("fk_communities_threads_author_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["community_id"],
            ["communities_communities.id"],
            name=op.f("fk_communities_threads_community_id_communities_communities"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_threads")),
    )
    op.create_index(
        op.f("ix_communities_threads_author_id"), "communities_threads", ["author_id"], unique=False
    )
    op.create_index(
        op.f("ix_communities_threads_community_id_last_activity_at"),
        "communities_threads",
        ["community_id", "last_activity_at"],
        unique=False,
    )
    op.create_table(
        "communities_comments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("thread_id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name=op.f("fk_communities_comments_author_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["communities_threads.id"],
            name=op.f("fk_communities_comments_thread_id_communities_threads"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_comments")),
    )
    op.create_index(
        op.f("ix_communities_comments_author_id"),
        "communities_comments",
        ["author_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_communities_comments_thread_id_updated_at_id"),
        "communities_comments",
        ["thread_id", "updated_at", "id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_communities_comments_thread_id"),
        "communities_comments",
        ["thread_id"],
        unique=False,
    )


def downgrade() -> None:
    # Index'ler tabloyla birlikte silinir. FK'nin kullandığı index MySQL'de ayrıca silinemez.
    op.drop_table("communities_comments")
    op.drop_table("communities_threads")
