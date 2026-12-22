"""Prod'da arayüz/şema URL'leri kapalı, her yanıtta güvenlik başlıkları var (#399)."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.core.config import Settings

DOC_PATHS = ("/docs", "/redoc", "/openapi.json")
BASE_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


def _client(monkeypatch: pytest.MonkeyPatch, env: str) -> TestClient:
    values: dict[str, object] = {"env": env}
    if env == "prod":
        values.update(
            jwt_secret="x" * 48,
            web_base_url="https://hiveitu.example.com",
            llm_primary_provider="anthropic",
            ai_monthly_token_budget=1000,
        )
    settings = Settings(_env_file=None, **values)  # type: ignore[arg-type]
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    return TestClient(main.create_app())


@pytest.mark.parametrize("path", DOC_PATHS)
def test_prod_hides_docs_and_schema(monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    assert _client(monkeypatch, "prod").get(path).status_code == 404


@pytest.mark.parametrize("path", DOC_PATHS)
def test_dev_serves_docs_and_schema(monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    assert _client(monkeypatch, "dev").get(path).status_code == 200


def test_prod_adds_headers_and_hsts_to_every_response(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, "prod")

    for path in ("/api/v1/health", "/api/v1/yok", "/docs"):  # 200, 404 (API), 404 (kapalı)
        headers = client.get(path).headers
        for name, value in BASE_HEADERS.items():
            assert headers[name] == value, path
        assert headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


@pytest.mark.parametrize("env", ["dev", "test"])
def test_hsts_is_prod_only(monkeypatch: pytest.MonkeyPatch, env: str) -> None:
    headers = _client(monkeypatch, env).get("/api/v1/health").headers

    assert "strict-transport-security" not in headers
    for name, value in BASE_HEADERS.items():
        assert headers[name] == value


def test_unhandled_500_envelope_has_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _client(monkeypatch, "prod").app

    @app.get("/_boom")
    def boom() -> None:
        raise RuntimeError("boom")

    response = TestClient(app, raise_server_exceptions=False).get("/_boom")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    for name, value in BASE_HEADERS.items():
        assert response.headers[name] == value
    assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


def test_headers_survive_cors_preflight(monkeypatch: pytest.MonkeyPatch) -> None:
    response = _client(monkeypatch, "prod").options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )

    assert response.headers["x-content-type-options"] == "nosniff"
