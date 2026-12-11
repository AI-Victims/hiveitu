"""`scripts/verify.py --db` için hedef DB koruması (#167).

Betik `services/api` paketinin parçası değildir; testi burada tutup betiği dosya yolundan
yüklüyoruz (bkz. `test_task_script.py`). Komutlar çalıştırılmaz, `_run` kaydedilir; DB adı ise
gerçek uygulama ayarlarından (alt süreçte) çözülür, bağlantı açılmaz.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "verify.py"


@pytest.fixture(scope="module")
def verify() -> ModuleType:
    spec = importlib.util.spec_from_file_location("verify_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def commands(verify: ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    recorded: list[list[str]] = []
    monkeypatch.setattr(verify, "_run", lambda cmd, cwd, title: recorded.append(list(cmd)))
    return recorded


def _alembic(commands: list[list[str]]) -> list[list[str]]:
    return [cmd for cmd in commands if "alembic" in cmd]


@pytest.mark.parametrize(
    "url",
    [
        "mysql+pymysql://hive:hive@localhost:3306/hiveitu",
        "mysql+pymysql://hive:hive@localhost:3306/hiveitu_test_backup",
        "mysql+pymysql://hive:hive@localhost:3306/",
    ],
    ids=["dev-db", "test-not-at-end", "no-db-name"],
)
def test_db_mode_stops_before_alembic_on_non_test_database(
    verify: ModuleType,
    commands: list[list[str]],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    url: str,
) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    with pytest.raises(SystemExit) as exc:
        verify.verify_backend(run_db=True)
    assert exc.value.code == 1
    assert _alembic(commands) == []
    assert "_test" in capsys.readouterr().err


def test_db_mode_runs_alembic_cycle_on_test_database(
    verify: ModuleType, commands: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL", "mysql+pymysql://hive:hive@localhost:3306/hiveitu_verify_test"
    )
    verify.verify_backend(run_db=True)
    assert [cmd[-2:] for cmd in _alembic(commands)] == [
        ["upgrade", "head"],
        ["downgrade", "base"],
        ["upgrade", "head"],
    ]


def test_without_db_mode_dev_database_is_not_blocked(
    verify: ModuleType, commands: list[list[str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://hive:hive@localhost:3306/hiveitu")
    verify.verify_backend(run_db=False)
    assert _alembic(commands) == []
    assert any("pytest" in cmd for cmd in commands)
