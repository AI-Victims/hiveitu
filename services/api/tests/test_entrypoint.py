"""İmajın entrypoint'i: açılışta migration (F-20 #114).

Entrypoint betiği Dockerfile'daki `printf` satırlarından okunur ve gerçek `sh` ile çalıştırılır.
Docker gerekmez: `id`, `setpriv`, `find`, `alembic` ve uygulama komutu, yaptıklarını bir log
dosyasına yazan sahte komutlarla değiştirilir. `setpriv`, komutu `app` kullanıcısına (uid 10001)
geçirmiş gibi davranır; böylece hangi adımın hangi uid ile çalıştığı görülür.

Railway'de pre-deploy komutu yalnızca panelde durur (#103). `MIGRATE_ON_START=true` iken
container, uygulamadan önce `alembic upgrade head` çalıştırır; ayar unutulsa da migration atlanmaz.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

DOCKERFILE = Path(__file__).resolve().parents[1] / "Dockerfile"
ENTRYPOINT_TARGET = "/usr/local/bin/hiveitu-entrypoint"
APP_UID = "10001"

pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="sh yok")

# Sahte komutlar: her biri log'a "<ad> uid=<uid> <argümanlar>" yazar.
FAKE_ID = '#!/bin/sh\n[ "$1" = "-u" ] && echo "${FAKE_UID:-0}" || echo "uid=${FAKE_UID:-0}"\n'
FAKE_SETPRIV = """#!/bin/sh
echo "setpriv uid=${FAKE_UID:-0} $*" >> "$LOG"
while [ "${1#--}" != "$1" ]; do shift; done
FAKE_UID=10001 exec "$@"
"""
FAKE_FIND = '#!/bin/sh\necho "find uid=${FAKE_UID:-0}" >> "$LOG"\n'
# FAKE_ALEMBIC_FAILS=n: ilk n çağrı başarısız olur (çıkış kodu 3), sonrakiler başarılı.
FAKE_ALEMBIC = """#!/bin/sh
echo "alembic uid=${FAKE_UID:-0} $*" >> "$LOG"
n=$(cat "$LOG.alembic-calls" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$LOG.alembic-calls"
[ "$n" -le "${FAKE_ALEMBIC_FAILS:-0}" ] && exit 3
exit 0
"""
# Gerçekten beklemez; yalnızca kaç saniye bekleneceğini log'a yazar.
FAKE_SLEEP = '#!/bin/sh\necho "sleep $*" >> "$LOG"\n'
MIGRATE = f"alembic uid={APP_UID} upgrade head"
FAKE_APP = '#!/bin/sh\necho "app uid=${FAKE_UID:-0}" >> "$LOG"\n'


def entrypoint_script() -> str:
    """Dockerfile'daki `RUN printf '%s\\n' ... > hiveitu-entrypoint` satırlarını betiğe çevirir."""
    lines = DOCKERFILE.read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().startswith("RUN printf '%s\\n'"))
    script: list[str] = []
    for line in lines[start + 1 :]:
        stripped = line.strip()
        if stripped.startswith(">") and ENTRYPOINT_TARGET in stripped:
            return "\n".join(script) + "\n"
        assert stripped.startswith("'"), f"beklenmeyen satır: {line!r}"
        script.append(stripped[1 : stripped.rindex("'")])
    raise AssertionError("entrypoint'in printf bloğu bulunamadı")


def _write_exec(path: Path, body: str) -> None:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@pytest.fixture
def run_entrypoint(tmp_path: Path):
    """Entrypoint'i sahte komutlarla çalıştırır; (çıkış kodu, log satırları) döner."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in {
        "id": FAKE_ID,
        "setpriv": FAKE_SETPRIV,
        "find": FAKE_FIND,
        "alembic": FAKE_ALEMBIC,
        "sleep": FAKE_SLEEP,
        "fake-app": FAKE_APP,
    }.items():
        _write_exec(bin_dir / name, body)
    entrypoint = tmp_path / "hiveitu-entrypoint"
    _write_exec(entrypoint, entrypoint_script())
    log = tmp_path / "log"

    def run(env: dict[str, str]) -> tuple[int, list[str]]:
        full_env = {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "LOG": str(log),
            "CHROMA_PATH": str(tmp_path / "chroma"),
            **env,
        }
        proc = subprocess.run(  # noqa: S603 (Dockerfile'daki betik, test dizininde)
            ["sh", str(entrypoint), "fake-app"],  # noqa: S607 (sh PATH'ten)
            env=full_env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        lines = log.read_text().splitlines() if log.exists() else []
        return proc.returncode, lines

    return run


def test_migrates_before_the_app_when_enabled(run_entrypoint) -> None:
    code, log = run_entrypoint({"FAKE_UID": APP_UID, "MIGRATE_ON_START": "true"})

    assert code == 0
    assert log == [f"alembic uid={APP_UID} upgrade head", f"app uid={APP_UID}"]


@pytest.mark.parametrize("value", [None, "", "false", "0"])
def test_does_not_migrate_when_disabled(run_entrypoint, value: str | None) -> None:
    env = {"FAKE_UID": APP_UID}
    if value is not None:
        env["MIGRATE_ON_START"] = value

    code, log = run_entrypoint(env)

    assert code == 0
    assert log == [f"app uid={APP_UID}"]


def test_retries_the_migration_while_the_database_is_not_ready(run_entrypoint) -> None:
    """Veritabanı geç açılırsa (ör. restart sonrası) migration 5 sn arayla yeniden denenir."""
    code, log = run_entrypoint(
        {"FAKE_UID": APP_UID, "MIGRATE_ON_START": "true", "FAKE_ALEMBIC_FAILS": "2"}
    )

    assert code == 0
    assert log == [MIGRATE, "sleep 5", MIGRATE, "sleep 5", MIGRATE, f"app uid={APP_UID}"]


def test_failed_migration_stops_the_container_after_five_attempts(run_entrypoint) -> None:
    code, log = run_entrypoint(
        {"FAKE_UID": APP_UID, "MIGRATE_ON_START": "true", "FAKE_ALEMBIC_FAILS": "99"}
    )

    assert code != 0
    assert log == [MIGRATE, "sleep 5"] * 4 + [MIGRATE]


def test_migration_and_app_run_as_app_user_when_started_as_root(run_entrypoint) -> None:
    """Railway root başlatır: önce volume'un sahibi düzeltilir, sonra `app`'e geçilir."""
    code, log = run_entrypoint({"FAKE_UID": "0", "MIGRATE_ON_START": "true"})

    assert code == 0
    assert log[0] == "find uid=0"
    assert log[1].startswith("setpriv uid=0 --reuid=app --regid=app --init-groups ")
    assert log[2:] == [f"alembic uid={APP_UID} upgrade head", f"app uid={APP_UID}"]
