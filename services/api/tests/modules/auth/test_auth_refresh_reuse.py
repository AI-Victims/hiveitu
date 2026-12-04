"""Refresh token yeniden kullanım tespiti, eşzamanlı yenileme ve oturum temizliği (#66).

Kararlar (#66, 2026-12-05):
- Yenilemeden sonra 30 sn içinde gelen eski refresh token oturumu kapatmaz, yeni token da
  almaz: `401 REFRESH_TOKEN_ROTATED`. İstemci sakladığı güncel token'la bir kez tekrar dener.
- 30 sn'den sonra gelen eski token çalınma işaretidir: oturum kapatılır (`SESSION_EXPIRED`).
- Bitişi veya kapatılışı 30 günden eski oturumlar `delete_finished_sessions` ile silinir.
"""

import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth import public as auth_public
from app.modules.auth import service
from app.modules.auth.models import AuthSession
from app.modules.users.public import UserStatus, set_user_status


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


def test_only_the_previous_token_is_tracked(auth, frozen_clock) -> None:
    # T0 → T1 → T2: T0 artık "önceki" token değil; bilinmeyen token gibi reddedilir,
    # oturumu kapatmaz.
    t0, t1 = _rotated(auth)
    t2 = auth.refresh(t1["refresh_token"]).json()

    frozen_clock.advance(minutes=5)
    assert auth.code(auth.refresh(t0["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.refresh(t2["refresh_token"]).status_code == 200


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
