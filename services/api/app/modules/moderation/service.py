"""Bildirme ve moderasyon kuyruğu iş mantığı (T-12.1, #34; ADR-0013 §5–§7).

Öğeler başka modüllerin satırlarıdır; yalnızca o modüllerin `public.py`'si üzerinden okunur ve
kaldırılır. Bildirimler içeriği kendiliğinden gizlemez (§5.2).

Kilitler (ADR-0014): bildirme, kaldırma ve reddetme önce `moderation_items` satırını kilitler.
Sayaç böylece bildirim satırlarıyla aynı kalır, kaldırılan öğe eşzamanlı bir bildirimle yeniden
açılmaz ve yazara tek bildirim gider.
"""

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import Select, exists, or_, select, tuple_, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer

from app.core.errors import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import INVALID_CURSOR, CursorPage, CursorParams, paginate
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import (
    ensure_community_for_course,
    get_reportable_comments,
    get_reportable_threads,
    is_community_member,
    moderated_community_ids,
    remove_comment,
    remove_thread,
)
from app.modules.listings.public import get_reportable_listings, remove_listing
from app.modules.notifications.public import (
    NotificationEvent,
    NotificationTarget,
    clear_target_title,
    notify,
)
from app.modules.slides.public import (
    RemovedAnswer,
    delete_answer_vector,
    get_reportable_answers,
    remove_answer,
)
from app.modules.users.public import Role, User

from .models import (
    NO_VERSION,
    CheckStatus,
    ItemState,
    ItemType,
    ModerationCheck,
    ModerationFlag,
    ModerationItem,
    ModerationReport,
)
from .schemas import (
    AiFlagOut,
    ContentAuthorOut,
    PersonOut,
    QueueItemOut,
    QueueReportOut,
    QueueSort,
    QueueSource,
    ReportedTextOut,
    ReportIn,
    UncheckedItemOut,
)

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali


def _now() -> datetime:
    """Naive UTC, saniyeye kesilmiş (MySQL DATETIME kesirli saniyeyi yuvarlar). Testler
    bunu değiştirir."""
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


# ---------------------------------------------------------------------------
# Öğenin sahibi olan modül
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class _Content:
    """Öğenin sahibi modülden okunan güncel hâli."""

    # Cevapta boş: dersin topluluğunu yalnızca `report_item` bulur. İlanda boş: topluluğu yoktur,
    # yalnızca adminler görür (§6.3).
    community_id: int | None
    author_id: int | None  # asistan cevabının yazarı yok
    text: str
    is_removed: bool
    answer_version: int = NO_VERSION
    course_id: int | None = None  # yalnızca cevapta


def _answer_text(question_text: str, answer_text: str) -> str:
    return f"Soru: {question_text}\n\nCevap: {answer_text}"


def _contents(db: Session, item_type: str, item_ids: Collection[int]) -> dict[int, _Content]:
    """Öğelerin güncel hâli, id ile. Bulunamayan öğe sonuçta yer almaz. Hiçbir şey yazmaz."""
    if item_type == ItemType.ANSWER:
        return {
            qa_id: _Content(
                community_id=None,
                author_id=None,
                text=_answer_text(answer.question_text, answer.answer_text),
                is_removed=answer.is_removed,
                answer_version=answer.answer_version,
                course_id=answer.course_id,
            )
            for qa_id, answer in get_reportable_answers(db, item_ids).items()
        }
    read = {
        ItemType.THREAD: get_reportable_threads,
        ItemType.COMMENT: get_reportable_comments,
        ItemType.LISTING: get_reportable_listings,
    }[ItemType(item_type)]
    return {
        item_id: _Content(
            community_id=content.community_id,
            author_id=content.author_id,
            text=content.text,
            is_removed=content.is_removed,
        )
        for item_id, content in read(db, item_ids).items()
    }


def _contents_by_type(
    db: Session, rows: Iterable[ModerationItem | ModerationCheck]
) -> dict[str, dict[int, _Content]]:
    ids: dict[str, set[int]] = defaultdict(set)
    for row in rows:
        ids[row.item_type].add(row.item_id)
    return {item_type: _contents(db, item_type, found) for item_type, found in ids.items()}


def _authors(
    db: Session, user: CurrentUser, contents: dict[str, dict[int, _Content]]
) -> dict[int, ContentAuthorOut]:
    """İçeriklerin sahipleri, kullanıcı id'siyle; tek sorgu. E-postayı yalnızca admin görür."""
    ids = {c.author_id for found in contents.values() for c in found.values() if c.author_id}
    if not ids:
        return {}
    sees_email = Role.ADMIN in user.roles
    rows = db.execute(select(User.id, User.full_name, User.email).where(User.id.in_(ids)))
    return {
        row.id: ContentAuthorOut(
            id=row.id, full_name=row.full_name, email=row.email if sees_email else None
        )
        for row in rows
    }


# ---------------------------------------------------------------------------
# Yetki
# ---------------------------------------------------------------------------
def _can_moderate(db: Session, user: CurrentUser, community_id: int | None) -> bool:
    return Role.ADMIN in user.roles or community_id in moderated_community_ids(db, user.id)


def _item_removed() -> ConflictError:
    return ConflictError("ITEM_REMOVED", "Bu içerik bir moderatör tarafından kaldırıldı.")


# ---------------------------------------------------------------------------
# Bildirme (FR-40)
# ---------------------------------------------------------------------------
def _lock_or_create_item(
    db: Session,
    *,
    item_type: ItemType,
    item_id: int,
    answer_version: int,
    community_id: int | None,
    now: datetime,
) -> ModerationItem:
    """Öğenin kuyruk satırını, yoksa oluşturarak, yazma kilidiyle döner."""
    key = {"item_type": item_type, "item_id": item_id, "answer_version": answer_version}
    # Tek upsert (ADR-0014 §2.4): eşzamanlı ilk iki bildirimden ikincisi burada bekler. Satır
    # varsa değeri değişmez, yalnızca kilitlenir; ardından gelen FOR UPDATE kilit yükseltmez.
    db.execute(
        mysql_insert(ModerationItem)
        .values(
            **key,
            community_id=community_id,
            state=ItemState.OPEN,
            report_count=0,
            last_reported_at=now,
        )
        .on_duplicate_key_update(id=ModerationItem.id)
    )
    return db.scalars(
        select(ModerationItem)
        .filter_by(**key)
        .with_for_update(of=ModerationItem)
        .execution_options(populate_existing=True)
    ).one()


def _reopen_if_dismissed(db: Session, item_type: ItemType, item_id: int, *, now: datetime) -> None:
    """§6.6: reddedilen öğe, düzenlenmiş sürümü işaretlenince ya da kontrol edilemeyip kuyruğa
    alınınca yeniden açılır: reddeden insan eski metni gördü, yenisini görmedi. Yalnızca
    düzenlenmiş sürüm (`content_version > 1`) için çağrılır; ilk sürümün geç gelen sonucu verilmiş
    kararı açmaz. Koşullu UPDATE: reddedilmemiş öğeye dokunmaz."""
    db.execute(
        update(ModerationItem)
        .where(
            ModerationItem.item_type == item_type,
            ModerationItem.item_id == item_id,
            ModerationItem.answer_version == NO_VERSION,
            ModerationItem.state == ItemState.DISMISSED,
        )
        .values(state=ItemState.OPEN, last_reported_at=now)
        .execution_options(synchronize_session=False)
    )


def _content_version(db: Session, item_type: str, item_id: int) -> int:
    """Öğenin güncel metin sürümü (§6.2). Metinle aynı görüntüden okunur; kontrol satırı yoksa
    (asistan cevabı) 1."""
    version = db.scalar(
        select(ModerationCheck.content_version).where(
            ModerationCheck.item_type == item_type, ModerationCheck.item_id == item_id
        )
    )
    return version or 1


def report_item(db: Session, user: CurrentUser, payload: ReportIn) -> ModerationReport:
    """Öğeyi gerekçesiyle bildirir. Reddedilmiş öğe yeni bildirimle kuyruğa döner (§6.6)."""
    content = _contents(db, payload.item_type, [payload.item_id]).get(payload.item_id)
    if content is None:
        raise NotFoundError("ITEM_NOT_FOUND", "Bildirilecek içerik bulunamadı.")
    community_id = content.community_id
    if content.course_id is not None:
        # Topluluğu olmayan bir derse admin doküman yükleyebilir: topluluk burada oluşur. Yalnızca
        # `flush` eder; aşağıda reddedilen bildirimle birlikte geri alınır.
        community_id = ensure_community_for_course(db, course_id=content.course_id).id
    # Topluluğu olmayan öğeyi (ilan) her kullanıcı bildirebilir (FR-40).
    if community_id is not None and not (
        is_community_member(db, user.id, community_id) or _can_moderate(db, user, community_id)
    ):
        raise ForbiddenError(
            "COMMUNITY_MEMBERS_ONLY", "Bu içeriği bildirmek için topluluğa katılın."
        )
    answer_version = payload.answer_version or NO_VERSION
    if answer_version != content.answer_version:
        raise ConflictError(
            "ANSWER_VERSION_OUTDATED", "Bu cevap yenilendi. Güncel cevabı bildirebilirsiniz."
        )
    if content.is_removed:
        raise _item_removed()
    if content.author_id == user.id:
        raise ConflictError("CANNOT_REPORT_OWN_ITEM", "Kendi içeriğinizi bildiremezsiniz.")

    now = _now()
    item = _lock_or_create_item(
        db,
        item_type=payload.item_type,
        item_id=payload.item_id,
        answer_version=answer_version,
        community_id=community_id,
        now=now,
    )
    if item.state == ItemState.REMOVED:
        # İçerik yukarıda okunduktan sonra, kilit beklenirken kaldırıldı.
        db.rollback()
        raise _item_removed()
    report = ModerationReport(
        moderation_item_id=item.id,
        user_id=user.id,
        item_type=payload.item_type,
        item_id=payload.item_id,
        answer_version=answer_version,
        reason=payload.reason,
        reported_text=content.text,
        content_version=_content_version(db, payload.item_type, payload.item_id),
        created_at=now,
    )
    db.add(report)
    item.report_count += 1
    item.state = ItemState.OPEN
    item.last_reported_at = now
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if getattr(exc.orig, "args", (None,))[0] != _MYSQL_DUPLICATE_ENTRY:
            raise
        raise ConflictError("ALREADY_REPORTED", "Bu içeriği zaten bildirdiniz.") from exc
    return report


# ---------------------------------------------------------------------------
# Kuyruk (FR-42)
# ---------------------------------------------------------------------------
def _queue_outs(db: Session, user: CurrentUser, items: list[ModerationItem]) -> list[QueueItemOut]:
    """`user`: yanıtı isteyen; yazarın e-postasını görüp görmeyeceğini belirler."""
    reports: dict[int, list[ModerationReport]] = defaultdict(list)
    for report in db.scalars(
        select(ModerationReport)
        .where(ModerationReport.moderation_item_id.in_([item.id for item in items]))
        .order_by(ModerationReport.id)
    ):
        reports[report.moderation_item_id].append(report)

    # Cevaplar kontrol edilmez (§5.4): `moderation_checks`'te satırları yoktur.
    checks = {
        (check.item_type, check.item_id): check
        for check in db.execute(
            select(
                ModerationCheck.item_type,
                ModerationCheck.item_id,
                ModerationCheck.content_version,
                ModerationCheck.score,
                ModerationCheck.category,
                ModerationCheck.reason,
                ModerationCheck.checked_text,
            ).where(
                tuple_(ModerationCheck.item_type, ModerationCheck.item_id).in_(
                    [(item.item_type, item.item_id) for item in items]
                ),
                ModerationCheck.check_status == CheckStatus.CHECKED,
            )
        )
    }

    # İşaretler kontrol durumundan bağımsız okunur: düzenleme kontrolü `pending` yapar (#274).
    flags: dict[tuple[str, int], list[AiFlagOut]] = defaultdict(list)
    for flag in db.scalars(
        select(ModerationFlag)
        .where(
            tuple_(ModerationFlag.item_type, ModerationFlag.item_id).in_(
                [(item.item_type, item.item_id) for item in items]
            )
        )
        .order_by(ModerationFlag.content_version)
    ):
        flags[(flag.item_type, flag.item_id)].append(AiFlagOut.model_validate(flag))

    def texts(item: ModerationItem) -> list[ReportedTextOut]:
        """Bildirilen ve kontrol edilen her farklı metin bir kez (§6.2)."""
        found = [(r.content_version, r.reported_text) for r in reports[item.id]]
        if check := checks.get((item.item_type, item.item_id)):
            found.append((check.content_version, check.checked_text))
        return [
            ReportedTextOut(content_version=version, text=text)
            for version, text in dict.fromkeys(found)
        ]

    def ai_result(item: ModerationItem) -> dict[str, object]:
        check = checks.get((item.item_type, item.item_id))
        if check is None:
            return {}
        return {"ai_score": check.score, "ai_category": check.category, "ai_reason": check.reason}

    # Kaldırılmış öğeler de okunur: metinleri gösterilmez, yazarları gösterilir.
    contents = _contents_by_type(db, items)
    authors = _authors(db, user, contents)

    def author(item: ModerationItem) -> ContentAuthorOut | None:
        content = contents[item.item_type].get(item.item_id)
        return None if content is None else authors.get(content.author_id)

    def current_text(item: ModerationItem) -> str | None:
        if item.state == ItemState.REMOVED:
            return None
        content = contents[item.item_type].get(item.item_id)
        if content is None or content.answer_version != item.answer_version:
            return None
        return content.text

    return [
        QueueItemOut(
            id=item.id,
            item_type=ItemType(item.item_type),
            item_id=item.item_id,
            answer_version=item.answer_version,
            community_id=item.community_id,
            author=author(item),
            state=ItemState(item.state),
            report_count=item.report_count,
            new_report_count=item.new_report_count,
            last_reported_at=item.last_reported_at,
            dismissed_at=item.dismissed_at,
            reports=[QueueReportOut.model_validate(r) for r in reports[item.id]],
            reported_texts=texts(item),
            current_text=current_text(item),
            removed_by=None if item.remover is None else PersonOut.model_validate(item.remover),
            removed_at=item.removed_at,
            removed_text=item.removed_text,
            ai_flags=flags[(item.item_type, item.item_id)],
            **ai_result(item),
        )
        for item in items
    ]


def _only_visible[T](
    db: Session,
    user: CurrentUser,
    stmt: Select[T],
    model: type[ModerationItem] | type[ModerationCheck],
    community_id: int | None,
) -> Select[T]:
    """Moderatör yalnızca atandığı toplulukları, admin hepsini görür (§6.3)."""
    if Role.ADMIN not in user.roles:
        moderated = moderated_community_ids(db, user.id)
        if community_id is not None and community_id not in moderated:
            raise ForbiddenError()
        stmt = stmt.where(model.community_id.in_(moderated))
    if community_id is not None:
        stmt = stmt.where(model.community_id == community_id)
    return stmt


# Açık öğelerden sonraki sıralama anahtarı; `newest`'te yalnızca son bildirim zamanı.
_SORT_KEYS = {
    QueueSort.NEWEST: (),
    QueueSort.REPORTS: (ModerationItem.new_report_count,),
    QueueSort.AI_SCORE: (ModerationItem.max_flag_score,),
}


def _cursor_prefix(sort: QueueSort) -> str:
    """Cursor'ın sıralaması. `paginate` yalnızca değerlerin sayısına ve tipine bakar: önek olmasa
    `reports` cursor'ı `ai_score`'da kabul edilir ve yanlış yerden sürerdi. `newest` öneksizdir."""
    return "" if sort is QueueSort.NEWEST else f"{sort}."


def _own_cursor(params: CursorParams, sort: QueueSort) -> CursorParams:
    """Cursor'ı öneksiz döner; başka bir sıralamanınsa 400."""
    if params.cursor is None:
        return params
    head, dot, cursor = params.cursor.rpartition(".")
    if head + dot != _cursor_prefix(sort) or not cursor:
        raise BadRequestError(INVALID_CURSOR, "Sayfa imleci geçersiz.")
    return CursorParams(cursor=cursor, limit=params.limit)


def list_queue(
    db: Session,
    user: CurrentUser,
    params: CursorParams,
    *,
    state: ItemState | None,
    community_id: int | None,
    sort: QueueSort,
    item_type: ItemType | None,
    source: QueueSource | None,
    min_reports: int | None,
    min_ai_score: float | None,
    reopened: bool,
) -> CursorPage[QueueItemOut]:
    """Önce açık öğeler, sonra `sort`; eşitlikte son bildirim zamanı (yeni üstte)."""
    stmt = _only_visible(db, user, select(ModerationItem), ModerationItem, community_id)
    if state is not None:
        stmt = stmt.where(ModerationItem.state == state)
    if item_type is not None:
        stmt = stmt.where(ModerationItem.item_type == item_type)
    if source is QueueSource.REPORTED:
        stmt = stmt.where(ModerationItem.report_count > 0)
    elif source is QueueSource.AI:
        stmt = stmt.where(
            exists().where(
                ModerationFlag.item_type == ModerationItem.item_type,
                ModerationFlag.item_id == ModerationItem.item_id,
            )
        )
    if min_reports is not None:
        stmt = stmt.where(ModerationItem.new_report_count >= min_reports)
    if min_ai_score is not None:
        stmt = stmt.where(ModerationItem.max_flag_score >= min_ai_score)
    if reopened:
        stmt = stmt.where(
            ModerationItem.state == ItemState.OPEN,
            # Zamanı bilinmeyen eski reddetmelerde yalnızca sayı doludur.
            or_(
                ModerationItem.dismissed_at.is_not(None), ModerationItem.dismissed_report_count > 0
            ),
            ModerationItem.new_report_count > 0,
        )
    if sort is QueueSort.AI_SCORE:
        stmt = stmt.options(undefer(ModerationItem.max_flag_score))
    page = paginate(
        db,
        stmt,
        _own_cursor(params, sort),
        order_by=(
            ModerationItem.open_rank,
            *_SORT_KEYS[sort],
            ModerationItem.last_reported_at,
            ModerationItem.id,
        ),
    )
    next_cursor = page.next_cursor and _cursor_prefix(sort) + page.next_cursor
    return CursorPage(items=_queue_outs(db, user, page.items), next_cursor=next_cursor)


# ---------------------------------------------------------------------------
# Kontrol edilemeyen içerik (§6.7)
# ---------------------------------------------------------------------------
def list_unchecked(
    db: Session, user: CurrentUser, params: CursorParams, *, community_id: int | None
) -> CursorPage[UncheckedItemOut]:
    """`unchecked` içerik, en eski önce. Kuyruğa bir kez girmiş öğe (reddedilmiş ya da kaldırılmış
    olsa da) yer almaz: onu zaten bir insan görüyor ya da gördü. İstisna: reddedildikten sonra
    düzenlenen öğenin yeni metnini bir insan görmedi (§6.6), o yer alır."""
    queued = exists().where(
        ModerationItem.item_type == ModerationCheck.item_type,
        ModerationItem.item_id == ModerationCheck.item_id,
        ModerationItem.answer_version == NO_VERSION,
        or_(ModerationItem.state != ItemState.DISMISSED, ModerationCheck.content_version == 1),
    )
    stmt = select(ModerationCheck).where(
        ModerationCheck.check_status == CheckStatus.UNCHECKED, ~queued
    )
    page = paginate(
        db,
        _only_visible(db, user, stmt, ModerationCheck, community_id),
        params,
        # `check_started_at` her denemede değişir; id içeriğin oluşturulma sırasıdır.
        order_by=(ModerationCheck.id,),
        descending=False,
    )
    contents = _contents_by_type(db, page.items)
    authors = _authors(db, user, contents)

    def author(check: ModerationCheck) -> ContentAuthorOut | None:
        content = contents[check.item_type].get(check.item_id)
        return None if content is None else authors.get(content.author_id)

    def current_text(check: ModerationCheck) -> str | None:
        content = contents[check.item_type].get(check.item_id)
        return None if content is None or content.is_removed else content.text

    items = [
        UncheckedItemOut(
            id=check.id,
            item_type=ItemType(check.item_type),
            item_id=check.item_id,
            community_id=check.community_id,
            author=author(check),
            current_text=current_text(check),
            check_started_at=check.check_started_at,
            invalid_answers=check.invalid_answers,
        )
        for check in page.items
    ]
    return CursorPage(items=items, next_cursor=page.next_cursor)


def queue_unchecked(db: Session, user: CurrentUser, check_id: int) -> QueueItemOut:
    """Kontrol edilemeyen içeriği bildirimsiz kuyruğa alır. Kuyrukta satırı varsa değişmeden döner:
    verilmiş karar yeniden açılmaz. İstisna: reddedildikten sonra düzenlenen öğe yeniden açılır
    (§6.6, `list_unchecked`)."""
    check = db.get(ModerationCheck, check_id)
    if check is None:
        raise NotFoundError("CHECK_NOT_FOUND", "İçerik kontrolü bulunamadı.")
    if not _can_moderate(db, user, check.community_id):
        raise ForbiddenError()
    item = db.scalars(
        select(ModerationItem).filter_by(
            item_type=check.item_type, item_id=check.item_id, answer_version=NO_VERSION
        )
    ).one_or_none()
    if item is None:
        content = _contents(db, check.item_type, [check.item_id]).get(check.item_id)
        if content is None or content.is_removed:
            raise _item_removed()
        # `pending` kabul edilir: moderatör listeye bakarken yeniden deneme öğeyi almış olabilir.
        if check.check_status not in (CheckStatus.UNCHECKED, CheckStatus.PENDING):
            raise ConflictError("CHECK_NOT_UNCHECKED", "Bu içerik artık kontrol edilmiş durumda.")
        item = _lock_or_create_item(
            db,
            item_type=ItemType(check.item_type),
            item_id=check.item_id,
            answer_version=NO_VERSION,
            community_id=check.community_id,
            now=_now(),
        )
        db.commit()
    elif (
        item.state == ItemState.DISMISSED
        and check.content_version > 1
        and check.check_status in (CheckStatus.UNCHECKED, CheckStatus.PENDING)
    ):
        _reopen_if_dismissed(db, ItemType(check.item_type), check.item_id, now=_now())
        db.commit()
        db.refresh(item)
    return _queue_outs(db, user, [item])[0]


# ---------------------------------------------------------------------------
# Kararlar (FR-42): yalnızca topluluğun moderatörü veya admin
# ---------------------------------------------------------------------------
def _locked_item(db: Session, user: CurrentUser, moderation_item_id: int) -> ModerationItem:
    item = db.scalars(
        select(ModerationItem)
        .where(ModerationItem.id == moderation_item_id)
        .with_for_update(of=ModerationItem)
        .execution_options(populate_existing=True)
    ).first()
    if item is None:
        raise NotFoundError("MODERATION_ITEM_NOT_FOUND", "Moderasyon kaydı bulunamadı.")
    if not _can_moderate(db, user, item.community_id):
        raise ForbiddenError()
    if Role.ADMIN not in user.roles:
        # Moderatör kendi içeriği hakkında karar veremez. Admin son mercidir ve muaftır.
        content = _contents(db, item.item_type, [item.item_id]).get(item.item_id)
        if content is not None and content.author_id == user.id:
            raise ForbiddenError(
                "CANNOT_MODERATE_OWN_ITEM", "Kendi içeriğiniz hakkında karar veremezsiniz."
            )
    return item


def _last_reported_text(db: Session, item: ModerationItem) -> str | None:
    return db.scalar(
        select(ModerationReport.reported_text)
        .where(ModerationReport.moderation_item_id == item.id)
        .order_by(ModerationReport.id.desc())
        .limit(1)
    )


def _remove_content(
    db: Session, item: ModerationItem
) -> tuple[str | None, int | None, RemovedAnswer | None]:
    """Öğeyi sahibi modülde kaldırır (commit etmez): (metin, yazar, kaldırılan cevap)."""
    if item.item_type == ItemType.ANSWER:
        removed = remove_answer(db, qa_id=item.item_id, answer_version=item.answer_version)
        if removed is None:
            # Dokümanı kaldırılmış: cevap zaten yok. Karar yine kaydedilir, metin bildirimden.
            return _last_reported_text(db, item), None, None
        return _answer_text(removed.question_text, removed.answer_text), None, removed
    if item.item_type == ItemType.THREAD:
        remove_thread(db, item.item_id)
    elif item.item_type == ItemType.LISTING:
        remove_listing(db, item.item_id)
    else:
        remove_comment(db, item.item_id)
    # Kaldırmadan sonra okunur: satır artık bu transaction'da kilitli, metin değişemez.
    content = _contents(db, item.item_type, [item.item_id])[item.item_id]
    return content.text, content.author_id, None


def remove_item(db: Session, user: CurrentUser, moderation_item_id: int) -> QueueItemOut:
    """Öğeyi kaldırır; zaten kaldırılmışsa bir şey değişmez.

    Commit'ten sonra (ADR-0014 §3.3): yazara bildirim (FR-36 e), bildirimlerdeki başlık kopyası
    ve cevabın soru vektörü.
    """
    item = _locked_item(db, user, moderation_item_id)
    if item.state == ItemState.REMOVED:
        return _queue_outs(db, user, [item])[0]
    text, author_id, removed_answer = _remove_content(db, item)
    item.state = ItemState.REMOVED
    item.removed_by = user.id
    item.removed_at = _now()
    item.removed_text = text
    db.commit()

    # Raportör ve gerekçe bildirimde yer almaz (§5.7); kaldıran moderatör de adıyla gösterilmez.
    if author_id is not None and author_id != user.id:
        notify(
            db,
            user_id=author_id,
            event=NotificationEvent.CONTENT_REMOVED,
            target_type=NotificationTarget(item.item_type),
            target_id=item.item_id,
        )
    if item.item_type in (ItemType.THREAD, ItemType.LISTING):
        # Kaldırma başlığı sildi; kaldırma commit edilirken yazılan bir bildirim onu yeniden
        # taşıyabilir: konuda yorum (#131), ilanda katılma, ayrılma, düzenleme, iptal (#289).
        clear_target_title(
            db, target_type=NotificationTarget(item.item_type), target_id=item.item_id
        )
        db.commit()
    if removed_answer is not None:
        delete_answer_vector(removed_answer.course_id, removed_answer.qa_id)
    db.refresh(item)
    return _queue_outs(db, user, [item])[0]


def dismiss_item(db: Session, user: CurrentUser, moderation_item_id: int) -> QueueItemOut:
    """Bildirimleri reddeder: içerik görünür kalır, öğe açık kuyruktan çıkar. Zaten reddedilmişse
    bir şey değişmez."""
    item = _locked_item(db, user, moderation_item_id)
    if item.state == ItemState.REMOVED:
        raise _item_removed()
    if item.state == ItemState.DISMISSED:
        return _queue_outs(db, user, [item])[0]
    item.state = ItemState.DISMISSED
    item.dismissed_at = _now()
    # Kilit altında okunan toplam: sonraki bildirimler yenidir (#422).
    item.dismissed_report_count = item.report_count
    db.commit()
    return _queue_outs(db, user, [item])[0]
