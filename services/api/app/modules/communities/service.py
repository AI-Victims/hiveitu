"""T-03.1 iş mantığı: topluluk (FR-09), üyelik, moderatör ataması ve duyurular (FR-10)."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate
from app.modules.auth.public import CurrentUser
from app.modules.courses.public import get_course
from app.modules.users.public import Role, get_user

from .models import (
    CODE_MAX,
    NAME_MAX,
    Announcement,
    Community,
    CommunityMember,
    CommunityModerator,
)
from .schemas import AnnouncementCreate, AnnouncementOut, AuthorOut, CommunityOut

COMMUNITY_NOT_FOUND = "COMMUNITY_NOT_FOUND"
COURSE_NOT_FOUND = "COURSE_NOT_FOUND"
_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali


@dataclass(frozen=True)
class CommunityRef:
    """Diğer modüllere açılan topluluk bilgisi. ORM nesnesi dışarı verilmez."""

    id: int
    course_id: int | None
    code: str
    name: str


def _ref(community: Community) -> CommunityRef:
    return CommunityRef(
        id=community.id, course_id=community.course_id, code=community.code, name=community.name
    )


def _course_not_found() -> NotFoundError:
    return NotFoundError(COURSE_NOT_FOUND, "Ders bulunamadı.")


def _community_or_404(db: Session, community_id: int) -> Community:
    community = db.get(Community, community_id)
    if community is None:
        raise NotFoundError(COMMUNITY_NOT_FOUND, "Topluluk bulunamadı.")
    return community


def _community_of_course(db: Session, course_id: int) -> Community | None:
    return db.scalars(select(Community).where(Community.course_id == course_id)).first()


def _insert_once(db: Session, row: object) -> bool:
    """Satırı SAVEPOINT içinde ekler; unique ihlalinde (zaten var) `False` döner.

    Eşzamanlı iki istek aynı satırı eklemeye çalışırsa biri unique'e takılır; transaction'ın
    geri kalanı bozulmaz. Diğer bütünlük hataları (ör. olmayan kullanıcıya FK) yeniden fırlatılır.
    """
    try:
        with db.begin_nested():
            db.add(row)
        return True
    except IntegrityError as exc:
        if getattr(exc.orig, "args", (None,))[0] == _MYSQL_DUPLICATE_ENTRY:
            return False
        raise


# ---------------------------------------------------------------------------
# Topluluk
# ---------------------------------------------------------------------------
def _create_for_course(db: Session, *, course_id: int, code: str, name: str) -> Community:
    community = Community(course_id=course_id, code=code, name=name)
    if _insert_once(db, community):
        return community
    # Aynı anda başka bir istek oluşturdu. REPEATABLE READ'de düz SELECT o satırı görmez
    # (transaction'ın ilk okuması anlık görüntüyü sabitledi); kilitli okuma son hali okur.
    # FOR SHARE, FOR UPDATE değil: unique'e takılan INSERT var olan satırda paylaşımlı kilit
    # bırakır (savepoint geri alınsa da). FOR UPDATE onu yükseltmeye çalışır; aynı anda iki
    # istek bunu yaparsa birbirini bekler ve MySQL birini 1213 Deadlock ile geri alır.
    return db.scalars(
        select(Community).where(Community.course_id == course_id).with_for_update(read=True)
    ).one()


def get_or_create_for_course(db: Session, user: CurrentUser, course_id: int) -> CommunityOut:
    """Dersin topluluğu (FR-09: her dersin topluluğu vardır).

    Katalogdaki aktif bir ders için ilk erişimde oluşturulur. Ders sonradan pasifleşirse
    var olan topluluk okunmaya devam eder; pasif veya olmayan ders için yeni topluluk açılmaz.
    """
    community = _community_of_course(db, course_id)
    if community is None:
        course = get_course(db, course_id)
        if course is None or not course.is_active:
            raise _course_not_found()
        community = _create_for_course(db, course_id=course.id, code=course.code, name=course.name)
        db.commit()
    return _out(db, user, community)


def get_community(db: Session, user: CurrentUser, community_id: int) -> CommunityOut:
    return _out(db, user, _community_or_404(db, community_id))


def _member_counts(db: Session, community_ids: Iterable[int]) -> dict[int, int]:
    ids = list(community_ids)
    if not ids:
        return {}
    rows = db.execute(
        select(CommunityMember.community_id, func.count())
        .where(CommunityMember.community_id.in_(ids))
        .group_by(CommunityMember.community_id)
    )
    return {community_id: count for community_id, count in rows}


def _ids_with_user(db: Session, model: type, user_id: int, community_ids: list[int]) -> set[int]:
    if not community_ids:
        return set()
    return set(
        db.scalars(
            select(model.community_id).where(
                model.user_id == user_id, model.community_id.in_(community_ids)
            )
        )
    )


def _outs(db: Session, user: CurrentUser, communities: list[Community]) -> list[CommunityOut]:
    ids = [c.id for c in communities]
    counts = _member_counts(db, ids)
    joined = _ids_with_user(db, CommunityMember, user.id, ids)
    if Role.ADMIN in user.roles:
        moderated = set(ids)
    elif Role.COMMUNITY_MODERATOR in user.roles:
        moderated = _ids_with_user(db, CommunityModerator, user.id, ids)
    else:
        moderated = set()
    return [
        CommunityOut(
            id=c.id,
            course_id=c.course_id,
            code=c.code,
            name=c.name,
            member_count=counts.get(c.id, 0),
            is_member=c.id in joined,
            can_moderate=c.id in moderated,
        )
        for c in communities
    ]


def _out(db: Session, user: CurrentUser, community: Community) -> CommunityOut:
    return _outs(db, user, [community])[0]


def list_my_communities(
    db: Session, user: CurrentUser, params: CursorParams
) -> CursorPage[CommunityOut]:
    """Kullanıcının üyesi olduğu topluluklar, ad sırasıyla."""
    stmt = (
        select(Community)
        .join(CommunityMember, CommunityMember.community_id == Community.id)
        .where(CommunityMember.user_id == user.id)
    )
    page = paginate(db, stmt, params, order_by=(Community.name, Community.id), descending=False)
    return CursorPage(items=_outs(db, user, page.items), next_cursor=page.next_cursor)


# ---------------------------------------------------------------------------
# Üyelik
# ---------------------------------------------------------------------------
def _add_member(db: Session, community_id: int, user_id: int) -> None:
    exists = db.scalar(
        select(CommunityMember.id).where(
            CommunityMember.community_id == community_id, CommunityMember.user_id == user_id
        )
    )
    if exists is None:
        _insert_once(db, CommunityMember(community_id=community_id, user_id=user_id))


def join(db: Session, user: CurrentUser, community_id: int) -> CommunityOut:
    """Topluluğa katılır. Zaten üyeyse bir şey değişmez."""
    community = _community_or_404(db, community_id)
    _add_member(db, community.id, user.id)
    db.commit()
    return _out(db, user, community)


def leave(db: Session, user: CurrentUser, community_id: int) -> None:
    """Topluluktan ayrılır. Üye değilse bir şey değişmez."""
    community = _community_or_404(db, community_id)
    db.execute(
        delete(CommunityMember).where(
            CommunityMember.community_id == community.id, CommunityMember.user_id == user.id
        )
    )
    db.commit()


# ---------------------------------------------------------------------------
# Moderatör ataması (yalnızca admin)
# ---------------------------------------------------------------------------
def assign_moderator(db: Session, community_id: int, user_id: int) -> None:
    community = _community_or_404(db, community_id)
    target = get_user(db, user_id)
    if target is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    if Role.COMMUNITY_MODERATOR not in target.role_set:
        raise AppError(
            "USER_NOT_MODERATOR",
            "Yalnızca topluluk moderatörü rolü olan kullanıcılar atanabilir.",
            status_code=422,
        )
    assigned = db.scalar(
        select(CommunityModerator.id).where(
            CommunityModerator.community_id == community.id, CommunityModerator.user_id == user_id
        )
    )
    if assigned is None:
        _insert_once(db, CommunityModerator(community_id=community.id, user_id=user_id))
    db.commit()


def remove_moderator(db: Session, community_id: int, user_id: int) -> None:
    community = _community_or_404(db, community_id)
    db.execute(
        delete(CommunityModerator).where(
            CommunityModerator.community_id == community.id, CommunityModerator.user_id == user_id
        )
    )
    db.commit()


def _is_assigned(db: Session, community_id: int, user_id: int) -> bool:
    return bool(_ids_with_user(db, CommunityModerator, user_id, [community_id]))


def _can_moderate(db: Session, roles: frozenset[Role], user_id: int, community_id: int) -> bool:
    if Role.ADMIN in roles:
        return True
    return Role.COMMUNITY_MODERATOR in roles and _is_assigned(db, community_id, user_id)


# ---------------------------------------------------------------------------
# Duyurular
# ---------------------------------------------------------------------------
def _announcement_out(announcement: Announcement) -> AnnouncementOut:
    return AnnouncementOut(
        id=announcement.id,
        community_id=announcement.community_id,
        title=announcement.title,
        body=announcement.body,
        author=AuthorOut(id=announcement.author.id, full_name=announcement.author.full_name),
        created_at=announcement.created_at.replace(tzinfo=UTC),
    )


def publish_announcement(
    db: Session, user: CurrentUser, community_id: int, payload: AnnouncementCreate
) -> AnnouncementOut:
    """Duyuru yayımlar (FR-10): yalnızca bu topluluğun moderatörü veya admin."""
    community = _community_or_404(db, community_id)
    if not _can_moderate(db, user.roles, user.id, community.id):
        raise ForbiddenError()
    announcement = Announcement(
        community_id=community.id, author_id=user.id, title=payload.title, body=payload.body
    )
    db.add(announcement)
    db.commit()
    db.refresh(announcement)
    return _announcement_out(announcement)


def list_announcements(
    db: Session, community_id: int, params: CursorParams
) -> CursorPage[AnnouncementOut]:
    """Topluluğun duyuruları, en yeni üstte. Giriş yapmış herkes görür (FR-09)."""
    community = _community_or_404(db, community_id)
    stmt = select(Announcement).where(Announcement.community_id == community.id)
    page = paginate(db, stmt, params, order_by=(Announcement.created_at, Announcement.id))
    return CursorPage(
        items=[_announcement_out(a) for a in page.items], next_cursor=page.next_cursor
    )


# ---------------------------------------------------------------------------
# Diğer modüller için (public.py)
# ---------------------------------------------------------------------------
def is_member(db: Session, user_id: int, course_id: int) -> bool:
    community = _community_of_course(db, course_id)
    return community is not None and bool(
        _ids_with_user(db, CommunityMember, user_id, [community.id])
    )


def can_moderate(db: Session, user_id: int, course_id: int) -> bool:
    """Kullanıcı dersin topluluğunda moderasyon yapabilir mi (admin veya atanmış moderatör).

    Admin için dersin varlığına bakılmaz (olmayan derste de `True`); dersi çağıran doğrular.
    """
    user = get_user(db, user_id)
    if user is None:
        return False
    roles = user.role_set
    if Role.ADMIN in roles:
        return True
    community = _community_of_course(db, course_id)
    return community is not None and _can_moderate(db, roles, user_id, community.id)


def ensure_community_for_course(
    db: Session,
    *,
    course_id: int | None = None,
    code: str | None = None,
    name: str | None = None,
    member_ids: Iterable[int] = (),
) -> CommunityRef:
    """Dersin topluluğunu bulur ya da oluşturur ve `member_ids`'i üye yapar (FR-17).

    `course_id` verilirse kod ve ad dersten alınır (ders pasif olabilir). Açılmayan bir ders
    için `course_id` yerine `code` ve `name` verilir (boş ya da uzunsa `ValueError`); aynı
    koddaki ders satırsız topluluk yeniden kullanılır. Yalnızca `flush` yapar: commit
    çağıranın transaction'ındadır.
    """
    if course_id is not None:
        community = _community_of_course(db, course_id)
        if community is None:
            course = get_course(db, course_id)
            if course is None:
                raise _course_not_found()
            community = _create_for_course(
                db, course_id=course.id, code=course.code, name=course.name
            )
    else:
        code, name = " ".join((code or "").split()), " ".join((name or "").split())
        if not code or not name or len(code) > CODE_MAX or len(name) > NAME_MAX:
            raise ValueError(
                f"course_id ya da boş olmayan code (en fazla {CODE_MAX}) ve name "
                f"(en fazla {NAME_MAX} karakter) verilmeli."
            )
        community = db.scalars(
            select(Community).where(Community.course_id.is_(None), Community.code == code)
        ).first()
        if community is None:
            community = Community(course_id=None, code=code, name=name)
            db.add(community)
            db.flush()
    for user_id in dict.fromkeys(member_ids):
        _add_member(db, community.id, user_id)
    db.flush()
    return _ref(community)


def list_user_communities(db: Session, user_id: int) -> list[CommunityRef]:
    """Kullanıcının üyesi olduğu topluluklar, ad sırasıyla (FR-38 profil)."""
    communities = db.scalars(
        select(Community)
        .join(CommunityMember, CommunityMember.community_id == Community.id)
        .where(CommunityMember.user_id == user_id)
        .order_by(Community.name, Community.id)
    )
    return [_ref(c) for c in communities]
