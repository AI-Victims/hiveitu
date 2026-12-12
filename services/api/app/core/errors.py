"""Standart API hata zarfı.

Tüm 4xx/5xx yanıtları aynı yapıyı döner (bkz. `docs/conventions.md` §2):

    {"error": {"code": "NOT_FOUND", "message": "Kayıt bulunamadı.", "details": {}}}

Kullanım (servis veya router katmanında):

    from app.core.errors import ConflictError, NotFoundError

    raise NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")
    raise ConflictError("PETITION_ALREADY_SIGNED", "Bu dilekçeyi zaten imzaladınız.")

Router'larda zarfı OpenAPI'de belgelemek için:

    @router.get("/{id}", response_model=..., responses=error_responses(404))

`code` alanı istemci tarafından makinece okunur: BÜYÜK_HARF_SNAKE_CASE, değiştirmek kırıcıdır.
`message` kullanıcıya gösterilebilir, Türkçedir.
"""

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)

VALIDATION_ERROR = "VALIDATION_ERROR"
INTERNAL_ERROR = "INTERNAL_ERROR"

# Framework'ün ürettiği HTTPException'lar (rota yok, yanlış metot vb.) için kod/mesaj eşlemesi.
_HTTP_DEFAULTS: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "İstek geçersiz."),
    401: ("UNAUTHORIZED", "Bu işlem için giriş yapmalısınız."),
    403: ("FORBIDDEN", "Bu işlem için yetkiniz yok."),
    404: ("NOT_FOUND", "Kayıt bulunamadı."),
    405: ("METHOD_NOT_ALLOWED", "Bu istek yöntemi desteklenmiyor."),
    409: ("CONFLICT", "İstek mevcut durumla çakışıyor."),
    413: ("PAYLOAD_TOO_LARGE", "İstek gövdesi çok büyük."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "Desteklenmeyen içerik türü."),
    422: (VALIDATION_ERROR, "Gönderilen veriler geçersiz."),
    429: ("TOO_MANY_REQUESTS", "Çok fazla istek gönderdiniz. Lütfen biraz bekleyin."),
    500: (INTERNAL_ERROR, "Beklenmeyen bir hata oluştu."),
    503: ("SERVICE_UNAVAILABLE", "Servis şu anda kullanılamıyor."),
}

# `_HTTP_DEFAULTS`'ta olmayan durum kodları için Türkçe genel mesajlar.
_GENERIC_CLIENT_ERROR_MESSAGE = "İstek işlenemedi."
_GENERIC_SERVER_ERROR_MESSAGE = _HTTP_DEFAULTS[500][1]

# FastAPI/Starlette'in kendi ürettiği İngilizce `detail` metinleri. Bunlar "özel mesaj"
# sayılmaz; yerine durum kodunun Türkçe varsayılanı döner. Örnek: `HTTPBearer()` kimliksiz
# istekte `401 "Not authenticated"` fırlatır (yeni kodda `auto_error=False` + `UnauthorizedError`).
_FRAMEWORK_MESSAGES = frozenset(
    {
        "Not authenticated",
        "Invalid authentication credentials",
        "There was an error parsing the body",
    }
)


def _http_default(status_code: int) -> tuple[str, str]:
    if status_code in _HTTP_DEFAULTS:
        return _HTTP_DEFAULTS[status_code]
    message = _GENERIC_SERVER_ERROR_MESSAGE if status_code >= 500 else _GENERIC_CLIENT_ERROR_MESSAGE
    return HTTPStatus(status_code).name, message


# ---------------------------------------------------------------------------
# Şemalar (OpenAPI)
# ---------------------------------------------------------------------------
class ErrorBody(BaseModel):
    code: str = Field(examples=["NOT_FOUND"])
    message: str = Field(examples=["Kayıt bulunamadı."])
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """Router `responses=` parametresi için hata zarfı tanımları üretir."""
    return {
        code: {
            "model": ErrorResponse,
            "description": _HTTP_DEFAULTS.get(code, ("", HTTPStatus(code).phrase))[1],
        }
        for code in status_codes
    }


# ---------------------------------------------------------------------------
# İstisnalar
# ---------------------------------------------------------------------------
class AppError(Exception):
    """Uygulama hatalarının tabanı. Handler bunu standart zarfa çevirir."""

    status_code: int = 400
    default_code: str = "BAD_REQUEST"
    default_message: str = "İstek geçersiz."

    def __init__(
        self,
        code: str | None = None,
        message: str | None = None,
        *,
        details: dict[str, Any] | None = None,
        status_code: int | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.code = code or self.default_code
        self.message = message or self.default_message
        self.details = details or {}
        if status_code is not None:
            self.status_code = status_code
        self.headers = headers
        super().__init__(self.message)


class BadRequestError(AppError):
    status_code = 400
    default_code = "BAD_REQUEST"
    default_message = "İstek geçersiz."


class UnauthorizedError(AppError):
    status_code = 401
    default_code = "UNAUTHORIZED"
    default_message = "Bu işlem için giriş yapmalısınız."


class ForbiddenError(AppError):
    status_code = 403
    default_code = "FORBIDDEN"
    default_message = "Bu işlem için yetkiniz yok."


class NotFoundError(AppError):
    status_code = 404
    default_code = "NOT_FOUND"
    default_message = "Kayıt bulunamadı."


class ConflictError(AppError):
    status_code = 409
    default_code = "CONFLICT"
    default_message = "İstek mevcut durumla çakışıyor."


# ---------------------------------------------------------------------------
# Handler'lar
# ---------------------------------------------------------------------------
def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def _json(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(error_payload(code, message, details)),
        headers=headers,
    )


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return _json(exc.status_code, exc.code, exc.message, exc.details, exc.headers)


async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, default_message = _http_default(exc.status_code)
    # `raise HTTPException(404, "Ders bulunamadı.")` gibi özel bir mesaj verildiyse onu kullan.
    # HTTP ifadesi ("Not Found") ve framework'ün İngilizce metinleri özel mesaj sayılmaz.
    detail = exc.detail
    is_custom = (
        isinstance(detail, str)
        and detail != HTTPStatus(exc.status_code).phrase
        and detail not in _FRAMEWORK_MESSAGES
    )
    message = detail if is_custom else default_message
    return _json(exc.status_code, code, message, headers=getattr(exc, "headers", None))


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # `input` ve `ctx` alanları ATILIR: şifre/token gibi kullanıcı girdisi yanıtta geri dönmez.
    fields = [
        {"loc": list(err.get("loc", ())), "msg": err.get("msg", ""), "type": err.get("type", "")}
        for err in exc.errors()
    ]
    code, message = _HTTP_DEFAULTS[422]
    return _json(422, code, message, {"fields": fields})


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    # İstek gövdesi/parametreleri loglanmaz (kişisel veri). Yalnızca yöntem + yol + traceback.
    logger.error("Beklenmeyen hata: %s %s", request.method, request.url.path, exc_info=exc)
    code, message = _HTTP_DEFAULTS[500]
    return _json(500, code, message)


class InternalErrorMiddleware:
    """Beklenmeyen istisnaları CORS katmanının İÇİNDE zarfa çevirir.

    `Exception` handler'ı Starlette'in en dıştaki `ServerErrorMiddleware`'inde, yani
    `CORSMiddleware`'in DIŞINDA çalışır: 500 yanıtında CORS başlığı olmaz ve tarayıcı zarfı
    göremez. Bu middleware `CORSMiddleware`'den ÖNCE eklenir (önce eklenen içte kalır) ve
    yanıt henüz başlamadıysa aynı `INTERNAL_ERROR` zarfını CORS'tan geçerek gönderir.

    İstisna sonra yeniden fırlatılır: dıştaki `unhandled_exception_handler` onu bir kez loglar
    (yanıt başladığı için ikinci bir yanıt göndermez) ve `TestClient` istisnayı görmeye devam eder.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception:
            if not response_started:
                code, message = _HTTP_DEFAULTS[500]
                await _json(500, code, message)(scope, receive, send)
            raise


# ---------------------------------------------------------------------------
# OpenAPI: 422 de zarfı belgeler
# ---------------------------------------------------------------------------
_SCHEMA_REF = "#/components/schemas/{model}"
_FASTAPI_VALIDATION_SCHEMAS = ("HTTPValidationError", "ValidationError")


def _is_fastapi_validation_response(response: Any) -> bool:
    if not isinstance(response, dict):
        return False
    schema = response.get("content", {}).get("application/json", {}).get("schema", {})
    return schema == {"$ref": _SCHEMA_REF.format(model="HTTPValidationError")}


def _use_error_envelope_for_validation(schema: dict[str, Any]) -> dict[str, Any]:
    """FastAPI'nin varsayılan 422 şemasını (`HTTPValidationError`) `ErrorResponse` ile değiştirir.

    `validation_exception_handler` 422'yi zarfla döndürür; sözleşme de aynısını söylemeli.
    Router'lara dokunmadan tüm operasyonlara uygulanır. Yalnızca şeması `HTTPValidationError`
    olan (FastAPI'nin ürettiği) 422'ler değişir; bir modülün elle yazdığı 422 tanımı (ör. iş
    kuralı hatası `CSV_INVALID`) olduğu gibi kalır. Tekrar çağrılması zararsızdır.
    """
    components = schema.setdefault("components", {}).setdefault("schemas", {})
    if "ErrorResponse" not in components:
        envelope = ErrorResponse.model_json_schema(ref_template=_SCHEMA_REF)
        components.update(envelope.pop("$defs", {}))
        components["ErrorResponse"] = envelope

    _, message = _HTTP_DEFAULTS[422]
    for item in schema.get("paths", {}).values():
        for operation in item.values():
            responses = operation.get("responses") if isinstance(operation, dict) else None
            if responses and _is_fastapi_validation_response(responses.get("422")):
                responses["422"] = {
                    "description": message,
                    "content": {
                        "application/json": {
                            "schema": {"$ref": _SCHEMA_REF.format(model="ErrorResponse")}
                        }
                    },
                }

    for name in _FASTAPI_VALIDATION_SCHEMAS:
        components.pop(name, None)
    return schema


def _install_openapi_envelope(app: FastAPI) -> None:
    default_openapi = app.openapi  # FastAPI şemayı `app.openapi_schema`'da önbelleğe alır.

    def openapi() -> dict[str, Any]:
        return _use_error_envelope_for_validation(default_openapi())

    app.openapi = openapi  # type: ignore[method-assign]


def register_error_handlers(app: FastAPI) -> None:
    """Standart hata zarfı handler'larını uygulamaya kaydeder (`main.create_app`).

    OpenAPI'de 422 yanıtlarını da `ErrorResponse` olarak belgeler (#161).
    """
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
    _install_openapi_envelope(app)
