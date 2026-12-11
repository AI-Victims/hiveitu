"""Mobil-Web tek kullanımlık Auth Handoff testleri (T-11.1, ADR-0003, #10)."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.main import create_app
from app.modules.auth import clock, schemas, service
from app.modules.auth import models as auth_models
from app.modules.auth import public as auth_public
from app.modules.auth.security import decode_access_token, hash_password, hash_token
from app.modules.users.public import (
    User,
    UserStatus,
    create_user,
    mark_email_verified,
    set_user_status,
)


# --- Başarılı akış ve oturum bağımsızlığı --------------------------------------
def test_handoff_and_exchange_issues_usable_web_session(auth, frozen_clock) -> None:
    mobile = auth.verified_user(client="mobile")

    handoff_res = auth.handoff(mobile["access_token"])
    assert handoff_res.status_code == 201
    handoff = handoff_res.json()
    assert isinstance(handoff["handoff_code"], str) and handoff["handoff_code"]
    assert handoff["expires_in"] == 60
    expected_code_exp = (frozen_clock() + timedelta(seconds=60)).replace(tzinfo=UTC)
    assert datetime.fromisoformat(handoff["expires_at"]) == expected_code_exp

    exchange_res = auth.exchange_handoff(handoff["handoff_code"])
    assert exchange_res.status_code == 200
    web = exchange_res.json()
    assert web["token_type"] == "bearer"
    assert web["access_token"] and web["access_token"] != mobile["access_token"]
    assert web["refresh_token"] and web["refresh_token"] != mobile["refresh_token"]
    assert web["expires_in"] == 30 * 60
    expected_web_exp = (frozen_clock() + timedelta(days=1)).replace(tzinfo=UTC)
    assert datetime.fromisoformat(web["session_expires_at"]) == expected_web_exp

    whoami = auth.whoami(web["access_token"])
    assert whoami.status_code == 200
    assert whoami.json()["email"] == auth.EMAIL

    # WebView yenilemesi mobil oturumun refresh token rotasyonunu bozmamalı (ADR-0007 §1.5).
    assert auth.refresh(web["refresh_token"]).status_code == 200
    assert auth.refresh(mobile["refresh_token"]).status_code == 200


# --- Süre, tek kullanım ve geçersiz kodlar ------------------------------------
def test_handoff_code_is_valid_at_59s_and_expired_at_60s(auth, frozen_clock) -> None:
    mobile = auth.verified_user(client="mobile")
    first = auth.handoff(mobile["access_token"]).json()["handoff_code"]
    second = auth.handoff(mobile["access_token"]).json()["handoff_code"]

    frozen_clock.advance(seconds=59)
    assert auth.exchange_handoff(first).status_code == 200

    frozen_clock.advance(seconds=1)  # tam 60. saniye: süresi dolmuş olmalı
    expired = auth.exchange_handoff(second)
    assert expired.status_code == 401
    assert auth.code(expired) == "INVALID_HANDOFF_CODE"


def test_handoff_code_is_single_use(auth) -> None:
    mobile = auth.verified_user(client="mobile")
    code = auth.handoff(mobile["access_token"]).json()["handoff_code"]

    assert auth.exchange_handoff(code).status_code == 200

    second = auth.exchange_handoff(code)
    assert second.status_code == 401
    assert auth.code(second) == "INVALID_HANDOFF_CODE"


def test_handoff_exchange_rejects_unknown_code(auth) -> None:
    response = auth.exchange_handoff("uydurma-handoff-kodu")

    assert response.status_code == 401
    assert auth.code(response) == "INVALID_HANDOFF_CODE"


# --- Yetkilendirme, oturum ve kullanıcı durumu --------------------------------
def test_handoff_requires_authentication(auth, api, frozen_clock) -> None:
    unauth = api.post(f"{auth.API}/auth/handoff")
    assert unauth.status_code == 401
    assert auth.code(unauth) == "UNAUTHORIZED"

    bad = api.post(f"{auth.API}/auth/handoff", headers=auth.bearer("bozuk-token"))
    assert bad.status_code == 401
    assert auth.code(bad) == "INVALID_TOKEN"

    tokens = auth.verified_user(client="mobile")
    frozen_clock.advance(minutes=31)
    expired = auth.handoff(tokens["access_token"])
    assert expired.status_code == 401
    assert auth.code(expired) == "TOKEN_EXPIRED"

    refreshed = auth.refresh(tokens["refresh_token"]).json()
    assert auth.logout(refreshed["access_token"]).status_code == 204
    logged_out = auth.handoff(refreshed["access_token"])
    assert logged_out.status_code == 401
    assert auth.code(logged_out) == "SESSION_EXPIRED"


def test_handoff_rejects_suspended_user(auth, db: Session) -> None:
    tokens = auth.verified_user(client="mobile")
    set_user_status(db, auth.user_id(tokens["access_token"]), UserStatus.SUSPENDED)

    response = auth.handoff(tokens["access_token"])

    assert response.status_code == 403
    assert auth.code(response) == "ACCOUNT_SUSPENDED"


def test_exchange_fails_if_source_session_logged_out_before_exchange(auth) -> None:
    tokens = auth.verified_user(client="mobile")
    code = auth.handoff(tokens["access_token"]).json()["handoff_code"]
    assert auth.logout(tokens["access_token"]).status_code == 204

    response = auth.exchange_handoff(code)

    assert response.status_code == 401
    assert auth.code(response) == "SESSION_EXPIRED"


def test_exchange_fails_if_user_suspended_before_exchange(auth, db: Session) -> None:
    tokens = auth.verified_user(client="mobile")
    user_id = auth.user_id(tokens["access_token"])
    code = auth.handoff(tokens["access_token"]).json()["handoff_code"]
    set_user_status(db, user_id, UserStatus.SUSPENDED)

    response = auth.exchange_handoff(code)

    assert response.status_code == 403
    assert auth.code(response) == "ACCOUNT_SUSPENDED"


def test_exchanged_session_expiry_does_not_exceed_source_session(auth, frozen_clock) -> None:
    web = auth.verified_user(client="web")
    frozen_clock.advance(hours=20)  # kaynak oturumun bitmesine 4 saat kaldı
    refreshed = auth.refresh(web["refresh_token"]).json()

    code = auth.handoff(refreshed["access_token"]).json()["handoff_code"]
    exchanged = auth.exchange_handoff(code)

    assert exchanged.status_code == 200
    assert datetime.fromisoformat(exchanged.json()["session_expires_at"]) == datetime.fromisoformat(
        web["session_expires_at"]
    )


# --- Girdi doğrulama ve saklama güvenliği -------------------------------------
@pytest.mark.parametrize("body", [{}, {"code": ""}, {"code": "x" * 201}])
def test_exchange_validates_request_body(auth, body: dict[str, str]) -> None:
    response = auth.api.post(f"{auth.API}/auth/handoff/exchange", json=body)

    assert response.status_code == 422
    assert auth.code(response) == "VALIDATION_ERROR"
    if body.get("code"):
        assert body["code"] not in response.text


def test_handoff_code_is_stored_only_as_sha256_hash(auth, db: Session) -> None:
    tokens = auth.verified_user(client="mobile")
    code = auth.handoff(tokens["access_token"]).json()["handoff_code"]

    row = db.scalar(select(auth_models.AuthHandoffCode))
    assert row is not None
    assert row.code_hash == hash_token(code)
    assert row.code_hash != code


def test_deleting_finished_session_cascades_handoff_codes(auth, db: Session, frozen_clock) -> None:
    tokens = auth.verified_user(client="mobile")
    assert auth.handoff(tokens["access_token"]).status_code == 201
    assert db.scalar(select(func.count()).select_from(auth_models.AuthHandoffCode)) == 1
    assert auth.logout(tokens["access_token"]).status_code == 204

    frozen_clock.advance(days=31)
    assert auth_public.delete_finished_sessions(db) == 1
    assert db.scalar(select(func.count()).select_from(auth_models.AuthHandoffCode)) == 0


# --- Eşzamanlı takas yarışı (MySQL) -------------------------------------------
def test_concurrent_handoff_exchange_on_separate_connections_only_one_wins(
    db_engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    """İki ayrı bağlantı ve thread ile aynı handoff kodu için gerçek yarış testi."""
    email = f"handoff.{uuid.uuid4().hex[:8]}@itu.edu.tr"
    password = "Handoff-test-1"
    with Session(db_engine) as setup:
        user = create_user(
            setup,
            email=email,
            full_name="Handoff Yarış Test",
            password_hash=hash_password(password),
        )
        mark_email_verified(setup, user, at=clock.utcnow())
        setup.commit()
        user_id = user.id

    try:
        with Session(db_engine) as setup_db:
            tokens = service.login(
                setup_db, schemas.LoginIn(email=email, password=password, client="mobile")
            )
            claims = decode_access_token(tokens.access_token, now=clock.utcnow())
            handoff = service.create_handoff_code(
                setup_db, user_id=claims.user_id, session_id=claims.session_id
            )

        first_has_read = threading.Event()
        second_is_done = threading.Event()
        real_new_token = service.new_token

        def new_token_waiting_in_first() -> str:
            if threading.current_thread().name == "first":
                first_has_read.set()
                assert second_is_done.wait(10)
            return real_new_token()

        monkeypatch.setattr(service, "new_token", new_token_waiting_in_first)
        outcomes: dict[str, object] = {}

        def exchange_in_own_connection(name: str) -> None:
            with Session(db_engine) as own_db:
                try:
                    outcomes[name] = service.exchange_handoff_code(own_db, handoff.handoff_code)
                except AppError as exc:
                    outcomes[name] = exc

        first = threading.Thread(target=exchange_in_own_connection, args=("first",), name="first")
        first.start()
        assert first_has_read.wait(10)
        second = threading.Thread(
            target=exchange_in_own_connection, args=("second",), name="second"
        )
        second.start()
        second.join(10)
        second_is_done.set()
        first.join(10)
        # Takılan thread KeyError yerine burada görünsün.
        assert not second.is_alive(), outcomes
        assert not first.is_alive(), outcomes

        assert isinstance(outcomes["second"], schemas.TokenOut)
        assert isinstance(outcomes["first"], AppError)
        assert outcomes["first"].status_code == 401
        assert outcomes["first"].code == "INVALID_HANDOFF_CODE"
        with Session(db_engine) as check_db:
            assert isinstance(
                service.refresh(check_db, outcomes["second"].refresh_token), schemas.TokenOut
            )
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


# --- OpenAPI sözleşmesi -------------------------------------------------------
def test_handoff_endpoints_present_in_openapi() -> None:
    paths = create_app().openapi()["paths"]

    assert paths["/api/v1/auth/handoff"]["post"]["operationId"] == "auth_create_handoff"
    assert paths["/api/v1/auth/handoff/exchange"]["post"]["operationId"] == "auth_exchange_handoff"
