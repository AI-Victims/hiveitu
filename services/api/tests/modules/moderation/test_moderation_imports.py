"""#34, #23: `communities` ve `listings` ile `moderation` birbirini çağırır; uygulama her sırayla
yüklenebilmeli.

Her durum yeni bir yorumlayıcıda denenir: bu süreçte modüller zaten yüklüdür.
"""

import subprocess
import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[3]
COMMUNITIES = "app.modules.communities.public"
MODERATION = "app.modules.moderation.public"
LISTINGS = "app.modules.listings.public"


@pytest.mark.parametrize(
    "modules",
    [
        ("app.main",),
        (COMMUNITIES, MODERATION),
        (MODERATION, COMMUNITIES),
        ("app.modules.moderation.service", COMMUNITIES),
        ("app.modules.communities.router", "app.modules.moderation.router"),
        (LISTINGS, MODERATION),
        (MODERATION, LISTINGS),
        ("app.modules.moderation.service", LISTINGS),
        ("app.modules.listings.router", "app.modules.moderation.router"),
    ],
    ids=lambda modules: "+".join(m.removeprefix("app.modules.") for m in modules),
)
def test_modules_load_together_in_any_order(modules: tuple[str, ...]) -> None:
    result = subprocess.run(  # noqa: S603 — sabit komut
        [sys.executable, "-c", "; ".join(f"import {module}" for module in modules)],
        cwd=API_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )

    assert result.returncode == 0, result.stderr
