import os

# Testler her zaman test ortamında ve sahte AI sağlayıcıyla çalışır (ağ erişimi yok).
os.environ.setdefault("ENV", "test")
os.environ.setdefault("LLM_PRIMARY_PROVIDER", "fake")
# `with TestClient(...)` `lifespan`'i de çalıştırır: periyodik işler testte DB'ye yazmasın.
os.environ.setdefault("PERIODIC_JOBS_ENABLED", "false")

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine, make_url  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402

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
# HTTP istemcisi
# ---------------------------------------------------------------------------
_NO_DB_MESSAGE = (
    "Bu test DB kullanan bir endpoint çağırıyor: test fonksiyonuna `db` fixture'ını ekleyin."
)


def _db_not_requested() -> Session:
    raise RuntimeError(_NO_DB_MESSAGE)


@pytest.fixture
def client(request: pytest.FixtureRequest) -> TestClient:
    """Uygulama istemcisi.

    - Test `db` fixture'ını da kullanıyorsa `get_db` o oturuma bağlanır; endpoint'in
      yazdıkları da test sonunda geri alınır.
    - Kullanmıyorsa `get_db` açık bir `RuntimeError` fırlatır: endpoint `DATABASE_URL`'e
      (dev DB'si dahil) asla bağlanmaz ve geri alınmayan yazılar testler arasına sızmaz.
    """
    app = create_app()
    if "db" in request.fixturenames:
        session: Session = request.getfixturevalue("db")
        app.dependency_overrides[get_db] = lambda: session
    else:
        app.dependency_overrides[get_db] = _db_not_requested
    return TestClient(app)


# F-03 kapsamında eklenecek: user_factory / auth_headers(role=...)
