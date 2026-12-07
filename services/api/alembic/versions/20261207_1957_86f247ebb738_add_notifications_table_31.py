"""add notifications table (#31)

Revision ID: 86f247ebb738
Revises: 80a5940289ed
Create Date: 2026-12-07 19:57:47.107072

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "86f247ebb738"
down_revision: str | None = "80a5940289ed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notifications_notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("target_title", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_notifications_notifications_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_notifications_notifications_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications_notifications")),
    )
    op.create_index(
        op.f("ix_notifications_notifications_actor_id"),
        "notifications_notifications",
        ["actor_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_notifications_user_id_created_at_id"),
        "notifications_notifications",
        ["user_id", "created_at", "id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_notifications_user_id_read_at"),
        "notifications_notifications",
        ["user_id", "read_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_notifications_target_type_target_id"),
        "notifications_notifications",
        ["target_type", "target_id"],
        unique=False,
    )


def downgrade() -> None:
    # Yalnızca tablo silinir: MySQL yabancı anahtarın kullandığı index'i tek başına silmez,
    # tablo silinince index'ler de gider.
    op.drop_table("notifications_notifications")
