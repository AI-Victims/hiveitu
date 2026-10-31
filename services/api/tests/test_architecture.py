"""Mimari kurallar — CI'da zorunlu.

Bu testler, farklı kişilerin (ve agent'ların) birbirinin modülüne iç içe bağımlılık
kurmasını engeller. Bir test kırılıyorsa kuralı gevşetme; doğru çözüm genellikle
hedef modülün `public.py` dosyasına bilinçli bir fonksiyon eklemektir.
"""

import ast
import re
from pathlib import Path

from app.main import create_app

APP_DIR = Path(__file__).resolve().parents[1] / "app"
MODULES_DIR = APP_DIR / "modules"


def _imported_names(path: Path) -> list[tuple[int, str, int]]:
    """(satır, tam modül adı, relative seviye) listesi döndürür."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[tuple[int, str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name, 0) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level == 0 and base.count(".") == 2 and base.startswith("app.modules."):
                # `from app.modules.x import public` biçimi
                found.extend((node.lineno, f"{base}.{alias.name}", 0) for alias in node.names)
            else:
                found.append((node.lineno, base, node.level))
    return found


def test_modules_use_only_public_api_of_other_modules() -> None:
    violations: list[str] = []
    for py in MODULES_DIR.rglob("*.py"):
        rel = py.relative_to(MODULES_DIR)
        if len(rel.parts) < 2:
            continue  # app/modules/__init__.py
        own = rel.parts[0]
        for lineno, name, level in _imported_names(py):
            if level >= 2:
                violations.append(f"{rel}:{lineno} modüller arası relative import yasak")
                continue
            parts = name.split(".")
            if parts[:2] != ["app", "modules"] or len(parts) < 3:
                continue
            target = parts[2]
            if target != own and (len(parts) < 4 or parts[3] != "public"):
                allowed = f"app.modules.{target}.public"
                violations.append(f"{rel}:{lineno} '{name}' → yalnızca '{allowed}' kullanılabilir")
    assert not violations, "Modül sınırı ihlali:\n" + "\n".join(violations)


def test_core_and_db_do_not_import_feature_modules() -> None:
    violations: list[str] = []
    for folder in ("core", "db"):
        for py in (APP_DIR / folder).rglob("*.py"):
            for lineno, name, _ in _imported_names(py):
                if name.startswith("app.modules.") and name != "app.modules":
                    violations.append(f"{py.relative_to(APP_DIR)}:{lineno} {name}")
    assert not violations, "core/db katmanı özellik modüllerine bağımlı olamaz:\n" + "\n".join(
        violations
    )


def test_operation_ids_are_stable_snake_case_and_unique() -> None:
    spec = create_app().openapi()
    ids = [op["operationId"] for path in spec["paths"].values() for op in path.values()]
    assert len(ids) == len(set(ids)), "Tekrarlanan operationId var"
    bad = [i for i in ids if not re.fullmatch(r"[a-z0-9_]+", i)]
    assert not bad, f"Geçersiz operationId: {bad}"
