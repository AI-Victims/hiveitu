"""Modül keşfi.

`app/modules/<modül>/router.py` içindeki `router` nesneleri ve
`app/modules/<modül>/models.py` dosyaları otomatik bulunur. Böylece yeni bir modül
eklemek için `main.py` veya merkezi bir kayıt dosyasını düzenlemek GEREKMEZ
(paralel PR'larda merge conflict'i önler).

`_` ile başlayan klasörler (ör. `_template`) atlanır.
"""

import importlib
import pkgutil
from types import ModuleType

from fastapi import APIRouter

import app.modules as modules_pkg


def iter_module_names() -> list[str]:
    return sorted(
        m.name
        for m in pkgutil.iter_modules(modules_pkg.__path__)
        if m.ispkg and not m.name.startswith("_")
    )


def import_submodule(module: str, submodule: str) -> ModuleType | None:
    name = f"app.modules.{module}.{submodule}"
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name == name:
            return None
        raise


def discover_routers() -> list[APIRouter]:
    routers: list[APIRouter] = []
    for module in iter_module_names():
        mod = import_submodule(module, "router")
        if mod is not None and isinstance(getattr(mod, "router", None), APIRouter):
            routers.append(mod.router)
    return routers


def load_all_models() -> None:
    """Alembic autogenerate için tüm modellerin metadata'ya kaydolmasını sağlar."""
    for module in iter_module_names():
        import_submodule(module, "models")
