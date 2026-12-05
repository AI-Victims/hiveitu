"""Birleşik LLM katmanı (ADR-0004).

Modüller `anthropic` / `google-genai` SDK'larını doğrudan çağırmaz; yalnızca bu servisi kullanır:

    from app.core.llm import get_llm_service

    result = get_llm_service().complete(prompt, system=system_prompt)
    result.text, result.provider, result.model, result.input_tokens, result.output_tokens

`LLM_PRIMARY_PROVIDER=fake` (dev/test varsayılanı) ağa çıkmadan deterministik yanıt döner.
"""

import hashlib
import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings, get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 1024

_FAKE_MODEL = "fake-1"
_FAKE_ECHO_CHARS = 80


@dataclass(frozen=True)
class LLMResult:
    """Tek bir LLM çağrısının sonucu. Çağıran modül kullanım kaydına yazar (NFR-12)."""

    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int


class LLMUnavailableError(AppError):
    """Kullanıcıya dönen tek LLM hatası. İç ayrıntı (sağlayıcı, status) yalnızca logda."""

    status_code = 503
    default_code = "LLM_UNAVAILABLE"
    default_message = "Yapay zekâ servisi şu anda kullanılamıyor. Lütfen daha sonra tekrar deneyin."


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult: ...


# ---------------------------------------------------------------------------
# Sağlayıcılar
# ---------------------------------------------------------------------------
def _count_words(*parts: str | None) -> int:
    return sum(len(p.split()) for p in parts if p)


class FakeProvider:
    """Ağsız, deterministik sağlayıcı: aynı girdi her zaman aynı metni ve token sayısını verir."""

    name = "fake"
    model = _FAKE_MODEL

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult:
        digest = hashlib.sha256(f"{system or ''}\x00{prompt}".encode()).hexdigest()[:12]
        text = f"[fake:{digest}] {prompt[:_FAKE_ECHO_CHARS]}".rstrip()
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=_count_words(system, prompt),
            output_tokens=_count_words(text),
        )


# ---------------------------------------------------------------------------
# Servis
# ---------------------------------------------------------------------------
class LLMService:
    def __init__(self, primary: LLMProvider, fallback: LLMProvider | None = None) -> None:
        self.primary = primary
        self.fallback = fallback

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = DEFAULT_MAX_TOKENS,
    ) -> LLMResult:
        result = self.primary.generate(prompt, system=system, max_tokens=max_tokens)
        logger.info(
            "LLM çağrısı: provider=%s model=%s input_tokens=%d output_tokens=%d",
            result.provider,
            result.model,
            result.input_tokens,
            result.output_tokens,
        )
        return result


def get_llm_service(settings: Settings | None = None) -> LLMService:
    settings = settings or get_settings()
    return LLMService(FakeProvider())
