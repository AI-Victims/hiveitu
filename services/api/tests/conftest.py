import os

# Testler her zaman test ortamında ve sahte AI sağlayıcıyla çalışır (ağ erişimi yok).
os.environ.setdefault("ENV", "test")
os.environ.setdefault("LLM_PRIMARY_PROVIDER", "fake")
# `with TestClient(...)` `lifespan`'i de çalıştırır: periyodik işler testte DB'ye yazmasın.
os.environ.setdefault("PERIODIC_JOBS_ENABLED", "false")

import copy  # noqa: E402
import itertools  # noqa: E402
from collections.abc import Callable, Iterator  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, make_url  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.modules.auth import security as auth_security  # noqa: E402
from app.modules.auth import service as auth_service  # noqa: E402
from app.modules.auth.public import CurrentUser, get_current_user  # noqa: E402

API_DIR = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# `db` marker'ı
# ---------------------------------------------------------------------------
# MySQL gerektiren testler `db` ile işaretlenir. `db` / `db_engine` fixture'ını kullanan
# testler OTOMATİK işaretlenir (unutulmasın diye).
#   - CI:                     `pytest --cov`            → DB testleri DAHİL (zorunlu)
#   - Yerel, MySQL yok:       `pytest -m "not db"`      → DB testleri seçim dışı (skip DEĞİL)
#   - Yerel, MySQL var:       `pytest`                  → hepsi
# MySQL erişilemezken DB testi çalıştırılırsa test SKIP EDİLMEZ, açık bir hatayla düşer.

_DB_FIXTURES = {"db", "db_engine"}

_LOCAL_DB_HELP = (
    "MySQL test veritabanı gerekiyor. Yerel kurulum (tek seferlik):\n"
    "  docker compose up -d db\n"
    '  docker compose exec db mysql -uroot -proot -e "CREATE DATABASE IF NOT EXISTS '
    "hiveitu_test; GRANT ALL ON hiveitu_test.* TO 'hive'@'%';\"\n"
    "  DATABASE_URL=mysql+pymysql://hive:hive@localhost:3306/hiveitu_test\n"
    'MySQL yoksa DB testlerini seçim dışı bırakın: pytest -m "not db"'
)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "db: MySQL test DB'si gerektirir (CI'da ve `verify.py --db` ile koşar)"
    )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if _DB_FIXTURES & set(getattr(item, "fixturenames", ())):
            item.add_marker(pytest.mark.db)


# ---------------------------------------------------------------------------
# Test DB fixture'ları
# ---------------------------------------------------------------------------
def _upgrade_schema() -> None:
    """Şemayı migration'larla kurar (idempotent). `alembic/env.py` DATABASE_URL'i kullanır.

    `alembic.ini` dosyası bilerek yüklenmez: içindeki `fileConfig` mevcut logger'ları
    kapatıp diğer testlerin log yakalamasını bozar.
    """
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def db_engine() -> Iterator[Engine]:
    url = make_url(get_settings().database_url)
    if not (url.database or "").endswith("_test"):
        pytest.fail(
            f"Testler yalnızca adı '_test' ile biten bir veritabanında çalışır "
            f"(şu an: '{url.database}'). Dev verisini korumak için durduruldu.\n{_LOCAL_DB_HELP}",
            pytrace=False,
        )
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect():
            pass
    except OperationalError as exc:
        engine.dispose()
        pytest.fail(
            f"MySQL'e bağlanılamadı ({url.host}:{url.port}/{url.database}): "
            f"{exc.orig}\n{_LOCAL_DB_HELP}",
            pytrace=False,
        )
    _upgrade_schema()
    yield engine
    engine.dispose()


@pytest.fixture
def db(db_engine: Engine) -> Iterator[Session]:
    """Her test için izole oturum: test sonunda HER ŞEY geri alınır.

    Dış transaction bağlantı üzerinde açılır; oturumdaki `commit()` çağrıları yalnızca
    SAVEPOINT'i kapatır (`join_transaction_mode="create_savepoint"`). Not: MySQL'de DDL
    (CREATE/ALTER/DROP) örtük commit yapar; testlerde DDL çalıştırmayın.
    """
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


# ---------------------------------------------------------------------------
# Şifre hash'leme (tüm testlerde hızlı scrypt; prod testi monkeypatch.undo ile)
# ---------------------------------------------------------------------------
_FAST_SCRYPT_PARAMS = auth_security.ScryptParams(n=2**10, r=1, p=1)


def _build_fast_dummy_hash() -> str:
    original = auth_security.PASSWORD_HASH_PARAMS
    auth_security.PASSWORD_HASH_PARAMS = _FAST_SCRYPT_PARAMS
    try:
        return auth_security.hash_password("hiveitu-olmayan-kullanici")
    finally:
        auth_security.PASSWORD_HASH_PARAMS = original


_FAST_DUMMY_HASH = _build_fast_dummy_hash()


@pytest.fixture(autouse=True)
def fast_password_hashing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Testlerde scrypt maliyetini düşürür (~0,55 ms vs prod ~305 ms).

    Prod parametreleri `tests/modules/auth/test_auth_security.py` içinde
    `monkeypatch.undo()` ile ayrıca doğrulanır.
    """
    monkeypatch.setattr(auth_security, "PASSWORD_HASH_PARAMS", _FAST_SCRYPT_PARAMS)
    monkeypatch.setattr(auth_service, "_DUMMY_PASSWORD_HASH", _FAST_DUMMY_HASH)


# ---------------------------------------------------------------------------
# Paylaşılan FastAPI uygulaması ve HTTP istemcileri
# ---------------------------------------------------------------------------
_NO_DB_MESSAGE = (
    "Bu test DB kullanan bir endpoint çağırıyor: test fonksiyonuna `db` fixture'ını ekleyin."
)
_ACTOR_HEADER = "X-Test-Actor"
_TEST_BEARER = HTTPBearer(auto_error=False)


def _db_not_requested() -> Session:
    raise RuntimeError(_NO_DB_MESSAGE)


@pytest.fixture(scope="session")
def _shared_app() -> FastAPI:
    """Tüm test oturumu boyunca tek `create_app()` kurulumu."""
    return create_app()


@pytest.fixture(scope="session")
def _openapi_schema(_shared_app: FastAPI) -> dict[str, Any]:
    """Oturum başına bir kez üretilen ham OpenAPI şeması."""
    return _shared_app.openapi()


@pytest.fixture
def openapi_schema(_openapi_schema: dict[str, Any]) -> dict[str, Any]:
    """Her test için izole OpenAPI şeması kopyası (mutasyonlar testler arasına sızmaz)."""
    return copy.deepcopy(_openapi_schema)


def _reset_app_state(app: FastAPI, base_route_count: int) -> None:
    app.dependency_overrides.clear()
    if hasattr(app.state, "auth_rate_limiter"):
        delattr(app.state, "auth_rate_limiter")
    if len(app.router.routes) != base_route_count:
        del app.router.routes[base_route_count:]
        app.openapi_schema = None


@pytest.fixture
def test_app(_shared_app: FastAPI) -> Iterator[FastAPI]:
    """Her test için temiz `dependency_overrides` ve `app.state` ile paylaşılan uygulama."""
    base_routes = len(_shared_app.router.routes)
    _reset_app_state(_shared_app, base_routes)
    try:
        yield _shared_app
    finally:
        _reset_app_state(_shared_app, base_routes)


@pytest.fixture
def make_actor_client(test_app: FastAPI) -> Callable[[CurrentUser | None], TestClient]:
    """Paylaşılan `test_app` üzerinde aynı testte birden fazla kullanıcı için istemci üretir.

    Her kullanıcı istemcisi benzersiz `X-Test-Actor` başlığı taşır. Başlık yoksa (ör. `anonymous`
    veya kök `client`) gerçek `get_current_user`'a düşer, böylece 401/JWT kontrolleri aynı testte
    birlikte çalışır.
    """
    actors: dict[str, CurrentUser] = {}
    counter = itertools.count(1)

    def _resolve_actor(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(_TEST_BEARER),
        db: Session = Depends(get_db),
    ) -> CurrentUser:
        actor_key = request.headers.get(_ACTOR_HEADER)
        if actor_key is not None and actor_key in actors:
            return actors[actor_key]
        return get_current_user(credentials=credentials, db=db)

    test_app.dependency_overrides[get_current_user] = _resolve_actor

    def _make(actor: CurrentUser | None) -> TestClient:
        if actor is None:
            return TestClient(test_app)
        key = str(next(counter))
        actors[key] = actor
        return TestClient(test_app, headers={_ACTOR_HEADER: key})

    return _make


@pytest.fixture
def client(request: pytest.FixtureRequest, test_app: FastAPI) -> TestClient:
    """Uygulama istemcisi.

    - Test `db` fixture'ını da kullanıyorsa `get_db` o oturuma bağlanır; endpoint'in
      yazdıkları da test sonunda geri alınır.
    - Kullanmıyorsa `get_db` açık bir `RuntimeError` fırlatır: endpoint `DATABASE_URL`'e
      (dev DB'si dahil) asla bağlanmaz ve geri alınmayan yazılar testler arasına sızmaz.
    """
    if "db" in request.fixturenames:
        session: Session = request.getfixturevalue("db")
        test_app.dependency_overrides[get_db] = lambda: session
    else:
        test_app.dependency_overrides[get_db] = _db_not_requested
    return TestClient(test_app)


# F-03 kapsamında eklenecek: user_factory / auth_headers(role=...)
