"""rename merkezi derslik locations (#368)

Revision ID: 28a57a99d84f
Revises: 04b442608fb8
Create Date: 2026-12-21 23:57:24.190399

Yalnızca veri: "Merkezî Derslik A/B/C" adları düz "i" ile yazılır (#368). Satır, adı hâlâ
eski hâliyse değişir; yönetici panelinden elle verilmiş bir ada dokunulmaz. `code` ve id'ler
aynı kalır. Yeni kurulumlarda `seed_campus_locations` zaten yeni adı kullanır.

Kural: Her migration geri alınabilir olmalı (downgrade dolu). CI upgrade → downgrade → upgrade çalıştırır.
Merge edilmiş migration'ları DÜZENLEME; yeni migration ekle. Bkz. .agents/skills/db-migration.
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = '28a57a99d84f'
down_revision: str | None = '04b442608fb8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_RENAMES = (
    ("merkezi-derslik-a", "Merkezî Derslik A", "Merkezi Derslik A"),
    ("merkezi-derslik-b", "Merkezî Derslik B", "Merkezi Derslik B"),
    ("merkezi-derslik-c", "Merkezî Derslik C", "Merkezi Derslik C"),
)

_RENAME = sa.text(
    "UPDATE locations_campus_locations SET name = :to_name "
    "WHERE code = :code AND name = :from_name"
)


def upgrade() -> None:
    for code, old, new in _RENAMES:
        op.execute(_RENAME.bindparams(code=code, from_name=old, to_name=new))


def downgrade() -> None:
    for code, old, new in _RENAMES:
        op.execute(_RENAME.bindparams(code=code, from_name=new, to_name=old))
