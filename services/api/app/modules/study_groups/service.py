"""T-05.1 iş mantığı: çalışma grupları (FR-18), katılma ve katılma istekleri (FR-19), davetler
ve üye çıkarma (FR-20), grubun başlığı ve `since` polling'i (FR-21, ADR-0009).

Erişim her istekte sunucuda denetlenir (NFR-01):
- Grubu görmek, açmak, katılmak ve istek göndermek için topluluk üyeliği gerekir (FR-09).
  Topluluktan ayrılanın grup üyeliği silinmez ama erişimi biter; dönerse geri gelir.
- Sahibin çıkardığı üye açık gruba kendisi dönemez; yalnızca sahip onu yeniden üye yapar (FR-20).
- Başlığı (mesajlar) ve üye listesini yalnızca grubun üyeleri görür; açık grupta da (FR-21).

Bildirimler (FR-36 b, c; ADR-0009): davet, katılma isteği, isteğe karar ve çıkarılma, her biri tek
bir yerden ve yalnızca bir şey değiştiğinde, işlem commit edildikten sonra `_notify` ile üretilir.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError, BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, decode_cursor, encode_cursor, paginate
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import (
    get_community_ref,
    is_community_member,
    list_user_communities,
)
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify
from app.modules.users.public import User

from .models import (
    GroupInvitation,
    GroupMember,
    GroupMessage,
    GroupRemoval,
    JoinRequest,
    StudyGroup,
    Visibility,
)
from .schemas import (
    GroupCreate,
    GroupInvitationOut,
    GroupJoinRequestOut,
    GroupMemberOut,
    GroupMessageCreate,
    GroupMessageOut,
    GroupMessagePage,
    GroupOut,
    GroupUserOut,
    MyStatus,
)

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali

# `next_since` yalnızca bu kadar eski satırları geçer (ADR-0009 §1; `communities` ile aynı).
# Zaman damgası ve id insert anında atanır: transaction'ı geç biten bir mesaj, sonra eklenip önce
# commit edilen bir mesajın gerisinde kalabilir. Daha yeni satırlar bir sonraki çağrıda tekrar
# gönderilir; istemci mesajları `id` ile günceller.
SETTLE_SECONDS = 2
_BEGINNING = datetime(1970, 1, 1)


def _now() -> datetime:
    """UTC, saat dilimi bilgisi olmadan (tablolar böyle saklar). Testler bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None)


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC)


def _user_out(user: User) -> GroupUserOut:
    return GroupUserOut(id=user.id, full_name=user.full_name)


def _insert_once(db: Session, row: object) -> bool:
    """Satırı SAVEPOINT içinde ekler; unique ihlalinde (zaten var) `False` döner.

    Eşzamanlı iki istek aynı satırı eklemeye çalışırsa biri unique'e takılır; transaction'ın
    geri kalanı bozulmaz. Diğer bütünlük hataları yeniden fırlatılır.
    """
    try:
        with db.begin_nested():
            db.add(row)
        return True
    except IntegrityError as exc:
        if getattr(exc.orig, "args", (None,))[0] == _MYSQL_DUPLICATE_ENTRY:
            return False
        raise


def _notify(
    db: Session, event: NotificationEvent, *, group_id: int, group_name: str, to: int, by: int
) -> None:
    """Grup olayının bildirimi; işlem commit edildikten sonra çağrılır (ADR-0009). Grubun adı
    commit'ten önce okunur."""
    notify(
        db,
        user_id=to,
        event=event,
        target_type=NotificationTarget.STUDY_GROUP,
        target_id=group_id,
        actor_id=by,
        target_title=group_name,
    )


# ---------------------------------------------------------------------------
# Erişim
# ---------------------------------------------------------------------------
def _community_members_only() -> ForbiddenError:
    return ForbiddenError("COMMUNITY_MEMBERS_ONLY", "Bu içeriği görmek için topluluğa katılın.")


def _require_community_member(db: Session, user_id: int, community_id: int) -> None:
    if get_community_ref(db, community_id) is None:
        raise NotFoundError("COMMUNITY_NOT_FOUND", "Topluluk bulunamadı.")
    if not is_community_member(db, user_id, community_id):
        raise _community_members_only()


def _group_or_404(db: Session, group_id: int) -> StudyGroup:
    group = db.get(StudyGroup, group_id)
    if group is None:
        raise NotFoundError("STUDY_GROUP_NOT_FOUND", "Çalışma grubu bulunamadı.")
    return group


def _visible_group(db: Session, user: CurrentUser, group_id: int) -> StudyGroup:
    """Grup; yalnızca topluluğunun üyelerine (FR-09)."""
    group = _group_or_404(db, group_id)
    if not is_community_member(db, user.id, group.community_id):
        raise _community_members_only()
    return group


def _locked_group(db: Session, group_id: int, *, write: bool) -> StudyGroup:
    """Grup satırını kilitleyip güncel hâliyle okur (`write`: FOR UPDATE, yoksa FOR SHARE).

    Sahip kontrolleri bununla yapılır: devir (#108) satırı FOR UPDATE ile kilitler, `leave` ve
    `remove_member` FOR SHARE ile okur. Böylece devir sürerken sahibi eski hâliyle okuyup grubu
    üye olmayan bir sahiple bırakamazlar."""
    return db.scalars(
        select(StudyGroup)
        .where(StudyGroup.id == group_id)
        .with_for_update(read=not write)
        .execution_options(populate_existing=True)
    ).one()


def _is_group_member(db: Session, group_id: int, user_id: int, *, lock: bool = False) -> bool:
    """`lock`: satırı FOR SHARE ile okur; transaction'ın eski görüntüsü yerine son commit'i görür
    ve satır silinemez."""
    query = select(GroupMember.id).where(
        GroupMember.group_id == group_id, GroupMember.user_id == user_id
    )
    return db.scalar(query.with_for_update(read=True) if lock else query) is not None


def _member_group(db: Session, user: CurrentUser, group_id: int) -> StudyGroup:
    """Grup; yalnızca topluluk üyesi olan grup üyelerine (FR-21)."""
    group = _visible_group(db, user, group_id)
    if not _is_group_member(db, group.id, user.id):
        raise ForbiddenError("NOT_GROUP_MEMBER", "Bu içerik yalnızca grubun üyelerine açık.")
    return group


def _owned_group(db: Session, user: CurrentUser, group_id: int) -> StudyGroup:
    group = _visible_group(db, user, group_id)
    if group.owner_id != user.id:
        raise _not_owner()
    return group


def _not_owner() -> ForbiddenError:
    return ForbiddenError("NOT_GROUP_OWNER", "Bu işlemi yalnızca grubun sahibi yapabilir.")


def _already_member() -> ConflictError:
    return ConflictError("ALREADY_MEMBER", "Kullanıcı zaten grubun üyesi.")


def _not_community_member() -> AppError:
    return AppError(
        "NOT_COMMUNITY_MEMBER",
        "Yalnızca topluluğun üyeleri gruba eklenebilir.",
        status_code=422,
    )


# ---------------------------------------------------------------------------
# Yanıtlar
# ---------------------------------------------------------------------------
def _ids(db: Session, model: type, user_id: int, group_ids: list[int]) -> set[int]:
    return set(
        db.scalars(
            select(model.group_id).where(model.user_id == user_id, model.group_id.in_(group_ids))
        )
    )


def _outs(db: Session, user: CurrentUser, groups: list[StudyGroup]) -> list[GroupOut]:
    group_ids = [g.id for g in groups]
    if not group_ids:
        return []
    counts = dict(
        db.execute(
            select(GroupMember.group_id, func.count())
            .where(GroupMember.group_id.in_(group_ids))
            .group_by(GroupMember.group_id)
        ).all()
    )
    member = _ids(db, GroupMember, user.id, group_ids)
    invited = _ids(db, GroupInvitation, user.id, group_ids)
    requested = _ids(db, JoinRequest, user.id, group_ids)
    removed = _ids(db, GroupRemoval, user.id, group_ids)

    def status(group: StudyGroup) -> MyStatus:
        if group.owner_id == user.id:
            return "owner"
        if group.id in member:
            return "member"
        if group.id in invited:
            return "invited"
        if group.id in requested:
            return "requested"
        return "removed" if group.id in removed else "none"

    return [
        GroupOut(
            id=g.id,
            community_id=g.community_id,
            name=g.name,
            description=g.description,
            visibility=g.visibility,
            owner=_user_out(g.owner),
            member_count=counts.get(g.id, 0),
            my_status=status(g),
            created_at=_utc(g.created_at),
        )
        for g in groups
    ]


def _out(db: Session, user: CurrentUser, group: StudyGroup) -> GroupOut:
    return _outs(db, user, [group])[0]


def _my_community_ids(db: Session, user_id: int) -> list[int]:
    return [c.id for c in list_user_communities(db, user_id)]


# ---------------------------------------------------------------------------
# Gruplar (FR-18)
# ---------------------------------------------------------------------------
def create_group(db: Session, user: CurrentUser, payload: GroupCreate) -> GroupOut:
    """Grup açar; açan sahibi ve ilk üyesidir."""
    _require_community_member(db, user.id, payload.community_id)
    group = StudyGroup(
        community_id=payload.community_id,
        owner_id=user.id,
        name=payload.name,
        description=payload.description,
        visibility=payload.visibility,
        created_at=_now(),
    )
    db.add(group)
    db.flush()
    db.add(GroupMember(group_id=group.id, user_id=user.id, joined_at=_now()))
    db.commit()
    return _out(db, user, group)


def list_groups(
    db: Session, user: CurrentUser, community_id: int, params: CursorParams
) -> CursorPage[GroupOut]:
    """Topluluğun açık ve özel grupları, en yeni üstte."""
    _require_community_member(db, user.id, community_id)
    stmt = select(StudyGroup).where(StudyGroup.community_id == community_id)
    page = paginate(db, stmt, params, order_by=(StudyGroup.id,))
    return CursorPage(items=_outs(db, user, page.items), next_cursor=page.next_cursor)


def list_my_groups(db: Session, user: CurrentUser, params: CursorParams) -> CursorPage[GroupOut]:
    """Üyesi olduğum gruplar; yalnızca hâlâ üyesi olduğum toplulukların (FR-09)."""
    stmt = (
        select(StudyGroup)
        .join(GroupMember, GroupMember.group_id == StudyGroup.id)
        .where(
            GroupMember.user_id == user.id,
            StudyGroup.community_id.in_(_my_community_ids(db, user.id)),
        )
    )
    page = paginate(db, stmt, params, order_by=(StudyGroup.id,))
    return CursorPage(items=_outs(db, user, page.items), next_cursor=page.next_cursor)


def get_group(db: Session, user: CurrentUser, group_id: int) -> GroupOut:
    return _out(db, user, _visible_group(db, user, group_id))


# ---------------------------------------------------------------------------
# Üyelik (FR-19, FR-20)
# ---------------------------------------------------------------------------
def _add_member(db: Session, group_id: int, user_id: int) -> None:
    """Üye yapar; bekleyen davetini, isteğini ve çıkarılma kaydını siler. Zaten üyeyse yalnızca
    siler."""
    if not _is_group_member(db, group_id, user_id):
        _insert_once(db, GroupMember(group_id=group_id, user_id=user_id, joined_at=_now()))
    for model in (GroupInvitation, JoinRequest, GroupRemoval):
        db.execute(delete(model).where(model.group_id == group_id, model.user_id == user_id))


def join(db: Session, user: CurrentUser, group_id: int) -> GroupOut:
    """Açık gruba doğrudan katılır (FR-19 A1). Zaten üyeyse bir şey değişmez. Sahibin çıkardığı
    kullanıcı kendisi dönemez (FR-20)."""
    group = _visible_group(db, user, group_id)
    is_member = _is_group_member(db, group.id, user.id)
    if not is_member and group.visibility == Visibility.PRIVATE:
        raise ForbiddenError(
            "GROUP_PRIVATE", "Özel gruba katılma isteği gönderin ya da davet bekleyin."
        )
    if not is_member and _ids(db, GroupRemoval, user.id, [group.id]):
        raise ForbiddenError(
            "REMOVED_FROM_GROUP",
            "Gruptan çıkarıldınız; ancak sahibin davetiyle dönebilirsiniz.",
        )
    _add_member(db, group.id, user.id)
    db.commit()
    return _out(db, user, group)


def leave(db: Session, user: CurrentUser, group_id: int) -> None:
    """Gruptan ayrılır. Üye değilse bir şey değişmez. Sahip ayrılamaz; sahip, devir (#108)
    sürüyorsa onun sonucuna göre okunur."""
    group = _locked_group(db, _group_or_404(db, group_id).id, write=False)
    if group.owner_id == user.id:
        raise _owner_cannot_leave()
    db.execute(
        delete(GroupMember).where(GroupMember.group_id == group.id, GroupMember.user_id == user.id)
    )
    db.commit()


def _owner_cannot_leave() -> ConflictError:
    return ConflictError("OWNER_CANNOT_LEAVE", "Grubun sahibi gruptan ayrılamaz.")


def request_to_join(db: Session, user: CurrentUser, group_id: int) -> None:
    """Özel gruba katılma isteği (FR-19 A2). Bekleyen istek varsa bir şey değişmez."""
    group = _visible_group(db, user, group_id)
    if group.visibility == Visibility.PUBLIC:
        raise ConflictError("GROUP_PUBLIC", "Açık gruba doğrudan katılabilirsiniz.")
    if _is_group_member(db, group.id, user.id):
        raise _already_member()
    created = _insert_once(db, JoinRequest(group_id=group.id, user_id=user.id, created_at=_now()))
    group_id, group_name, owner_id = group.id, group.name, group.owner_id
    db.commit()
    if created:
        _notify(
            db,
            NotificationEvent.GROUP_JOIN_REQUEST,
            group_id=group_id,
            group_name=group_name,
            to=owner_id,
            by=user.id,
        )


def list_join_requests(
    db: Session, user: CurrentUser, group_id: int, params: CursorParams
) -> CursorPage[GroupJoinRequestOut]:
    """Bekleyen katılma istekleri, eskiden yeniye; yalnızca sahip görür."""
    group = _owned_group(db, user, group_id)
    stmt = select(JoinRequest).where(JoinRequest.group_id == group.id)
    page = paginate(db, stmt, params, order_by=(JoinRequest.id,), descending=False)
    items = [
        GroupJoinRequestOut(user=_user_out(r.user), created_at=_utc(r.created_at))
        for r in page.items
    ]
    return CursorPage(items=items, next_cursor=page.next_cursor)


def decide_join_request(
    db: Session, user: CurrentUser, group_id: int, requester_id: int, *, accept: bool
) -> None:
    """Sahip isteği onaylar (üye olur) ya da reddeder; istek silinir. İsteği gönderen karar
    bildirimini bir kez alır: aynı isteğe eşzamanlı ikinci karar, silinecek satır bulamaz (404)."""
    group = _owned_group(db, user, group_id)
    pending = (JoinRequest.group_id == group.id, JoinRequest.user_id == requester_id)
    not_found = NotFoundError("JOIN_REQUEST_NOT_FOUND", "Katılma isteği bulunamadı.")
    if db.scalar(select(JoinRequest.id).where(*pending)) is None:
        raise not_found
    if accept and not is_community_member(db, requester_id, group.community_id):
        raise _not_community_member()
    if not db.execute(delete(JoinRequest).where(*pending)).rowcount:
        db.rollback()
        raise not_found
    if accept:
        _add_member(db, group.id, requester_id)
        event = NotificationEvent.GROUP_REQUEST_ACCEPTED
    else:
        event = NotificationEvent.GROUP_REQUEST_REJECTED
    group_id, group_name = group.id, group.name
    db.commit()
    _notify(
        db,
        event,
        group_id=group_id,
        group_name=group_name,
        to=requester_id,
        by=user.id,
    )


def invite(db: Session, user: CurrentUser, group_id: int, invitee_id: int) -> None:
    """Sahip bir topluluk üyesini davet eder (FR-20, UC-07 E1). Bekleyen davet varsa bir şey
    değişmez."""
    group = _owned_group(db, user, group_id)
    if not is_community_member(db, invitee_id, group.community_id):
        raise _not_community_member()
    if _is_group_member(db, group.id, invitee_id):
        raise _already_member()
    created = _insert_once(
        db,
        GroupInvitation(
            group_id=group.id, user_id=invitee_id, invited_by_id=user.id, created_at=_now()
        ),
    )
    group_id, group_name = group.id, group.name
    db.commit()
    if created:
        _notify(
            db,
            NotificationEvent.GROUP_INVITATION,
            group_id=group_id,
            group_name=group_name,
            to=invitee_id,
            by=user.id,
        )


def list_my_invitations(
    db: Session, user: CurrentUser, params: CursorParams
) -> CursorPage[GroupInvitationOut]:
    """Bekleyen davetlerim, en yeni üstte; yalnızca hâlâ üyesi olduğum toplulukların."""
    stmt = (
        select(GroupInvitation)
        .join(StudyGroup, StudyGroup.id == GroupInvitation.group_id)
        .where(
            GroupInvitation.user_id == user.id,
            StudyGroup.community_id.in_(_my_community_ids(db, user.id)),
        )
    )
    page = paginate(db, stmt, params, order_by=(GroupInvitation.id,))
    group_ids = [i.group_id for i in page.items]
    invited_groups = list(db.scalars(select(StudyGroup).where(StudyGroup.id.in_(group_ids))))
    groups = {g.id: g for g in _outs(db, user, invited_groups)}
    items = [
        GroupInvitationOut(
            group=groups[i.group_id],
            invited_by=_user_out(i.invited_by),
            created_at=_utc(i.created_at),
        )
        for i in page.items
    ]
    return CursorPage(items=items, next_cursor=page.next_cursor)


def answer_invitation(db: Session, user: CurrentUser, group_id: int, *, accept: bool) -> None:
    """Davet edilen kabul eder (üye olur) ya da reddeder; davet silinir (UC-07, A3)."""
    group = _visible_group(db, user, group_id)
    # Daveti silen tek DELETE (`decide_join_request` gibi): aynı davete eşzamanlı ikinci yanıt
    # silecek satır bulamaz ve 404 alır; ret önce commit olursa eşzamanlı kabul üyelik eklemez
    # (#134).
    invited = (GroupInvitation.group_id == group.id, GroupInvitation.user_id == user.id)
    if not db.execute(delete(GroupInvitation).where(*invited)).rowcount:
        db.rollback()
        raise NotFoundError("INVITATION_NOT_FOUND", "Davet bulunamadı.")
    if accept:
        _add_member(db, group.id, user.id)
    db.commit()


def list_members(
    db: Session, user: CurrentUser, group_id: int, params: CursorParams
) -> CursorPage[GroupMemberOut]:
    """Üyeler, katılma sırasıyla; yalnızca grubun üyeleri görür."""
    group = _member_group(db, user, group_id)
    stmt = select(GroupMember).where(GroupMember.group_id == group.id)
    page = paginate(db, stmt, params, order_by=(GroupMember.id,), descending=False)
    items = [
        GroupMemberOut(user=_user_out(m.user), joined_at=_utc(m.joined_at)) for m in page.items
    ]
    return CursorPage(items=items, next_cursor=page.next_cursor)


def remove_member(db: Session, user: CurrentUser, group_id: int, member_id: int) -> None:
    """Sahip bir üyeyi çıkarır; başlığa erişimi biter ve açık gruba kendisi dönemez (A4, FR-20).
    Üye değilse bir şey değişmez."""
    group = _locked_group(db, _owned_group(db, user, group_id).id, write=False)
    if group.owner_id != user.id:
        raise _not_owner()
    if member_id == group.owner_id:
        raise _owner_cannot_leave()
    removed = db.execute(
        delete(GroupMember).where(
            GroupMember.group_id == group.id, GroupMember.user_id == member_id
        )
    )
    if removed.rowcount:
        _insert_once(db, GroupRemoval(group_id=group.id, user_id=member_id, removed_at=_now()))
    group_id, group_name = group.id, group.name
    db.commit()
    if removed.rowcount:
        _notify(
            db,
            NotificationEvent.GROUP_REMOVED,
            group_id=group_id,
            group_name=group_name,
            to=member_id,
            by=user.id,
        )


def transfer_ownership(
    db: Session, user: CurrentUser, group_id: int, new_owner_id: int
) -> GroupOut:
    """Sahipliği grubun bir üyesine devreder (#108). Eski sahip üye olarak kalır ve artık gruptan
    ayrılabilir. Kendine devir bir şey değiştirmez.

    Yeni sahip hem topluluğun (`422 NOT_COMMUNITY_MEMBER`) hem grubun
    (`422 TARGET_NOT_GROUP_MEMBER`) üyesi olmalı. Bilinen kısıt: sahip devretmeden topluluktan
    ayrılırsa grubu yönetemez (`403 COMMUNITY_MEMBERS_ONLY`); topluluğa dönünce devredebilir."""
    group = _locked_group(db, _owned_group(db, user, group_id).id, write=True)
    if group.owner_id != user.id:
        raise _not_owner()
    if new_owner_id != user.id:
        if not is_community_member(db, new_owner_id, group.community_id):
            raise _not_community_member()
        if not _is_group_member(db, group.id, new_owner_id, lock=True):
            raise AppError(
                "TARGET_NOT_GROUP_MEMBER",
                "Sahiplik yalnızca grubun bir üyesine devredilebilir.",
                status_code=422,
            )
        group.owner_id = new_owner_id
    db.commit()
    db.refresh(group)
    return _out(db, user, group)


# ---------------------------------------------------------------------------
# Grubun başlığı (FR-21, ADR-0009)
# ---------------------------------------------------------------------------
def _message_out(message: GroupMessage) -> GroupMessageOut:
    removed = message.removed_at is not None
    return GroupMessageOut(
        id=message.id,
        group_id=message.group_id,
        body=None if removed else message.body,
        author=_user_out(message.author),
        created_at=_utc(message.created_at),
        updated_at=_utc(message.updated_at),
        is_removed=removed,
    )


def post_message(
    db: Session, user: CurrentUser, group_id: int, payload: GroupMessageCreate
) -> GroupMessageOut:
    group = _member_group(db, user, group_id)
    now = _now()
    message = GroupMessage(
        group_id=group.id, author_id=user.id, body=payload.body, created_at=now, updated_at=now
    )
    db.add(message)
    db.commit()
    return _message_out(message)


def _since_token(updated_at: datetime, message_id: int) -> str:
    return encode_cursor([updated_at, message_id])


def _decode_since(since: str) -> tuple[datetime, int]:
    invalid = BadRequestError("INVALID_SINCE", "Polling imleci (since) geçersiz.")
    try:
        updated_at, message_id = decode_cursor(since, expected_len=2)
    except BadRequestError as exc:
        raise invalid from exc
    if not isinstance(updated_at, datetime) or type(message_id) is not int:
        raise invalid
    return updated_at, message_id


def _settled_watermark(db: Session, group_id: int, cutoff: datetime) -> str:
    """Oturmuş (cutoff'tan eski) en son değişikliğin `since` token'ı."""
    row = db.execute(
        select(GroupMessage.updated_at, GroupMessage.id)
        .where(GroupMessage.group_id == group_id, GroupMessage.updated_at <= cutoff)
        .order_by(GroupMessage.updated_at.desc(), GroupMessage.id.desc())
        .limit(1)
    ).first()
    return _since_token(*row) if row else _since_token(_BEGINNING, 0)


def list_messages(
    db: Session, user: CurrentUser, group_id: int, params: CursorParams, since: str | None
) -> GroupMessagePage:
    """Mesajlar (ADR-0009 §1); üç kullanım için `GroupMessagePage`'e bakın."""
    group = _member_group(db, user, group_id)
    if since is not None and params.cursor is not None:
        raise BadRequestError("SINCE_WITH_CURSOR", "`since` ve `cursor` birlikte gönderilemez.")
    cutoff = _now() - timedelta(seconds=SETTLE_SECONDS)
    by_group = GroupMessage.group_id == group.id

    if since is not None:
        key = _decode_since(since)
        changed = list(
            db.scalars(
                select(GroupMessage)
                .where(by_group, tuple_(GroupMessage.updated_at, GroupMessage.id) > key)
                .order_by(GroupMessage.updated_at, GroupMessage.id)
                .limit(params.limit)
            )
        )
        # Sıralama updated_at'e göre olduğu için oturmuş satırlar listenin başındadır.
        settled = [m for m in changed if m.updated_at <= cutoff]
        next_since = _since_token(settled[-1].updated_at, settled[-1].id) if settled else since
        return GroupMessagePage(items=[_message_out(m) for m in changed], next_since=next_since)

    page = paginate(db, select(GroupMessage).where(by_group), params, order_by=(GroupMessage.id,))
    return GroupMessagePage(
        items=[_message_out(m) for m in reversed(page.items)],
        next_cursor=page.next_cursor,
        next_since=None if params.cursor else _settled_watermark(db, group.id, cutoff),
    )


# ---------------------------------------------------------------------------
# Diğer modüller için (public.py)
# ---------------------------------------------------------------------------
def remove_message(db: Session, message_id: int) -> None:
    """Mesajı kaldırır (FR-42, #34). `updated_at` değiştiği için polling'de görünür.
    Zaten kaldırılmışsa bir şey değişmez. Yalnızca `flush` yapar: commit çağıranındır."""
    message = db.get(GroupMessage, message_id)
    if message is None:
        raise NotFoundError("MESSAGE_NOT_FOUND", "Mesaj bulunamadı.")
    if message.removed_at is None:
        message.removed_at = message.updated_at = _now()
        db.flush()
