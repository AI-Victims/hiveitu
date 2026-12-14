import os
import socket
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import make_url

# CI `pytest` komutunu çalıştırır (`python -m pytest` değil) ve `services/api`'yi yola eklemez;
# `python -m tests.evaluation.…` ile aynı import yolları testlerde de çalışsın.
_API_DIR = str(Path(__file__).resolve().parents[2])
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import get_settings  # noqa: E402


def _test_db_addresses() -> set[tuple]:
    """Test DB'sinin adresleri. Adı `_test` ile bitmiyorsa boş: dev DB'sine izin verilmez."""
    url = make_url(get_settings().database_url)
    if not (url.database or "").endswith("_test"):
        return set()
    found = socket.getaddrinfo(url.host, url.port or 3306, type=socket.SOCK_STREAM)
    return {address[:2] for *_, address in found}


@pytest.fixture(autouse=True)
def no_real_ai(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Geliştiricinin ortamında gerçek sağlayıcı ayarlı olsa da bu testler AI'ı çağırmaz.

    Ağ kapalıdır; yalnızca `db` fixture'ını kullanan testler test DB'sinin adresine bağlanabilir.
    """
    allowed = _test_db_addresses() if "db" in request.fixturenames else set()
    connect = socket.socket.connect

    def _refuse(self: socket.socket, address: tuple) -> None:
        if address[:2] not in allowed:
            raise AssertionError("Değerlendirme testleri ağa çıkamaz")
        connect(self, address)

    for name in list(os.environ):
        if name.upper() in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "MODERATION_FLAG_THRESHOLD"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("LLM_PRIMARY_PROVIDER", "fake")
    monkeypatch.setattr(socket.socket, "connect", _refuse)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
