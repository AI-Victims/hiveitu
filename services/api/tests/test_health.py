"""`/api/v1/health` testleri (F-07 #43, deploy doğrulaması #88).

`commit`, çalışan imajın commit SHA'sıdır: önce `GIT_SHA` (Docker build argümanı, `deploy.yml`
verir), yoksa `RAILWAY_GIT_COMMIT_SHA`, ikisi de yoksa `null`.
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings

SHA = "0123456789abcdef0123456789abcdef01234567"
OTHER_SHA = "fedcba9876543210fedcba9876543210fedcba98"
SHA_VARS = ("GIT_SHA", "RAILWAY_GIT_COMMIT_SHA")


@pytest.fixture
def sha_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    """SHA değişkenlerini temizler; ayarlar önbelleği test öncesi ve sonrası sıfırlanır."""
    for name in SHA_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["env"] == "test"


def test_health_commit_is_null_without_a_build_sha(client: TestClient, sha_env) -> None:
    body = client.get("/api/v1/health").json()

    assert body["commit"] is None


def test_health_returns_the_build_sha(client: TestClient, sha_env) -> None:
    sha_env.setenv("GIT_SHA", SHA)

    body = client.get("/api/v1/health").json()

    assert body["commit"] == SHA


def test_health_falls_back_to_railway_commit_sha(client: TestClient, sha_env) -> None:
    sha_env.setenv("RAILWAY_GIT_COMMIT_SHA", OTHER_SHA)

    assert client.get("/api/v1/health").json()["commit"] == OTHER_SHA


def test_build_sha_wins_over_railway_commit_sha(client: TestClient, sha_env) -> None:
    sha_env.setenv("GIT_SHA", SHA)
    sha_env.setenv("RAILWAY_GIT_COMMIT_SHA", OTHER_SHA)

    assert client.get("/api/v1/health").json()["commit"] == SHA


@pytest.mark.parametrize("value", ["", "   "])
def test_empty_build_sha_counts_as_missing(client: TestClient, sha_env, value: str) -> None:
    sha_env.setenv("GIT_SHA", value)

    assert client.get("/api/v1/health").json()["commit"] is None


def test_build_sha_is_trimmed(sha_env) -> None:
    sha_env.setenv("GIT_SHA", f"  {SHA}\n")

    assert Settings(_env_file=None).git_sha == SHA


def test_settings_default_has_no_sha(sha_env) -> None:
    assert Settings(_env_file=None).git_sha is None


def test_contract_has_a_nullable_commit_field(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()["components"]["schemas"]["HealthResponse"]

    assert "commit" in schema["required"]
    assert {"type": "null"} in schema["properties"]["commit"]["anyOf"]
