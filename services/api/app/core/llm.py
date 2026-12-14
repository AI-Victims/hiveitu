"""Birleşik LLM katmanı (ADR-0004).

Modüller `anthropic` / `google-genai` SDK'larını doğrudan çağırmaz; yalnızca bu servisi kullanır:

    from app.core.llm import get_llm_service

    result = get_llm_service().complete(prompt, system=system_prompt)
    result.text, result.provider, result.model, result.input_tokens, result.output_tokens
    result.stop_reason  # END dışındaysa yanıt yarım ya da reddedilmiş olabilir (#85)

`LLM_PRIMARY_PROVIDER=fake` (dev/test varsayılanı) ağa çıkmadan deterministik yanıt döner.

`complete()` senkron; `async def` içinden çağırmayın, normal `def` endpoint veya
`BackgroundTasks` kullanın (en kötü durumda ~2×30 sn bloklar). Bu yüzden her modül aynı anda
çalışan çağrılarını kendi `LLMSlots` örneğiyle sınırlar.
"""

import hashlib
import logging
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from app.core.config import Settings, get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 1024
LLM_TIMEOUT_SECONDS = 30.0
DEFAULT_ANTHROPIC_MODEL = "claude-haiku-5-5"

_FAKE_MODEL = "fake-1"
_FAKE_ECHO_CHARS = 80


class StopReason(StrEnum):
    """Yanıtın nasıl bittiği, sağlayıcıdan bağımsız (#85)."""

    END = "end"  # model yanıtı kendisi bitirdi
    MAX_TOKENS = "max_tokens"  # `max_tokens`'a ya da bağlam sınırına takıldı: metin yarım
    REFUSAL = "refusal"  # model reddetti ya da güvenlik/içerik filtresi kesti
    OTHER = "other"  # bilinmeyen ya da bu katmanın kullanmadığı bir sebep


@dataclass(frozen=True)
class LLMResult:
    """Tek bir LLM çağrısının sonucu. Çağıran modül kullanım kaydına yazar (NFR-12).

    `stop_reason` `END` değilse metin yarım ya da boş olabilir; ne yapılacağına çağıran karar verir.
    """

    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    stop_reason: StopReason = StopReason.END


class LLMUnavailableError(AppError):
    """Kullanıcıya dönen tek LLM hatası. İç ayrıntı (sağlayıcı, status) yalnızca logda."""

    status_code = 503
    default_code = "LLM_UNAVAILABLE"
    default_message = "Yapay zekâ servisi şu anda kullanılamıyor. Lütfen daha sonra tekrar deneyin."


class ProviderErrorKind(StrEnum):
    TRANSIENT = "transient"  # timeout, bağlantı, 408, 429, 5xx → fallback (WARNING)
    # anahtar/model/SDK yok, 401, 402 (kredi), 403, 404 (yanlış model) → fallback (ERROR)
    CONFIG = "config"
    REQUEST = "request"  # 400, 413, 422 ve diğer 4xx → fallback YOK (ERROR)


class LLMProviderError(Exception):
    """Sağlayıcı hatasının iç temsili. Bu modülün dışına çıkmaz.

    Yalnızca sabit alanlar taşır; SDK'nın hata mesajı (anahtar içerebilir) burada tutulmaz.
    """

    def __init__(
        self,
        provider: str,
        kind: ProviderErrorKind,
        reason: str,
        *,
        status_code: int | None = None,
    ) -> None:
        self.provider = provider
        self.kind = kind
        self.reason = reason
        self.status_code = status_code
        super().__init__(f"{provider}: {kind} ({reason}, status={status_code})")


def _kind_for_status(status_code: int) -> ProviderErrorKind:
    if status_code in (401, 402, 403, 404):
        return ProviderErrorKind.CONFIG
    if status_code in (408, 429) or status_code >= 500:
        return ProviderErrorKind.TRANSIENT
    return ProviderErrorKind.REQUEST


class LLMProvider(Protocol):
    name: str
    model: str

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult: ...


# ---------------------------------------------------------------------------
# Sağlayıcılar
# ---------------------------------------------------------------------------
_ANTHROPIC_STOP_REASONS = {
    "end_turn": StopReason.END,
    "stop_sequence": StopReason.END,
    "max_tokens": StopReason.MAX_TOKENS,
    "model_context_window_exceeded": StopReason.MAX_TOKENS,
    "refusal": StopReason.REFUSAL,
}


class AnthropicProvider:
    """Claude API. SDK (`[ai]` extra'sı) yalnızca çağrı anında import edilir.

    İstemci ilk çağrıda bir kez kurulur ve sonraki çağrılarda bağlantı havuzuyla birlikte
    yeniden kullanılır (#85).
    """

    name = "anthropic"

    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self.model = model
        self._client: Any = None
        self._client_lock = threading.Lock()

    def __repr__(self) -> str:  # anahtar repr'a da sızmasın
        return f"AnthropicProvider(model={self.model!r})"

    def _error(
        self, kind: ProviderErrorKind, reason: str, status: int | None = None
    ) -> LLMProviderError:
        return LLMProviderError(self.name, kind, reason, status_code=status)

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult:
        if not self._api_key:
            raise self._error(ProviderErrorKind.CONFIG, "api_key_missing")
        try:
            import anthropic
        except ImportError:
            raise self._error(ProviderErrorKind.CONFIG, "sdk_missing") from None

        client = self._get_client(anthropic)
        request: dict = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            request["system"] = system
        # `from None`: SDK istisnası (mesajı anahtar/istek içerebilir) zincire eklenmez.
        try:
            response = client.messages.create(**request)
        except anthropic.APITimeoutError:
            raise self._error(ProviderErrorKind.TRANSIENT, "timeout") from None
        except anthropic.APIConnectionError:
            raise self._error(ProviderErrorKind.TRANSIENT, "connection") from None
        except anthropic.APIStatusError as exc:
            status = exc.status_code
            raise self._error(_kind_for_status(status), "status", status) from None

        text = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        )
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            stop_reason=_ANTHROPIC_STOP_REASONS.get(
                getattr(response, "stop_reason", None), StopReason.OTHER
            ),
        )

    def _get_client(self, anthropic: Any) -> Any:
        with self._client_lock:
            if self._client is None:
                # SDK kendi retry'ını yapmasın: fallback kararını bu katman verir.
                self._client = anthropic.Anthropic(
                    api_key=self._api_key, timeout=LLM_TIMEOUT_SECONDS, max_retries=0
                )
            return self._client


# Güvenlik ve içerik filtreleri: metin kesildi ya da hiç üretilmedi.
_GEMINI_REFUSALS = frozenset(
    {
        "SAFETY",
        "RECITATION",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "IMAGE_SAFETY",
        "IMAGE_PROHIBITED_CONTENT",
        "IMAGE_RECITATION",
        "MODEL_ARMOR",
    }
)


def _gemini_stop_reason(response: Any) -> StopReason:
    candidates = getattr(response, "candidates", None)
    if not candidates:
        # Aday yoksa prompt engellenmiştir (`prompt_feedback.block_reason`).
        return StopReason.REFUSAL
    reason = getattr(candidates[0], "finish_reason", None)
    name = getattr(reason, "value", reason)  # SDK'da `str` tabanlı enum
    if name == "STOP":
        return StopReason.END
    if name == "MAX_TOKENS":
        return StopReason.MAX_TOKENS
    if name in _GEMINI_REFUSALS:
        return StopReason.REFUSAL
    return StopReason.OTHER


def _is_invalid_gemini_key(details: Any) -> bool:
    """Google hata gövdesindeki `ErrorInfo.reason` `API_KEY_INVALID` mı?

    Gövde: `{"error": {"code": 400, "status": "INVALID_ARGUMENT", "details": [{"reason": …}]}}`.
    Yalnızca yapılandırılmış alana bakılır; mesaj metninde aranmaz.
    """
    error = details.get("error") if isinstance(details, dict) else None
    infos = error.get("details") if isinstance(error, dict) else None
    if not isinstance(infos, list):
        return False
    return any(isinstance(i, dict) and i.get("reason") == "API_KEY_INVALID" for i in infos)


class GeminiProvider:
    """Gemini API (yedek). Model ayarlanmamışsa yapılandırılmamış sayılır.

    İstemci ilk çağrıda bir kez kurulur ve yeniden kullanılır (#85).
    """

    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        self._api_key = api_key
        self.model = model
        self._client: Any = None
        self._client_lock = threading.Lock()

    def __repr__(self) -> str:  # anahtar repr'a da sızmasın
        return f"GeminiProvider(model={self.model!r})"

    def _error(
        self, kind: ProviderErrorKind, reason: str, status: int | None = None
    ) -> LLMProviderError:
        return LLMProviderError(self.name, kind, reason, status_code=status)

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult:
        if not self._api_key:
            raise self._error(ProviderErrorKind.CONFIG, "api_key_missing")
        if not self.model:
            raise self._error(ProviderErrorKind.CONFIG, "model_missing")
        try:
            import httpx
            from google import genai
            from google.genai import errors, types
        except ImportError:
            raise self._error(ProviderErrorKind.CONFIG, "sdk_missing") from None

        client = self._get_client(genai, types)
        config = types.GenerateContentConfig(
            max_output_tokens=max_tokens, system_instruction=system
        )
        try:
            response = client.models.generate_content(
                model=self.model, contents=prompt, config=config
            )
        except httpx.TimeoutException:
            raise self._error(ProviderErrorKind.TRANSIENT, "timeout") from None
        except httpx.TransportError:
            raise self._error(ProviderErrorKind.TRANSIENT, "connection") from None
        except errors.APIError as exc:
            status = exc.code
            # Gemini geçersiz anahtarda 401 değil 400 döner (#85).
            if status == 400 and _is_invalid_gemini_key(getattr(exc, "details", None)):
                raise self._error(ProviderErrorKind.CONFIG, "api_key_invalid", status) from None
            raise self._error(_kind_for_status(status), "status", status) from None

        usage = response.usage_metadata
        return LLMResult(
            text=response.text or "",
            provider=self.name,
            model=self.model,
            input_tokens=getattr(usage, "prompt_token_count", None) or 0,
            output_tokens=getattr(usage, "candidates_token_count", None) or 0,
            stop_reason=_gemini_stop_reason(response),
        )

    def _get_client(self, genai: Any, types: Any) -> Any:
        with self._client_lock:
            if self._client is None:
                self._client = genai.Client(
                    api_key=self._api_key,
                    http_options=types.HttpOptions(timeout=int(LLM_TIMEOUT_SECONDS * 1000)),
                )
            return self._client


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
# Eşzamanlılık sınırı
# ---------------------------------------------------------------------------
class LLMSlots:
    """Bir modülün aynı anda çalışan AI çağrılarının sınırı (NFR-09).

    Senkron uçlar ve arka plan görevleri aynı anyio havuzunu (40 iş parçacığı) paylaşır: sınır
    olmasa yavaş bir AI bütün API'yi bekletirdi. Her modül kendi örneğini oluşturur, böylece biri
    ötekini aç bırakmaz. Sınır süreç başınadır.

        _slots = LLMSlots("petitions.draft", 4)

        with _slots.slot():                # kullanıcı bekliyor: yer yoksa 503
            ...
        with _slots.try_slot() as free:    # arka plan işi: yer yoksa `False`
            if not free:
                return

    Yer beklenmez ve yalnızca `with` ile alınır: blok nasıl biterse bitsin geri verilir, alınamayan
    yer ise geri verilemez.
    """

    def __init__(self, name: str, size: int) -> None:
        if size < 1:
            raise ValueError(f"size en az 1 olmalı: {size}")
        self.name = name
        self.size = size
        self._in_use = 0
        self._lock = threading.Lock()

    @property
    def in_use(self) -> int:
        """Şu anda dolu olan yer sayısı."""
        return self._in_use

    @contextmanager
    def slot(self) -> Iterator[None]:
        """Yer yoksa blok çalışmaz, `LLMUnavailableError` (503) yükselir."""
        with self.try_slot() as free:
            if not free:
                raise LLMUnavailableError()
            yield

    @contextmanager
    def try_slot(self) -> Iterator[bool]:
        """Yer alındıysa `True` verir ve yeri blok bitene kadar tutar. Yer yoksa blok yine çalışır
        ve `False` alır: çağıran bunu kontrol etmelidir."""
        # `try`'ın dışında: alınamayan yer geri verilmez.
        if not self._take():
            logger.warning("AI eşzamanlılık sınırı dolu: limit=%s size=%d", self.name, self.size)
            yield False
            return
        try:
            yield True
        finally:
            with self._lock:
                self._in_use -= 1

    def _take(self) -> bool:
        with self._lock:
            if self._in_use >= self.size:
                return False
            self._in_use += 1
            return True


# ---------------------------------------------------------------------------
# Servis
# ---------------------------------------------------------------------------
class LLMService:
    """Birincil sağlayıcıyı dener; geçici veya yapılandırma hatasında yedeğe düşer.

    Dışarıya yalnızca `LLMResult` veya `LLMUnavailableError` çıkar. Sağlayıcı ayrıntısı
    (ad, model, hata türü, status) yalnızca loglanır; prompt ve SDK mesajı loglanmaz.
    """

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
        providers = [p for p in (self.primary, self.fallback) if p is not None]
        for index, provider in enumerate(providers):
            has_next = index + 1 < len(providers)
            try:
                result = provider.generate(prompt, system=system, max_tokens=max_tokens)
            except LLMProviderError as exc:
                fall_back = has_next and exc.kind is not ProviderErrorKind.REQUEST
                level = (
                    logging.WARNING if exc.kind is ProviderErrorKind.TRANSIENT else logging.ERROR
                )
                logger.log(
                    level,
                    "LLM sağlayıcısı başarısız: provider=%s model=%s kind=%s reason=%s "
                    "status=%s fallback=%s",
                    provider.name,
                    provider.model,
                    exc.kind,
                    exc.reason,
                    exc.status_code,
                    fall_back,
                )
                if not fall_back:
                    break
                continue
            except Exception as exc:  # sağlayıcı hatası bu modülden çıkmaz
                # Yalnızca sınıf adı: istisna mesajı/traceback anahtar veya prompt içerebilir.
                logger.error(
                    "LLM sağlayıcısında beklenmeyen hata: provider=%s model=%s error=%s "
                    "fallback=%s",
                    provider.name,
                    provider.model,
                    type(exc).__name__,
                    has_next,
                )
                continue

            logger.info(
                "LLM çağrısı: provider=%s model=%s input_tokens=%d output_tokens=%d stop_reason=%s",
                result.provider,
                result.model,
                result.input_tokens,
                result.output_tokens,
                result.stop_reason.value,
            )
            if not result.text:
                # Metnin kendisi değil, yalnızca boş olduğu ve sebebi loglanır.
                logger.warning(
                    "LLM yanıtı boş: provider=%s model=%s stop_reason=%s",
                    result.provider,
                    result.model,
                    result.stop_reason.value,
                )
            return result

        raise LLMUnavailableError() from None


# Varsayılan servis, onu kuran `Settings` nesnesiyle birlikte saklanır (#85).
_default_service: tuple[Settings, LLMService] | None = None
_default_service_lock = threading.Lock()


def get_llm_service(settings: Settings | None = None) -> LLMService:
    """fake → yalnız Fake; aksi halde seçilen sağlayıcı birincil, diğeri yedek.

    Argümansız çağrı aynı servisi (ve böylece aynı SDK istemcilerini) döndürür. Önbellek
    `get_settings()`'in nesnesine bağlıdır: `get_settings.cache_clear()` sonrasında servis yeni
    ayarlarla yeniden kurulur. `settings` verilirse her seferinde yeni servis kurulur.
    """
    global _default_service
    if settings is not None:
        return _build_llm_service(settings)
    current = get_settings()
    with _default_service_lock:
        if _default_service is None or _default_service[0] is not current:
            _default_service = (current, _build_llm_service(current))
        return _default_service[1]


def _build_llm_service(settings: Settings) -> LLMService:
    if settings.llm_primary_provider == "fake":
        return LLMService(FakeProvider())

    claude = AnthropicProvider(
        api_key=settings.anthropic_api_key,
        model=settings.anthropic_model or DEFAULT_ANTHROPIC_MODEL,
    )
    gemini = GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    if settings.llm_primary_provider == "gemini":
        return LLMService(gemini, fallback=claude)
    return LLMService(claude, fallback=gemini)
