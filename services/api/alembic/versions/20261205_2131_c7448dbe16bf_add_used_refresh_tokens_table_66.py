"""add used refresh tokens table (#66)

Bir oturumun yerine yenisi verilmiş refresh token'larının hash'leri ve değiştirilme
zamanları: bunlardan biri tolerans süresinden sonra tekrar gelirse oturum kapatılır.

Revision ID: c7448dbe16bf
Revises: 687598fd57d7
Create Date: 2026-12-05 21:31:50.204495

Kural: Her migration geri alınabilir olmalı (downgrade dolu).
CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c7448dbe16bf"
down_revision: str | None = "687598fd57d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "auth_used_refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("replaced_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["auth_sessions.id"],
            name=op.f("fk_auth_used_refresh_tokens_session_id_auth_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_auth_used_refresh_tokens")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_auth_used_refresh_tokens_token_hash")),
    )
    op.create_index(
        op.f("ix_auth_used_refresh_tokens_session_id"),
        "auth_used_refresh_tokens",
        ["session_id"],
        unique=False,
    )


def downgrade() -> None:
    # Tablo silinince index'leri ve foreign key'i de silinir. MySQL, foreign key'in
    # kullandığı index'in tek başına silinmesine izin vermez.
    op.drop_table("auth_used_refresh_tokens")
