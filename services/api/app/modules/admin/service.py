"""T-12.1 yönetim servisi (#34): kullanıcılar (FR-43), dersler (FR-44), dilekçe eşiği (FR-46).

Admin modülünün kendi tablosu yoktur: her işlem, verinin sahibi olan modülün `public.py`'sine
devredilir (ADR-0001). Burada yalnızca yöneticiye özel kurallar bulunur.
"""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams
from app.modules.courses.public import CourseImportReport, import_course_csv, set_current_term
from app.modules.petitions.public import (
    describe_signature_threshold,
    open_communities_reaching_threshold,
    set_signature_threshold,
)
from app.modules.users import public as users
from app.modules.users.public import Role, User, UserStatus

from .schemas import AdminUserOut, PetitionThresholdOut, PetitionThresholdUpdateOut


# ---------------------------------------------------------------------------
# Kullanıcılar (FR-43)
# ---------------------------------------------------------------------------
def _user_out(user: User) -> AdminUserOut:
    return AdminUserOut(
        **users.to_user_out(user).model_dump(),
        status=UserStatus(user.status),
        is_demo=user.is_demo,
    )


def list_users(db: Session, params: CursorParams, q: str | None) -> CursorPage[AdminUserOut]:
    page = users.list_users(db, params, q)
    return CursorPage(items=[_user_out(u) for u in page.items], next_cursor=page.next_cursor)


def get_user(db: Session, user_id: int) -> AdminUserOut:
    user = users.get_user(db, user_id)
    if user is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    return _user_out(user)


def _require_still_admin(db: Session, admin_id: int, target_id: int) -> None:
    """Yönetici bu arada çıkarıldıysa ya da askıya alındıysa işlem yapamaz (son yönetici)."""
    if not users.lock_active_admin(db, admin_id, target_id=target_id):
        raise ForbiddenError()


def set_user_roles(db: Session, admin_id: int, user_id: int, roles: Sequence[Role]) -> AdminUserOut:
    if user_id == admin_id and Role.ADMIN not in roles:
        raise ConflictError("ADMIN_SELF_DEMOTION", "Kendi yönetici rolünüzü kaldıramazsınız.")
    _require_still_admin(db, admin_id, user_id)
    if not get_user(db, user_id).email_verified:
        # `scripts/manage_users.py` ile aynı kural: hesabı adresin sahibi açmamış olabilir.
        raise ConflictError(
            "USER_NOT_VERIFIED", "E-postası doğrulanmamış bir hesabın rolleri değiştirilemez."
        )
    return _user_out(users.set_user_roles(db, user_id, roles))


def set_user_status(db: Session, admin_id: int, user_id: int, status: UserStatus) -> AdminUserOut:
    if user_id == admin_id and status == UserStatus.SUSPENDED:
        raise ConflictError("ADMIN_SELF_SUSPENSION", "Kendi hesabınızı askıya alamazsınız.")
    _require_still_admin(db, admin_id, user_id)
    return _user_out(users.set_user_status(db, user_id, status))


def set_demo_account(db: Session, admin_id: int, user_id: int, is_demo: bool) -> AdminUserOut:
    """Demo hesabı işareti (FR-35, ADR-0010 §4): deploy gerekmeden eklenip kaldırılır."""
    _require_still_admin(db, admin_id, user_id)
    return _user_out(users.set_demo_account(db, user_id, is_demo))


# ---------------------------------------------------------------------------
# Dersler (FR-44, ADR-0011 §3.5)
# ---------------------------------------------------------------------------
def import_courses(
    db: Session, *, term_code: str, term_name: str, data: bytes, make_current: bool
) -> CourseImportReport:
    report = import_course_csv(db, term_code=term_code, term_name=term_name, data=data)
    # Geçerli satır yoksa hiçbir şey yüklenmez ve dönem de açılmamış olabilir: yalnızca rapor döner.
    if make_current and report.courses_loaded:
        set_current_term(db, report.term_code)
    return report


# ---------------------------------------------------------------------------
# Dilekçe imza eşiği (FR-46, FR-17)
# ---------------------------------------------------------------------------
def get_petition_threshold(db: Session) -> PetitionThresholdOut:
    current = describe_signature_threshold(db)
    return PetitionThresholdOut(threshold=current.value, source=current.source)


def set_petition_threshold(db: Session, value: int) -> PetitionThresholdUpdateOut:
    """Eşiği kaydeder ve eşiği geçmiş dilekçelerin topluluklarını açar.

    Tarama idempotent; yarışta eski önceki değere göre karar verilmesin diye her kayıtta yapılır.
    Yarıda kalan bir isteği tekrarlamak da eksik toplulukları tamamlar. Açılmış topluluk yükselen
    eşikte kapanmaz.
    """
    set_signature_threshold(db, value)
    opened = open_communities_reaching_threshold(db)
    return PetitionThresholdUpdateOut(
        **get_petition_threshold(db).model_dump(), opened_communities=opened
    )
