"""app.core.llm testleri (ADR-0004).

Ağ ve gerçek SDK kullanılmaz: `anthropic` / `google-genai` CI'da kurulu değildir.
Gerçek adaptör kodu, `sys.modules` üzerinden enjekte edilen sahte SDK modülleriyle sınanır.
"""

import socket
import sys
import types
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import AppError, register_error_handlers
from app.core.llm import (
    LLM_TIMEOUT_SECONDS,
    AnthropicProvider,
    FakeProvider,
    LLMProviderError,
    LLMResult,
    LLMUnavailableError,
    ProviderErrorKind,
    get_llm_service,
)

API_KEY = "sk-test-SECRET-123"


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _blocked(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("Testte ağ erişimi yasak.")

    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket.socket, "connect", _blocked)


# ---------------------------------------------------------------------------
# Fake sağlayıcı
# ---------------------------------------------------------------------------
def test_fake_provider_is_deterministic(no_network: None) -> None:
    provider = FakeProvider()

    first = provider.generate("Merhaba dünya", system="Kısa yanıt ver.", max_tokens=100)
    second = provider.generate("Merhaba dünya", system="Kısa yanıt ver.", max_tokens=100)

    assert isinstance(first, LLMResult)
    assert first == second
    assert first.provider == "fake"
    assert first.model == "fake-1"
    assert first.text.startswith("[fake:")


def test_fake_provider_differs_for_different_input() -> None:
    provider = FakeProvider()

    a = provider.generate("birinci", system=None, max_tokens=100)
    b = provider.generate("ikinci", system=None, max_tokens=100)

    assert a.text != b.text


def test_fake_provider_counts_tokens_deterministically() -> None:
    result = FakeProvider().generate("bir iki üç", system="dört beş", max_tokens=100)

    assert result.input_tokens == 5
    assert result.output_tokens == len(result.text.split())
    assert result.output_tokens > 0


def test_fake_mode_service_returns_result_without_network(no_network: None) -> None:
    service = get_llm_service(Settings(llm_primary_provider="fake"))

    result = service.complete("Dilekçe taslağı yaz.")

    assert result.provider == "fake"
    assert result.input_tokens == 3


# ---------------------------------------------------------------------------
# LLMUnavailableError
# ---------------------------------------------------------------------------
def test_llm_unavailable_error_is_app_error_with_503() -> None:
    err = LLMUnavailableError()

    assert isinstance(err, AppError)
    assert err.status_code == 503
    assert err.code == "LLM_UNAVAILABLE"
    assert err.details == {}
    assert "Yapay zekâ servisi" in err.message


def test_llm_unavailable_error_renders_standard_envelope() -> None:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    def boom() -> None:
        raise LLMUnavailableError()

    response = TestClient(app).get("/boom")

    assert response.status_code == 503
    body = response.json()["error"]
    assert body["code"] == "LLM_UNAVAILABLE"
    assert body["message"] == LLMUnavailableError().message
    assert body["details"] == {}


# ---------------------------------------------------------------------------
# Sahte Anthropic SDK
# ---------------------------------------------------------------------------
class _FakeAnthropicSDK(types.ModuleType):
    """`anthropic` paketinin kullandığımız yüzeyi. `error` verilirse create() onu fırlatır."""

    def __init__(self) -> None:
        super().__init__("anthropic")
        self.client_kwargs: dict[str, Any] = {}
        self.create_kwargs: dict[str, Any] = {}
        self.error: Exception | None = None

        class APIConnectionError(Exception):
            pass

        class APITimeoutError(APIConnectionError):
            pass

        class APIStatusError(Exception):
            def __init__(self, message: str, status_code: int) -> None:
                super().__init__(message)
                self.status_code = status_code

        self.APIConnectionError = APIConnectionError
        self.APITimeoutError = APITimeoutError
        self.APIStatusError = APIStatusError
        sdk = self

        class _Messages:
            def create(self, **kwargs: Any) -> Any:
                sdk.create_kwargs = kwargs
                if sdk.error is not None:
                    raise sdk.error
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(type="text", text="Claude yanıtı")],
                    usage=types.SimpleNamespace(input_tokens=12, output_tokens=7),
                )

        class Anthropic:
            def __init__(self, **kwargs: Any) -> None:
                sdk.client_kwargs = kwargs
                self.messages = _Messages()

        self.Anthropic = Anthropic


@pytest.fixture
def anthropic_sdk(monkeypatch: pytest.MonkeyPatch) -> _FakeAnthropicSDK:
    sdk = _FakeAnthropicSDK()
    monkeypatch.setitem(sys.modules, "anthropic", sdk)
    return sdk


def _anthropic(model: str = "claude-haiku-5-5") -> AnthropicProvider:
    return AnthropicProvider(api_key=API_KEY, model=model)


# ---------------------------------------------------------------------------
# Anthropic adaptörü
# ---------------------------------------------------------------------------
def test_anthropic_returns_text_provider_model_and_tokens(
    anthropic_sdk: _FakeAnthropicSDK,
) -> None:
    result = _anthropic().generate("Merhaba", system="Sistem", max_tokens=50)

    assert result == LLMResult(
        text="Claude yanıtı",
        provider="anthropic",
        model="claude-haiku-5-5",
        input_tokens=12,
        output_tokens=7,
    )
    assert anthropic_sdk.create_kwargs == {
        "model": "claude-haiku-5-5",
        "max_tokens": 50,
        "system": "Sistem",
        "messages": [{"role": "user", "content": "Merhaba"}],
    }


def test_anthropic_omits_system_when_not_given(anthropic_sdk: _FakeAnthropicSDK) -> None:
    _anthropic().generate("Merhaba", system=None, max_tokens=50)

    assert "system" not in anthropic_sdk.create_kwargs


def test_anthropic_client_uses_timeout_and_no_sdk_retries(
    anthropic_sdk: _FakeAnthropicSDK,
) -> None:
    _anthropic().generate("Merhaba", system=None, max_tokens=50)

    assert anthropic_sdk.client_kwargs == {
        "api_key": API_KEY,
        "timeout": LLM_TIMEOUT_SECONDS,
        "max_retries": 0,
    }


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (408, ProviderErrorKind.TRANSIENT),
        (429, ProviderErrorKind.TRANSIENT),
        (500, ProviderErrorKind.TRANSIENT),
        (503, ProviderErrorKind.TRANSIENT),
        (529, ProviderErrorKind.TRANSIENT),
        (401, ProviderErrorKind.CONFIG),
        (403, ProviderErrorKind.CONFIG),
        (400, ProviderErrorKind.REQUEST),
        (404, ProviderErrorKind.REQUEST),
        (422, ProviderErrorKind.REQUEST),
    ],
)
def test_anthropic_maps_status_errors(
    anthropic_sdk: _FakeAnthropicSDK, status: int, kind: ProviderErrorKind
) -> None:
    anthropic_sdk.error = anthropic_sdk.APIStatusError("sdk hata", status_code=status)

    with pytest.raises(LLMProviderError) as exc_info:
        _anthropic().generate("Merhaba", system=None, max_tokens=50)

    assert exc_info.value.kind is kind
    assert exc_info.value.status_code == status
    assert exc_info.value.provider == "anthropic"


@pytest.mark.parametrize("error_name", ["APITimeoutError", "APIConnectionError"])
def test_anthropic_maps_timeout_and_connection_errors_to_transient(
    anthropic_sdk: _FakeAnthropicSDK, error_name: str
) -> None:
    anthropic_sdk.error = getattr(anthropic_sdk, error_name)("ağ hatası")

    with pytest.raises(LLMProviderError) as exc_info:
        _anthropic().generate("Merhaba", system=None, max_tokens=50)

    assert exc_info.value.kind is ProviderErrorKind.TRANSIENT
    assert exc_info.value.status_code is None


def test_anthropic_without_api_key_is_config_error(anthropic_sdk: _FakeAnthropicSDK) -> None:
    with pytest.raises(LLMProviderError) as exc_info:
        AnthropicProvider(api_key="", model="claude-haiku-5-5").generate(
            "Merhaba", system=None, max_tokens=50
        )

    assert exc_info.value.kind is ProviderErrorKind.CONFIG
    assert anthropic_sdk.client_kwargs == {}


def test_anthropic_without_sdk_is_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "anthropic", None)  # import → ImportError

    with pytest.raises(LLMProviderError) as exc_info:
        _anthropic().generate("Merhaba", system=None, max_tokens=50)

    assert exc_info.value.kind is ProviderErrorKind.CONFIG
