"""`app.core.config` testleri (#67, #7).

`Settings(_env_file=None, ...)` ile kurulur; yerel `.env` dosyası sonucu etkilemez.
"""

import warnings

import jwt
import pytest
from jwt.warnings import InsecureKeyLengthWarning
from pydantic import ValidationError

from app.core.config import Settings

MIN_SECRET_BYTES = 32  # HS256 için RFC 7518 §3.2


PROD_WEB_BASE_URL = "https://hiveitu.up.railway.app"
PROD_SECRET = "x" * MIN_SECRET_BYTES


def _prod(secret: str = PROD_SECRET, web_base_url: str = PROD_WEB_BASE_URL) -> Settings:
    return Settings(_env_file=None, env="prod", jwt_secret=secret, web_base_url=web_base_url)


def test_prod_rejects_secret_shorter_than_32_bytes() -> None:
    with pytest.raises(ValidationError, match="32 bayt"):
        _prod("x" * (MIN_SECRET_BYTES - 1))


def test_prod_accepts_32_byte_secret() -> None:
    assert _prod("x" * MIN_SECRET_BYTES).jwt_secret == "x" * MIN_SECRET_BYTES


def test_prod_rejects_the_dev_default_secret() -> None:
    default = Settings(_env_file=None, env="dev").jwt_secret
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _prod(default)


def test_secret_length_is_counted_in_utf8_bytes() -> None:
    # PyJWT anahtarı UTF-8 baytı olarak kullanır: "ş" 2 bayttır.
    assert _prod("ş" * 16).jwt_secret == "ş" * 16  # 32 bayt, 16 karakter
    with pytest.raises(ValidationError, match="32 bayt"):
        _prod("ş" * 15 + "x")  # 31 bayt


@pytest.mark.parametrize("env", ["dev", "test"])
def test_default_secret_is_long_enough_outside_prod(env: str) -> None:
    secret = Settings(_env_file=None, env=env).jwt_secret
    assert len(secret.encode("utf-8")) >= MIN_SECRET_BYTES


def test_default_secret_gives_no_insecure_key_warning() -> None:
    secret = Settings(_env_file=None, env="test").jwt_secret
    with warnings.catch_warnings():
        warnings.simplefilter("error", InsecureKeyLengthWarning)
        token = jwt.encode({"sub": "1"}, secret, algorithm="HS256")
        assert jwt.decode(token, secret, algorithms=["HS256"]) == {"sub": "1"}


def test_unused_refresh_ttl_setting_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    # Oturum süreleri auth modülünde sabit (NFR-02); bu ayar hiçbir şeyi değiştirmiyordu.
    assert "jwt_refresh_ttl_days" not in Settings.model_fields
    monkeypatch.setenv("JWT_REFRESH_TTL_DAYS", "99")
    assert not hasattr(Settings(_env_file=None), "jwt_refresh_ttl_days")


# --- WEB_BASE_URL (#7): doğrulama e-postasındaki linkin adresi ----------------------
@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:5173",  # varsayılan: Railway'de ayarlanmazsa
        "https://localhost:5173",
        "https://127.0.0.1",
        "http://hiveitu.up.railway.app",  # linkte token var: https zorunlu
        "",
    ],
)
def test_prod_rejects_local_or_insecure_web_base_url(url: str) -> None:
    with pytest.raises(ValidationError, match="WEB_BASE_URL"):
        _prod(web_base_url=url)


def test_prod_accepts_https_web_base_url() -> None:
    assert _prod().web_base_url == PROD_WEB_BASE_URL


@pytest.mark.parametrize("env", ["dev", "test"])
def test_local_web_base_url_is_fine_outside_prod(env: str) -> None:
    assert Settings(_env_file=None, env=env).web_base_url == "http://localhost:5173"
