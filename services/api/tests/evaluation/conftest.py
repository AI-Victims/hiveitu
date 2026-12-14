import os
import socket
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

# CI `pytest` komutunu çalıştırır (`python -m pytest` değil) ve `services/api`'yi yola eklemez;
# `python -m tests.evaluation.…` ile aynı import yolları testlerde de çalışsın.
_API_DIR = str(Path(__file__).resolve().parents[2])
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_ai(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Geliştiricinin ortamında gerçek sağlayıcı ayarlı olsa da bu testler AI'ı çağırmaz."""

    def _refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Değerlendirme testleri ağa çıkamaz")

    for name in list(os.environ):
        if name.upper() in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "MODERATION_FLAG_THRESHOLD"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("LLM_PRIMARY_PROVIDER", "fake")
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
