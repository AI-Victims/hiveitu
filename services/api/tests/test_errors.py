"""Standart hata zarfı testleri (F-02)."""

import logging

import pytest
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    ErrorResponse,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    error_responses,
    register_error_handlers,
)
from app.main import create_app


class LoginIn(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=8)


def _build_app() -> FastAPI:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/app-error/{kind}")
    def raise_app_error(kind: str) -> None:
        errors: dict[str, AppError] = {
            "bad": BadRequestError(),
            "unauth": UnauthorizedError(headers={"WWW-Authenticate": "Bearer"}),
            "forbidden": ForbiddenError(),
            "notfound": NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı."),
            "conflict": ConflictError(
                "PETITION_ALREADY_SIGNED",
                "Bu dilekçeyi zaten imzaladınız.",
                details={"petition_id": 7},
            ),
            "custom": AppError("QUOTA_FULL", "Kontenjan dolu.", status_code=422),
        }
        raise errors[kind]

    @app.get("/http-error")
    def raise_http_error() -> None:
        raise HTTPException(status_code=404, detail="Ders bulunamadı.")

    @app.get("/http-error-default")
    def raise_http_error_default() -> None:
        raise HTTPException(status_code=403)

    @app.get("/http-error-unmapped")
    def raise_http_error_unmapped() -> None:
        raise HTTPException(status_code=418)

    @app.get("/secured")
    def secured(_: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> None:
        return None

    @app.post("/login")
    def login(payload: LoginIn) -> dict[str, str]:
        return {"email": payload.email}

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("gizli iç ayrıntı: db şifresi=hunter2")

    return app


@pytest.fixture
def err_client() -> TestClient:
    # raise_server_exceptions=False: 500 handler'ının ürettiği yanıtı görmek için.
    return TestClient(_build_app(), raise_server_exceptions=False)


def _assert_envelope(body: dict) -> dict:
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    ErrorResponse.model_validate(body)
    return body["error"]


@pytest.mark.parametrize(
    ("kind", "status", "code", "message"),
    [
        ("bad", 400, "BAD_REQUEST", "İstek geçersiz."),
        ("unauth", 401, "UNAUTHORIZED", "Bu işlem için giriş yapmalısınız."),
        ("forbidden", 403, "FORBIDDEN", "Bu işlem için yetkiniz yok."),
        ("notfound", 404, "COURSE_NOT_FOUND", "Ders bulunamadı."),
        ("conflict", 409, "PETITION_ALREADY_SIGNED", "Bu dilekçeyi zaten imzaladınız."),
        ("custom", 422, "QUOTA_FULL", "Kontenjan dolu."),
    ],
)
def test_app_errors_use_envelope(
    err_client: TestClient, kind: str, status: int, code: str, message: str
) -> None:
    response = err_client.get(f"/app-error/{kind}")
    assert response.status_code == status
    error = _assert_envelope(response.json())
    assert error["code"] == code
    assert error["message"] == message


def test_app_error_keeps_details_and_headers(err_client: TestClient) -> None:
    conflict = err_client.get("/app-error/conflict")
    assert _assert_envelope(conflict.json())["details"] == {"petition_id": 7}

    unauth = err_client.get("/app-error/unauth")
    assert unauth.headers["www-authenticate"] == "Bearer"
    assert _assert_envelope(unauth.json())["details"] == {}


def test_http_exception_with_custom_detail(err_client: TestClient) -> None:
    response = err_client.get("/http-error")
    assert response.status_code == 404
    error = _assert_envelope(response.json())
    assert error == {"code": "NOT_FOUND", "message": "Ders bulunamadı.", "details": {}}


def test_http_exception_default_message_is_turkish(err_client: TestClient) -> None:
    response = err_client.get("/http-error-default")
    assert response.status_code == 403
    error = _assert_envelope(response.json())
    assert error["code"] == "FORBIDDEN"
    assert error["message"] == "Bu işlem için yetkiniz yok."


def test_http_exception_unmapped_status(err_client: TestClient) -> None:
    response = err_client.get("/http-error-unmapped")
    assert response.status_code == 418
    error = _assert_envelope(response.json())
    assert error["code"] == "IM_A_TEAPOT"
    assert error["message"] == "İstek işlenemedi."


def test_framework_security_message_is_turkish(err_client: TestClient) -> None:
    # `HTTPBearer()` kimliksiz istekte İngilizce "Not authenticated" fırlatır.
    response = err_client.get("/secured")
    assert response.status_code == 401
    error = _assert_envelope(response.json())
    assert error == {
        "code": "UNAUTHORIZED",
        "message": "Bu işlem için giriş yapmalısınız.",
        "details": {},
    }
    assert "Not authenticated" not in response.text


def test_unknown_route_returns_not_found(err_client: TestClient) -> None:
    response = err_client.get("/does-not-exist")
    assert response.status_code == 404
    assert _assert_envelope(response.json())["code"] == "NOT_FOUND"


def test_wrong_method_returns_method_not_allowed(err_client: TestClient) -> None:
    response = err_client.get("/login")
    assert response.status_code == 405
    assert _assert_envelope(response.json())["code"] == "METHOD_NOT_ALLOWED"
    assert "allow" in response.headers


def test_validation_error_does_not_echo_input(err_client: TestClient) -> None:
    secret = "Xq7#zP"  # min_length=8 ihlali; yanıtta asla görünmemeli
    response = err_client.post("/login", json={"email": "a@itu.edu.tr", "password": secret})
    assert response.status_code == 422
    error = _assert_envelope(response.json())
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"] == "Gönderilen veriler geçersiz."
    fields = error["details"]["fields"]
    assert fields == [
        {"loc": ["body", "password"], "msg": fields[0]["msg"], "type": "string_too_short"}
    ]
    assert secret not in response.text


def test_validation_error_missing_body(err_client: TestClient) -> None:
    response = err_client.post("/login")
    assert response.status_code == 422
    assert _assert_envelope(response.json())["details"]["fields"][0]["type"] == "missing"


def test_unhandled_exception_hides_internals(
    err_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.core.errors"):
        response = err_client.get("/boom")
    assert response.status_code == 500
    error = _assert_envelope(response.json())
    assert error == {
        "code": "INTERNAL_ERROR",
        "message": "Beklenmeyen bir hata oluştu.",
        "details": {},
    }
    assert "hunter2" not in response.text
    assert any("/boom" in r.getMessage() for r in caplog.records)


def test_error_responses_helper() -> None:
    responses = error_responses(404, 409, 418)
    assert set(responses) == {404, 409, 418}
    assert responses[404] == {"model": ErrorResponse, "description": "Kayıt bulunamadı."}
    assert responses[418]["description"] == "I'm a Teapot"


def _main_app_with_boom() -> FastAPI:
    app = create_app()

    @app.get("/_boom")
    def boom() -> None:
        raise RuntimeError("gizli iç ayrıntı: db şifresi=hunter2")

    return app


def test_unhandled_exception_keeps_cors_headers(caplog: pytest.LogCaptureFixture) -> None:
    # Tarayıcı CORS başlığı olmayan 500'ü ağ hatası sayar; istemci zarfı hiç göremez.
    origin = get_settings().cors_origins[0]
    client = TestClient(_main_app_with_boom(), raise_server_exceptions=False)
    with caplog.at_level(logging.ERROR, logger="app.core.errors"):
        response = client.get("/_boom", headers={"Origin": origin})
    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == origin
    assert _assert_envelope(response.json()) == {
        "code": "INTERNAL_ERROR",
        "message": "Beklenmeyen bir hata oluştu.",
        "details": {},
    }
    assert "hunter2" not in response.text
    # Hata bir kez loglanır (yalnızca yöntem + yol + traceback).
    assert [r.getMessage() for r in caplog.records] == ["Beklenmeyen hata: GET /_boom"]


def test_unhandled_exception_still_raises_in_test_client() -> None:
    # Testlerde istisna 500'ün arkasında kaybolmamalı (ör. conftest'in `db` uyarısı).
    client = TestClient(_main_app_with_boom())
    with pytest.raises(RuntimeError, match="hunter2"):
        client.get("/_boom")


def test_main_app_registers_handlers() -> None:
    client = TestClient(create_app())
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert _assert_envelope(response.json())["code"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# OpenAPI: 422 de ortak zarfı belgeler (#161, ADR-0008)
# ---------------------------------------------------------------------------
_ERROR_REF = "#/components/schemas/ErrorResponse"


def _validation_responses(spec: dict) -> list[tuple[str, str, dict]]:
    return [
        (path, method, operation["responses"]["422"])
        for path, item in spec["paths"].items()
        for method, operation in item.items()
        if "422" in operation.get("responses", {})
    ]


def test_openapi_documents_validation_error_as_envelope() -> None:
    spec = create_app().openapi()
    responses = _validation_responses(spec)
    assert responses, "Sözleşmede 422 yanıtı olan operasyon kalmadı; test anlamını yitirdi."
    for path, method, response in responses:
        schema = response["content"]["application/json"]["schema"]
        assert schema == {"$ref": _ERROR_REF}, f"{method.upper()} {path}"
        assert response["description"] == "Gönderilen veriler geçersiz."
    schemas = spec["components"]["schemas"]
    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas
    assert {"ErrorResponse", "ErrorBody"} <= set(schemas)


def test_openapi_envelope_without_error_responses_helper() -> None:
    # Hiçbir rota `error_responses()` kullanmasa da ErrorResponse şeması bileşenlere eklenir.
    spec = _build_app().openapi()
    responses = _validation_responses(spec)
    assert responses
    for path, method, response in responses:
        schema = response["content"]["application/json"]["schema"]
        assert schema == {"$ref": _ERROR_REF}, f"{method.upper()} {path}"
        assert response["description"] == "Gönderilen veriler geçersiz."
    schemas = spec["components"]["schemas"]
    assert {"ErrorResponse", "ErrorBody"} <= set(schemas)
    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas


class _CsvDetails(BaseModel):
    missing_columns: list[str]


def test_openapi_keeps_hand_written_422_responses() -> None:
    # Yalnızca FastAPI'nin varsayılan 422'si (HTTPValidationError) zarfa çevrilir. Bir modülün
    # iş kuralı 422'sini (ör. CSV_INVALID) belgelemek için yazdığı tanım olduğu gibi kalmalı.
    app = FastAPI()
    register_error_handlers(app)
    custom = {"model": _CsvDetails, "description": "CSV_INVALID: sütunlar eksik."}

    @app.post("/csv", responses={422: custom})
    def upload_csv(payload: LoginIn) -> None:
        return None

    spec = app.openapi()
    response = spec["paths"]["/csv"]["post"]["responses"]["422"]
    assert response["description"] == "CSV_INVALID: sütunlar eksik."
    assert response["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/_CsvDetails"
    }
    assert "_CsvDetails" in spec["components"]["schemas"]


def test_openapi_is_stable_across_calls() -> None:
    app = create_app()
    assert app.openapi() == app.openapi()
