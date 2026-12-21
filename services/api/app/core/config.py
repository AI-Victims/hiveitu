"""Uygulama ayarları.

Yeni bir ortam değişkeni eklerken:
1. Buraya tipli bir alan ekle (varsayılanı güvenli olsun).
2. Kök dizindeki `.env.example` dosyasına açıklamasıyla ekle.
3. Prod'da gerekiyorsa Railway secret'ı olarak tanımlanması için PR açıklamasında belirt.
"""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Yalnızca geliştirme/test varsayılanı; prod'da reddedilir. PyJWT kısa anahtarda uyarı verdiği için
# o da en az 32 bayt.
_DEV_JWT_SECRET = "dev-only-change-me-never-use-in-production"  # noqa: S105
# HS256 anahtarı en az özet uzunluğu kadar olmalı: 256 bit = 32 bayt (RFC 7518 §3.2).
_MIN_JWT_SECRET_BYTES = 32
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}  # noqa: S104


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
    # E-postadaki linklerin (ör. doğrulama) açacağı web uygulamasının adresi, sonda `/` yok.
    web_base_url: str = "http://localhost:5173"

    # --- Veritabanı ---
    database_url: str = "mysql+pymysql://hive:hive@localhost:3306/hiveitu"

    # --- Auth ---
    jwt_secret: str = _DEV_JWT_SECRET
    jwt_access_ttl_minutes: int = 30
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

    # --- Soru önbelleği (bkz. ADR-0006 §7) ---
    # Sabit değil ayar: WBS-6.5 (#36) değerlendirme setinde ayarlar.
    # Aralık dışı bir değerde uygulama açılmaz.
    # Benzer soru isabeti için en düşük kosinüs benzerliği (0–1).
    qcache_similarity_threshold: float = Field(0.90, ge=0, le=1)
    # Benzer soru aramasında bakılan en fazla aday sayısı.
    qcache_top_k: int = Field(3, ge=1)
    # Benzer isabette yeni sorunun sayfalarıyla adayın `page_refs`'i arasındaki en az ortak sayfa.
    qcache_min_page_overlap: int = Field(1, ge=1)

    # --- Dilekçeler (#153; FR-17, FR-46) ---
    # Açılmayan ders dilekçesinin topluluk açması için gereken imza sayısı. Yöneticinin belirlediği
    # değer `petitions_settings` tablosunda (#177); bu ayar yalnızca tabloda değer yokken geçerli.
    # İkisi de yoksa eşik belirlenmemiştir, topluluk açılmaz (UC-06 E1). Geçerli eşiği
    # `petitions.public.get_signature_threshold` verir. 0 ya da negatif değerde uygulama açılmaz.
    petition_signature_threshold: int | None = Field(None, ge=1)

    # --- Moderasyon (ADR-0013; #34, FR-41) ---
    # Aralık dışı bir değerde uygulama açılmaz.
    # AI skoru (0–1) bu değere eşit ya da büyükse öğe işaretlenir (§2.2). Başlangıç değeri; #36
    # değerlendirme setinde ayarlar.
    moderation_flag_threshold: float = Field(0.5, ge=0, le=1)
    # `unchecked` ve takılı `pending` öğeleri yeniden deneyen periyodik işin aralığı, saniye (§3.3).
    moderation_retry_interval_seconds: int = Field(600, ge=60)
    # Periyodik işin bir turda yeniden denediği en fazla öğe sayısı (§3.3).
    moderation_retry_batch_size: int = Field(20, ge=1)
    # Bu süreden (saniye) uzun `pending` kalan öğe takılı sayılır ve yeniden denenir (§3.3).
    moderation_pending_timeout_seconds: int = Field(300, ge=60)

    # --- Periyodik işler (ADR-0012 §2.7; #205) ---
    # FastAPI `lifespan`'indeki `asyncio` döngülerini açar. Varsayılan açık: prod'da unutulmasın.
    # Yerelde `.env.example` kapatır; testlerde `conftest` kapatacak (#34 PR 3b).
    periodic_jobs_enabled: bool = True
    # Biten oturumları silen işin (`delete_finished_sessions`) aralığı, saniye; günde bir.
    session_cleanup_interval_seconds: int = Field(86400, ge=60)

    # --- AI bütçesi (ADR-0013 §3.2, §3.4; NFR-12; #205) ---
    # Tüm modüllerin bir UTC takvim ayındaki input + output token toplamı bu değere ulaşınca
    # moderasyon kontrolü ve yeniden denemeler ay sonuna kadar durur. Boş: sınır yok.
    # NFR-12 bütçesi USD (20 USD/ay); token karşılığı ekip kararıyla Railway'e girilecek.
    # Kullanım `ai_usage.public.monthly_usage` ile ölçülür (#124).
    ai_monthly_token_budget: int | None = Field(None, ge=1)
    # Bir kullanıcının bir UTC gününde slayt cevabı ve dilekçe taslağı için harcayabileceği
    # input + output token (#364). Dolunca 429 `AI_USER_LIMIT_REACHED`; yöneticiler sınırsız,
    # moderasyon sayılmaz. Boş ya da 0: sınır yok (`None`). Aylık bütçenin yerine geçmez.
    ai_user_daily_token_limit: int | None = Field(None, ge=0)

    # --- Build bilgisi (#88) ---
    # Çalışan imajın commit SHA'sı; `/api/v1/health` döndürür, `deploy.yml` deploy sonrası bekler.
    # Sıra: `BUILD_GIT_SHA` (Dockerfile `GIT_SHA` build argümanından imaja gömer; Railway'de bu
    # adla değişken yoktur, servis değişkeni ezemez) → `GIT_SHA` → Railway'in git değişkeni (CLI ile
    # yüklemede boştur). Hiçbiri yoksa `None`. Elle doldurulmaz.
    build_git_sha: str | None = None
    git_sha: str | None = None
    railway_git_commit_sha: str | None = None

    @field_validator(
        "petition_signature_threshold",
        "ai_monthly_token_budget",
        "ai_user_daily_token_limit",
        mode="before",
    )
    @classmethod
    def _empty_value_is_unset(cls, value: object) -> object:
        # `.env.example`'daki boş satır (ör. `PETITION_SIGNATURE_THRESHOLD=`) boş metin gelir.
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("ai_user_daily_token_limit")
    @classmethod
    def _zero_limit_is_unset(cls, value: int | None) -> int | None:
        # 0 da "sınır yok": kullanan kod yalnızca `None`'a bakar.
        return value or None

    @model_validator(mode="after")
    def _resolve_git_sha(self) -> "Settings":
        candidates = (self.build_git_sha, self.git_sha, self.railway_git_commit_sha)
        self.git_sha = next((s for s in ((c or "").strip() for c in candidates) if s), None)
        return self

    @model_validator(mode="after")
    def _guard_prod(self) -> "Settings":
        if self.env != "prod":
            return self
        if self.jwt_secret == _DEV_JWT_SECRET:
            raise ValueError("Prod ortamında JWT_SECRET ayarlanmalı.")
        if len(self.jwt_secret.encode("utf-8")) < _MIN_JWT_SECRET_BYTES:
            raise ValueError(
                f"Prod ortamında JWT_SECRET en az {_MIN_JWT_SECRET_BYTES} bayt olmalı. "
                'Üretmek için: python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )
        # Doğrulama e-postasındaki link bu adresi açar ve token taşır: yerel adres ya da
        # şifresiz bağlantı prod'da kimsenin kayıt olamaması veya token sızması demek.
        url = urlsplit(self.web_base_url)
        if url.scheme != "https" or not url.hostname or url.hostname in _LOCAL_HOSTS:
            raise ValueError(
                "Prod ortamında WEB_BASE_URL web uygulamasının https adresi olmalı "
                "(ör. https://hiveitu.up.railway.app)."
            )
        # Varsayılan `fake`: değişken unutulursa kullanıcıya hatasız sahte AI metni dönerdi (#84).
        if self.llm_primary_provider == "fake":
            raise ValueError(
                "Prod ortamında LLM_PRIMARY_PROVIDER ayarlanmalı (anthropic ya da gemini)."
            )
        # Bütçe boşsa uygulamada sınır yoktur; harcamayı yalnızca Console'daki limit durdurur (#84).
        if self.ai_monthly_token_budget is None:
            raise ValueError(
                "Prod ortamında AI_MONTHLY_TOKEN_BUDGET ayarlanmalı (aylık token sınırı, "
                "ör. 4000000)."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
