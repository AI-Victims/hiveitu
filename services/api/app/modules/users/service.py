"""Kullanıcı işlemleri.

`create_user`, `update_unverified_user` ve `mark_email_verified` yalnızca `flush` yapar:
çağıran servis (auth) kendi transaction'ının parçası olarak commit eder. `set_user_roles` ve
`set_user_status` tek başına anlamlı işlemlerdir (ör. T-12 admin paneli) ve kendileri commit
eder.
"""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, func, insert, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate

from .models import Role, User, UserRole, UserStatus
from .schemas import UserOut

_LIKE_ESCAPE = "!"


def get_user(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_user_by_email(db: Session, email: str) -> User | None:
    """`email` normalize edilmiş (küçük harf, boşluksuz) olmalı."""
    return db.scalar(select(User).where(User.email == email))


def list_users(db: Session, params: CursorParams, q: str | None = None) -> CursorPage[User]:
    """Kullanıcılar, en yeni kayıt önce. `q` e-postada veya adda geçen metni arar (FR-43)."""
    stmt = select(User)
    # MySQL harmanlaması `ı`'yı `i` saymaz (#301): adda ve aramada `ı` → `i` çevrilir.
    query = " ".join((q or "").split()).replace("ı", "i")
    if query:
        for char in (_LIKE_ESCAPE, "%", "_"):
            query = query.replace(char, _LIKE_ESCAPE + char)
        pattern = f"%{query}%"
        stmt = stmt.where(
            or_(
                User.email.ilike(pattern, escape=_LIKE_ESCAPE),
                func.replace(User.full_name, "ı", "i").ilike(pattern, escape=_LIKE_ESCAPE),
            )
        )
    return paginate(db, stmt, params, order_by=(User.id,))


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


def lock_active_admin(db: Session, admin_id: int, *, target_id: int) -> bool:
    """İki hesabın satırını kilitler; `admin_id` hâlâ etkin bir yönetici mi?

    Aynı anda birbirinin yetkisini kaldıran iki yönetici burada sıraya girer ve ikincisi `False`
    alır: en az bir yönetici kalır (ADR-0007). Kilitli okuma en güncel satırı verir; normal
    sorgu, istek başındaki görüntüyü okurdu. Kilitler çağıranın commit'ine kadar sürer.
    """
    db.execute(
        select(User.id)
        .where(User.id.in_({admin_id, target_id}))
        .order_by(User.id)
        .with_for_update()
    ).all()
    admin = db.execute(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .where(
            User.id == admin_id,
            User.status == UserStatus.ACTIVE.value,
            UserRole.role == Role.ADMIN.value,
        )
        .with_for_update()
    ).first()
    return admin is not None


def set_user_roles(db: Session, user_id: int, roles: Iterable[Role]) -> User:
    """Kullanıcının rollerini verilen kümeyle değiştirir. Etkisi bir sonraki istekte görülür.

    Fark kilitli okumayla hesaplanır ve doğrudan SQL ile yazılır: oturumdaki `user.roles`
    isteğin başındaki görüntü olabilir; aynı anda rolü değiştiren bir istekten sonra var olan
    rolü ekleyip 500 alırdı (#317 incelemesi, ADR-0014 §3).
    """
    wanted = {Role(r) for r in roles}
    if not wanted:
        raise ValueError("Bir kullanıcının en az bir rolü olmalı.")
    user = _require_user(db, user_id)
    current = locked_roles(db, user_id)
    for role in sorted(current - wanted):
        revoke_role(db, user_id, role)
    for role in sorted(wanted - current):
        grant_role(db, user_id, role)
    # Yazılacak bir şey olmasa da (istenen küme aynı anda gelen bir değişiklikle zaten oluşmuş)
    # oturumdaki liste istek başındaki görüntüdür; commit'ten sonra yeniden okunur.
    _forget_roles(db, user_id)
    db.commit()
    return user


def locked_roles(db: Session, user_id: int) -> set[Role]:
    """Kullanıcının rollerini kilitli okur: en son commit edilmiş hâl (#218).

    Düz okuma REPEATABLE READ'de isteğin ilk okumasındaki görüntüyü verir ve bu arada başka
    bir isteğin verdiği/aldığı rolü görmez (ADR-0014). Çağıran önce kullanıcının satırını
    kilitler (`lock_active_admin`); rolü değiştiren her yol aynı kilidi alır.
    """
    rows = db.scalars(select(UserRole.role).where(UserRole.user_id == user_id).with_for_update())
    return {Role(role) for role in rows}


def grant_role(db: Session, user_id: int, role: Role) -> None:
    """Rolü ekler; zaten varsa bir şey yapmaz. Commit çağıranındır (#218).

    Oturumda eski görüntüden yüklenmiş bir `UserRole` nesnesi olabilir; ORM yerine doğrudan
    `INSERT` kullanılır. Kullanıcı satırı kilitli olmalı (`locked_roles`).
    """
    if role not in locked_roles(db, user_id):
        db.execute(insert(UserRole).values(user_id=user_id, role=Role(role).value))
        _forget_roles(db, user_id)


def revoke_role(db: Session, user_id: int, role: Role) -> None:
    """Rolü kaldırır; yoksa bir şey yapmaz. Commit çağıranındır (#218)."""
    db.execute(
        delete(UserRole).where(UserRole.user_id == user_id, UserRole.role == Role(role).value)
    )
    _forget_roles(db, user_id)


def _forget_roles(db: Session, user_id: int) -> None:
    """Doğrudan SQL'den sonra oturumdaki `user.roles` eskir; sonraki erişimde yeniden okunur."""
    user = db.get(User, user_id)
    if user is not None:
        db.expire(user, ["roles"])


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


def is_demo_account(db: Session, user_id: int) -> bool:
    """Hesap demo hesabı mı (FR-35)? Kilitsiz okunur: bayrak aynı anda kaldırılırsa check-in
    yine demo olarak işaretli kaydedilir, istatistik dışında kalır."""
    user = get_user(db, user_id)
    return user is not None and user.is_demo


def set_demo_account(db: Session, user_id: int, is_demo: bool) -> User:
    """Hesabı demo hesabı olarak işaretler ya da işareti kaldırır (ADR-0010 §4). Commit eder."""
    user = _require_user(db, user_id)
    user.is_demo = is_demo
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
