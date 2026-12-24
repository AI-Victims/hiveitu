"""`/api/v1/health` testleri (F-07 #43, deploy doğrulaması #88).

`commit`, çalışan imajın commit SHA'sıdır: önce `BUILD_GIT_SHA` (imaja gömülü; Dockerfile
`GIT_SHA` build argümanından yazar), yoksa `GIT_SHA`, yoksa `RAILWAY_GIT_COMMIT_SHA`, hiçbiri
yoksa `null`. `GIT_SHA` Railway'de servis değişkeni de olduğu için çalışma anında imajdakini
ezebilir; bu yüzden gömülü değer ayrı adla tutulur (#100 incelemesi, M-01).
"""

import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings

SHA = "0123456789abcdef0123456789abcdef01234567"
OTHER_SHA = "fedcba9876543210fedcba9876543210fedcba98"
BUILD_SHA = "00112233445566778899aabbccddeeff00112233"
SHA_VARS = ("BUILD_GIT_SHA", "GIT_SHA", "RAILWAY_GIT_COMMIT_SHA")
API_DIR = Path(__file__).resolve().parents[1]
DOCKERFILE = API_DIR / "Dockerfile"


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


def test_health_returns_the_version_in_pyproject(client: TestClient) -> None:
    """Sürüm iki yerde yazılıdır (`app/__init__.py`, `pyproject.toml`); biri unutulmasın (#481)."""
    project = tomllib.loads((API_DIR / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert client.get("/api/v1/health").json()["version"] == project["version"]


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


def test_image_sha_wins_over_the_runtime_service_variable(client: TestClient, sha_env) -> None:
    """Railway servis değişkeni `GIT_SHA` başka bir deploy'u gösterse de health imajdakini döner."""
    sha_env.setenv("BUILD_GIT_SHA", BUILD_SHA)
    sha_env.setenv("GIT_SHA", SHA)
    sha_env.setenv("RAILWAY_GIT_COMMIT_SHA", OTHER_SHA)

    assert client.get("/api/v1/health").json()["commit"] == BUILD_SHA


def test_empty_image_sha_falls_back_to_git_sha(client: TestClient, sha_env) -> None:
    sha_env.setenv("BUILD_GIT_SHA", " ")
    sha_env.setenv("GIT_SHA", SHA)

    assert client.get("/api/v1/health").json()["commit"] == SHA


def test_dockerfile_bakes_the_sha_under_a_name_railway_does_not_set() -> None:
    """İmaja `GIT_SHA` adıyla yazılırsa Railway'in aynı adlı servis değişkeni onu ezer."""
    env_lines = [
        line.split()[1].split("=")[0]
        for line in DOCKERFILE.read_text().splitlines()
        if line.startswith("ENV ")
    ]

    assert "BUILD_GIT_SHA" in env_lines
    assert "GIT_SHA" not in env_lines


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
