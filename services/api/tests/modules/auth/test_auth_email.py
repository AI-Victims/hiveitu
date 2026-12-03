"""Doğrulama e-postası göndericileri (UT-07, NFR-09). Ağ kullanılmaz: `httpx.post` taklit edilir."""

import httpx
import pytest

from app.core.config import Settings
from app.modules.auth import email as email_module
from app.modules.auth.email import (
    BrevoEmailSender,
    ConsoleEmailSender,
    EmailDeliveryError,
    UnconfiguredEmailSender,
    get_email_sender,
)

LINK = "http://localhost:5173/verify-email?token=abc"


def _settings(**overrides: str) -> Settings:
    return Settings(_env_file=None, brevo_api_key="test-key", **overrides)


def test_brevo_sender_posts_expected_request(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict] = []

    def fake_post(url: str, **kwargs) -> httpx.Response:
        calls.append({"url": url, **kwargs})
        return httpx.Response(201, json={"messageId": "1"})

    monkeypatch.setattr(email_module.httpx, "post", fake_post)

    BrevoEmailSender(_settings()).send_verification(
        to="ayse@itu.edu.tr", full_name="Ayşe <b>Yılmaz</b>", link=LINK
    )

    [call] = calls
    assert call["url"] == email_module.BREVO_URL
    assert call["headers"]["api-key"] == "test-key"
    assert call["timeout"] <= 10
    body = call["json"]
    assert body["to"] == [{"email": "ayse@itu.edu.tr", "name": "Ayşe <b>Yılmaz</b>"}]
    assert LINK in body["textContent"]
    assert "&lt;b&gt;" in body["htmlContent"]  # ad HTML olarak kaçışlanır
    assert "<b>Yılmaz" not in body["htmlContent"]


@pytest.mark.parametrize(
    "outcome",
    [httpx.ConnectTimeout("zaman aşımı"), httpx.Response(500), httpx.Response(401)],
    ids=["timeout", "server-error", "bad-key"],
)
def test_brevo_failures_become_delivery_errors(
    monkeypatch: pytest.MonkeyPatch, outcome: object
) -> None:
    def fake_post(url: str, **kwargs) -> httpx.Response:
        if isinstance(outcome, Exception):
            raise outcome
        return outcome  # type: ignore[return-value]

    monkeypatch.setattr(email_module.httpx, "post", fake_post)

    with pytest.raises(EmailDeliveryError):
        BrevoEmailSender(_settings()).send_verification(
            to="ayse@itu.edu.tr", full_name="Ayşe", link=LINK
        )


def test_console_sender_prints_the_link(capsys: pytest.CaptureFixture[str]) -> None:
    ConsoleEmailSender().send_verification(to="ayse@itu.edu.tr", full_name="Ayşe", link=LINK)

    assert LINK in capsys.readouterr().out


def test_unconfigured_sender_fails() -> None:
    with pytest.raises(EmailDeliveryError):
        UnconfiguredEmailSender().send_verification(to="a@itu.edu.tr", full_name="A", link=LINK)


@pytest.mark.parametrize(
    ("env", "api_key", "expected"),
    [
        ("dev", "anahtar", BrevoEmailSender),
        ("prod", "anahtar", BrevoEmailSender),
        ("dev", "", ConsoleEmailSender),
        ("test", "", ConsoleEmailSender),
        # Prod'da anahtar yoksa link konsola düşmez; gönderim başarısız sayılır.
        ("prod", "", UnconfiguredEmailSender),
    ],
)
def test_sender_selection(
    monkeypatch: pytest.MonkeyPatch, env: str, api_key: str, expected: type
) -> None:
    settings = Settings(_env_file=None, env=env, brevo_api_key=api_key, jwt_secret="x" * 32)
    monkeypatch.setattr(email_module, "get_settings", lambda: settings)

    assert isinstance(get_email_sender(), expected)
