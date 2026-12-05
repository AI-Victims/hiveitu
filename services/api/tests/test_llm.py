"""app.core.llm testleri (ADR-0004).

Ağ ve gerçek SDK kullanılmaz: `anthropic` / `google-genai` CI'da kurulu değildir.
Gerçek adaptör kodu, `sys.modules` üzerinden enjekte edilen sahte SDK modülleriyle sınanır.
"""

import socket

import pytest

from app.core.config import Settings
from app.core.llm import FakeProvider, LLMResult, get_llm_service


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
