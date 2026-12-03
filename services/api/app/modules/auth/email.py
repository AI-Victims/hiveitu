"""Doğrulama e-postası gönderimi (UT-07, NFR-09).

- `BREVO_API_KEY` doluysa Brevo HTTP API'si kullanılır (kısa timeout).
- Boşsa dev/test ortamında e-posta konsola yazılır. Prod'da anahtar yoksa gönderim
  başarısız sayılır (link konsola/loga düşmez).
- Gönderim hatası `EmailDeliveryError` olarak yükselir; servis bunu yakalar ve hesabı yine
  oluşturur (UC-01 E2). E-posta adresleri ve token'lar loglanmaz.
- Testler `get_email_sender` bağımlılığını sahte göndericiyle değiştirir (ağ yok).
"""

import html
import logging
from typing import Protocol

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
SUBJECT = "HiveITU hesabını doğrula"


class EmailDeliveryError(Exception):
    """E-posta gönderilemedi (servis yok, zaman aşımı, hatalı yanıt)."""


class EmailSender(Protocol):
    def send_verification(self, *, to: str, full_name: str, link: str) -> None: ...


def _bodies(full_name: str, link: str) -> tuple[str, str]:
    text = (
        f"Merhaba {full_name},\n\n"
        f"HiveITU hesabını doğrulamak için bu linki aç (24 saat geçerli):\n{link}\n\n"
        "Bu kaydı sen yapmadıysan bu e-postayı yok sayabilirsin."
    )
    name, url = html.escape(full_name), html.escape(link, quote=True)
    body = (
        f"<p>Merhaba {name},</p>"
        f'<p>HiveITU hesabını doğrulamak için <a href="{url}">bu linki</a> aç '
        "(24 saat geçerli).</p>"
        "<p>Bu kaydı sen yapmadıysan bu e-postayı yok sayabilirsin.</p>"
    )
    return text, body


class BrevoEmailSender:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send_verification(self, *, to: str, full_name: str, link: str) -> None:
        text, body = _bodies(full_name, link)
        try:
            response = httpx.post(
                BREVO_URL,
                headers={"api-key": self._settings.brevo_api_key, "accept": "application/json"},
                json={
                    "sender": {"email": self._settings.email_from, "name": "HiveITU"},
                    "to": [{"email": to, "name": full_name}],
                    "subject": SUBJECT,
                    "textContent": text,
                    "htmlContent": body,
                },
                timeout=5.0,
            )
        except httpx.HTTPError as exc:
            raise EmailDeliveryError("E-posta servisine ulaşılamadı.") from exc
        if response.status_code >= 400:
            raise EmailDeliveryError(f"E-posta servisi {response.status_code} döndü.")


class ConsoleEmailSender:
    """Yalnızca dev/test: e-postayı standart çıktıya yazar."""

    def send_verification(self, *, to: str, full_name: str, link: str) -> None:
        text, _ = _bodies(full_name, link)
        print(f"\n--- [dev e-posta] Kime: {to} | Konu: {SUBJECT} ---\n{text}\n---\n")  # noqa: T201


class UnconfiguredEmailSender:
    def send_verification(self, *, to: str, full_name: str, link: str) -> None:
        raise EmailDeliveryError("BREVO_API_KEY tanımlı değil.")


def get_email_sender() -> EmailSender:
    """FastAPI bağımlılığı."""
    settings = get_settings()
    if settings.brevo_api_key:
        return BrevoEmailSender(settings)
    if settings.env == "prod":
        return UnconfiguredEmailSender()
    return ConsoleEmailSender()
