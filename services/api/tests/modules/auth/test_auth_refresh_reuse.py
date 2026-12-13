"""Refresh token yeniden kullanım tespiti, eşzamanlı yenileme ve oturum temizliği (#66).

Kararlar (#66, 2026-12-05):
- Bir oturumun kullanılmış bütün refresh token'ları hatırlanır (yalnızca bir öncekini değil;
  #79 incelemesi). Eski bir token, yerine yenisi verildikten sonraki 30 sn içinde gelirse
  oturumu kapatmaz, yeni token da almaz: `401 REFRESH_TOKEN_ROTATED`. İstemci sakladığı
  güncel token'la bir kez tekrar dener.
- 30 sn'den sonra gelen eski token çalınma işaretidir: oturum kapatılır (`SESSION_EXPIRED`).
- Bitişi veya kapatılışı 30 günden eski oturumlar `delete_finished_sessions` ile silinir.
"""

import logging
import threading
import uuid
from datetime import timedelta

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth import clock, schemas, service
from app.modules.auth import models as auth_models
from app.modules.auth import public as auth_public
from app.modules.auth.models import AuthSession
from app.modules.auth.security import hash_password
from app.modules.users.public import (
    User,
    UserStatus,
    create_user,
    mark_email_verified,
    set_user_status,
)


def _rotated(auth) -> tuple[dict, dict]:
    """Giriş + bir yenileme: (girişteki token'lar, yenilemeden gelen token'lar)."""
    first = auth.verified_user()
    response = auth.refresh(first["refresh_token"])
    assert response.status_code == 200, response.text
    return first, response.json()


# --- Yeniden kullanım tespiti -------------------------------------------------
def test_old_refresh_token_after_grace_ends_the_session(auth, frozen_clock) -> None:
    old, new = _rotated(auth)

    frozen_clock.advance(seconds=31)
    reused = auth.refresh(old["refresh_token"])

    assert reused.status_code == 401
    assert auth.code(reused) == "SESSION_EXPIRED"
    # Oturumun tamamı kapandı: saldırgan da kullanıcı da dışarıda.
    assert auth.code(auth.refresh(new["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.whoami(new["access_token"])) == "SESSION_EXPIRED"


def test_attacker_who_refreshed_first_is_logged_out_when_the_user_returns(
    auth, frozen_clock
) -> None:
    stolen = auth.verified_user()
    attacker = auth.refresh(stolen["refresh_token"]).json()

    frozen_clock.advance(minutes=10)
    user_attempt = auth.refresh(stolen["refresh_token"])  # kullanıcının elindeki eski token

    assert auth.code(user_attempt) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(attacker["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.whoami(attacker["access_token"])) == "SESSION_EXPIRED"


def test_old_refresh_token_within_grace_keeps_the_session(auth, frozen_clock) -> None:
    old, new = _rotated(auth)

    frozen_clock.advance(seconds=30)  # sınır dahil
    reused = auth.refresh(old["refresh_token"])

    assert reused.status_code == 401
    assert auth.code(reused) == "REFRESH_TOKEN_ROTATED"
    assert "refresh_token" not in reused.json()
    # Oturum açık; güncel token'la devam edilir.
    assert auth.whoami(new["access_token"]).status_code == 200
    assert auth.refresh(new["refresh_token"]).status_code == 200


def test_grace_is_counted_from_the_latest_refresh(auth, frozen_clock) -> None:
    # 0. sn: T0 → T1, 40. sn: T1 → T2. 50. sn'de T1 gelir: son yenilemenin üzerinden 10 sn
    # geçmiş, tolerans içinde. Süre ilk yenilemeden sayılsaydı oturum kapanırdı.
    _, t1 = _rotated(auth)
    frozen_clock.advance(seconds=40)
    t2 = auth.refresh(t1["refresh_token"]).json()

    frozen_clock.advance(seconds=10)
    reused = auth.refresh(t1["refresh_token"])

    assert auth.code(reused) == "REFRESH_TOKEN_ROTATED"
    assert auth.refresh(t2["refresh_token"]).status_code == 200


def test_reuse_is_logged_without_the_token(auth, frozen_clock, caplog) -> None:
    old, new = _rotated(auth)

    frozen_clock.advance(seconds=31)
    with caplog.at_level(logging.WARNING, logger="app.modules.auth.service"):
        auth.refresh(old["refresh_token"])

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    message = warnings[0].getMessage()
    assert "oturum kapatıldı" in message
    assert "session_id=" in message and "user_id=" in message
    for token in (old["refresh_token"], new["refresh_token"], new["access_token"]):
        assert token not in caplog.text


def test_any_older_token_after_grace_ends_the_session(auth, frozen_clock) -> None:
    # T0 → T1 → T2: T0 artık bir önceki token değil, ama kullanılmış bir token. Geç gelirse
    # oturum yine kapatılır.
    t0, t1 = _rotated(auth)
    t2 = auth.refresh(t1["refresh_token"]).json()

    frozen_clock.advance(minutes=5)
    assert auth.code(auth.refresh(t0["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(t2["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.whoami(t2["access_token"])) == "SESSION_EXPIRED"


def test_attacker_who_refreshed_twice_is_logged_out_when_the_user_returns(
    auth, frozen_clock
) -> None:
    # #79 incelemesi (M-05): saldırgan çaldığı T1'i hemen iki kez yeniler (T1 → T2 → T3).
    # Kullanıcı daha sonra T1 ile gelir; T1 bir önceki token olmasa da oturum kapanmalı.
    stolen = auth.verified_user()
    t2 = auth.refresh(stolen["refresh_token"]).json()
    t3 = auth.refresh(t2["refresh_token"]).json()

    frozen_clock.advance(minutes=10)
    user_attempt = auth.refresh(stolen["refresh_token"])

    assert auth.code(user_attempt) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(t3["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.whoami(t3["access_token"])) == "SESSION_EXPIRED"


def test_grace_is_counted_from_when_that_token_was_replaced(auth, frozen_clock) -> None:
    # 0. sn: T0 → T1, 10. sn: T1 → T2. 20. sn'de T0 gelir (ör. geride kalmış bir sekme):
    # T0'ın yerine yenisi verileli 20 sn oldu, tolerans içinde. Oturum açık kalır.
    t0, t1 = _rotated(auth)
    frozen_clock.advance(seconds=10)
    t2 = auth.refresh(t1["refresh_token"]).json()

    frozen_clock.advance(seconds=10)
    reused = auth.refresh(t0["refresh_token"])

    assert auth.code(reused) == "REFRESH_TOKEN_ROTATED"
    assert auth.refresh(t2["refresh_token"]).status_code == 200


def test_used_tokens_of_another_session_do_not_affect_this_one(auth, frozen_clock) -> None:
    # Aynı kullanıcının iki oturumu (ör. web ve mobil). Birinin eski token'ı geç gelirse
    # yalnızca o oturum kapanır.
    web_old, web_new = _rotated(auth)
    mobile = auth.login(client="mobile").json()

    frozen_clock.advance(minutes=5)
    assert auth.code(auth.refresh(web_old["refresh_token"])) == "SESSION_EXPIRED"

    assert auth.code(auth.whoami(web_new["access_token"])) == "SESSION_EXPIRED"
    assert auth.refresh(mobile["refresh_token"]).status_code == 200


def test_old_token_of_a_logged_out_session_does_not_count_as_reuse(auth, frozen_clock) -> None:
    old, new = _rotated(auth)
    assert auth.logout(new["access_token"]).status_code == 204

    frozen_clock.advance(seconds=5)
    response = auth.refresh(old["refresh_token"])

    assert response.status_code == 401
    assert auth.code(response) == "SESSION_EXPIRED"


def test_suspended_user_gets_403_for_an_old_token(auth, db: Session, frozen_clock) -> None:
    old, new = _rotated(auth)
    set_user_status(db, auth.user_id(new["access_token"]), UserStatus.SUSPENDED)

    frozen_clock.advance(minutes=5)
    response = auth.refresh(old["refresh_token"])

    assert response.status_code == 403
    assert auth.code(response) == "ACCOUNT_SUSPENDED"


def test_refresh_validates_the_request_body(auth) -> None:
    for body in ({}, {"refresh_token": ""}, {"refresh_token": "x" * 201}):
        response = auth.api.post(f"{auth.API}/auth/refresh", json=body)
        assert response.status_code == 422
        assert auth.code(response) == "VALIDATION_ERROR"


# --- Eşzamanlı yenileme -------------------------------------------------------
def test_concurrent_refreshes_with_the_same_token_only_one_wins(
    auth, db: Session, monkeypatch
) -> None:
    tokens = auth.verified_user()
    real_new_token = service.new_token
    outcomes: list = []

    def refresh_once() -> None:
        try:
            outcomes.append(service.refresh(db, tokens["refresh_token"]))
        except AppError as exc:
            outcomes.append(exc)

    def new_token_with_race() -> str:
        # İlk istek oturumu okuduktan sonra, token'ı değiştirmeden önce ikinci istek aynı
        # refresh token'la gelip tamamlanır. (TestClient iç içe istek desteklemediği için
        # yarış servis düzeyinde taklit ediliyor.)
        monkeypatch.setattr(service, "new_token", real_new_token)
        refresh_once()
        return real_new_token()

    monkeypatch.setattr(service, "new_token", new_token_with_race)
    refresh_once()

    winners = [o for o in outcomes if not isinstance(o, AppError)]
    losers = [o for o in outcomes if isinstance(o, AppError)]
    assert len(winners) == 1 and len(losers) == 1
    assert losers[0].status_code == 401
    assert losers[0].code == "REFRESH_TOKEN_ROTATED"
    # Kazananın token'ı geçerli, oturum kapanmadı.
    assert auth.refresh(winners[0].refresh_token).status_code == 200


def test_refresh_does_not_renew_a_session_closed_meanwhile(auth, db: Session, monkeypatch) -> None:
    # #79 incelemesi (M-05): istek oturumu okuduktan sonra, token'ı değiştirmeden önce başka
    # bir istek (logout ya da reuse tespiti) oturumu kapatır. Kapatılmış oturuma yeni token
    # verilmemeli. İstemci sakladığı token'ı tekrar okur; aynıysa çıkış yapmış sayar.
    tokens = auth.verified_user()
    session_id = db.scalar(select(AuthSession.id))
    real_new_token = service.new_token

    def new_token_after_logout() -> str:
        service.logout(db, session_id)
        return real_new_token()

    monkeypatch.setattr(service, "new_token", new_token_after_logout)
    response = auth.refresh(tokens["refresh_token"])
    monkeypatch.setattr(service, "new_token", real_new_token)

    assert response.status_code == 401
    assert auth.code(response) == "REFRESH_TOKEN_ROTATED"
    assert "refresh_token" not in response.json()
    assert auth.code(auth.refresh(tokens["refresh_token"])) == "SESSION_EXPIRED"


def _join_started(*threads: threading.Thread) -> None:
    """Başlamış thread'leri bekler; temizlik, thread'ler DB'yi kullanırken çalışmasın."""
    for thread in threads:
        if thread.ident is not None:
            thread.join(30)


def test_concurrent_refreshes_on_separate_connections_only_one_wins(
    db_engine: Engine, monkeypatch
) -> None:
    """İki ayrı bağlantı ve thread ile gerçek yarış (#79 incelemesi, M-05).

    İlk istek oturumu okur ve bekler. İkinci istek aynı token'la yenileyip commit eder. İlk
    istek devam edince koşullu `UPDATE` (InnoDB'de son commit edilmiş satırı okur) 0 satır
    değiştirir: ilk istek `REFRESH_TOKEN_ROTATED` alır. Test DB'ye gerçekten yazar ve
    sonunda kullanıcıyı siler (oturumlar ve kullanılmış token'lar CASCADE ile gider).
    """
    email = f"eszamanli.{uuid.uuid4().hex[:8]}@itu.edu.tr"
    password = "Eszamanli-test-1"
    with Session(db_engine) as setup:
        user = create_user(
            setup, email=email, full_name="Eşzamanlı Test", password_hash=hash_password(password)
        )
        mark_email_verified(setup, user, at=clock.utcnow())
        setup.commit()
        user_id = user.id
    second_is_done = threading.Event()
    threads: list[threading.Thread] = []
    try:
        with Session(db_engine) as login_db:
            tokens = service.login(
                login_db, schemas.LoginIn(email=email, password=password, client="web")
            )

        first_has_read = threading.Event()
        real_new_token = service.new_token

        def new_token_waiting_in_first() -> str:
            if threading.current_thread().name == "first":
                first_has_read.set()
                assert second_is_done.wait(10)
            return real_new_token()

        monkeypatch.setattr(service, "new_token", new_token_waiting_in_first)
        outcomes: dict[str, object] = {}

        def refresh_in_own_connection(name: str) -> None:
            with Session(db_engine) as own_db:
                try:
                    outcomes[name] = service.refresh(own_db, tokens.refresh_token)
                except AppError as exc:
                    outcomes[name] = exc

        first = threading.Thread(target=refresh_in_own_connection, args=("first",), name="first")
        threads.append(first)
        first.start()
        assert first_has_read.wait(10), outcomes
        second = threading.Thread(target=refresh_in_own_connection, args=("second",), name="second")
        threads.append(second)
        second.start()
        second.join(10)
        # Takılan thread KeyError yerine burada, toplanan sonuçlarla görünsün (ADR-0014 §4.2).
        assert not second.is_alive(), outcomes
        second_is_done.set()
        first.join(10)
        assert not first.is_alive(), outcomes

        assert isinstance(outcomes["second"], schemas.TokenOut)
        assert isinstance(outcomes["first"], AppError)
        assert outcomes["first"].code == "REFRESH_TOKEN_ROTATED"
        with Session(db_engine) as check_db:
            winner = outcomes["second"].refresh_token
            assert isinstance(service.refresh(check_db, winner), schemas.TokenOut)
    finally:
        second_is_done.set()  # bir kontrol düşerse ilk thread beklemede kalmasın
        _join_started(*threads)
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


# --- Oturum temizliği ---------------------------------------------------------
def test_delete_finished_sessions_removes_only_old_finished_ones(
    auth, db: Session, frozen_clock
) -> None:
    auth.verified_user()
    sessions = [auth.login().json() for _ in range(4)]
    rows = db.scalars(select(AuthSession).order_by(AuthSession.id)).all()
    assert len(rows) == 5
    now = frozen_clock.now
    old_expired, old_revoked, recently_revoked, live = rows[0], rows[1], rows[2], rows[3]
    old_expired.expires_at = now - timedelta(days=31)
    old_revoked.revoked_at = now - timedelta(days=31)
    recently_revoked.revoked_at = now - timedelta(days=29)
    db.flush()

    deleted = auth_public.delete_finished_sessions(db)

    assert deleted == 2
    remaining = {row.id for row in db.scalars(select(AuthSession)).all()}
    assert remaining == {recently_revoked.id, live.id, rows[4].id}
    assert auth.whoami(sessions[-1]["access_token"]).status_code == 200


def test_delete_finished_sessions_accepts_a_custom_age(auth, db: Session, frozen_clock) -> None:
    tokens = auth.verified_user()
    auth.logout(tokens["access_token"])

    frozen_clock.advance(days=2)
    assert auth_public.delete_finished_sessions(db, older_than=timedelta(days=3)) == 0
    assert auth_public.delete_finished_sessions(db, older_than=timedelta(days=1)) == 1


def test_deleting_a_session_also_deletes_its_used_tokens(auth, db: Session, frozen_clock) -> None:
    used_token = auth_models.UsedRefreshToken
    _, new = _rotated(auth)
    assert db.scalar(select(func.count()).select_from(used_token)) == 1
    auth.logout(new["access_token"])

    frozen_clock.advance(days=31)
    assert auth_public.delete_finished_sessions(db) == 1

    assert db.scalar(select(func.count()).select_from(used_token)) == 0
