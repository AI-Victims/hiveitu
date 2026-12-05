"""Roller ve hesap durumu (FR-04, FR-43'ün oturuma etkisi)."""

import logging

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.users.public import Role, UserStatus, set_user_roles, set_user_status


def test_new_account_is_only_a_student(auth) -> None:
    tokens = auth.verified_user()

    assert auth.whoami(tokens["access_token"]).json()["roles"] == ["student"]


def test_role_protected_route_requires_login(api) -> None:
    response = api.get("/_test/admin-only")

    assert response.status_code == 401


def test_wrong_role_is_forbidden(auth) -> None:
    tokens = auth.verified_user()

    response = auth.api.get("/_test/admin-only", headers=auth.bearer(tokens["access_token"]))

    assert response.status_code == 403
    assert auth.code(response) == "FORBIDDEN"


def test_role_change_applies_at_next_request(auth, db: Session) -> None:
    tokens = auth.verified_user()
    headers = auth.bearer(tokens["access_token"])
    assert auth.api.get("/_test/admin-only", headers=headers).status_code == 403

    set_user_roles(db, auth.user_id(tokens["access_token"]), {Role.STUDENT, Role.ADMIN})

    # Aynı access token ile: yeniden giriş gerekmez.
    assert auth.api.get("/_test/admin-only", headers=headers).status_code == 200
    assert auth.whoami(tokens["access_token"]).json()["roles"] == ["admin", "student"]

    set_user_roles(db, auth.user_id(tokens["access_token"]), {Role.STUDENT})
    assert auth.api.get("/_test/admin-only", headers=headers).status_code == 403


def test_unknown_role_in_database_is_ignored(auth, db: Session, caplog) -> None:
    # Ör. yeni bir rol ekleyen sürüm geri alındı: o kullanıcının her isteği 500 olmamalı.
    # Bilinmeyen rol hiçbir yetki vermez (güvenli taraf) ve loglanır.
    tokens = auth.verified_user()
    user_id = auth.user_id(tokens["access_token"])
    db.execute(
        text("INSERT INTO user_roles (user_id, role) VALUES (:user_id, 'superhero')"),
        {"user_id": user_id},
    )
    db.commit()
    db.expire_all()

    with caplog.at_level(logging.WARNING):
        response = auth.whoami(tokens["access_token"])

    assert response.status_code == 200
    assert response.json()["roles"] == ["student"]
    headers = auth.bearer(tokens["access_token"])
    assert auth.api.get("/_test/admin-only", headers=headers).status_code == 403
    assert "superhero" in caplog.text


@pytest.mark.parametrize(
    ("roles", "status"),
    [
        ({Role.STUDENT, Role.COMMUNITY_MODERATOR}, 200),
        ({Role.STUDENT, Role.ADMIN}, 200),
        ({Role.STUDENT, Role.CLUB_REPRESENTATIVE}, 403),
        ({Role.STUDENT}, 403),
    ],
)
def test_any_of_the_allowed_roles_is_enough(auth, db: Session, roles: set, status: int) -> None:
    tokens = auth.verified_user()
    set_user_roles(db, auth.user_id(tokens["access_token"]), roles)

    response = auth.api.get("/_test/moderation", headers=auth.bearer(tokens["access_token"]))

    assert response.status_code == status


def test_user_cannot_be_left_without_roles(auth, db: Session) -> None:
    tokens = auth.verified_user()

    with pytest.raises(ValueError):
        set_user_roles(db, auth.user_id(tokens["access_token"]), set())


# --- Askıya alma (FR-43) ------------------------------------------------------
def test_suspended_user_cannot_log_in(auth, db: Session) -> None:
    tokens = auth.verified_user()
    set_user_status(db, auth.user_id(tokens["access_token"]), UserStatus.SUSPENDED)

    response = auth.login()

    assert response.status_code == 403
    assert auth.code(response) == "ACCOUNT_SUSPENDED"


def test_suspension_ends_open_sessions(auth, db: Session) -> None:
    web = auth.verified_user(client="web")
    mobile = auth.login(client="mobile").json()
    user_id = auth.user_id(web["access_token"])

    set_user_status(db, user_id, UserStatus.SUSPENDED)

    for tokens in (web, mobile):
        assert auth.code(auth.whoami(tokens["access_token"])) == "ACCOUNT_SUSPENDED"
        assert auth.code(auth.refresh(tokens["refresh_token"])) == "ACCOUNT_SUSPENDED"

    # Askı kaldırılsa bile eski oturumlar geri gelmez; yeniden giriş gerekir.
    set_user_status(db, user_id, UserStatus.ACTIVE)
    assert auth.code(auth.whoami(web["access_token"])) == "SESSION_EXPIRED"
    assert auth.code(auth.refresh(mobile["refresh_token"])) == "SESSION_EXPIRED"
    assert auth.login().status_code == 200
