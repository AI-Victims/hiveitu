"""T-03.1 iş mantığı: topluluk (FR-09), üyelik, moderatör ataması, duyurular (FR-10),
başlıklar (FR-11), yorumlar ve `since` polling'i (FR-12, ADR-0009).

Bildirim (FR-36 a, #130): başlığa yazılan yorum, başlık sahibine bir `thread_reply` üretir. Yalnızca
başlık sahibi alır; kendi başlığına yazana `notify` bildirim üretmez. Başlık kaldırılınca
bildirimlerdeki başlık adı silinir."""

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, Select, and_, delete, func, select, tuple_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, load_only, noload

from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, decode_cursor, encode_cursor, paginate
from app.modules.auth.public import CurrentUser
from app.modules.courses.public import get_course
from app.modules.moderation.public import ItemType, register_check
from app.modules.notifications.public import (
    NotificationEvent,
    NotificationTarget,
    clear_target_title,
    notify,
)
from app.modules.users.public import (
    Role,
    User,
    UserStatus,
    get_user,
    grant_role,
    lock_active_admin,
)

from .models import (
    CODE_MAX,
    NAME_MAX,
    Announcement,
    Community,
    CommunityMember,
    CommunityModerator,
    CommunityThread,
    ThreadComment,
)
from .schemas import (
    AnnouncementCreate,
    AnnouncementOut,
    AuthorOut,
    CommentCreate,
    CommentOut,
    CommentPage,
    CommunityMemberOut,
    CommunityOut,
    ThreadCreate,
    ThreadOut,
)

COMMUNITY_NOT_FOUND = "COMMUNITY_NOT_FOUND"
COURSE_NOT_FOUND = "COURSE_NOT_FOUND"
_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali
THREAD_NOT_FOUND = "THREAD_NOT_FOUND"
THREAD_REMOVED = "THREAD_REMOVED"
MAX_PINNED = 3  # topluluk başına, duyuru ve tartışma için ayrı ayrı (#424)

# `next_since` yalnızca bu kadar eski satırları geçer (ADR-0009 §1). Zaman damgası ve id insert
# anında atanır: transaction'ı geç biten bir yorum, sonra eklenip önce commit edilen bir yorumun
# gerisinde kalabilir. Daha yeni satırlar bir sonraki çağrıda tekrar gönderilir; istemci
# yorumları `id` ile günceller. Transaction'lar tek insert'ten ibaret olduğu için 2 sn yeterli.
SETTLE_SECONDS = 2
_BEGINNING = datetime(1970, 1, 1)
_LIKE_ESCAPE = "!"


def _now() -> datetime:
    """UTC, saat dilimi bilgisi olmadan (tablolar böyle saklar). Testler bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None)


@dataclass(frozen=True)
class CommunityRef:
    """Diğer modüllere açılan topluluk bilgisi. ORM nesnesi dışarı verilmez."""

    id: int
    course_id: int | None
    code: str
    name: str


@dataclass(frozen=True)
class ReportableContent:
    """Bildirilebilen başlık ya da yorum (#34). Kaldırılmış olsa da `text` doludur: yalnızca
    moderasyon kaydı için, kullanıcıya gösterilmeden önce `is_removed` kontrol edilmeli."""

    id: int
    community_id: int
    author_id: int
    text: str
    is_removed: bool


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


def _lock_community(db: Session, community_id: int, *, share: bool = False) -> None:
    """Topluluk satırını kilitler (ADR-0014 §3.1: önce üst satır).

    Başlık, yorum ya da duyuru ekleyen veya kaldıran her yol, kendi satırını
    kilitlemeden ÖNCE bunu `share=True` ile çağırır; bu yollar topluluk satırında birbirini
    beklemez. Sabitleme (#424) `FOR UPDATE` alır, sonra topluluğun satırlarını kilitler.

    Transaction topluluğu sonradan, dolaylı olarak da kilitler: MySQL, satır eklenirken ve yabancı
    anahtarın index'indeki bir sütun değişirken üst satırı kilitler (ör. moderasyon kaldırırken
    kuyruk satırının `state`'i). Satırını önce kilitleyen yol o anda topluluğu beklerken sabitleme
    de o satırı bekler ve biri 1213 Deadlock alırdı.
    """
    db.execute(
        select(Community.id).where(Community.id == community_id).with_for_update(read=share)
    ).all()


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
def _user_or_404(db: Session, user_id: int) -> User:
    user = get_user(db, user_id)
    if user is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    return user


def assign_moderator(db: Session, admin_id: int, community_id: int, user_id: int) -> None:
    """Kullanıcıyı topluluğun moderatörü yapar; moderatör rolü yoksa onu da verir (#407).

    Atama ve rol aynı commit'tedir. Önce iki hesabın satırı kilitlenir: rolü değiştiren her yol
    aynı kilidi alır ve yöneticiliği bu arada kaldırılan kişi 403 alır (ADR-0014).
    """
    community = _community_or_404(db, community_id)
    if not lock_active_admin(db, admin_id, target_id=user_id):
        raise ForbiddenError()
    if not _user_or_404(db, user_id).email_verified:
        # `/admin` rol uçlarıyla aynı kural: hesabı adresin sahibi açmamış olabilir.
        raise ConflictError(
            "USER_NOT_VERIFIED", "E-postası doğrulanmamış bir hesap moderatör yapılamaz."
        )
    # Ön kontrol yok: düz okuma isteğin başındaki görüntüyü görür ve bu arada silinen atamayı
    # "zaten var" sanardı.
    _insert_once(db, CommunityModerator(community_id=community.id, user_id=user_id))
    grant_role(db, user_id, Role.COMMUNITY_MODERATOR)
    db.commit()


def remove_moderator(db: Session, community_id: int, user_id: int) -> None:
    """Atamayı kaldırır; rol kalır. Atanmamış kullanıcıda bir şey değişmez."""
    community = _community_or_404(db, community_id)
    _user_or_404(db, user_id)
    db.execute(
        delete(CommunityModerator).where(
            CommunityModerator.community_id == community.id, CommunityModerator.user_id == user_id
        )
    )
    db.commit()


def _moderates(community_id: int) -> ColumnElement[bool]:
    """Topluluğa atanmış VE moderatör rolü var (`CommunityModerator` ile `User` birleştirilmiş)."""
    return and_(
        CommunityModerator.community_id == community_id,
        User.roles.any(role=Role.COMMUNITY_MODERATOR.value),
    )


def _moderator_ids(db: Session, community_id: int, user_ids: list[int]) -> set[int]:
    """`user_ids` içinden bu topluluğa atanmış VE moderatör rolü olanlar, tek sorguyla."""
    if not user_ids:
        return set()
    return set(
        db.scalars(
            select(CommunityModerator.user_id)
            .join(User, User.id == CommunityModerator.user_id)
            .where(_moderates(community_id), CommunityModerator.user_id.in_(user_ids))
        )
    )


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
        is_pinned=bool(announcement.pin_rank),
    )


def publish_announcement(
    db: Session, user: CurrentUser, community_id: int, payload: AnnouncementCreate
) -> AnnouncementOut:
    """Duyuru yayımlar (FR-10): yalnızca bu topluluğun moderatörü veya admin."""
    community = _community_or_404(db, community_id)
    if not _can_moderate(db, user.roles, user.id, community.id):
        raise ForbiddenError()
    _lock_community(db, community.id, share=True)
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
    """Topluluğun duyuruları: sabitlenenler önce, sonra en yeni üstte.
    Giriş yapmış herkes görür (FR-09)."""
    community = _community_or_404(db, community_id)
    stmt = select(Announcement).where(Announcement.community_id == community.id)
    page = paginate(
        db,
        stmt,
        params,
        order_by=(Announcement.pin_rank, Announcement.created_at, Announcement.id),
    )
    return CursorPage(
        items=[_announcement_out(a) for a in page.items], next_cursor=page.next_cursor
    )


# ---------------------------------------------------------------------------
# Üye listesi: çalışma grubu davetleri (#297, FR-20) ve topluluk sayfası (#407, FR-43)
# ---------------------------------------------------------------------------
def _contains_pattern(text: str) -> str:
    for char in (_LIKE_ESCAPE, "%", "_"):
        text = text.replace(char, _LIKE_ESCAPE + char)
    return f"%{text}%"


def _listable_users() -> Select[tuple[User]]:
    """Listelerde görünebilen hesaplar: etkin ve e-postası doğrulanmış."""
    # Rolleri (`selectin`) ve diğer sütunları (e-posta, şifre özeti) yüklenmez.
    return (
        select(User)
        .options(load_only(User.id, User.full_name), noload(User.roles))
        .where(User.status == UserStatus.ACTIVE.value, User.email_verified_at.is_not(None))
    )


def list_moderators(
    db: Session, user: CurrentUser, community_id: int, params: CursorParams
) -> CursorPage[CommunityMemberOut]:
    """Topluluğun moderatörleri, ada göre; topluluğa üye olmasalar da (#407). Erişim ve
    listelenmeyen hesaplar `list_members` ile aynı."""
    community = _community_or_404(db, community_id)
    _require_access(db, user, community.id)
    stmt = (
        _listable_users()
        .join(CommunityModerator, CommunityModerator.user_id == User.id)
        .where(_moderates(community.id))
    )
    page = paginate(db, stmt, params, order_by=(User.full_name, User.id), descending=False)
    return CursorPage(
        items=[
            CommunityMemberOut(id=u.id, full_name=u.full_name, is_moderator=True)
            for u in page.items
        ],
        next_cursor=page.next_cursor,
    )


def list_members(
    db: Session, user: CurrentUser, community_id: int, params: CursorParams, q: str | None
) -> CursorPage[CommunityMemberOut]:
    """Topluluğun üyeleri, ada göre. Başlıklarla aynı erişim: üyeler, atanmış moderatörler ve
    adminler. Askıdaki ve e-postası doğrulanmamış hesaplar listelenmez. `q` adda geçen metni
    büyük/küçük harf ayırmadan arar."""
    community = _community_or_404(db, community_id)
    _require_access(db, user, community.id)
    stmt = (
        _listable_users()
        .join(CommunityMember, CommunityMember.user_id == User.id)
        .where(CommunityMember.community_id == community.id)
    )
    query = " ".join((q or "").split())
    if query:
        # MySQL harmanlaması `ı`'yı `i` saymaz (#301): adda ve aramada `ı` → `i` çevrilir.
        stmt = stmt.where(
            func.replace(User.full_name, "ı", "i").ilike(
                _contains_pattern(query.replace("ı", "i")), escape=_LIKE_ESCAPE
            )
        )
    page = paginate(db, stmt, params, order_by=(User.full_name, User.id), descending=False)
    moderators = _moderator_ids(db, community.id, [u.id for u in page.items])
    return CursorPage(
        items=[
            CommunityMemberOut(id=u.id, full_name=u.full_name, is_moderator=u.id in moderators)
            for u in page.items
        ],
        next_cursor=page.next_cursor,
    )


# ---------------------------------------------------------------------------
# Başlıklar ve yorumlar: yalnızca üyeler, topluluğun moderatörleri ve adminler (FR-09, FR-11)
# ---------------------------------------------------------------------------
def _require_access(db: Session, user: CurrentUser, community_id: int) -> None:
    if Role.ADMIN in user.roles or _ids_with_user(db, CommunityMember, user.id, [community_id]):
        return
    if Role.COMMUNITY_MODERATOR in user.roles and _is_assigned(db, community_id, user.id):
        return
    raise ForbiddenError("COMMUNITY_MEMBERS_ONLY", "Bu içeriği görmek için topluluğa katılın.")


def _thread_not_found() -> NotFoundError:
    return NotFoundError(THREAD_NOT_FOUND, "Başlık bulunamadı.")


def _thread_or_404(db: Session, thread_id: int) -> CommunityThread:
    thread = db.get(CommunityThread, thread_id)
    if thread is None:
        raise _thread_not_found()
    return thread


def _accessible_thread(db: Session, user: CurrentUser, thread_id: int) -> CommunityThread:
    thread = _thread_or_404(db, thread_id)
    _require_access(db, user, thread.community_id)
    return thread


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC)


def _author(user: User) -> AuthorOut:
    return AuthorOut(id=user.id, full_name=user.full_name)


def _thread_outs(db: Session, threads: list[CommunityThread]) -> list[ThreadOut]:
    ids = [t.id for t in threads]
    counts: dict[int, int] = {}
    if ids:
        rows = db.execute(
            select(ThreadComment.thread_id, func.count())
            .where(ThreadComment.thread_id.in_(ids), ThreadComment.removed_at.is_(None))
            .group_by(ThreadComment.thread_id)
        )
        counts = {thread_id: count for thread_id, count in rows}
    return [
        ThreadOut(
            id=t.id,
            community_id=t.community_id,
            title=None if t.removed_at else t.title,
            body=None if t.removed_at else t.body,
            author=_author(t.author),
            created_at=_utc(t.created_at),
            last_activity_at=_utc(t.last_activity_at),
            comment_count=counts.get(t.id, 0),
            is_removed=t.removed_at is not None,
            is_pinned=bool(t.pin_rank),
        )
        for t in threads
    ]


def list_threads(
    db: Session, user: CurrentUser, community_id: int, params: CursorParams
) -> CursorPage[ThreadOut]:
    """Topluluğun başlıkları: sabitlenenler önce, sonra son etkinlik (açılış ya da son yorum)
    en üstte."""
    community = _community_or_404(db, community_id)
    _require_access(db, user, community.id)
    stmt = select(CommunityThread).where(CommunityThread.community_id == community.id)
    page = paginate(
        db,
        stmt,
        params,
        order_by=(CommunityThread.pin_rank, CommunityThread.last_activity_at, CommunityThread.id),
    )
    return CursorPage(items=_thread_outs(db, page.items), next_cursor=page.next_cursor)


def create_thread(
    db: Session, user: CurrentUser, community_id: int, payload: ThreadCreate
) -> ThreadOut:
    community = _community_or_404(db, community_id)
    _require_access(db, user, community.id)
    _lock_community(db, community.id, share=True)
    now = _now()
    thread = CommunityThread(
        community_id=community.id,
        author_id=user.id,
        title=payload.title,
        body=payload.body,
        created_at=now,
        updated_at=now,
        last_activity_at=now,
    )
    db.add(thread)
    db.flush()
    register_check(db, ItemType.THREAD, thread.id, community.id)
    db.commit()
    db.refresh(thread)
    return _thread_outs(db, [thread])[0]


def get_thread(db: Session, user: CurrentUser, thread_id: int) -> ThreadOut:
    return _thread_outs(db, [_accessible_thread(db, user, thread_id)])[0]


def _comment_out(comment: ThreadComment, *, thread_removed: bool = False) -> CommentOut:
    """`thread_removed`: başlık kaldırıldıysa gövde de boş döner (#34). `is_removed` yorumun kendi
    durumudur ve değişmez."""
    return CommentOut(
        id=comment.id,
        thread_id=comment.thread_id,
        body=None if thread_removed or comment.removed_at else comment.body,
        author=_author(comment.author),
        created_at=_utc(comment.created_at),
        updated_at=_utc(comment.updated_at),
        is_removed=comment.removed_at is not None,
    )


def create_comment(
    db: Session, user: CurrentUser, thread_id: int, payload: CommentCreate
) -> CommentOut:
    thread = _accessible_thread(db, user, thread_id)
    _lock_community(db, thread.community_id, share=True)
    now = _now()
    # Önce başlığı güncelleyen tek UPDATE, sonra yorum (#133):
    # - Başlık satırını baştan özel kilitler. Önce INSERT yapılsaydı, yorumun yabancı anahtarı
    #   başlığa paylaşımlı kilit alır ve aynı anda gelen iki yorum UPDATE'te birbirini bekleyip
    #   deadlock olurdu.
    # - `removed_at IS NULL` satırın son haliyle değerlendirilir: commit edilmemiş bir kaldırmayı
    #   bekler, sonra hiç satır güncellemez ve yorum 409 alır.
    # - GREATEST: son etkinlik, eski saatle gelen bir yorumla geri gitmez.
    # `rowcount` eşleşen satırı sayar (SQLAlchemy'nin MySQL sürücüsü FOUND_ROWS açar): GREATEST
    # değeri değiştirmese de 1'dir; 0 yalnızca başlık kaldırılmışsa.
    bumped = db.execute(
        update(CommunityThread)
        .where(CommunityThread.id == thread.id, CommunityThread.removed_at.is_(None))
        .values(last_activity_at=func.greatest(CommunityThread.last_activity_at, now))
        .execution_options(synchronize_session=False)
    ).rowcount
    if not bumped:
        db.rollback()
        raise ConflictError(THREAD_REMOVED, "Bu başlık kaldırıldı; yorum yazılamaz.")
    comment = ThreadComment(
        thread_id=thread.id, author_id=user.id, body=payload.body, created_at=now, updated_at=now
    )
    db.add(comment)
    db.flush()
    register_check(db, ItemType.COMMENT, comment.id, thread.community_id)
    thread_id, title, author_id = thread.id, thread.title, thread.author_id
    db.commit()
    notify(
        db,
        user_id=author_id,
        event=NotificationEvent.THREAD_REPLY,
        target_type=NotificationTarget.THREAD,
        target_id=thread_id,
        actor_id=user.id,
        target_title=title,
    )
    db.refresh(comment)
    return _comment_out(comment)


def _since_token(updated_at: datetime, comment_id: int) -> str:
    return encode_cursor([updated_at, comment_id])


def _decode_since(since: str) -> tuple[datetime, int]:
    invalid = BadRequestError("INVALID_SINCE", "Polling imleci (since) geçersiz.")
    try:
        updated_at, comment_id = decode_cursor(since, expected_len=2)
    except BadRequestError as exc:
        raise invalid from exc
    if not isinstance(updated_at, datetime) or type(comment_id) is not int:
        raise invalid
    return updated_at, comment_id


def _settled_watermark(db: Session, thread_id: int, cutoff: datetime) -> str:
    """Oturmuş (cutoff'tan eski) en son değişikliğin `since` token'ı."""
    row = db.execute(
        select(ThreadComment.updated_at, ThreadComment.id)
        .where(ThreadComment.thread_id == thread_id, ThreadComment.updated_at <= cutoff)
        .order_by(ThreadComment.updated_at.desc(), ThreadComment.id.desc())
        .limit(1)
    ).first()
    return _since_token(*row) if row else _since_token(_BEGINNING, 0)


def list_comments(
    db: Session, user: CurrentUser, thread_id: int, params: CursorParams, since: str | None
) -> CommentPage:
    """Yorumlar (ADR-0009 §1); üç kullanım için `CommentPage`'e bakın."""
    thread = _accessible_thread(db, user, thread_id)
    if since is not None and params.cursor is not None:
        raise BadRequestError("SINCE_WITH_CURSOR", "`since` ve `cursor` birlikte gönderilemez.")
    cutoff = _now() - timedelta(seconds=SETTLE_SECONDS)
    by_thread = ThreadComment.thread_id == thread.id
    thread_removed = thread.removed_at is not None

    if since is not None:
        key = _decode_since(since)
        changed = list(
            db.scalars(
                select(ThreadComment)
                .where(by_thread, tuple_(ThreadComment.updated_at, ThreadComment.id) > key)
                .order_by(ThreadComment.updated_at, ThreadComment.id)
                .limit(params.limit)
            )
        )
        # Sıralama updated_at'e göre olduğu için oturmuş satırlar listenin başındadır.
        settled = [c for c in changed if c.updated_at <= cutoff]
        next_since = _since_token(settled[-1].updated_at, settled[-1].id) if settled else since
        return CommentPage(
            items=[_comment_out(c, thread_removed=thread_removed) for c in changed],
            next_since=next_since,
        )

    page = paginate(
        db, select(ThreadComment).where(by_thread), params, order_by=(ThreadComment.id,)
    )
    return CommentPage(
        items=[_comment_out(c, thread_removed=thread_removed) for c in reversed(page.items)],
        next_cursor=page.next_cursor,
        next_since=None if params.cursor else _settled_watermark(db, thread.id, cutoff),
    )


def remove_thread(db: Session, thread_id: int) -> None:
    """Başlığı kaldırır (FR-42, #34). İçerik gizlenir; zaten kaldırılmışsa bir şey değişmez.
    Sabitlemesi de düşer (#424). Yalnızca `flush` yapar: commit çağıranın transaction'ındadır."""
    community_id = db.scalar(
        select(CommunityThread.community_id).where(CommunityThread.id == thread_id)
    )
    if community_id is None:
        raise _thread_not_found()
    _lock_community(db, community_id, share=True)
    # Kilitli okuma: istek başındaki görüntüde olmayan bir sabitleme de görülür ve silinir.
    thread = db.scalars(
        select(CommunityThread)
        .where(CommunityThread.id == thread_id)
        .with_for_update(of=CommunityThread)
        .execution_options(populate_existing=True)
    ).one()
    if thread.removed_at is None:
        thread.removed_at = thread.updated_at = _now()
        thread.pinned_at = None
        clear_target_title(db, target_type=NotificationTarget.THREAD, target_id=thread.id)
        db.flush()


# ---------------------------------------------------------------------------
# Sabitleme (#424): yalnızca topluluğun moderatörü veya admin
# ---------------------------------------------------------------------------
def _pinnable_community(db: Session, user: CurrentUser, community_id: int) -> Community:
    community = _community_or_404(db, community_id)
    if not _can_moderate(db, user.roles, user.id, community.id):
        raise ForbiddenError()
    return community


def _locked_in_community[T: (Announcement, CommunityThread)](
    db: Session, model: type[T], community_id: int, item_id: int
) -> T | None:
    return db.scalars(
        select(model)
        .where(model.id == item_id, model.community_id == community_id)
        .with_for_update(of=model)
        .execution_options(populate_existing=True)
    ).first()


def _require_free_pin(
    db: Session, model: type[Announcement] | type[CommunityThread], community_id: int, noun: str
) -> None:
    """Sınır doluysa 409. Çağıran topluluğu `FOR UPDATE` ile kilitlemiş olmalı.

    Kilitli okuma: düz okuma isteğin başındaki görüntüyü sayar ve bu arada commit edilen
    sabitlemeyi görmezdi. Index zorunlu: topluluk tablonun çoğunu oluşturunca MySQL tam taramayı
    seçer ve başka toplulukların satırlarını da kilitlerdi.
    """
    (index,) = (i for i in model.__table__.indexes if i.columns[0].name == "community_id")
    pinned = db.scalars(
        select(model.id)
        .with_hint(model, f"FORCE INDEX ({index.name})", "mysql")
        .where(model.community_id == community_id, model.pin_rank == 1)
        .with_for_update()
    ).all()
    if len(pinned) >= MAX_PINNED:
        raise ConflictError(
            "PIN_LIMIT_REACHED",
            f"En fazla {MAX_PINNED} {noun} sabitlenebilir. Önce birinin sabitlemesini kaldırın.",
        )


def _announcement_not_found() -> NotFoundError:
    return NotFoundError("ANNOUNCEMENT_NOT_FOUND", "Duyuru bulunamadı.")


def pin_announcement(
    db: Session, user: CurrentUser, community_id: int, announcement_id: int
) -> None:
    """Duyuruyu sabitler; zaten sabitse bir şey değişmez."""
    community = _pinnable_community(db, user, community_id)
    _lock_community(db, community.id)
    announcement = _locked_in_community(db, Announcement, community.id, announcement_id)
    if announcement is None:
        raise _announcement_not_found()
    if announcement.pinned_at is None:
        _require_free_pin(db, Announcement, community.id, "duyuru")
        announcement.pinned_at = _now()
    db.commit()


def unpin_announcement(
    db: Session, user: CurrentUser, community_id: int, announcement_id: int
) -> None:
    """Duyurunun sabitlemesini kaldırır; sabit değilse bir şey değişmez."""
    community = _pinnable_community(db, user, community_id)
    announcement = _locked_in_community(db, Announcement, community.id, announcement_id)
    if announcement is None:
        raise _announcement_not_found()
    announcement.pinned_at = None
    db.commit()


def pin_thread(db: Session, user: CurrentUser, community_id: int, thread_id: int) -> None:
    """Başlığı sabitler; zaten sabitse bir şey değişmez. Son etkinlik zamanı değişmez."""
    community = _pinnable_community(db, user, community_id)
    _lock_community(db, community.id)
    thread = _locked_in_community(db, CommunityThread, community.id, thread_id)
    if thread is None:
        raise _thread_not_found()
    if thread.removed_at is not None:
        raise ConflictError(THREAD_REMOVED, "Bu başlık kaldırıldı; sabitlenemez.")
    if thread.pinned_at is None:
        _require_free_pin(db, CommunityThread, community.id, "tartışma")
        thread.pinned_at = thread.updated_at = _now()
    db.commit()


def unpin_thread(db: Session, user: CurrentUser, community_id: int, thread_id: int) -> None:
    """Başlığın sabitlemesini kaldırır; sabit değilse bir şey değişmez."""
    community = _pinnable_community(db, user, community_id)
    thread = _locked_in_community(db, CommunityThread, community.id, thread_id)
    if thread is None:
        raise _thread_not_found()
    if thread.pinned_at is not None:
        thread.pinned_at = None
        thread.updated_at = _now()
    db.commit()


def remove_comment(db: Session, comment_id: int) -> None:
    """Yorumu kaldırır (FR-42, #34). `updated_at` değiştiği için polling'de görünür.
    Zaten kaldırılmışsa bir şey değişmez. Yalnızca `flush` yapar."""
    comment = db.get(ThreadComment, comment_id)
    if comment is None:
        raise NotFoundError("COMMENT_NOT_FOUND", "Yorum bulunamadı.")
    community_id = db.scalar(
        select(CommunityThread.community_id).where(CommunityThread.id == comment.thread_id)
    )
    _lock_community(db, community_id, share=True)
    if comment.removed_at is None:
        comment.removed_at = comment.updated_at = _now()
        db.flush()


# ---------------------------------------------------------------------------
# Diğer modüller için (public.py)
# ---------------------------------------------------------------------------
def is_member(db: Session, user_id: int, course_id: int) -> bool:
    community = _community_of_course(db, course_id)
    return community is not None and bool(
        _ids_with_user(db, CommunityMember, user_id, [community.id])
    )


def get_community_ref(db: Session, community_id: int) -> CommunityRef | None:
    """Topluluk, id ile; ders satırı olmayanlar da dahil (#19 çalışma grupları)."""
    community = db.get(Community, community_id)
    return None if community is None else _ref(community)


def is_community_member(db: Session, user_id: int, community_id: int) -> bool:
    """Kullanıcı topluluğun üyesi mi; olmayan toplulukta `False` (#19)."""
    return bool(_ids_with_user(db, CommunityMember, user_id, [community_id]))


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


def moderated_community_ids(db: Session, user_id: int) -> set[int]:
    """Moderatör olarak atandığı topluluklar (#34 kuyruğu); moderatör rolü yoksa boş.

    Adminin bütün topluluklardaki yetkisi burada yoktur; admin rolüne çağıran bakar.
    """
    user = get_user(db, user_id)
    if user is None or Role.COMMUNITY_MODERATOR not in user.role_set:
        return set()
    return set(
        db.scalars(
            select(CommunityModerator.community_id).where(CommunityModerator.user_id == user_id)
        )
    )


# İki okuma da sütun seçer, ORM nesnesi değil: aynı transaction'da kaldırılan satır, oturumdaki
# eski kopyadan değil veritabanından okunur.
def get_reportable_threads(
    db: Session, thread_ids: Collection[int]
) -> dict[int, ReportableContent]:
    """Başlıklar, id ile; metin başlık ve gövdedir. Olmayan id sonuçta yer almaz (#34)."""
    rows = db.execute(
        select(
            CommunityThread.id,
            CommunityThread.community_id,
            CommunityThread.author_id,
            CommunityThread.title,
            CommunityThread.body,
            CommunityThread.removed_at,
        ).where(CommunityThread.id.in_(thread_ids))
    )
    return {
        row.id: ReportableContent(
            id=row.id,
            community_id=row.community_id,
            author_id=row.author_id,
            text=f"{row.title}\n\n{row.body}",
            is_removed=row.removed_at is not None,
        )
        for row in rows
    }


def get_reportable_comments(
    db: Session, comment_ids: Collection[int]
) -> dict[int, ReportableContent]:
    """Yorumlar, id ile. Başlığı kaldırılan yorum da kaldırılmış sayılır: gövdesi görünmez (#34)."""
    rows = db.execute(
        select(
            ThreadComment.id,
            CommunityThread.community_id,
            ThreadComment.author_id,
            ThreadComment.body,
            ThreadComment.removed_at,
            CommunityThread.removed_at.label("thread_removed_at"),
        )
        .join(CommunityThread, CommunityThread.id == ThreadComment.thread_id)
        .where(ThreadComment.id.in_(comment_ids))
    )
    return {
        row.id: ReportableContent(
            id=row.id,
            community_id=row.community_id,
            author_id=row.author_id,
            text=row.body,
            is_removed=row.removed_at is not None or row.thread_removed_at is not None,
        )
        for row in rows
    }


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
