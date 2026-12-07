"""`scripts/manage_users.py`: test hesaplarına ve ilk admine rol atama, askıya alma (#81).

Araç `main(argv, session=...)` ile test DB oturumunda çalıştırılır. Askıya alma, gerçek bir
girişin access token'ıyla uçtan uca denenir (ADR-0007 §4, FR-43).
"""

import importlib.util
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.modules.auth.security import hash_password
from app.modules.users.public import (
    User,
    create_user,
    get_user_by_email,
    mark_email_verified,
)

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "manage_users.py"
EMAIL = "test.moderator@itu.edu.tr"
PASSWORD = "Guclu-Sifre-123"
API = "/api/v1"


@pytest.fixture(scope="module")
def manage_users() -> ModuleType:
    spec = importlib.util.spec_from_file_location("manage_users", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _user(db: Session, email: str = EMAIL, *, verified: bool = True) -> User:
    user = create_user(
        db, email=email, full_name="Test Moderatör", password_hash=hash_password(PASSWORD)
    )
    if verified:
        mark_email_verified(db, user, at=datetime.now(UTC).replace(tzinfo=None))
    db.commit()
    return user


def _roles(db: Session, email: str = EMAIL) -> list[str]:
    user = get_user_by_email(db, email)
    assert user is not None
    db.refresh(user)
    return sorted(r.role for r in user.roles)


def _run(manage_users: ModuleType, db: Session, *argv: str) -> int:
    return manage_users.main(list(argv), session=db)


# --- set-roles ---------------------------------------------------------------------
def test_set_roles_replaces_roles_and_prints_the_result(manage_users, db, capsys) -> None:
    _user(db)

    code = _run(manage_users, db, "set-roles", EMAIL, "student", "community_moderator")

    assert code == 0
    assert _roles(db) == ["community_moderator", "student"]
    captured = capsys.readouterr()
    assert EMAIL in captured.out and "community_moderator" in captured.out
    assert "student" in captured.out
    assert captured.err == ""  # student korunduğu için uyarı yok


def test_set_roles_without_student_warns_but_applies(manage_users, db, capsys) -> None:
    # Rol kümesi olduğu gibi uygulanır; öğrenci rolünün düştüğü yine de söylenir.
    _user(db)

    code = _run(manage_users, db, "set-roles", EMAIL, "admin")

    assert code == 0
    assert _roles(db) == ["admin"]
    err = capsys.readouterr().err
    assert "Uyarı" in err and "student" in err


def test_set_roles_can_remove_a_role_and_is_repeatable(manage_users, db) -> None:
    _user(db)
    _run(manage_users, db, "set-roles", EMAIL, "student", "admin")

    assert _run(manage_users, db, "set-roles", EMAIL, "student") == 0
    assert _run(manage_users, db, "set-roles", EMAIL, "student") == 0

    assert _roles(db) == ["student"]


def test_email_is_matched_case_and_space_insensitively(manage_users, db) -> None:
    _user(db)

    code = _run(manage_users, db, "set-roles", "  Test.Moderator@ITU.edu.tr ", "admin")

    assert code == 0
    assert _roles(db) == ["admin"]


def test_roles_are_not_given_to_an_unverified_account(manage_users, db, capsys) -> None:
    # Doğrulanmamış hesap, adresin sahibinin açtığını göstermez; ona admin verilmemeli.
    _user(db, verified=False)

    code = _run(manage_users, db, "set-roles", EMAIL, "admin")

    assert code == 1
    assert "doğrulanmamış" in capsys.readouterr().err
    assert _roles(db) == ["student"]


# --- set-status (FR-43) ---------------------------------------------------------------
def test_suspension_rejects_the_open_session_and_activation_allows_a_new_login(
    manage_users, db, client
) -> None:
    _user(db)
    login = client.post(
        f"{API}/auth/login", json={"email": EMAIL, "password": PASSWORD, "client": "web"}
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(f"{API}/users/me", headers=headers).status_code == 200

    assert _run(manage_users, db, "set-status", EMAIL, "suspended") == 0

    suspended = client.get(f"{API}/users/me", headers=headers)
    assert suspended.status_code == 403
    assert suspended.json()["error"]["code"] == "ACCOUNT_SUSPENDED"

    assert _run(manage_users, db, "set-status", EMAIL, "active") == 0

    # Eski oturum geri gelmez (ADR-0007 §4); yeni giriş çalışır.
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401
    again = client.post(
        f"{API}/auth/login", json={"email": EMAIL, "password": PASSWORD, "client": "web"}
    )
    assert again.status_code == 200


def test_unverified_account_can_still_be_suspended(manage_users, db) -> None:
    _user(db, verified=False)

    assert _run(manage_users, db, "set-status", EMAIL, "suspended") == 0

    user = get_user_by_email(db, EMAIL)
    assert user is not None and user.is_suspended


# --- show --------------------------------------------------------------------------
def test_show_prints_roles_status_and_verification(manage_users, db, capsys) -> None:
    _user(db)
    _run(manage_users, db, "set-roles", EMAIL, "student", "club_representative")
    capsys.readouterr()

    assert _run(manage_users, db, "show", EMAIL) == 0

    out = capsys.readouterr().out
    assert EMAIL in out
    assert "club_representative" in out and "student" in out
    assert "active" in out
    assert "doğrulandı" in out


def test_show_marks_an_unverified_account(manage_users, db, capsys) -> None:
    _user(db, verified=False)

    assert _run(manage_users, db, "show", EMAIL) == 0

    assert "doğrulanmadı" in capsys.readouterr().out


# --- Oturum verilmeden çalıştırma (DATABASE_URL) ------------------------------------------
def test_without_a_session_the_app_database_is_used(manage_users, db, monkeypatch) -> None:
    # Gerçek kullanımda `main()` oturumu `app.db.session`'dan açar. Test, aynı bağlantıda
    # SAVEPOINT'li bir oturum fabrikası vererek yazılanları test sonunda geri alır.
    _user(db)
    factory = sessionmaker(
        bind=db.connection(), join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    monkeypatch.setattr("app.db.session.get_sessionmaker", lambda: factory)

    assert manage_users.main(["set-roles", EMAIL, "student", "admin"]) == 0

    assert _roles(db) == ["admin", "student"]


def test_unreachable_database_gives_a_clear_error(manage_users, monkeypatch, capsys) -> None:
    # Kapalı bir porta bağlanmaya çalışır; SQLAlchemy'nin uzun hata çıktısı yerine kısa mesaj.
    engine = create_engine("mysql+pymysql://hive:yanlis@127.0.0.1:1/yok")
    monkeypatch.setattr("app.db.session.get_sessionmaker", lambda: sessionmaker(bind=engine))

    code = manage_users.main(["show", EMAIL])

    assert code == 1
    err = capsys.readouterr().err
    assert "Veritabanına bağlanılamadı" in err and "DATABASE_URL" in err
    assert "Traceback" not in err


# --- Hatalar: çıkış kodu 1, hiçbir şey değişmez ------------------------------------------
@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (("set-roles", "kimse@itu.edu.tr", "admin"), "bulunamadı"),
        (("set-status", "kimse@itu.edu.tr", "suspended"), "bulunamadı"),
        (("show", "kimse@itu.edu.tr"), "bulunamadı"),
        (("set-roles", EMAIL, "student", "superuser"), "superuser"),
        (("set-roles", EMAIL), "en az bir rol"),
        (("set-status", EMAIL, "banned"), "banned"),
    ],
    ids=[
        "roller-bilinmeyen",
        "durum-bilinmeyen",
        "show-bilinmeyen",
        "gecersiz-rol",
        "rolsuz",
        "gecersiz-durum",
    ],
)
def test_errors_exit_with_1_and_change_nothing(manage_users, db, capsys, argv, message) -> None:
    _user(db)

    code = _run(manage_users, db, *argv)

    assert code == 1
    assert message in capsys.readouterr().err
    assert _roles(db) == ["student"]
    user = get_user_by_email(db, EMAIL)
    assert user is not None and not user.is_suspended


def test_invalid_role_error_lists_the_valid_roles(manage_users, db, capsys) -> None:
    _user(db)

    _run(manage_users, db, "set-roles", EMAIL, "moderator")

    err = capsys.readouterr().err
    for role in ("student", "community_moderator", "club_representative", "admin"):
        assert role in err
