"""HiveITU birleşik doğrulama aracı (`python scripts/verify.py`).

Her oturum sonunda ve PR açmadan önce çalıştırılır:
- Backend: ruff format --check, ruff check, OpenAPI sözleşme kontrolü, pytest --cov
  (`db` marker'lı, MySQL gerektiren testler hariç)
- Opsiyonel (`--db`): Alembic tek head + upgrade -> downgrade -> upgrade + `db` testleri
  (yalnızca adı `_test` ile biten DB'de; değilse hiçbir adım çalışmaz, #167)
- Frontend/Shared (kurulduğunda): pnpm generate drift, lint, typecheck, test
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "services" / "api"


def _find_api_python() -> str:
    win = API_DIR / ".venv" / "Scripts" / "python.exe"
    posix = API_DIR / ".venv" / "bin" / "python"
    if win.exists():
        return str(win)
    if posix.exists():
        return str(posix)
    return sys.executable


def _run(cmd: list[str], cwd: Path, title: str) -> None:
    print(f"\n==> {title}")
    print(f"    $ {' '.join(cmd)}  (cwd={cwd.relative_to(ROOT) if cwd != ROOT else '.'})")
    res = subprocess.run(cmd, cwd=str(cwd), check=False)
    if res.returncode != 0:
        print(f"\n[HATA] '{title}' başarısız oldu (exit={res.returncode}).", file=sys.stderr)
        raise SystemExit(res.returncode)


# Alembic'in kullanacağı DB adını uygulamanın kendi ayarlarından çözer (`DATABASE_URL` ortam
# değişkeni, yoksa `.env`). Bağlantı açılmaz.
_DB_NAME_PROBE = (
    "from sqlalchemy import make_url; from app.core.config import get_settings; "
    "print(make_url(get_settings().database_url).database or '')"
)


def _target_database(py: str) -> tuple[str | None, str]:
    """(DB adı, hata nedeni). Probe hata verirse ad `None`, neden stderr'in son satırıdır."""
    res = subprocess.run(
        [py, "-c", _DB_NAME_PROBE], cwd=str(API_DIR), capture_output=True, text=True, check=False
    )
    if res.returncode == 0:
        return res.stdout.strip(), ""
    lines = res.stderr.strip().splitlines()
    return None, (lines[-1] if lines else f"çıkış kodu {res.returncode}")


def ensure_test_database(py: str) -> None:
    """`--db` yalnızca adı `_test` ile biten bir DB'de çalışır (#167).

    Alembic döngüsü `downgrade base` içerir: dev DB'de çalışırsa tüm tabloları siler. pytest'in
    `conftest.py` koruması alembic adımlarından sonra geldiği için kontrol burada, en başta.
    """
    name, reason = _target_database(py)
    if name and name.endswith("_test"):
        return
    if name is None:
        shown = f"çözülemedi: {reason}"
    else:
        shown = f"'{name}'" if name else "URL'de DB adı yok"
    url = "mysql+pymysql://hive:hive@127.0.0.1:3306/hiveitu_test"  # README'deki test DB'si
    print(
        f"\n[HATA] --db yalnızca adı '_test' ile biten bir veritabanında çalışır "
        f"(hedef: {shown}). Alembic 'downgrade base' veriyi siler; hiçbir adım çalıştırılmadı.\n"
        f"  bash/zsh:   DATABASE_URL={url} python scripts/verify.py --db\n"
        f'  PowerShell: $env:DATABASE_URL="{url}"; python scripts/verify.py --db; '
        "Remove-Item Env:DATABASE_URL",
        file=sys.stderr,
    )
    raise SystemExit(1)


def verify_backend(run_db: bool) -> None:
    py = _find_api_python()
    if run_db:
        ensure_test_database(py)
    _run([py, "-m", "ruff", "format", "--check", "."], API_DIR, "Backend: ruff format --check")
    _run([py, "-m", "ruff", "check", "."], API_DIR, "Backend: ruff check")
    _run(
        [py, "services/api/scripts/export_openapi.py", "--check"],
        ROOT,
        "Contract: OpenAPI şeması güncel mi?",
    )
    if run_db:
        _run(
            [
                py,
                "-c",
                (
                    "from alembic.config import Config; from alembic.script import ScriptDirectory; "
                    "heads = ScriptDirectory.from_config(Config('alembic.ini')).get_heads(); "
                    "assert len(heads) <= 1, f'Birden fazla Alembic head: {heads}'"
                ),
            ],
            API_DIR,
            "DB: Alembic tek head kontrolü",
        )
        _run([py, "-m", "alembic", "upgrade", "head"], API_DIR, "DB: alembic upgrade head")
        _run([py, "-m", "alembic", "downgrade", "base"], API_DIR, "DB: alembic downgrade base")
        _run([py, "-m", "alembic", "upgrade", "head"], API_DIR, "DB: alembic upgrade head (tekrar)")
    # `db` marker'lı testler MySQL ister: yerelde yalnızca --db ile koşar. CI filtresiz koşar.
    # Onlar atlanınca coverage `fail_under`'ın altına düşer; eşik o yüzden yalnızca --db ile ve
    # CI'da uygulanır (#220).
    pytest_cmd = [py, "-m", "pytest", "--cov"]
    title = "Backend: pytest --cov + mimari sınırlar"
    if not run_db:
        pytest_cmd += ["-m", "not db", "--cov-fail-under=0"]
        title += " (DB testleri hariç, coverage eşiği yok; dahil etmek için --db)"
    _run(pytest_cmd, API_DIR, title)
    if not run_db:
        print(
            "\n[NOT] Coverage eşiği (`pyproject.toml` `fail_under`) bu çalıştırmada uygulanmadı: "
            "DB testleri atlandığı için coverage düşük görünür. Eşik --db ile ve CI'da kontrol edilir."
        )


def verify_frontend() -> None:
    has_subpackages = any((ROOT / d).glob("*/package.json") for d in ("packages", "apps"))
    if not has_subpackages:
        print("\n==> Frontend/Shared: Henüz alt paket yok (F-01/F-04/F-05/F-06 bekleniyor), atlandı.")
        return
    pnpm = shutil.which("pnpm")
    if not pnpm:
        print("\n[UYARI] pnpm bulunamadı; frontend kontrolleri atlandı.", file=sys.stderr)
        return
    # Her pakette zorunlu: kök `package.json`'daki `pnpm.requiredScripts` eksik script'te
    # komutu kırar (#61; `--if-present` olmadan da pnpm eksik script'i sessizce atlıyor).
    _run([pnpm, "-r", "run", "lint"], ROOT, "Frontend: lint")
    _run([pnpm, "-r", "run", "typecheck"], ROOT, "Frontend: typecheck")
    _run([pnpm, "-r", "run", "test"], ROOT, "Frontend: test")


def main() -> int:
    parser = argparse.ArgumentParser(description="HiveITU yerel doğrulama koşucusu")
    parser.add_argument(
        "--area",
        choices=["all", "backend", "frontend"],
        default="all",
        help="Sadece belirli bir alanı doğrula",
    )
    parser.add_argument(
        "--db",
        action="store_true",
        help=(
            "Alembic upgrade/downgrade döngüsünü ve `db` marker'lı testleri de çalıştır "
            "(MySQL çalışıyor ve DATABASE_URL '_test' ile biten bir DB'yi gösteriyor olmalı)"
        ),
    )
    args = parser.parse_args()

    if args.area in ("all", "backend"):
        verify_backend(run_db=args.db)
    if args.area in ("all", "frontend"):
        verify_frontend()

    print("\n✅ Tüm doğrulama adımları başarıyla geçti!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
