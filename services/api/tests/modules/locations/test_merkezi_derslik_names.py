"""#368: "Merkezî Derslik A/B/C" adları düz "i" ile "Merkezi Derslik A/B/C" olur.

Seed listesi yeni kurulumları, veri migration'ı var olan veritabanlarını (prod dahil) düzeltir.
Migration yalnızca adı hâlâ eski olan satırı değiştirir: yönetici panelinden elle verilmiş
bir ada dokunmaz. `code` ve id'ler aynı kalır (rozet ve etkinlik bağlantıları).
"""

import importlib.util
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import Connection, Engine, bindparam, text

from app.modules.locations.seed import AYAZAGA_LOCATIONS

VERSIONS = Path(__file__).resolve().parents[3] / "alembic" / "versions"
NEW = {
    "merkezi-derslik-a": "Merkezi Derslik A",
    "merkezi-derslik-b": "Merkezi Derslik B",
    "merkezi-derslik-c": "Merkezi Derslik C",
}
OLD = {code: name.replace("Merkezi", "Merkezî") for code, name in NEW.items()}

_SELECT = {
    "name": text("SELECT code, name FROM locations_campus_locations WHERE code IN :codes"),
    "id": text("SELECT code, id FROM locations_campus_locations WHERE code IN :codes"),
}


def _rows(conn: Connection, column: str) -> dict[str, object]:
    query = _SELECT[column].bindparams(bindparam("codes", expanding=True))
    return {code: value for code, value in conn.execute(query, {"codes": list(NEW)})}


def _rename_migration() -> ModuleType:
    files = sorted(VERSIONS.glob("*_merkezi_derslik_*.py"))
    assert len(files) == 1, f"#368 veri migration'ı bulunamadı: {files}"
    spec = importlib.util.spec_from_file_location("rename_merkezi_derslik", files[0])
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run(conn: Connection, step: str) -> None:
    with Operations.context(MigrationContext.configure(conn)):
        getattr(_rename_migration(), step)()


@pytest.fixture
def conn(db_engine: Engine) -> Iterator[Connection]:
    """Migration adımlarını tek işlemde çalıştırır ve sonunda geri alır."""
    with db_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def test_seed_uses_plain_i_for_merkezi_derslik() -> None:
    seed = {item.code: item.name for item in AYAZAGA_LOCATIONS}
    assert {code: seed[code] for code in NEW} == NEW
    assert [item.name for item in AYAZAGA_LOCATIONS if "î" in item.name] == []


def test_database_has_plain_i_names_after_migrations(conn: Connection) -> None:
    assert _rows(conn, "name") == NEW


def test_downgrade_restores_old_names_and_upgrade_fixes_them_again(conn: Connection) -> None:
    ids_before = _rows(conn, "id")

    _run(conn, "downgrade")
    assert _rows(conn, "name") == OLD

    _run(conn, "upgrade")
    assert _rows(conn, "name") == NEW
    assert _rows(conn, "id") == ids_before


def test_migration_leaves_a_name_changed_by_an_admin_alone(conn: Connection) -> None:
    conn.execute(
        text("UPDATE locations_campus_locations SET name = :name WHERE code = :code"),
        {"name": "Derslik B (yenilendi)", "code": "merkezi-derslik-b"},
    )

    _run(conn, "downgrade")
    _run(conn, "upgrade")

    names = _rows(conn, "name")
    assert names["merkezi-derslik-b"] == "Derslik B (yenilendi)"
    assert names["merkezi-derslik-a"] == NEW["merkezi-derslik-a"]
