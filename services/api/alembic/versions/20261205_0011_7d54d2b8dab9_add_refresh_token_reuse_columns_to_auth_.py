"""add refresh token reuse columns to auth sessions (#66)

Önceki refresh token'ın hash'i ve son yenileme zamanı: tolerans süresinden sonra eski
token tekrar gelirse oturum kapatılır.

Revision ID: 7d54d2b8dab9
Revises: 687598fd57d7
Create Date: 2026-12-05 00:11:49.480981

Kural: Her migration geri alınabilir olmalı (downgrade dolu).
CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7d54d2b8dab9"
down_revision: str | None = "687598fd57d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "auth_sessions",
        sa.Column("previous_refresh_token_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "auth_sessions", sa.Column("refreshed_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index(
        op.f("ix_auth_sessions_previous_refresh_token_hash"),
        "auth_sessions",
        ["previous_refresh_token_hash"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_auth_sessions_previous_refresh_token_hash"), table_name="auth_sessions")
    op.drop_column("auth_sessions", "refreshed_at")
    op.drop_column("auth_sessions", "previous_refresh_token_hash")
