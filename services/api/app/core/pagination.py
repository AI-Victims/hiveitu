"""Cursor (keyset) sayfalama yardımcısı.

Liste endpoint'leri `?cursor=&limit=` alır (bkz. `docs/conventions.md` §3) ve şunu döner:

    {"items": [...], "next_cursor": "eyJ..."}   # next_cursor null ise son sayfa

Cursor istemci için OPAKTIR: içinde son öğenin sıralama değerleri (ör. `created_at`, `id`)
base64url-JSON olarak taşınır. İstemci onu çözmeye çalışmamalı, aynen geri göndermelidir.

Kullanım (router):

    from app.core.pagination import CursorParams, Page, paginate

    @router.get("", response_model=Page[schemas.ItemOut])
    def list_items(
        params: CursorParams = Depends(), db: Session = Depends(get_db)
    ) -> Page[schemas.ItemOut]:
        page = paginate(db, select(Item), params, order_by=(Item.created_at, Item.id))
        return Page[schemas.ItemOut].model_validate(page, from_attributes=True)

Kurallar (ADR-0008):
- `order_by`'ın SON sütunu benzersiz olmalı (genelde `id`). Eşit `created_at` değerleri böyle
  ayrışır ve sayfa sınırında öğe kaybolmaz/tekrarlanmaz. Bu modelden her zaman anlaşılamadığı
  için `paginate` KONTROL ETMEZ: çağıran sağlamalıdır.
- Tüm sıralama sütunları NOT NULL olmalı. Nullable sütun verilirse `paginate` `ValueError`
  fırlatır (`(col, id) < (NULL, 5)` NULL olur ve sonraki sayfa boş gelir).
- Cursor'daki her değer sütunun tipine uymalı; uymuyorsa (ör. tarih sütununa metin)
  `400 INVALID_CURSOR`.
- Tüm sütunlar aynı yönde sıralanır (`descending=True` → en yeni önce).
- `stmt` üzerindeki mevcut ORDER BY / LIMIT yok sayılır; `paginate` kendisi uygular.
"""

import base64
import binascii
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Select, tuple_
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.errors import BadRequestError

DEFAULT_LIMIT = 20
MAX_LIMIT = 100

INVALID_CURSOR = "INVALID_CURSOR"
_INVALID_CURSOR_MESSAGE = "Sayfa imleci geçersiz."


# ---------------------------------------------------------------------------
# İstek / yanıt
# ---------------------------------------------------------------------------
class CursorParams:
    """FastAPI bağımlılığı: `params: CursorParams = Depends()`."""

    def __init__(
        self,
        cursor: str | None = Query(
            default=None,
            description="Önceki yanıttaki `next_cursor`. İlk sayfa için boş bırakın.",
        ),
        limit: int = Query(
            default=DEFAULT_LIMIT,
            ge=1,
            le=MAX_LIMIT,
            description=f"Sayfa başına öğe sayısı (en fazla {MAX_LIMIT}).",
        ),
    ) -> None:
        self.cursor = cursor or None
        self.limit = limit


class Page[T](BaseModel):
    """Sayfalı liste yanıtı. `next_cursor` null ise başka sayfa yoktur."""

    model_config = ConfigDict(from_attributes=True)

    items: list[T]
    next_cursor: str | None = None


@dataclass(frozen=True)
class CursorPage[T]:
    """`paginate` sonucu (ORM nesneleri). Yanıt için `Page[Schema].model_validate(...)`."""

    items: list[T]
    next_cursor: str | None


# ---------------------------------------------------------------------------
# Cursor kodlama
# ---------------------------------------------------------------------------
def _invalid_cursor() -> BadRequestError:
    return BadRequestError(INVALID_CURSOR, _INVALID_CURSOR_MESSAGE)


def _encode_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return {"dt": value.isoformat()}
    if value is None or isinstance(value, bool | int | float | str):
        return value
    raise TypeError(f"Cursor'da desteklenmeyen değer tipi: {type(value).__name__}")


def _decode_value(raw: Any) -> Any:
    if isinstance(raw, dict):
        if set(raw) != {"dt"} or not isinstance(raw["dt"], str):
            raise _invalid_cursor()
        try:
            return datetime.fromisoformat(raw["dt"])
        except ValueError as exc:
            raise _invalid_cursor() from exc
    if raw is None or isinstance(raw, bool | int | float | str):
        return raw
    raise _invalid_cursor()


def encode_cursor(values: Sequence[Any]) -> str:
    payload = json.dumps([_encode_value(v) for v in values], separators=(",", ":"))
    return base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")


def _reject_constant(name: str) -> Any:
    # `json.loads` NaN/Infinity/-Infinity'yi kabul eder; MySQL sürücüsü bunlarda 500'e yol açar.
    raise ValueError(f"Cursor'da sonlu olmayan sayı: {name}")


def decode_cursor(cursor: str, *, expected_len: int) -> list[Any]:
    """Cursor'ı çözer. Bozuksa `BadRequestError(INVALID_CURSOR)` fırlatır."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = json.loads(
            base64.urlsafe_b64decode(padded.encode("ascii")), parse_constant=_reject_constant
        )
    except (binascii.Error, UnicodeError, ValueError) as exc:
        raise _invalid_cursor() from exc
    if not isinstance(raw, list) or len(raw) != expected_len:
        raise _invalid_cursor()
    return [_decode_value(v) for v in raw]


# ---------------------------------------------------------------------------
# Sorgu
# ---------------------------------------------------------------------------
def _matches_column_type(column: InstrumentedAttribute[Any], value: Any) -> bool:
    """Cursor'dan çözülen `value` sütunun Python tipine uyuyor mu?"""
    try:
        expected = column.type.python_type
    except NotImplementedError:  # tipi bilinmeyen özel sütun: kontrol edilemez
        return True
    if value is None:  # sıralama sütunları NOT NULL olmak zorunda
        return False
    if isinstance(value, bool) or expected is bool:  # bool, int'in alt sınıfıdır
        return isinstance(value, bool) and expected is bool
    if expected is float:
        return isinstance(value, int | float)
    return isinstance(value, expected)


def paginate(
    db: Session,
    stmt: Select[Any],
    params: CursorParams,
    *,
    order_by: Sequence[InstrumentedAttribute[Any]],
    descending: bool = True,
) -> CursorPage[Any]:
    """`stmt` (tek ORM varlığı seçen bir `select`) üzerinde keyset sayfalama uygular."""
    if not order_by:
        raise ValueError("order_by en az bir sütun içermeli (son sütun benzersiz olmalı).")

    columns = list(order_by)
    nullable = [c.key for c in columns if getattr(c.expression, "nullable", False)]
    if nullable:
        raise ValueError(
            f"Sıralama sütunları NOT NULL olmalı; nullable sütun: {', '.join(nullable)}. "
            "NULL değerli satırlar sayfa sınırında atlanır."
        )
    stmt = stmt.order_by(None).limit(None)

    if params.cursor is not None:
        values = decode_cursor(params.cursor, expected_len=len(columns))
        if not all(_matches_column_type(c, v) for c, v in zip(columns, values, strict=True)):
            raise _invalid_cursor()
        # Sağ taraf düz tuple: bind parametreleri sol taraftaki sütun tiplerini alır.
        key = tuple_(*columns)
        bound = tuple(values)
        stmt = stmt.where(key < bound if descending else key > bound)

    ordering = [c.desc() if descending else c.asc() for c in columns]
    rows = list(db.scalars(stmt.order_by(*ordering).limit(params.limit + 1)))

    has_more = len(rows) > params.limit
    items = rows[: params.limit]
    next_cursor = None
    if has_more:
        last = items[-1]
        next_cursor = encode_cursor([getattr(last, c.key) for c in columns])
    return CursorPage(items=items, next_cursor=next_cursor)
