"""T-04.1 servisi: dilekçe (FR-13), imza (FR-14) ve eşik topluluğu (FR-17, FR-46, FR-36 d).

Eşzamanlılık:
- İmza ve geri çekme dilekçe satırını `FOR UPDATE` ile kilitler; sayı, kilit altında okunan
  güncel değerden değişir (kayıp güncelleme yok). Tekrar imza unique anahtara takılır (409).
- Geri çekme yalnızca gerçekten silinen satır için sayıyı düşürür (`rowcount`).
- Topluluk yalnızca `community_id` boşken açılır ve aynı işlemde yazılır: eşiği aynı anda
  aşan imzalar kilitte sıraya girer, tek topluluk ve tek bildirim turu üretir.
- Eşik, imzada paylaşımlı kilitle okunur: aynı anda düşürülen eşik imzayı bekler ya da imza yeni
  değeri görür; eşiğe ulaşan dilekçe arada kalmaz (#34).
- Aynı kodla eşzamanlı iki öneri `course_code` unique anahtarına takılır (409).
Bildirimler commit'ten sonra yazılır (ADR-0009).
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.pagination import CursorPage, CursorParams, paginate
from app.modules.communities.public import ensure_community_for_course
from app.modules.courses.public import CourseRef, find_active_course_by_code, get_course
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify_many
from app.modules.users.public import get_user

from .models import SETTINGS_ID, Petition, PetitionSettings, PetitionSignature, PetitionType
from .pdf import PetitionDocument, render_petition_pdf
from .pdf_links import PDF_LINK_TTL, create_pdf_token, read_pdf_token
from .schemas import PetitionCreate, PetitionOut, PetitionPdfLinkOut, PetitionUserOut

_MYSQL_DUPLICATE_ENTRY = 1062  # ER_DUP_ENTRY: unique ihlali
_LIKE_ESCAPE = "!"


def _now() -> datetime:
    return datetime.now(UTC)


def _insert_once(db: Session, row: object) -> bool:
    """Satırı SAVEPOINT içinde ekler; unique ihlalinde `False` döner (transaction bozulmaz)."""
    try:
        with db.begin_nested():
            db.add(row)
        return True
    except IntegrityError as exc:
        if getattr(exc.orig, "args", (None,))[0] == _MYSQL_DUPLICATE_ENTRY:
            return False
        raise


def _not_found() -> NotFoundError:
    return NotFoundError("PETITION_NOT_FOUND", "Dilekçe bulunamadı.")


# ---------------------------------------------------------------------------
# Eşik (FR-46; #153, #34)
# ---------------------------------------------------------------------------
class ThresholdSource(StrEnum):
    ADMIN = "admin"
    CONFIG = "config"
    UNSET = "unset"


@dataclass(frozen=True)
class SignatureThreshold:
    value: int | None
    source: ThresholdSource


def describe_signature_threshold(db: Session, *, lock: bool = False) -> SignatureThreshold:
    """Geçerli eşik ve kaynağı: yöneticinin değeri, yoksa `PETITION_SIGNATURE_THRESHOLD`.

    `lock`: en güncel değeri paylaşımlı kilitle okur. İmza bunu kullanır; aksi halde istek
    başındaki görüntüden eski eşiği okuyabilir ve eşiğe ulaşıldığını kaçırırdı.
    """
    stmt = select(PetitionSettings.signature_threshold).where(PetitionSettings.id == SETTINGS_ID)
    saved = db.scalar(stmt.with_for_update(read=True) if lock else stmt)
    if saved is not None:
        return SignatureThreshold(saved, ThresholdSource.ADMIN)
    configured = get_settings().petition_signature_threshold
    if configured is not None:
        return SignatureThreshold(configured, ThresholdSource.CONFIG)
    return SignatureThreshold(None, ThresholdSource.UNSET)


def get_signature_threshold(db: Session) -> int | None:
    """Açılmayan ders dilekçesinin topluluk açması için gereken imza sayısı; `None`: yok."""
    return describe_signature_threshold(db).value


def set_signature_threshold(db: Session, value: int) -> None:
    """Yöneticinin eşiğini kaydeder ve commit eder (FR-46). Toplulukları açmaz."""
    if value < 1:
        raise ValueError("İmza eşiği en az 1 olmalı.")
    stmt = mysql_insert(PetitionSettings).values(id=SETTINGS_ID, signature_threshold=value)
    db.execute(stmt.on_duplicate_key_update(signature_threshold=value))
    db.commit()


@dataclass(frozen=True)
class _Opened:
    """Commit'ten sonra gönderilecek eşik bildirimi."""

    community_id: int
    community_name: str
    signer_ids: list[int]


def _open_community_if_reached(db: Session, petition: Petition) -> _Opened | None:
    """Kilitli dilekçe eşiğe ulaştıysa topluluğu açar ve imzalayanları üye yapar (FR-17)."""
    if petition.type != PetitionType.UNOFFERED_COURSE or petition.community_id is not None:
        return None
    threshold = describe_signature_threshold(db, lock=True).value
    if threshold is None or petition.signature_count < threshold:
        return None
    signer_ids = list(
        db.scalars(
            select(PetitionSignature.user_id)
            .where(PetitionSignature.petition_id == petition.id)
            .order_by(PetitionSignature.id)
        )
    )
    community = ensure_community_for_course(
        db, code=petition.course_code, name=petition.course_name, member_ids=signer_ids
    )
    petition.community_id = community.id
    return _Opened(community.id, community.name, signer_ids)


def _notify_opened(db: Session, opened: _Opened | None) -> None:
    """FR-36 d: imzalayanların hepsine, eşiği aşan dahil (`actor_id` yok; #17 karar 5)."""
    if opened is None:
        return
    notify_many(
        db,
        user_ids=opened.signer_ids,
        event=NotificationEvent.PETITION_COMMUNITY_CREATED,
        target_type=NotificationTarget.COMMUNITY,
        target_id=opened.community_id,
        target_title=opened.community_name,
    )


def open_communities_reaching_threshold(db: Session) -> int:
    """Eşiği zaten geçmiş ama topluluğu açılmamış dilekçelerin topluluğunu açar (#34: eşik her
    kaydedildiğinde çağrılır). Her dilekçeyi ayrı commit eder ve sonra bildirir; açılan sayıyı
    döner."""
    threshold = get_signature_threshold(db)
    if threshold is None:
        return 0
    candidates = list(
        db.scalars(
            select(Petition.id).where(
                Petition.type == PetitionType.UNOFFERED_COURSE,
                Petition.community_id.is_(None),
                Petition.signature_count >= threshold,
            )
        )
    )
    opened_count = 0
    for petition_id in candidates:
        petition = _locked(db, petition_id)
        opened = _open_community_if_reached(db, petition)
        db.commit()
        _notify_opened(db, opened)
        opened_count += opened is not None
    return opened_count


# ---------------------------------------------------------------------------
# Yanıt
# ---------------------------------------------------------------------------
def _outs(db: Session, petitions: list[Petition], user_id: int) -> list[PetitionOut]:
    ids = [p.id for p in petitions]
    signed = (
        set(
            db.scalars(
                select(PetitionSignature.petition_id).where(
                    PetitionSignature.user_id == user_id, PetitionSignature.petition_id.in_(ids)
                )
            )
        )
        if ids
        else set()
    )
    courses = {cid: get_course(db, cid) for cid in {p.course_id for p in petitions} - {None}}
    # Eşik yalnızca açılmayan ders dilekçesinde geçerlidir (FR-17); sayfa başına bir kez okunur.
    has_unoffered = any(p.type == PetitionType.UNOFFERED_COURSE for p in petitions)
    threshold = get_signature_threshold(db) if has_unoffered else None
    outs = []
    for p in petitions:
        course = courses.get(p.course_id) if p.course_id is not None else None
        outs.append(
            PetitionOut(
                id=p.id,
                type=p.type,
                course_id=p.course_id,
                course_code=course.code if course else p.course_code,
                course_name=course.name if course else p.course_name,
                title=p.title,
                body=p.body,
                creator=PetitionUserOut(id=p.creator.id, full_name=p.creator.full_name),
                signature_count=p.signature_count,
                signature_threshold=threshold if p.type == PetitionType.UNOFFERED_COURSE else None,
                my_signature=p.id in signed,
                community_id=p.community_id,
                created_at=p.created_at,
            )
        )
    return outs


def _out(db: Session, petition: Petition, user_id: int) -> PetitionOut:
    return _outs(db, [petition], user_id)[0]


def _locked(db: Session, petition_id: int) -> Petition:
    petition = db.scalars(
        select(Petition)
        .where(Petition.id == petition_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if petition is None:
        raise _not_found()
    return petition


# ---------------------------------------------------------------------------
# Dilekçe (FR-13)
# ---------------------------------------------------------------------------
def _duplicate_course() -> ConflictError:
    return ConflictError("PETITION_DUPLICATE_COURSE", "Bu ders için zaten bir dilekçe açılmış.")


def require_active_course(db: Session, course_id: int) -> CourseRef:
    course = get_course(db, course_id)
    if course is None or not course.is_active:
        raise NotFoundError("COURSE_NOT_FOUND", "Ders bulunamadı.")
    return course


def ensure_code_is_free(db: Session, course_code: str) -> None:
    """Aynı kodla dilekçe varsa 409. Kilitsiz ön kontrol (#154): asıl koruma unique anahtardır."""
    if db.scalar(select(Petition.id).where(Petition.course_code == course_code)) is not None:
        raise _duplicate_course()


def ensure_not_in_catalog(db: Session, course_code: str) -> None:
    """Güncel dönemde açılan ders için açılmayan ders dilekçesi açılamaz (FR-13, #159)."""
    if find_active_course_by_code(db, course_code) is not None:
        raise AppError(
            "COURSE_IN_CATALOG",
            "Bu ders katalogda var. Kontenjan artırma ya da yeni şube dilekçesi açabilirsiniz.",
            status_code=422,
        )


def create_petition(db: Session, user_id: int, payload: PetitionCreate) -> PetitionOut:
    """Dilekçeyi açar. Oluşturan otomatik imzalamaz (#17 karar 1)."""
    petition = Petition(
        type=payload.type,
        creator_id=user_id,
        title=payload.title,
        body=payload.body,
        signature_count=0,
        created_at=_now(),
    )
    if payload.type == PetitionType.UNOFFERED_COURSE:
        ensure_not_in_catalog(db, payload.course_code)
        petition.course_code = payload.course_code
        petition.course_name = payload.course_name
        if not _insert_once(db, petition):
            raise _duplicate_course()
    else:
        petition.course_id = require_active_course(db, payload.course_id).id
        db.add(petition)
    db.commit()
    return _out(db, petition, user_id)


def _contains_pattern(text: str) -> str:
    for char in (_LIKE_ESCAPE, "%", "_"):
        text = text.replace(char, _LIKE_ESCAPE + char)
    return f"%{text}%"


def list_petitions(
    db: Session,
    user_id: int,
    params: CursorParams,
    *,
    course_id: int | None = None,
    petition_type: str | None = None,
    q: str | None = None,
) -> CursorPage[PetitionOut]:
    """Dilekçeler, en yeni üstte; `course_id` dersin topluluk görünümü içindir (FR-13).

    `q` açılmayan ders dilekçesinin kodunda (boşluksuz) ve ders adında arar (#444). Katalog
    dilekçelerinde bu alanlar boştur; onlar ders seçilerek `course_id` ile bulunur.
    """
    stmt = select(Petition)
    if course_id is not None:
        stmt = stmt.where(Petition.course_id == course_id)
    if petition_type is not None:
        stmt = stmt.where(Petition.type == petition_type)
    # Katalog aramasıyla aynı kural: MySQL harmanlaması `ı`'yı `i` saymaz (#301).
    query = " ".join((q or "").split()).replace("ı", "i")
    if query:
        stmt = stmt.where(
            or_(
                func.replace(Petition.course_code, " ", "").ilike(
                    _contains_pattern(query.replace(" ", "")), escape=_LIKE_ESCAPE
                ),
                func.replace(Petition.course_name, "ı", "i").ilike(
                    _contains_pattern(query), escape=_LIKE_ESCAPE
                ),
            )
        )
    page = paginate(db, stmt, params, order_by=(Petition.id,))
    return CursorPage(items=_outs(db, page.items, user_id), next_cursor=page.next_cursor)


def get_petition(db: Session, user_id: int, petition_id: int) -> PetitionOut:
    petition = db.get(Petition, petition_id)
    if petition is None:
        raise _not_found()
    return _out(db, petition, user_id)


def _signed_petition(db: Session, user_id: int, petition_id: int) -> tuple[Petition, datetime]:
    """Dilekçe ve kullanıcının imza zamanı. Dilekçeler herkese açık okunduğu için önce 404,
    imza yoksa 403 (dilekçeyi açan ve yönetici dahil)."""
    petition = db.get(Petition, petition_id)
    if petition is None:
        raise _not_found()
    signed_at = db.scalar(
        select(PetitionSignature.signed_at).where(
            PetitionSignature.petition_id == petition.id, PetitionSignature.user_id == user_id
        )
    )
    if signed_at is None:
        raise ForbiddenError(
            "PETITION_NOT_SIGNED", "Dilekçenin PDF'ini almak için önce dilekçeyi imzalayın."
        )
    return petition, signed_at


def create_pdf_link(db: Session, user_id: int, petition_id: int) -> PetitionPdfLinkOut:
    """İmzalayanın nüshasını tarayıcıda açan kısa ömürlü bağlantı (#499)."""
    petition, _ = _signed_petition(db, user_id, petition_id)
    expires_at = _now().replace(microsecond=0) + PDF_LINK_TTL
    token = create_pdf_token(user_id=user_id, petition_id=petition.id, expires_at=expires_at)
    return PetitionPdfLinkOut(
        path=f"/api/v1/petitions/pdf/{token}", token=token, expires_at=expires_at
    )


def open_pdf_link(db: Session, token: str) -> tuple[str, bytes]:
    """Bağlantıdaki PDF. İmza yeniden kontrol edilir: geri çekildiyse bağlantı da açılmaz."""
    claims = read_pdf_token(token, now=_now())
    return export_pdf(db, claims.user_id, claims.petition_id)


def export_pdf(db: Session, user_id: int, petition_id: int) -> tuple[str, bytes]:
    """İmzalayanın kendi PDF nüshası: `(dosya adı, içerik)` (FR-16, #155, #499).

    Yalnızca dilekçeyi imzalamış kişi alır. İmza sayısı istek anındaki değerdir (kilit gerekmez).
    """
    petition, signed_at = _signed_petition(db, user_id, petition_id)
    signer = get_user(db, user_id)
    out = _out(db, petition, user_id)
    document = PetitionDocument(
        type=out.type,
        course_code=out.course_code,
        course_name=out.course_name,
        title=out.title,
        signer_name=signer.full_name,
        signer_email=signer.email,
        signed_at=signed_at,
        signature_count=out.signature_count,
        generated_at=_now(),
    )
    return f"dilekce-{petition.id}.pdf", render_petition_pdf(document)


# ---------------------------------------------------------------------------
# İmza (FR-14)
# ---------------------------------------------------------------------------
def sign(db: Session, user_id: int, petition_id: int) -> PetitionOut:
    """İmzalar. Tekrar imza 409 (UC-05 E2). Eşiğe ulaşılırsa topluluk açılır; eşikten sonra
    imzalayan topluluğa üye olur ve bildirim almaz (#17 karar 3)."""
    petition = _locked(db, petition_id)
    if not _insert_once(
        db, PetitionSignature(petition_id=petition.id, user_id=user_id, signed_at=_now())
    ):
        raise ConflictError("PETITION_ALREADY_SIGNED", "Bu dilekçeyi zaten imzaladınız.")
    petition.signature_count += 1
    opened = _open_community_if_reached(db, petition)
    if opened is None and petition.community_id is not None:
        ensure_community_for_course(
            db, code=petition.course_code, name=petition.course_name, member_ids=[user_id]
        )
    db.commit()
    _notify_opened(db, opened)
    return _out(db, petition, user_id)


def withdraw(db: Session, user_id: int, petition_id: int) -> None:
    """İmzayı geri çeker (UC-05 A2). İmza yoksa bir şey değişmez (#17 karar 2). Açılmış
    topluluk ve üyelik kalır."""
    petition = _locked(db, petition_id)
    removed = db.execute(
        delete(PetitionSignature).where(
            PetitionSignature.petition_id == petition.id, PetitionSignature.user_id == user_id
        )
    ).rowcount
    if removed:
        petition.signature_count -= 1
    db.commit()
