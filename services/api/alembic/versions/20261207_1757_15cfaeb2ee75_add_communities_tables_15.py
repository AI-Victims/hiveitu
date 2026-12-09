"""add communities tables (#15)

Revision ID: 15cfaeb2ee75
Revises: 86f247ebb738
Create Date: 2026-12-07 17:57:49.684830

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "15cfaeb2ee75"
down_revision: str | None = "86f247ebb738"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # T-03.1 (WBS-3.1): ders topluluğu, üyelik, topluluk bazında moderatör ve duyurular.
    op.create_table(
        "communities_communities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=True),
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses_courses.id"],
            name=op.f("fk_communities_communities_course_id_courses_courses"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_communities")),
        sa.UniqueConstraint("course_id", name=op.f("uq_communities_communities_course_id")),
    )
    op.create_table(
        "communities_announcements",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("community_id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.id"], name=op.f("fk_communities_announcements_author_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["community_id"],
            ["communities_communities.id"],
            name=op.f("fk_communities_announcements_community_id_communities_communities"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_announcements")),
    )
    op.create_index(
        op.f("ix_communities_announcements_author_id"),
        "communities_announcements",
        ["author_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_communities_announcements_community_id_created_at"),
        "communities_announcements",
        ["community_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "communities_members",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("community_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["community_id"],
            ["communities_communities.id"],
            name=op.f("fk_communities_members_community_id_communities_communities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_communities_members_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_members")),
        sa.UniqueConstraint(
            "community_id", "user_id", name=op.f("uq_communities_members_community_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_communities_members_user_id"), "communities_members", ["user_id"], unique=False
    )
    op.create_table(
        "communities_moderators",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("community_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["community_id"],
            ["communities_communities.id"],
            name=op.f("fk_communities_moderators_community_id_communities_communities"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_communities_moderators_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_communities_moderators")),
        sa.UniqueConstraint(
            "community_id", "user_id", name=op.f("uq_communities_moderators_community_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_communities_moderators_user_id"),
        "communities_moderators",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    # Index'ler tabloyla birlikte silinir. FK'nin kullandığı index MySQL'de ayrıca silinemez.
    op.drop_table("communities_moderators")
    op.drop_table("communities_members")
    op.drop_table("communities_announcements")
    op.drop_table("communities_communities")
