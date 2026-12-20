"""Soru önbelleği, MySQL tarafı (#41; ADR-0006 §2, §4–§5 ve uygulama notları (a), (b)).

Fonksiyonlar commit etmez; transaction sınırlarını `documents.py` (ve moderasyon için çağıran
modül) belirler. Kilit kuralları (#98, #101'deki MySQL sorunları yüzünden):

- **İsabet:** kilitsiz `SELECT` ile `qa_id` bulunur, ardından satır `qa_id` ile atomik
  `UPDATE` edilir (`is_removed = 0 AND is_stale = 0` koşuluyla). Etkilenen satır yoksa cevap o
  arada kaldırılmıştır ve miss sayılır. `FOR SHARE` + `UPDATE` kullanılmaz (S→X yükseltmesi
  eşzamanlı iki isabette deadlock verir). Satır yokken anahtarla `UPDATE` yapılmaz (gap lock).
- **Benzer isabet:** qcache vektör deposunun döndüğü adaylar MySQL'de kilitsiz doğrulanır (aynı
  doküman ve sürüm, kaldırılmamış, eskimemiş); depoda kalmış ("sızan") vektör böylece kullanılmaz.
  Sayfa kontrolünü geçen ilk aday exact ile aynı atomik `UPDATE` ile sayılır.
- **Miss yazımı:** önce doküman satırı `FOR SHARE` ile okunur (eşzamanlı değiştirmeyle sıra
  kurulur), sonra tek `INSERT … ON DUPLICATE KEY UPDATE`, sonra satır `FOR UPDATE` ile okunur.

Komut imzası (#358): komutlu sorunun `question_norm`'u `komut:<imza>|<norm>` biçimindedir ve
`question_hash` bu metnin özetidir. Komutsuz soru öneksiz kalır; prod'daki eski satırlar da
öneksizdir ve komutsuz sayılır. `normalize_question` `P*` kategorilerini siler: `:` (`Po`) her
zaman silindiği için öneksiz bir norm `komut:` ile başlayamaz, bu yüzden önekli ve öneksiz
anahtarlar çakışamaz. `|` (`Sm`) normalize metinde kalabilir; imza `|` içermediği için önekteki
ilk `|` imzayı soru metninden güvenle ayırır. Migration gerekmez.
"""

from collections.abc import Collection
from dataclasses import dataclass

from sqlalchemy import delete, false, func, or_, select, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.orm import Session

from .models import CourseDocument, DocumentQA, utcnow

COMMAND_PREFIX = "komut:"


def keyed_norm(signature: str, question_norm: str) -> str:
    """Önbellek anahtarına giren metin: komutsuz soruda `question_norm`'un aynısı (#358)."""
    if not signature:
        return question_norm
    return f"{COMMAND_PREFIX}{signature}|{question_norm}"


def signature_of(stored_norm: str) -> str:
    """Saklı `question_norm`'dan komut imzası; öneksiz (komutsuz ya da eski) satırda boş."""
    if not stored_norm.startswith(COMMAND_PREFIX):
        return ""
    return stored_norm[len(COMMAND_PREFIX) :].split("|", 1)[0]


@dataclass(frozen=True)
class CachedAnswer:
    """Saklanan bir cevabın commit'ten sonra da okunabilen kopyası."""

    qa_id: int
    answer_version: int
    document_id: int
    document_version: int
    answer_text: str
    page_refs: list[int]
    is_not_covered: bool


@dataclass(frozen=True)
class RemovedAnswer:
    """Moderatörün kaldırdığı cevabın kopyası; moderasyon kaydına yazılır (ADR-0013 §6.4)."""

    qa_id: int
    answer_version: int
    document_id: int
    course_id: int
    question_text: str
    answer_text: str
    page_refs: list[int]
    is_not_covered: bool


@dataclass(frozen=True)
class ReportableAnswer:
    """Bildirilebilen asistan cevabı (ADR-0013 §5.4). Kimliği (`qa_id`, `answer_version`)
    çiftidir; burada yalnızca güncel sürüm vardır. Cevabın yazarı yoktur."""

    qa_id: int
    answer_version: int
    course_id: int
    question_text: str
    answer_text: str
    is_removed: bool


def _copy(row: DocumentQA) -> CachedAnswer:
    return CachedAnswer(
        qa_id=row.qa_id,
        answer_version=row.answer_version,
        document_id=row.document_id,
        document_version=row.document_version,
        answer_text=row.answer_text,
        page_refs=list(row.page_refs),
        is_not_covered=row.is_not_covered,
    )


def _reusable():
    return (DocumentQA.is_removed.is_(False), DocumentQA.is_stale.is_(False))


def _locked_row(db: Session, *where) -> DocumentQA:
    # Satırın yazma kilidi bu işlemde: kilitli okuma son hâlini görür, yükseltme gerekmez.
    return db.scalars(
        select(DocumentQA).where(*where).with_for_update().execution_options(populate_existing=True)
    ).one()


def find_exact(
    db: Session, *, document_id: int, document_version: int, question_hash: str
) -> int | None:
    """Tekrar kullanılabilir (kaldırılmamış, eskimemiş) exact satırın `qa_id`'si; kilitsiz."""
    return db.scalar(
        select(DocumentQA.qa_id).where(
            DocumentQA.document_id == document_id,
            DocumentQA.document_version == document_version,
            DocumentQA.question_hash == question_hash,
            *_reusable(),
        )
    )


def _count_hit(db: Session, qa_id: int) -> CachedAnswer | None:
    """Satırı atomik olarak sayar ve cevabı döner; o arada kaldırıldı ya da eskidiyse `None`."""
    counted = db.execute(
        update(DocumentQA)
        .where(DocumentQA.qa_id == qa_id, *_reusable())
        .values(ask_count=DocumentQA.ask_count + 1, last_asked_at=utcnow())
        .execution_options(synchronize_session=False)
    )
    if counted.rowcount != 1:
        return None
    return _copy(_locked_row(db, DocumentQA.qa_id == qa_id))


def reuse_exact(
    db: Session, *, document_id: int, document_version: int, question_hash: str
) -> CachedAnswer | None:
    """Exact isabet: sayacı artırır ve cevabı döner (FR-24, FR-25). Yoksa `None` (miss)."""
    qa_id = find_exact(
        db, document_id=document_id, document_version=document_version, question_hash=question_hash
    )
    if qa_id is None:
        return None
    return _count_hit(db, qa_id)


@dataclass(frozen=True)
class SimilarHit:
    answer: CachedAnswer
    similarity: float


def _pages_match(
    *, page_refs: list[int], is_not_covered: bool, slide_numbers: list[int], min_overlap: int
) -> bool:
    """ADR-0006 §4.3 sayfa kontrolü."""
    if is_not_covered:
        return not slide_numbers  # yeni soru da kapsam dışı olmalı
    return len(set(page_refs) & set(slide_numbers)) >= min_overlap


def reuse_similar(
    db: Session,
    *,
    document_id: int,
    document_version: int,
    candidates: list[tuple[int, float]],
    threshold: float,
    slide_numbers: list[int],
    min_overlap: int,
    command_signature: str = "",
) -> SimilarHit | None:
    """Benzer isabet (FR-24, ADR-0006 §4.3): eşiği (≥) ve sayfa kontrolünü geçen ilk aday.

    `candidates` vektör deposundan `(qa_id, benzerlik)`; `slide_numbers` yeni sorunun getirdiği
    slaytlar (boşsa soru kapsam dışı). Adaylar benzerliğe göre (yüksekten) denenir. Adayın imzası
    (`question_norm` öneki) `command_signature`'dan farklıysa aday kullanılmaz (#358): depoda
    yanlış imzalı kalmış vektör böylece elenir.
    """
    passing = sorted((c for c in candidates if c[1] >= threshold), key=lambda c: c[1], reverse=True)
    if not passing:
        return None
    rows = {
        row.qa_id: row
        for row in db.execute(
            select(
                DocumentQA.qa_id,
                DocumentQA.page_refs,
                DocumentQA.is_not_covered,
                DocumentQA.question_norm,
            ).where(
                DocumentQA.qa_id.in_([qa_id for qa_id, _ in passing]),
                DocumentQA.document_id == document_id,
                DocumentQA.document_version == document_version,
                *_reusable(),
            )
        )
    }
    for qa_id, similarity in passing:
        row = rows.get(qa_id)
        if row is None:
            continue  # sızan vektör: satır yok, başka doküman/sürüm, kaldırılmış ya da eskimiş
        if signature_of(row.question_norm) != command_signature:
            continue  # başka komut imzası (#358)
        if not _pages_match(
            page_refs=list(row.page_refs),
            is_not_covered=row.is_not_covered,
            slide_numbers=slide_numbers,
            min_overlap=min_overlap,
        ):
            continue
        counted = _count_hit(db, qa_id)
        if counted is not None:
            return SimilarHit(counted, similarity)
    return None


def store_answer(
    db: Session,
    *,
    document_id: int,
    document_version: int,
    question_text: str,
    question_norm: str,
    question_hash: str,
    answer_text: str,
    page_refs: list[int],
    is_not_covered: bool,
) -> CachedAnswer | None:
    """Miss cevabını yazar ve satırdaki cevabı döner (ADR-0006 §4.5, §5).

    `document_version`, cevabın üretildiği sürümdür. Doküman o arada değiştirildiyse satır
    `is_stale` yazılır ve cevap yine döner. Satır zaten varsa ve kaldırılmamışsa saklı cevap
    korunur (eşzamanlı ikinci istek ilk yazılanı alır); kaldırılmışsa aynı satır yeni cevapla
    güncellenir ve `answer_version` bir artar. Doküman kaldırıldıysa hiçbir şey yazılmaz: `None`.
    """
    current_version = db.scalar(
        select(CourseDocument.document_version)
        .where(CourseDocument.id == document_id, CourseDocument.removed_at.is_(None))
        .with_for_update(read=True)
    )
    if current_version is None:
        return None
    now = utcnow()
    upsert = mysql_insert(DocumentQA).values(
        document_id=document_id,
        document_version=document_version,
        question_text=question_text,
        question_norm=question_norm,
        question_hash=question_hash,
        answer_text=answer_text,
        answer_version=1,
        page_refs=page_refs,
        is_not_covered=is_not_covered,
        ask_count=1,
        is_stale=current_version != document_version,
        is_removed=False,
        created_at=now,
        last_asked_at=now,
    )
    new = upsert.inserted
    removed = DocumentQA.is_removed  # bu ifadede satırın o anki değeri
    db.execute(
        upsert.on_duplicate_key_update(
            # Sıra önemli: MySQL atamaları soldan sağa yapar. `is_removed` en sonda sıfırlanır;
            # öncekiler satırın kaldırılmış olup olmadığını onun eski değerinden okur.
            [
                ("answer_text", func.if_(removed, new.answer_text, DocumentQA.answer_text)),
                ("page_refs", func.if_(removed, new.page_refs, DocumentQA.page_refs)),
                (
                    "is_not_covered",
                    func.if_(removed, new.is_not_covered, DocumentQA.is_not_covered),
                ),
                (
                    "answer_version",
                    func.if_(removed, DocumentQA.answer_version + 1, DocumentQA.answer_version),
                ),
                ("ask_count", DocumentQA.ask_count + 1),
                ("last_asked_at", new.last_asked_at),
                ("is_stale", or_(DocumentQA.is_stale, new.is_stale)),
                ("is_removed", false()),
            ]
        )
    )
    return _copy(
        _locked_row(
            db,
            DocumentQA.document_id == document_id,
            DocumentQA.document_version == document_version,
            DocumentQA.question_hash == question_hash,
        )
    )


def mark_stale(db: Session, *, document_id: int, current_version: int) -> None:
    """Değiştirilen dokümanın eski sürüm satırları bir daha kullanılmaz (FR-26)."""
    db.execute(
        update(DocumentQA)
        .where(
            DocumentQA.document_id == document_id,
            DocumentQA.document_version < current_version,
            DocumentQA.is_stale.is_(False),
        )
        .values(is_stale=True)
        .execution_options(synchronize_session=False)
    )


def delete_for_document(db: Session, *, document_id: int) -> None:
    """Kaldırılan dokümanın tüm satırları silinir (FR-22, ADR-0006 §5)."""
    db.execute(
        delete(DocumentQA)
        .where(DocumentQA.document_id == document_id)
        .execution_options(synchronize_session=False)
    )


def get_reportable_answers(db: Session, qa_ids: Collection[int]) -> dict[int, ReportableAnswer]:
    """Cevapların güncel sürümleri, `qa_id` ile (#34). Dokümanı kaldırılan cevabın satırı
    silindiği için (ADR-0006 §5) sonuçta yer almaz.

    Hiçbir şey yazmaz. Dersin topluluğu henüz olmayabilir; onu bildirme oluşturur.
    """
    rows = db.execute(
        select(
            DocumentQA.qa_id,
            DocumentQA.answer_version,
            DocumentQA.question_text,
            DocumentQA.answer_text,
            DocumentQA.is_removed,
            CourseDocument.course_id,
        )
        .join(CourseDocument, CourseDocument.id == DocumentQA.document_id)
        .where(DocumentQA.qa_id.in_(qa_ids))
    ).all()
    return {
        row.qa_id: ReportableAnswer(
            qa_id=row.qa_id,
            answer_version=row.answer_version,
            course_id=row.course_id,
            question_text=row.question_text,
            answer_text=row.answer_text,
            is_removed=row.is_removed,
        )
        for row in rows
    }


def remove_answer(db: Session, *, qa_id: int, answer_version: int) -> RemovedAnswer | None:
    """Cevabın bu sürümünü kaldırır (FR-24, ADR-0013 §6.4). Commit etmez.

    Yalnızca (`qa_id`, `answer_version`) hâlâ güncel ve kaldırılmamışsa uygulanır; eski bir
    sürüm, zaten kaldırılmış ya da olmayan cevap için `None` döner ve satıra dokunmaz.
    """
    result = db.execute(
        update(DocumentQA)
        .where(
            DocumentQA.qa_id == qa_id,
            DocumentQA.answer_version == answer_version,
            DocumentQA.is_removed.is_(False),
        )
        .values(is_removed=True)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        return None
    row = _locked_row(db, DocumentQA.qa_id == qa_id)
    course_id = db.scalar(
        select(CourseDocument.course_id).where(CourseDocument.id == row.document_id)
    )
    return RemovedAnswer(
        qa_id=row.qa_id,
        answer_version=row.answer_version,
        document_id=row.document_id,
        course_id=course_id,
        question_text=row.question_text,
        answer_text=row.answer_text,
        page_refs=list(row.page_refs),
        is_not_covered=row.is_not_covered,
    )
