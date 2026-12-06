"""Giriş, çıkış, token yenileme ve oturum süreleri (FR-03, FR-05, NFR-02)."""

import pytest

from app.modules.auth.security import create_access_token, decode_access_token


# --- Giriş (FR-03, UC-02) -----------------------------------------------------
@pytest.mark.parametrize("client", ["web", "mobile"])
def test_verified_user_can_log_in(auth, client: str) -> None:
    tokens = auth.verified_user(client=client)

    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["expires_in"] == 30 * 60

    me = auth.api.get(f"{auth.API}/users/me", headers=auth.bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json() == {
        "id": me.json()["id"],
        "email": auth.EMAIL,
        "full_name": auth.FULL_NAME,
        "roles": ["student"],
        "email_verified": True,
    }


def test_login_email_is_case_insensitive(auth) -> None:
    auth.verified_user()

    assert auth.login(email="  AYSE@itu.edu.tr ").status_code == 200


def test_accent_variant_of_address_cannot_log_in(auth) -> None:
    # MySQL karşılaştırması `ayşe@` ile `ayse@`'yi eşit sayar; giriş bunu kullanmamalı.
    auth.verified_user()

    response = auth.login(email="ayşe@itu.edu.tr")

    assert response.status_code == 401
    assert auth.code(response) == "INVALID_CREDENTIALS"


@pytest.mark.parametrize(
    ("email", "password"),
    [("ayse@itu.edu.tr", "Yanlis-Sifre-123"), ("kimse@itu.edu.tr", "Guclu-Sifre-123")],
    ids=["wrong-password", "unknown-user"],
)
def test_wrong_credentials_give_the_same_error(auth, email: str, password: str) -> None:
    auth.verified_user()

    response = auth.login(email=email, password=password)

    assert response.status_code == 401
    assert auth.code(response) == "INVALID_CREDENTIALS"
    assert password not in response.text


def test_unverified_user_with_wrong_password_gets_invalid_credentials(auth) -> None:
    auth.register()

    response = auth.login(password="Yanlis-Sifre-123")

    assert auth.code(response) == "INVALID_CREDENTIALS"


def test_login_requires_known_client_type(auth) -> None:
    auth.verified_user()

    response = auth.login(client="desktop")

    assert response.status_code == 422
    assert auth.code(response) == "VALIDATION_ERROR"


# --- Kimlik doğrulama hataları (401) ------------------------------------------
def test_protected_route_without_token(api) -> None:
    response = api.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
    assert response.json()["error"]["message"] != "Not authenticated"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("header", ["Bearer bozuk-token", "Basic YWJjOmRlZg==", "Bearer "])
def test_protected_route_with_bad_token(api, header: str) -> None:
    response = api.get("/api/v1/users/me", headers={"Authorization": header})

    assert response.status_code == 401
    assert response.json()["error"]["code"] in {"INVALID_TOKEN", "UNAUTHORIZED"}


def test_token_pointing_to_another_users_session_is_rejected(auth, frozen_clock) -> None:
    # İmzası geçerli ama `sub` Ayşe'yi, `sid` Mehmet'in oturumunu gösteren bir token
    # (ör. JWT secret sızarsa). Mehmet'in açık oturumu Ayşe'ye kimlik kazandırmamalı.
    ayse = auth.verified_user()
    mehmet = auth.verified_user(email="mehmet@itu.edu.tr")
    now = frozen_clock()
    ayse_id = decode_access_token(ayse["access_token"], now=now).user_id
    mehmet_sid = decode_access_token(mehmet["access_token"], now=now).session_id

    forged = create_access_token(user_id=ayse_id, session_id=mehmet_sid, now=now)
    response = auth.whoami(forged)

    assert response.status_code == 401
    assert auth.code(response) == "SESSION_EXPIRED"
    # Her iki gerçek oturum etkilenmez.
    assert auth.whoami(ayse["access_token"]).status_code == 200
    assert auth.whoami(mehmet["access_token"]).status_code == 200


# --- Çıkış (FR-03) ------------------------------------------------------------
def test_logout_ends_the_session(auth) -> None:
    tokens = auth.verified_user()

    assert auth.logout(tokens["access_token"]).status_code == 204

    after = auth.whoami(tokens["access_token"])
    assert after.status_code == 401
    assert auth.code(after) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(tokens["refresh_token"])) == "SESSION_EXPIRED"


def test_logout_only_ends_that_session(auth) -> None:
    web = auth.verified_user(client="web")
    mobile = auth.login(client="mobile").json()

    auth.logout(web["access_token"])

    assert auth.whoami(mobile["access_token"]).status_code == 200


# --- Access token ve yenileme --------------------------------------------------
def test_access_token_expires_and_refresh_issues_a_new_one(auth, frozen_clock) -> None:
    tokens = auth.verified_user()

    frozen_clock.advance(minutes=31)
    expired = auth.whoami(tokens["access_token"])
    assert expired.status_code == 401
    assert auth.code(expired) == "TOKEN_EXPIRED"

    refreshed = auth.refresh(tokens["refresh_token"])
    assert refreshed.status_code == 200
    assert auth.whoami(refreshed.json()["access_token"]).status_code == 200


def test_refresh_token_is_rotated(auth) -> None:
    tokens = auth.verified_user()

    first = auth.refresh(tokens["refresh_token"])
    assert first.status_code == 200
    assert first.json()["refresh_token"] != tokens["refresh_token"]

    # Eski token artık yeni token vermez. Hemen (30 sn tolerans içinde) tekrar gelmesi
    # oturumu kapatmaz (#66); tolerans dışı durumlar test_auth_refresh_reuse.py'de.
    reused = auth.refresh(tokens["refresh_token"])
    assert reused.status_code == 401
    assert auth.code(reused) == "REFRESH_TOKEN_ROTATED"
    assert auth.refresh(first.json()["refresh_token"]).status_code == 200


def test_unknown_refresh_token(auth) -> None:
    response = auth.refresh("uydurma-refresh-token")

    assert response.status_code == 401
    assert auth.code(response) == "SESSION_EXPIRED"


# --- Oturum süresi (NFR-02: web 1 gün, mobil 30 gün) ---------------------------
def test_web_session_ends_one_day_after_login(auth, frozen_clock) -> None:
    tokens = auth.verified_user(client="web")

    frozen_clock.advance(hours=23, minutes=45)
    late = auth.refresh(tokens["refresh_token"])
    assert late.status_code == 200  # oturum hâlâ geçerli, ama süresi uzamaz

    frozen_clock.advance(minutes=16)  # girişten 24 saat 1 dakika sonra
    assert auth.code(auth.whoami(late.json()["access_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(late.json()["refresh_token"])) == "SESSION_EXPIRED"


def test_mobile_session_lasts_thirty_days(auth, frozen_clock) -> None:
    tokens = auth.verified_user(client="mobile")

    frozen_clock.advance(days=29, hours=23)
    still = auth.refresh(tokens["refresh_token"])
    assert still.status_code == 200

    frozen_clock.advance(hours=1, minutes=1)
    assert auth.code(auth.refresh(still.json()["refresh_token"])) == "SESSION_EXPIRED"
