"""Kullanıcının bugünkü kalan AI hakkı: `GET /api/v1/ai-usage/me` (#403; #364, ADR-0013 §3.4).

Uç, sınır kontrolüyle (`ensure_within_user_limit`) aynı hesabı (`user_daily_quota`) kullanır: iki
yer farklı sayı vermez. Sınır yoksa (ayar boş ya da 0) veya kullanıcı yöneticiyse `limit` ve
`remaining` `null`'dır; `used` ve `resets_at` (bir sonraki UTC gece yarısı) her zaman dolu gelir.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from itertools import count

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult
from app.modules.ai_usage import service
from app.modules.ai_usage.public import (
    AIUserLimitReachedError,
    ensure_within_user_limit,
    record_usage,
    user_daily_quota,
)
from app.modules.auth.public import CurrentUser
from app.modules.users.public import Role, create_user

URL = "/api/v1/ai-usage/me"
NOW = datetime(2026, 12, 15, 21, 30, 0)  # gün dönümüne 9000 sn
RESETS_AT = "2026-12-16T00:00:00Z"
LIMIT = 1000
_emails = count(1)

Actor = Callable[..., tuple[int, TestClient]]


@pytest.fixture(autouse=True)
def _clock_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_now", lambda: NOW)
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", LIMIT)


@pytest.fixture
def actor(client: TestClient, db: Session, make_actor_client) -> Actor:
    """Verilen rollerle bir kullanıcı ve onun istemcisi. `client`, `get_db`'yi `db`'ye bağlar."""

    def _make(*roles: Role) -> tuple[int, TestClient]:
        user = create_user(
            db, email=f"aihak{next(_emails)}@itu.edu.tr", full_name="Öğrenci", password_hash="x"
        )
        db.commit()
        current = CurrentUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=frozenset(roles or {Role.STUDENT}),
            session_id=1,
        )
        return user.id, make_actor_client(current)

    return _make


def _spend(
    db: Session,
    user_id: int,
    tokens: int,
    *,
    module: str = "slides",
    provider: str = "anthropic",
    at: datetime = NOW,
    monkeypatch: pytest.MonkeyPatch | None = None,
) -> None:
    if monkeypatch is not None:
        monkeypatch.setattr(service, "_now", lambda: at)
    result = LLMResult("", provider, "claude-haiku-5-5", input_tokens=tokens, output_tokens=0)
    record_usage(db, result, module=module, operation="op", user_id=user_id)
    db.commit()
    if monkeypatch is not None:
        monkeypatch.setattr(service, "_now", lambda: NOW)


def _me(client: TestClient) -> dict:
    response = client.get(URL)
    assert response.status_code == 200, response.text
    return response.json()


# --- Uç ------------------------------------------------------------------------------------------
def test_with_a_limit_shows_used_and_remaining(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    _spend(db, user_id, 300, module="slides")
    _spend(db, user_id, 50, module="petitions")

    assert _me(client) == {"limit": LIMIT, "used": 350, "remaining": 650, "resets_at": RESETS_AT}


def test_without_records_everything_remains(actor: Actor) -> None:
    _, client = actor()

    assert _me(client) == {"limit": LIMIT, "used": 0, "remaining": LIMIT, "resets_at": RESETS_AT}


def test_remaining_does_not_go_below_zero(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    _spend(db, user_id, LIMIT + 400)

    assert _me(client)["remaining"] == 0


def test_others_moderation_and_fake_records_are_not_counted(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    other_id, _ = actor()
    _spend(db, other_id, 500)
    _spend(db, user_id, 200, module="moderation")
    _spend(db, user_id, 200, provider="fake")

    assert _me(client)["used"] == 0


@pytest.mark.parametrize("unset", [None, 0])
def test_without_a_limit_limit_and_remaining_are_null(
    db: Session, actor: Actor, monkeypatch: pytest.MonkeyPatch, unset: int | None
) -> None:
    # 0'ı Settings doğrulayıcısı `None` yapar; burada ham değerin de `None` sayıldığı sınanır.
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", unset)
    user_id, client = actor()
    _spend(db, user_id, 120)

    assert _me(client) == {"limit": None, "used": 120, "remaining": None, "resets_at": RESETS_AT}


def test_admin_has_no_limit(db: Session, actor: Actor) -> None:
    user_id, client = actor(Role.STUDENT, Role.ADMIN)
    _spend(db, user_id, LIMIT + 1)

    assert _me(client) == {
        "limit": None,
        "used": LIMIT + 1,
        "remaining": None,
        "resets_at": RESETS_AT,
    }


@pytest.mark.parametrize("role", [Role.COMMUNITY_MODERATOR, Role.CLUB_REPRESENTATIVE])
def test_other_roles_see_their_limit(db: Session, actor: Actor, role: Role) -> None:
    user_id, client = actor(role)
    _spend(db, user_id, 10)

    assert _me(client)["remaining"] == LIMIT - 10


def test_anonymous_is_401(db: Session, client: TestClient) -> None:  # noqa: ARG001
    response = client.get(URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"]


def test_yesterdays_usage_is_not_counted(
    db: Session, actor: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, client = actor()
    _spend(db, user_id, 700, at=datetime(2026, 12, 14, 23, 59, 59), monkeypatch=monkeypatch)
    _spend(db, user_id, 100, at=datetime(2026, 12, 15, 0, 0, 0), monkeypatch=monkeypatch)

    assert _me(client)["used"] == 100


def test_resets_at_moves_with_the_utc_day(
    db: Session, actor: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, client = actor()
    _spend(db, user_id, 400)
    monkeypatch.setattr(service, "_now", lambda: datetime(2026, 12, 16, 0, 0, 0))

    assert _me(client) == {
        "limit": LIMIT,
        "used": 0,
        "remaining": LIMIT,
        "resets_at": "2026-12-17T00:00:00Z",
    }


def test_endpoint_is_in_the_contract(openapi_schema: dict) -> None:
    operation = openapi_schema["paths"][URL]["get"]

    assert operation["operationId"] == "ai_usage_get_my_daily_quota"
    assert operation["tags"] == ["ai_usage"]


# --- Uç ile sınır kontrolü aynı sayıyı verir ------------------------------------------------------
STUDENT = frozenset({Role.STUDENT})


def test_one_below_the_limit_both_allow(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    _spend(db, user_id, LIMIT - 1)

    assert _me(client)["remaining"] == 1
    ensure_within_user_limit(db, user_id, STUDENT)  # fırlatmaz


def test_at_the_limit_both_say_full(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    _spend(db, user_id, LIMIT)

    body = _me(client)
    with pytest.raises(AIUserLimitReachedError) as caught:
        ensure_within_user_limit(db, user_id, STUDENT)

    assert body["remaining"] == 0
    resets_at = datetime.fromisoformat(body["resets_at"])
    expected = int((resets_at - NOW.replace(tzinfo=UTC)).total_seconds())
    assert caught.value.details == {"retry_after_seconds": expected}
    assert expected == 9000


def test_quota_function_matches_the_endpoint(db: Session, actor: Actor) -> None:
    user_id, client = actor()
    _spend(db, user_id, 250)

    quota = user_daily_quota(db, user_id, STUDENT)

    assert (quota.limit, quota.used, quota.remaining) == (LIMIT, 250, LIMIT - 250)
    assert quota.resets_at == datetime(2026, 12, 16, tzinfo=UTC)
    assert _me(client)["remaining"] == quota.remaining
    assert quota.resets_at - NOW.replace(tzinfo=UTC) == timedelta(seconds=9000)
