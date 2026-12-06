"""Test hesaplarına ve ilk admine rol atama, hesap askıya alma (#81, T-01.6).

Kullanım (services/api klasöründen; veritabanı `DATABASE_URL` ile seçilir):
    python scripts/manage_users.py set-roles <email> <rol> [<rol> ...]
    python scripts/manage_users.py set-status <email> active|suspended
    python scripts/manage_users.py show <email>

Roller: student, community_moderator, club_representative, admin.
Rol verilen kümeyle değiştirilir (ekleme değil); listede student yoksa uyarı yazılır.
Hesap oluşturmaz, şifre almaz: kullanıcı önce uygulamadan kayıt olup e-postasını
doğrulamalı. Ayrıntılar: docs/qa/test-accounts.md.

Başarılı olursa sonuç tek satırda yazılır ve çıkış kodu 0 olur. Hata olursa Türkçe mesaj
stderr'e yazılır, çıkış kodu 1 olur ve hiçbir şey değişmez.
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy.orm import Session

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

from app.modules.users.public import (  # noqa: E402
    Role,
    User,
    UserStatus,
    get_user_by_email,
    set_user_roles,
    set_user_status,
)

VALID_ROLES = [r.value for r in Role]
VALID_STATUSES = [s.value for s in UserStatus]


class CommandError(Exception):
    """Kullanıcıya gösterilecek hata; çıkış kodu 1."""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage_users.py", description="Kullanıcı rollerini ve hesap durumunu yönetir."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    roles = commands.add_parser("set-roles", help="Rolleri verilen kümeyle değiştirir.")
    roles.add_argument("email")
    # Rol listesi elle doğrulanır; böylece hatalar Türkçe ve çıkış kodu 1 olur.
    roles.add_argument("roles", nargs="*", metavar="rol", help=", ".join(VALID_ROLES))

    status = commands.add_parser("set-status", help="Hesabı askıya alır veya etkinleştirir.")
    status.add_argument("email")
    status.add_argument("status", metavar="durum", help=" | ".join(VALID_STATUSES))

    show = commands.add_parser("show", help="Rolleri ve hesap durumunu gösterir.")
    show.add_argument("email")
    return parser


def _find_user(db: Session, email: str) -> User:
    normalized = email.strip().lower()
    user = get_user_by_email(db, normalized)
    if user is None:
        raise CommandError(f"'{normalized}' adresiyle kayıtlı kullanıcı bulunamadı.")
    return user


def _parse_roles(values: list[str]) -> list[Role]:
    if not values:
        raise CommandError(
            f"Rol verilmedi; en az bir rol gerekli. Geçerli roller: {', '.join(VALID_ROLES)}."
        )
    invalid = [v for v in values if v not in VALID_ROLES]
    if invalid:
        raise CommandError(
            f"Geçersiz rol: {', '.join(invalid)}. Geçerli roller: {', '.join(VALID_ROLES)}."
        )
    return [Role(v) for v in values]


def _parse_status(value: str) -> UserStatus:
    if value not in VALID_STATUSES:
        raise CommandError(
            f"Geçersiz durum: {value}. Geçerli durumlar: {', '.join(VALID_STATUSES)}."
        )
    return UserStatus(value)


def _describe(user: User) -> str:
    roles = ", ".join(sorted(r.role for r in user.roles))
    verified = "doğrulandı" if user.email_verified else "doğrulanmadı"
    return f"{user.email} | roller: {roles} | durum: {user.status} | e-posta: {verified}"


def _run(db: Session, args: argparse.Namespace) -> User:
    if args.command == "set-roles":
        # Girdiler veritabanına bakmadan önce doğrulanır.
        roles = _parse_roles(args.roles)
        user = _find_user(db, args.email)
        if not user.email_verified:
            # Doğrulanmamış hesap, adresin sahibinin açtığını göstermez; ona rol verilmez.
            raise CommandError(
                f"{user.email} hesabının e-postası doğrulanmamış. "
                "Rol atamadan önce kullanıcı e-postasını doğrulamalı."
            )
        had_student = any(r.role == Role.STUDENT.value for r in user.roles)
        user = set_user_roles(db, user.id, roles)
        if had_student and Role.STUDENT not in roles:
            # Rol kümesi olduğu gibi uygulanır; yanlışlıkla düşürüldüyse fark edilsin.
            print(
                f"Uyarı: listede student yok; {user.email} hesabının öğrenci rolü kaldırıldı.",
                file=sys.stderr,
            )
        return user
    if args.command == "set-status":
        status = _parse_status(args.status)
        user = _find_user(db, args.email)
        return set_user_status(db, user.id, status)
    return _find_user(db, args.email)


def main(argv: list[str] | None = None, *, session: Session | None = None) -> int:
    """Testler kendi oturumlarını `session` ile verir; yoksa `DATABASE_URL` kullanılır."""
    args = _parser().parse_args(argv)
    if session is not None:
        return _execute(session, args)

    from sqlalchemy.exc import OperationalError

    from app.db.session import get_sessionmaker

    with get_sessionmaker()() as db:
        try:
            db.connection()
        except OperationalError:
            print(
                "Hata: Veritabanına bağlanılamadı. DATABASE_URL'i ve veritabanının "
                "çalıştığını kontrol et.",
                file=sys.stderr,
            )
            return 1
        return _execute(db, args)


def _execute(db: Session, args: argparse.Namespace) -> int:
    try:
        user = _run(db, args)
    except CommandError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    print(_describe(user))
    return 0


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        _stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]  # Windows konsolu
    raise SystemExit(main())
