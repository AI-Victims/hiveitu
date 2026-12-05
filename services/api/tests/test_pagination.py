"""Cursor sayfalama ve test DB fixture testleri (F-02).

Aynı senaryolar iki yerde koşar:
- Bellek içi SQLite: keyset mantığı, MySQL olmadan da (işaretsiz).
- MySQL (`db` marker'ı): gerçek hedef veritabanı + transaction/rollback izolasyonu (CI).
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy import DateTime, Engine, String, create_engine, func, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool

from app.core.errors import BadRequestError, register_error_handlers
from app.core.pagination import (
    DEFAULT_LIMIT,
    INVALID_CURSOR,
    CursorParams,
    Page,
    decode_cursor,
    encode_cursor,
    paginate,
)
from app.db.session import get_db

TABLE = "_f02_pagination_items"


# Uygulama metadata'sından bağımsız: Alembic/autogenerate bu tabloyu görmez.
class _TestBase(DeclarativeBase):
    pass


class Item(_TestBase):
    __tablename__ = TABLE

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(50))  # nullable: sıralamada yasak


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


# MySQL DATETIME tz saklamaz; karşılaştırmalar tutarlı olsun diye naive UTC kullanılır.
T0 = datetime(2026, 1, 1, 12, 0, 0)
# İki çift aynı created_at: sayfa sınırında id ile ayrışmalı.
SEED = [
    (1, T0),
    (2, T0 + timedelta(minutes=1)),
    (3, T0 + timedelta(minutes=1)),
    (4, T0 + timedelta(minutes=2)),
    (5, T0 + timedelta(minutes=2)),
]
EXPECTED_DESC = [5, 4, 3, 2, 1]
EXPECTED_ASC = [1, 2, 3, 4, 5]


def _seed(session: Session) -> None:
    session.add_all(Item(id=i, name=f"item-{i}", created_at=ts) for i, ts in SEED)
    session.flush()


def _params(cursor: str | None = None, limit: int = DEFAULT_LIMIT) -> CursorParams:
    return CursorParams(cursor=cursor, limit=limit)


def _walk(session: Session, *, limit: int, descending: bool) -> tuple[list[int], list[int]]:
    """Tüm sayfaları gezer → (sırayla id'ler, sayfa boyutları)."""
    ids: list[int] = []
    sizes: list[int] = []
    cursor: str | None = None
    for _ in range(20):  # sonsuz döngü koruması
        page = paginate(
            session,
            select(Item),
            _params(cursor, limit),
            order_by=(Item.created_at, Item.id),
            descending=descending,
        )
        ids += [item.id for item in page.items]
        sizes.append(len(page.items))
        cursor = page.next_cursor
        if cursor is None:
            return ids, sizes
    raise AssertionError("Sayfalama bitmedi")


# ---------------------------------------------------------------------------
# Ortak senaryolar (SQLite ve MySQL)
# ---------------------------------------------------------------------------
def check_walk_descending(session: Session) -> None:
    _seed(session)
    assert _walk(session, limit=2, descending=True) == (EXPECTED_DESC, [2, 2, 1])


def check_walk_ascending(session: Session) -> None:
    _seed(session)
    assert _walk(session, limit=2, descending=False) == (EXPECTED_ASC, [2, 2, 1])


def check_exact_fit_has_no_next_page(session: Session) -> None:
    _seed(session)
    page = paginate(session, select(Item), _params(limit=5), order_by=(Item.created_at, Item.id))
    assert [i.id for i in page.items] == EXPECTED_DESC
    assert page.next_cursor is None


def check_empty(session: Session) -> None:
    page = paginate(session, select(Item), _params(), order_by=(Item.id,))
    assert page.items == []
    assert page.next_cursor is None


def check_respects_filters_and_ignores_existing_order(session: Session) -> None:
    _seed(session)
    stmt = select(Item).where(Item.id != 4).order_by(Item.name).limit(1)
    page = paginate(session, stmt, _params(limit=10), order_by=(Item.id,))
    assert [i.id for i in page.items] == [5, 3, 2, 1]


SCENARIOS = [
    check_walk_descending,
    check_walk_ascending,
    check_exact_fit_has_no_next_page,
    check_empty,
    check_respects_filters_and_ignores_existing_order,
]


# ---------------------------------------------------------------------------
# SQLite (yerel, MySQL gerektirmez)
# ---------------------------------------------------------------------------
@pytest.fixture
def sqlite_session() -> Iterator[Session]:
    # StaticPool: TestClient sync endpoint'leri başka thread'de çalıştırır; tek bağlantı paylaşılır.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    _TestBase.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda f: f.__name__)
def test_paginate_sqlite(sqlite_session: Session, scenario) -> None:
    scenario(sqlite_session)


# ---------------------------------------------------------------------------
# Cursor kodlama
# ---------------------------------------------------------------------------
def test_cursor_roundtrip() -> None:
    values = [datetime(2026, 5, 1, 8, 30, tzinfo=UTC), 42, "abc", None, 1.5, True]
    cursor = encode_cursor(values)
    assert "=" not in cursor
    assert decode_cursor(cursor, expected_len=len(values)) == values


def test_encode_cursor_rejects_unknown_type() -> None:
    with pytest.raises(TypeError):
        encode_cursor([object()])


@pytest.mark.parametrize(
    "cursor",
    [
        "%%%",  # base64 değil
        encode_cursor([1, 2])[:-3] + "!!!",  # bozulmuş
        "bm90LWpzb24",  # base64("not-json")
        "eyJhIjoxfQ",  # base64('{"a":1}') — liste değil
        encode_cursor([1]),  # yanlış uzunluk
        "W3siZHQiOiJ4In0sMV0",  # base64('[{"dt":"x"},1]') — tarih değil
        "W3siYSI6MX0sMV0",  # base64('[{"a":1},1]') — bilinmeyen etiket
        "W1sxXSwxXQ",  # base64('[[1],1]') — iç içe liste
    ],
)
def test_decode_cursor_rejects_invalid(cursor: str) -> None:
    with pytest.raises(BadRequestError) as exc_info:
        decode_cursor(cursor, expected_len=2)
    assert exc_info.value.code == INVALID_CURSOR
    assert exc_info.value.status_code == 400


NON_FINITE_CURSORS = [
    encode_cursor([float("nan"), 1]),  # '[NaN,1]'
    encode_cursor([1, float("inf")]),  # '[1,Infinity]'
    encode_cursor([float("-inf"), 1]),  # '[-Infinity,1]'
]


@pytest.mark.parametrize("cursor", NON_FINITE_CURSORS, ids=["nan", "inf", "-inf"])
def test_decode_cursor_rejects_non_finite_numbers(cursor: str) -> None:
    with pytest.raises(BadRequestError) as exc_info:
        decode_cursor(cursor, expected_len=2)
    assert exc_info.value.code == INVALID_CURSOR


def test_paginate_requires_order_by(sqlite_session: Session) -> None:
    with pytest.raises(ValueError, match="order_by"):
        paginate(sqlite_session, select(Item), _params(), order_by=())


def test_paginate_rejects_nullable_sort_column(sqlite_session: Session) -> None:
    # NULL içeren sütunda `(col, id) < (NULL, 5)` NULL olur: sayfalar boş gelir / satır atlanır.
    with pytest.raises(ValueError, match="note"):
        paginate(sqlite_session, select(Item), _params(), order_by=(Item.note, Item.id))


# ---------------------------------------------------------------------------
# HTTP katmanı (CursorParams + Page + hata zarfı)
# ---------------------------------------------------------------------------
def _items_client(session: Session) -> TestClient:
    """`/items` listesini `session` üzerinde sunan küçük uygulama (veri tohumlanmış)."""
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/items", response_model=Page[ItemOut])
    def list_items(
        params: CursorParams = Depends(), db: Session = Depends(get_db)
    ) -> Page[ItemOut]:
        page = paginate(db, select(Item), params, order_by=(Item.created_at, Item.id))
        return Page[ItemOut].model_validate(page, from_attributes=True)

    _seed(session)
    app.dependency_overrides[get_db] = lambda: session
    return TestClient(app)


@pytest.fixture
def http_client(sqlite_session: Session) -> TestClient:
    return _items_client(sqlite_session)


def test_http_pages_through_items(http_client: TestClient) -> None:
    first = http_client.get("/items", params={"limit": 3})
    assert first.status_code == 200
    body = first.json()
    assert body["items"] == [{"id": i, "name": f"item-{i}"} for i in (5, 4, 3)]
    assert isinstance(body["next_cursor"], str)

    second = http_client.get("/items", params={"limit": 3, "cursor": body["next_cursor"]})
    assert second.status_code == 200
    assert [i["id"] for i in second.json()["items"]] == [2, 1]
    assert second.json()["next_cursor"] is None


def test_http_default_limit_and_empty_cursor(http_client: TestClient) -> None:
    response = http_client.get("/items", params={"cursor": ""})
    assert response.status_code == 200
    assert len(response.json()["items"]) == 5


@pytest.mark.parametrize("limit", [0, -1, 101, "abc"])
def test_http_limit_out_of_range(http_client: TestClient, limit) -> None:
    response = http_client.get("/items", params={"limit": limit})
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"]["fields"][0]["loc"] == ["query", "limit"]


def test_http_limit_max_is_allowed(http_client: TestClient) -> None:
    assert http_client.get("/items", params={"limit": 100}).status_code == 200


def test_http_invalid_cursor(http_client: TestClient) -> None:
    response = http_client.get("/items", params={"cursor": "bozuk"})
    assert response.status_code == 400
    assert response.json() == {
        "error": {"code": INVALID_CURSOR, "message": "Sayfa imleci geçersiz.", "details": {}}
    }


# ---------------------------------------------------------------------------
# MySQL (`db` marker'ı: CI'da ve `verify.py --db` ile koşar)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def mysql_table(db_engine: Engine) -> Iterator[None]:
    # DDL MySQL'de örtük commit yapar → test transaction'ının DIŞINDA, modül başına bir kez.
    _TestBase.metadata.drop_all(db_engine)
    _TestBase.metadata.create_all(db_engine)
    yield
    _TestBase.metadata.drop_all(db_engine)


@pytest.mark.db
@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda f: f.__name__)
def test_paginate_mysql(mysql_table: None, db: Session, scenario) -> None:
    scenario(db)


# Sıralama (created_at: datetime, id: int) için sütun tipine uymayan değerler.
WRONG_TYPE_CURSORS = {
    "text-for-datetime": encode_cursor(["2026-01-01 12:00:00", 3]),
    "int-for-datetime": encode_cursor([1, 3]),
    "text-for-int": encode_cursor([T0, "3"]),
    "bool-for-int": encode_cursor([T0, True]),
    "float-for-int": encode_cursor([T0, 2.5]),
    "null-for-int": encode_cursor([T0, None]),
    "null-for-datetime": encode_cursor([None, 3]),
}


@pytest.mark.db
@pytest.mark.parametrize(
    "cursor",
    NON_FINITE_CURSORS + list(WRONG_TYPE_CURSORS.values()),
    ids=["nan", "inf", "-inf", *WRONG_TYPE_CURSORS],
)
def test_http_rejects_bad_cursor_values_mysql(mysql_table: None, db: Session, cursor: str) -> None:
    # Bozuk değer MySQL'e ulaşırsa 500 olur; 400 INVALID_CURSOR beklenir.
    response = _items_client(db).get("/items", params={"cursor": cursor})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == INVALID_CURSOR


@pytest.mark.db
def test_db_fixture_starts_empty_and_isolates_commits(
    mysql_table: None, db: Session, db_engine: Engine
) -> None:
    # Önceki testlerin yazdıkları geri alınmış olmalı.
    assert db.scalar(select(func.count()).select_from(Item)) == 0

    _seed(db)
    db.commit()  # yalnızca SAVEPOINT'i kapatır; dış transaction açık kalır
    assert db.scalar(select(func.count()).select_from(Item)) == len(SEED)

    # Başka bir bağlantı, test transaction'ı geri alınacağı için veriyi görmemeli.
    with db_engine.connect() as other:
        assert other.scalar(text(f"SELECT COUNT(*) FROM {TABLE}")) == 0  # noqa: S608


@pytest.mark.db
def test_db_fixture_survives_rollback_in_code(mysql_table: None, db: Session) -> None:
    _seed(db)
    db.rollback()  # servis kodunda rollback olsa bile oturum kullanılabilir kalmalı
    assert db.scalar(select(func.count()).select_from(Item)) == 0
    db.add(Item(id=99, name="after-rollback", created_at=T0))
    db.flush()
    assert db.scalar(select(func.count()).select_from(Item)) == 1


@pytest.mark.db
def test_client_uses_test_session(db: Session, client: TestClient) -> None:
    override = client.app.dependency_overrides[get_db]  # type: ignore[attr-defined]
    assert override() is db


def test_client_without_db_fixture_refuses_database(client: TestClient) -> None:
    # `db` istenmediyse endpoint DATABASE_URL'e bağlanmamalı; açık bir hatayla düşmeli.
    @client.app.get("/_needs_db")  # type: ignore[attr-defined]
    def needs_db(session: Session = Depends(get_db)) -> dict[str, bool]:
        return {"ok": session is not None}

    with pytest.raises(RuntimeError, match="`db` fixture'ını ekleyin"):
        client.get("/_needs_db")
