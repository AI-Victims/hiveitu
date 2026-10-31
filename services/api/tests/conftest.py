import os

# Testler her zaman test ortamında ve sahte AI sağlayıcıyla çalışır (ağ erişimi yok).
os.environ.setdefault("ENV", "test")
os.environ.setdefault("LLM_PRIMARY_PROVIDER", "fake")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


# F-02/F-03 kapsamında eklenecek ortak fixture'lar:
#   - db: her test için transaction açıp sonunda rollback eden MySQL oturumu
#   - user_factory / auth_headers(role=...): rol bazlı kimlik doğrulamalı istekler
