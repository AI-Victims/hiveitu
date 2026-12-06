"""Kullanıcı işlemleri.

`create_user`, `update_unverified_user` ve `mark_email_verified` yalnızca `flush` yapar:
çağıran servis (auth) kendi transaction'ının parçası olarak commit eder. `set_user_roles` ve
`set_user_status` tek başına anlamlı işlemlerdir (ör. T-12 admin paneli) ve kendileri commit
eder.
"""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError

from .models import Role, User, UserRole, UserStatus
from .schemas import UserOut


def get_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> User | None:
    """`email` normalize edilmiş (küçük harf, boşluksuz) olmalı."""
    return db.scalar(select(User).where(User.email == email))


def create_user(db: Session, *, email: str, full_name: str, password_hash: str) -> User:
    """Doğrulanmamış, yalnızca öğrenci rolüne sahip bir kullanıcı oluşturur (FR-04)."""
    user = User(
        email=email,
        full_name=full_name,
        password_hash=password_hash,
        roles=[UserRole(role=Role.STUDENT.value)],
    )
    db.add(user)
    db.flush()
    return user


def update_unverified_user(db: Session, user: User, *, full_name: str, password_hash: str) -> None:
    """Doğrulanmamış hesabın adını ve şifresini yeni kayıttakilerle değiştirir (UC-01 A1).

    Doğrulanmış hesaplar bu yolla değiştirilemez.
    """
    if user.email_verified:
        raise ValueError("Doğrulanmış hesabın bilgileri kayıtla değiştirilemez.")
    user.full_name = full_name
    user.password_hash = password_hash
    db.flush()


def mark_email_verified(db: Session, user: User, *, at: datetime) -> None:
    if user.email_verified_at is None:
        user.email_verified_at = at
        db.flush()


def _require_user(db: Session, user_id: int) -> User:
    user = get_user(db, user_id)
    if user is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    return user


def set_user_roles(db: Session, user_id: int, roles: Iterable[Role]) -> User:
    """Kullanıcının rollerini verilen kümeyle değiştirir. Etkisi bir sonraki istekte görülür."""
    wanted = {Role(r).value for r in roles}
    if not wanted:
        raise ValueError("Bir kullanıcının en az bir rolü olmalı.")
    user = _require_user(db, user_id)
    current = {r.role: r for r in user.roles}
    for role, link in current.items():
        if role not in wanted:
            user.roles.remove(link)
    for role in sorted(wanted - current.keys()):
        user.roles.append(UserRole(role=role))
    db.commit()
    return user


def set_user_status(db: Session, user_id: int, status: UserStatus) -> User:
    """Hesabı askıya alır veya etkinleştirir.

    Askıya alma, kullanıcının açık oturumlarını kalıcı olarak sonlandırır (FR-43): askı
    kaldırılsa bile eski oturumlar geri gelmez, yeniden giriş gerekir.
    """
    user = _require_user(db, user_id)
    status = UserStatus(status)
    if status == UserStatus.SUSPENDED and not user.is_suspended:
        user.session_version += 1
    user.status = status.value
    db.commit()
    return user


def to_user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=sorted(r.role for r in user.roles),
        email_verified=user.email_verified,
    )
