"""#34, #23: `communities` ve `listings` ile `moderation` birbirini çağırır; uygulama her sırayla
yüklenebilmeli.

Her durum yeni bir yorumlayıcıda denenir: bu süreçte modüller zaten yüklüdür.
"""

import concurrent.futures
import subprocess
import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[3]
COMMUNITIES = "app.modules.communities.public"
MODERATION = "app.modules.moderation.public"
LISTINGS = "app.modules.listings.public"

_CASES: tuple[tuple[str, ...], ...] = (
    ("app.main",),
    (COMMUNITIES, MODERATION),
    (MODERATION, COMMUNITIES),
    ("app.modules.moderation.service", COMMUNITIES),
    ("app.modules.communities.router", "app.modules.moderation.router"),
    (LISTINGS, MODERATION),
    (MODERATION, LISTINGS),
    ("app.modules.moderation.service", LISTINGS),
    ("app.modules.listings.router", "app.modules.moderation.router"),
)


def _run_import(modules: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, "-c", "; ".join(f"import {module}" for module in modules)]
    try:
        return subprocess.run(  # noqa: S603 — sabit komut
            cmd,
            cwd=API_DIR,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=120,
        )
    except subprocess.TimeoutExpired as exc:
        if isinstance(exc.stderr, bytes):
            stderr = exc.stderr.decode("utf-8", errors="replace")
        else:
            stderr = exc.stderr or ""
        return subprocess.CompletedProcess(
            cmd,
            returncode=-1,
            stdout="",
            stderr=(
                f"Import {exc.timeout}s zaman aşımına uğradı ({', '.join(modules)}).\n{stderr}"
            ),
        )


@pytest.fixture(scope="module")
def _import_results() -> dict[tuple[str, ...], subprocess.CompletedProcess[str]]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(_CASES)) as pool:
        return dict(zip(_CASES, pool.map(_run_import, _CASES), strict=True))


@pytest.mark.parametrize(
    "modules",
    _CASES,
    ids=lambda modules: "+".join(m.removeprefix("app.modules.") for m in modules),
)
def test_modules_load_together_in_any_order(
    modules: tuple[str, ...],
    _import_results: dict[tuple[str, ...], subprocess.CompletedProcess[str]],
) -> None:
    result = _import_results[modules]

    assert result.returncode == 0, result.stderr
