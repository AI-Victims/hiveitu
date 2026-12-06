"""T-01 güvenlik yardımcıları: şifre hash'i, token'lar, JWT, e-posta alan adı (DB'siz)."""

import unicodedata
from datetime import datetime, timedelta

import jwt
import pytest

from app.core.errors import UnauthorizedError
from app.modules.auth import security
from app.modules.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_token,
    verify_password,
)
from app.modules.auth.service import ACCESS_TOKEN_TTL, is_allowed_email, normalize_email

T0 = datetime(2026, 12, 1, 9, 0, 0)


# --- Şifreler (NFR-02) -------------------------------------------------------
def test_password_hash_is_not_readable_and_verifies() -> None:
    hashed = hash_password("Guclu-Sifre-123")
    assert "Guclu-Sifre-123" not in hashed
    assert verify_password("Guclu-Sifre-123", hashed)
    assert not verify_password("guclu-sifre-123", hashed)
    assert not verify_password("", hashed)


def test_password_hash_is_salted() -> None:
    assert hash_password("ayni-sifre-1") != hash_password("ayni-sifre-1")


def test_verify_password_rejects_malformed_hash() -> None:
    assert not verify_password("x", "bozuk-hash")


def test_production_hash_meets_owasp_scrypt_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    # OWASP Password Storage Cheat Sheet: N=2^14 (16 MiB), r=8 için p=5.
    monkeypatch.undo()  # otomatik `fast_password_hashing` fixture'ını geri al
    hashed = hash_password("Guclu-Sifre-123")

    algorithm, n, r, p, _salt, _digest = hashed.split("$")
    assert (algorithm, int(n), int(r), int(p)) == ("scrypt", 2**14, 8, 5)
    assert verify_password("Guclu-Sifre-123", hashed)


def test_hash_with_older_parameters_still_verifies(monkeypatch: pytest.MonkeyPatch) -> None:
    old = hash_password("Guclu-Sifre-123")  # testlerdeki düşük maliyet (p=1)
    monkeypatch.undo()

    assert security.PASSWORD_HASH_PARAMS.p == 5
    assert verify_password("Guclu-Sifre-123", old)


def test_password_unicode_forms_are_equivalent() -> None:
    # "ş", "ğ" gibi harfler bazı cihazlarda tek, bazılarında iki karakter (harf + işaret)
    # olarak üretilir. Aynı şifre her iki biçimde de doğrulanmalı.
    composed = unicodedata.normalize("NFC", "Şifre-ğüç-123")
    decomposed = unicodedata.normalize("NFD", composed)
    assert composed != decomposed

    assert verify_password(decomposed, hash_password(composed))
    assert verify_password(composed, hash_password(decomposed))


# --- Rastgele token'lar (refresh, doğrulama linki) ---------------------------
def test_new_tokens_are_long_and_unique() -> None:
    tokens = {new_token() for _ in range(50)}
    assert len(tokens) == 50
    assert all(len(t) >= 40 for t in tokens)


def test_token_hash_is_deterministic_and_hides_token() -> None:
    token = new_token()
    assert hash_token(token) == hash_token(token)
    assert token not in hash_token(token)
    assert hash_token(token) != hash_token(new_token())


# --- Access token (JWT) -------------------------------------------------------
def test_access_token_roundtrip() -> None:
    token = create_access_token(user_id=7, session_id=42, now=T0)
    claims = decode_access_token(token, now=T0 + ACCESS_TOKEN_TTL - timedelta(seconds=1))
    assert claims.user_id == 7
    assert claims.session_id == 42


def test_access_token_expires() -> None:
    token = create_access_token(user_id=7, session_id=42, now=T0)
    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(token, now=T0 + ACCESS_TOKEN_TTL + timedelta(seconds=1))
    assert exc_info.value.code == "TOKEN_EXPIRED"


@pytest.mark.parametrize(
    "token",
    [
        "bozuk",
        jwt.encode(
            {"sub": "7", "sid": 42, "exp": 9999999999},
            "baska-bir-anahtar-en-az-32-bayt-uzunlukta",
            algorithm="HS256",
        ),
        # {"alg": "none"} başlıklı, imzasız token
        "eyJhbGciOiJub25lIn0.eyJzdWIiOiI3Iiwic2lkIjo0Mn0.",
    ],
    ids=["garbage", "wrong-secret", "alg-none"],
)
def test_invalid_access_tokens_are_rejected(token: str) -> None:
    with pytest.raises(UnauthorizedError) as exc_info:
        decode_access_token(token, now=T0)
    assert exc_info.value.code == "INVALID_TOKEN"


def test_tampered_access_token_is_rejected() -> None:
    token = create_access_token(user_id=7, session_id=42, now=T0)
    header, payload, signature = token.split(".")
    tampered = ".".join(
        [header, payload, signature[:-2] + ("AA" if signature[-2:] != "AA" else "BB")]
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(tampered, now=T0)


# --- E-posta alan adı (FR-01) -------------------------------------------------
@pytest.mark.parametrize(
    ("email", "allowed"),
    [
        ("ayse@itu.edu.tr", True),
        ("Ayse.Yilmaz@ITU.EDU.TR", True),
        ("  ayse@itu.edu.tr  ", True),
        ("ayse@gmail.com", False),
        ("ayse@itu.edu.tr.evil.com", False),
        ("ayse@student.itu.edu.tr", False),
        ("ayse@xitu.edu.tr", False),
        ("itu.edu.tr", False),
        ("@itu.edu.tr", False),
        ("a@b@itu.edu.tr", False),
        ("ayşe@itu.edu.tr", False),
        ("ali veli@itu.edu.tr", False),
        # `+` aynı kutuya giden sınırsız adres demek (bkz. test_auth_register).
        ("ayse.yilmaz+hive@itu.edu.tr", False),
    ],
)
def test_only_itu_addresses_are_allowed(email: str, allowed: bool) -> None:
    assert is_allowed_email(email) is allowed


def test_normalize_email() -> None:
    assert normalize_email("  Ayse.Yilmaz@ITU.edu.tr ") == "ayse.yilmaz@itu.edu.tr"
