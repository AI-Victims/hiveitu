"""`app.core.config` testleri (#67, #7).

`Settings(_env_file=None, ...)` ile kurulur; yerel `.env` dosyası sonucu etkilemez.
"""

import warnings
from pathlib import Path

import jwt
import pytest
from jwt.warnings import InsecureKeyLengthWarning
from pydantic import ValidationError

from app.core.config import Settings

MIN_SECRET_BYTES = 32  # HS256 için RFC 7518 §3.2


PROD_WEB_BASE_URL = "https://hiveitu.up.railway.app"
PROD_SECRET = "x" * MIN_SECRET_BYTES
PROD_TOKEN_BUDGET = 4_000_000


def _prod(
    secret: str = PROD_SECRET,
    web_base_url: str = PROD_WEB_BASE_URL,
    llm_primary_provider: str = "anthropic",
    ai_monthly_token_budget: int | None = PROD_TOKEN_BUDGET,
) -> Settings:
    # Sağlayıcı açıkça verilir: testlerin `conftest`'i `LLM_PRIMARY_PROVIDER=fake` ayarlar (#84).
    return Settings(
        _env_file=None,
        env="prod",
        jwt_secret=secret,
        web_base_url=web_base_url,
        llm_primary_provider=llm_primary_provider,
        ai_monthly_token_budget=ai_monthly_token_budget,
    )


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


# --- LLM_PRIMARY_PROVIDER (#84): prod sahte LLM ile açılmaz ------------------------------------
def test_prod_rejects_the_fake_llm_provider() -> None:
    with pytest.raises(ValidationError, match="LLM_PRIMARY_PROVIDER ayarlanmalı"):
        _prod(llm_primary_provider="fake")


def test_prod_rejects_an_unset_llm_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    """Railway'de değişken hiç tanımlanmazsa varsayılan `fake`'tir; uygulama açılmamalı."""
    monkeypatch.delenv("LLM_PRIMARY_PROVIDER", raising=False)
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("JWT_SECRET", PROD_SECRET)
    monkeypatch.setenv("WEB_BASE_URL", PROD_WEB_BASE_URL)

    with pytest.raises(ValidationError, match="LLM_PRIMARY_PROVIDER ayarlanmalı"):
        Settings(_env_file=None)


@pytest.mark.parametrize("provider", ["anthropic", "gemini"])
def test_prod_accepts_a_real_llm_provider(provider: str) -> None:
    assert _prod(llm_primary_provider=provider).llm_primary_provider == provider


def test_prod_rejects_a_missing_token_budget() -> None:
    """Bütçe unutulursa gerçek sağlayıcı sınırsız harcar (NFR-12, 20 USD)."""
    with pytest.raises(ValidationError, match="AI_MONTHLY_TOKEN_BUDGET ayarlanmalı"):
        _prod(ai_monthly_token_budget=None)


@pytest.mark.parametrize("value", [None, ""])
def test_prod_rejects_an_unset_or_empty_token_budget_from_env(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """`.env.example`'daki boş satır (`AI_MONTHLY_TOKEN_BUDGET=`) prod'da da bütçesiz demektir."""
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("JWT_SECRET", PROD_SECRET)
    monkeypatch.setenv("WEB_BASE_URL", PROD_WEB_BASE_URL)
    monkeypatch.setenv("LLM_PRIMARY_PROVIDER", "anthropic")
    if value is None:
        monkeypatch.delenv("AI_MONTHLY_TOKEN_BUDGET", raising=False)
    else:
        monkeypatch.setenv("AI_MONTHLY_TOKEN_BUDGET", value)

    with pytest.raises(ValidationError, match="AI_MONTHLY_TOKEN_BUDGET ayarlanmalı"):
        Settings(_env_file=None)


def test_prod_accepts_a_token_budget() -> None:
    assert _prod().ai_monthly_token_budget == PROD_TOKEN_BUDGET


@pytest.mark.parametrize("env", ["dev", "test"])
def test_token_budget_is_optional_outside_prod(env: str) -> None:
    settings = Settings(
        _env_file=None, env=env, llm_primary_provider="anthropic", ai_monthly_token_budget=None
    )

    assert settings.ai_monthly_token_budget is None


@pytest.mark.parametrize("env", ["dev", "test"])
def test_fake_llm_provider_is_fine_outside_prod(env: str) -> None:
    settings = Settings(_env_file=None, env=env, llm_primary_provider="fake")

    assert settings.llm_primary_provider == "fake"


# --- Soru önbelleği (#143, ADR-0006 §7): sabit değil ayar ---------------------------
def test_qcache_defaults_match_adr_0006() -> None:
    settings = Settings(_env_file=None)
    assert settings.qcache_similarity_threshold == 0.90
    assert settings.qcache_top_k == 3
    assert settings.qcache_min_page_overlap == 1


def test_qcache_settings_are_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QCACHE_SIMILARITY_THRESHOLD", "0.85")
    monkeypatch.setenv("QCACHE_TOP_K", "5")
    monkeypatch.setenv("QCACHE_MIN_PAGE_OVERLAP", "2")
    settings = Settings(_env_file=None)
    assert settings.qcache_similarity_threshold == 0.85
    assert settings.qcache_top_k == 5
    assert settings.qcache_min_page_overlap == 2


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("qcache_similarity_threshold", 1.01),
        ("qcache_similarity_threshold", -0.01),
        ("qcache_top_k", 0),
        ("qcache_min_page_overlap", 0),
    ],
)
def test_qcache_rejects_out_of_range_values(field: str, value: float) -> None:
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize("threshold", [0, 1])
def test_qcache_threshold_bounds_are_valid(threshold: float) -> None:
    settings = Settings(_env_file=None, qcache_similarity_threshold=threshold)
    assert settings.qcache_similarity_threshold == threshold


# --- Dilekçe imza eşiği (#153; FR-17, FR-46) ---
# Yöneticinin değeri `petitions_settings` tablosunda (#177); bu ayar yalnızca orada değer yokken
# geçerli. İkisi de yoksa eşik belirlenmemiştir, topluluk açılmaz (UC-06 E1).


def test_petition_threshold_is_unset_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PETITION_SIGNATURE_THRESHOLD", raising=False)
    assert Settings(_env_file=None).petition_signature_threshold is None


def test_empty_petition_threshold_means_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """`.env.example`'daki boş satır (`PETITION_SIGNATURE_THRESHOLD=`) uygulamayı açar."""
    monkeypatch.setenv("PETITION_SIGNATURE_THRESHOLD", "")
    assert Settings(_env_file=None).petition_signature_threshold is None


def test_petition_threshold_is_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PETITION_SIGNATURE_THRESHOLD", "25")
    assert Settings(_env_file=None).petition_signature_threshold == 25


@pytest.mark.parametrize("value", ["0", "-1", "yirmi"])
def test_petition_threshold_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("PETITION_SIGNATURE_THRESHOLD", value)
    with pytest.raises(ValidationError, match="petition_signature_threshold"):
        Settings(_env_file=None)


def test_env_example_lists_the_petition_threshold_empty() -> None:
    env_example = Path(__file__).resolve().parents[3] / ".env.example"
    lines = env_example.read_text(encoding="utf-8").splitlines()
    assert "PETITION_SIGNATURE_THRESHOLD=" in lines


# --- Moderasyon (#187; ADR-0013 §2.2, §3.3; FR-41) ---
MODERATION_DEFAULTS = {
    "moderation_flag_threshold": 0.5,
    "moderation_retry_interval_seconds": 600,
    "moderation_retry_batch_size": 20,
    "moderation_pending_timeout_seconds": 300,
}


def test_moderation_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for field in MODERATION_DEFAULTS:
        monkeypatch.delenv(field.upper(), raising=False)
    settings = Settings(_env_file=None)
    assert {field: getattr(settings, field) for field in MODERATION_DEFAULTS} == MODERATION_DEFAULTS


def test_moderation_settings_are_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODERATION_FLAG_THRESHOLD", "0.7")
    monkeypatch.setenv("MODERATION_RETRY_INTERVAL_SECONDS", "900")
    monkeypatch.setenv("MODERATION_RETRY_BATCH_SIZE", "5")
    monkeypatch.setenv("MODERATION_PENDING_TIMEOUT_SECONDS", "120")
    settings = Settings(_env_file=None)
    assert settings.moderation_flag_threshold == 0.7
    assert settings.moderation_retry_interval_seconds == 900
    assert settings.moderation_retry_batch_size == 5
    assert settings.moderation_pending_timeout_seconds == 120


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("moderation_flag_threshold", -0.1),
        ("moderation_flag_threshold", 1.1),
        ("moderation_retry_interval_seconds", 59),
        ("moderation_retry_batch_size", 0),
        ("moderation_pending_timeout_seconds", 59),
    ],
)
def test_moderation_rejects_out_of_range_values(field: str, value: float) -> None:
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("moderation_flag_threshold", 0),
        ("moderation_flag_threshold", 1),
        ("moderation_retry_interval_seconds", 60),
        ("moderation_retry_batch_size", 1),
        ("moderation_pending_timeout_seconds", 60),
    ],
)
def test_moderation_bounds_are_valid(field: str, value: float) -> None:
    settings = Settings(_env_file=None, **{field: value})
    assert getattr(settings, field) == value


def test_env_example_lists_the_moderation_defaults() -> None:
    env_example = Path(__file__).resolve().parents[3] / ".env.example"
    lines = env_example.read_text(encoding="utf-8").splitlines()
    for field, default in MODERATION_DEFAULTS.items():
        assert f"{field.upper()}={default}" in lines


# --- Periyodik işler ve AI token bütçesi (#205; ADR-0012 §2.7, ADR-0013 §3.2, §3.4; NFR-12) ---
PERIODIC_DEFAULTS = {
    "periodic_jobs_enabled": True,
    "session_cleanup_interval_seconds": 86400,
    "ai_monthly_token_budget": None,
}


def test_periodic_and_budget_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for field in PERIODIC_DEFAULTS:
        monkeypatch.delenv(field.upper(), raising=False)
    settings = Settings(_env_file=None)
    assert {field: getattr(settings, field) for field in PERIODIC_DEFAULTS} == PERIODIC_DEFAULTS


def test_periodic_and_budget_settings_are_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PERIODIC_JOBS_ENABLED", "false")
    monkeypatch.setenv("SESSION_CLEANUP_INTERVAL_SECONDS", "3600")
    monkeypatch.setenv("AI_MONTHLY_TOKEN_BUDGET", "100000")
    settings = Settings(_env_file=None)
    assert settings.periodic_jobs_enabled is False
    assert settings.session_cleanup_interval_seconds == 3600
    assert settings.ai_monthly_token_budget == 100000


def test_empty_token_budget_means_no_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    """`.env.example`'daki boş satır (`AI_MONTHLY_TOKEN_BUDGET=`) uygulamayı açar."""
    monkeypatch.setenv("AI_MONTHLY_TOKEN_BUDGET", "")
    assert Settings(_env_file=None).ai_monthly_token_budget is None


@pytest.mark.parametrize(
    ("field", "value"),
    [("session_cleanup_interval_seconds", 59), ("ai_monthly_token_budget", 0)],
)
def test_periodic_and_budget_reject_out_of_range_values(field: str, value: int) -> None:
    with pytest.raises(ValidationError, match=field):
        Settings(_env_file=None, **{field: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [("session_cleanup_interval_seconds", 60), ("ai_monthly_token_budget", 1)],
)
def test_periodic_and_budget_bounds_are_valid(field: str, value: int) -> None:
    settings = Settings(_env_file=None, **{field: value})
    assert getattr(settings, field) == value


@pytest.mark.parametrize(
    "line",
    [
        # Varsayılandan bilerek farklı: yerel geliştirmede periyodik işler kapalı.
        "PERIODIC_JOBS_ENABLED=false",
        "SESSION_CLEANUP_INTERVAL_SECONDS=86400",
        "AI_MONTHLY_TOKEN_BUDGET=",
    ],
)
def test_env_example_lists_the_periodic_and_budget_settings(line: str) -> None:
    env_example = Path(__file__).resolve().parents[3] / ".env.example"
    assert line in env_example.read_text(encoding="utf-8").splitlines()


# --- Kullanıcı başına günlük AI token sınırı (#364; ADR-0013 §3.4; NFR-12) ---
# Boş ya da 0: sınır yok (`None`). Prod'da zorunlu değil: aylık bütçe zaten zorunlu.


def test_user_daily_token_limit_is_unset_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AI_USER_DAILY_TOKEN_LIMIT", raising=False)
    assert Settings(_env_file=None).ai_user_daily_token_limit is None


@pytest.mark.parametrize("value", ["", "  ", "0"])
def test_empty_or_zero_user_daily_token_limit_means_no_limit(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """`.env.example`'daki boş satır ve `0` uygulamayı açar; ikisi de sınır yok demektir."""
    monkeypatch.setenv("AI_USER_DAILY_TOKEN_LIMIT", value)
    assert Settings(_env_file=None).ai_user_daily_token_limit is None


def test_user_daily_token_limit_is_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_USER_DAILY_TOKEN_LIMIT", "60000")
    assert Settings(_env_file=None).ai_user_daily_token_limit == 60000


@pytest.mark.parametrize("value", ["-1", "altmış bin"])
def test_user_daily_token_limit_rejects_invalid_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("AI_USER_DAILY_TOKEN_LIMIT", value)
    with pytest.raises(ValidationError, match="ai_user_daily_token_limit"):
        Settings(_env_file=None)


def test_user_daily_token_limit_accepts_one() -> None:
    assert Settings(_env_file=None, ai_user_daily_token_limit=1).ai_user_daily_token_limit == 1


def test_prod_does_not_require_a_user_daily_token_limit() -> None:
    assert _prod().ai_user_daily_token_limit is None


def test_env_example_lists_the_user_daily_token_limit_empty() -> None:
    env_example = Path(__file__).resolve().parents[3] / ".env.example"
    lines = env_example.read_text(encoding="utf-8").splitlines()
    assert "AI_USER_DAILY_TOKEN_LIMIT=" in lines
