"""Uygulama ayarları.

Yeni bir ortam değişkeni eklerken:
1. Buraya tipli bir alan ekle (varsayılanı güvenli olsun).
2. Kök dizindeki `.env.example` dosyasına açıklamasıyla ekle.
3. Prod'da gerekiyorsa Railway secret'ı olarak tanımlanması için PR açıklamasında belirt.
"""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_JWT_SECRET = "dev-only-change-me"  # noqa: S105 - yalnızca geliştirme varsayılanı


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # services/api içinden veya repo kökünden çalıştırılabilsin diye iki konum.
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Genel ---
    env: Literal["dev", "test", "prod"] = "dev"
    app_name: str = "HiveITU API"
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8081"]

    # --- Veritabanı ---
    database_url: str = "mysql+pymysql://hive:hive@localhost:3306/hiveitu"

    # --- Auth ---
    jwt_secret: str = _DEV_JWT_SECRET
    jwt_access_ttl_minutes: int = 30
    jwt_refresh_ttl_days: int = 14
    allowed_email_domain: str = "itu.edu.tr"

    # --- E-posta (Brevo) ---
    brevo_api_key: str = ""
    email_from: str = "no-reply@hiveitu.app"

    # --- AI (bkz. ADR-0004) ---
    llm_primary_provider: Literal["anthropic", "gemini", "fake"] = "fake"
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    chroma_path: str = "./data/chroma"

    @model_validator(mode="after")
    def _guard_prod(self) -> "Settings":
        if self.env == "prod" and self.jwt_secret == _DEV_JWT_SECRET:
            raise ValueError("Prod ortamında JWT_SECRET ayarlanmalı.")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
