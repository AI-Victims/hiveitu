"""#21: aynı dokümanı eşzamanlı değiştiren iki istek sırayla sürüm alır (FOR UPDATE kilidi).

Gerçek MySQL, ayrı bağlantı ve thread'lerle (#107, #134'teki kalıp). İlk değiştirme satırı
`FOR UPDATE` ile kilitler ve indekslemede (sahte embedder'da) bekletilir. Bu sırada ikinci
değiştirme başlar ve kilitte beklemelidir; ilki commit edince sürüm 2'yi görüp sürüm 3'ü yazar.
Kilit olmasaydı ikisi de sürüm 2'yi hesaplar ve iki PDF'in parçaları aynı sürümde karışırdı.

Test DB'ye gerçekten yazar ve sonunda dokümanı, topluluğu, dersi, dönemi ve kullanıcıyı siler.
"""

import threading
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import Engine, delete, select, text
from sqlalchemy.orm import Session

from app.modules.communities.public import ensure_community_for_course
from app.modules.courses.models import Course, Term
from app.modules.slides import documents
from app.modules.slides.chunking import Chunk
from app.modules.slides.documents import Index, UploadedPdf
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.models import CourseDocument
from app.modules.slides.vector_store import InMemoryStore
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

PDF_HEADER = b"%PDF-1.7\n"


def _make_pdf(text_: str) -> bytes:
    """Tek sayfalık sahte PDF; `fake_pdf_reader` sayfa metnini olduğu gibi döner."""
    return PDF_HEADER + text_.encode()


class _Page:
    def __init__(self, text_: str) -> None:
        self._text = text_

    def extract_text(self) -> str:
        return self._text


def fake_pdf_reader(stream):
    reader = type("Reader", (), {})()
    reader.pages = [_Page(stream.read()[len(PDF_HEADER) :].decode())]
    return reader


FIRST_TEXT = "birinci dosya tcp el sikismasi"
SECOND_TEXT = "ikinci dosya quic http3"


class RecordingStore(InMemoryStore):
    """Yazılan her parçanın sürümünü ve metnini kaydeder; iki thread'den güvenle çağrılır."""

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self.written: list[tuple[int, str]] = []

    def upsert(self, course_id: int, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        with self._lock:
            self.written += [(c.metadata["document_version"], c.text) for c in chunks]
            super().upsert(course_id, chunks, vectors)

    def delete(self, course_id: int, **kwargs) -> None:
        with self._lock:
            super().delete(course_id, **kwargs)

    def stored(self, course_id: int) -> list[tuple[int, str]]:
        with self._lock:
            return [
                (chunk.metadata["document_version"], chunk.text)
                for chunk, _ in self._items.get(course_id, {}).values()
            ]


class GatedEmbedder(FakeEmbedder):
    """İlk çağrıda `entered`'ı işaretler ve `release` gelene kadar bekler."""

    def __init__(self) -> None:
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.entered.set()
        assert self.release.wait(30), "ilk değiştirme serbest bırakılmadı"
        return super().embed(texts)


def test_concurrent_replaces_take_versions_in_turn(db_engine: Engine) -> None:
    tag = uuid.uuid4().hex[:8]
    store = RecordingStore()
    plain = Index(embedder=FakeEmbedder(), store=store, reader_factory=fake_pdf_reader)
    gated_embedder = GatedEmbedder()
    gated = Index(embedder=gated_embedder, store=store, reader_factory=fake_pdf_reader)

    term_id = community_id = user_id = None
    try:
        with Session(db_engine) as setup:
            user = create_user(
                setup,
                email=f"slayt-yaris-{tag}@itu.edu.tr",
                full_name="Yönetici",
                password_hash="x",
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            setup.flush()
            user_id = user.id
            set_user_roles(setup, user_id, [Role.ADMIN])
            term = Term(code=f"yaris-{tag}", name="Yarış dönemi")
            setup.add(term)
            setup.flush()
            term_id = term.id
            course = Course(term_id=term_id, code=f"YR{tag[:6]}", name="Yarış")
            setup.add(course)
            setup.flush()
            course_id = course.id
            community_id = ensure_community_for_course(setup, course_id=course_id).id
            setup.commit()
            document_id = documents.add_document(
                setup,
                user_id,
                course_id,
                title="Yarış",
                upload=UploadedPdf("v1.pdf", _make_pdf("ilk surum")),
                share_consent=True,
                index=plain,
            ).id

        outcome: dict[str, object] = {}

        def replace(name: str, text_: str, index: Index) -> None:
            with Session(db_engine) as own:
                try:
                    documents.replace_document(
                        own,
                        user_id,
                        document_id,
                        upload=UploadedPdf(f"{name}.pdf", _make_pdf(text_)),
                        share_consent=True,
                        title=None,
                        index=index,
                    )
                    outcome[name] = "ok"
                except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                    own.rollback()
                    outcome[name] = exc

        first = threading.Thread(target=replace, args=("first", FIRST_TEXT, gated))
        first.start()
        # İlk değiştirme satırı kilitledi ve indekslemede bekliyor.
        assert gated_embedder.entered.wait(30), outcome
        waiter = threading.Thread(target=replace, args=("second", SECOND_TEXT, plain))
        waiter.start()
        time.sleep(1.0)  # ikinci değiştirme kilidi beklesin
        # Hâlâ bekliyor olmalı; yoksa ikinci değiştirme kilidi beklemeden geçmiş, yarış yoktur.
        assert waiter.is_alive(), outcome
        gated_embedder.release.set()  # ilk değiştirme indekslemeyi bitirip commit eder
        first.join(30)
        waiter.join(30)
        assert not first.is_alive(), outcome
        assert not waiter.is_alive(), outcome

        assert outcome == {"first": "ok", "second": "ok"}, outcome
        with Session(db_engine) as check:
            assert check.get(CourseDocument, document_id).document_version == 3
        # Depoda yalnızca sürüm 3, hepsi ikinci PDF'ten.
        assert {version for version, _ in store.stored(course_id)} == {3}
        assert {t for _, t in store.stored(course_id)} == {SECOND_TEXT}
        # Sürüm 2 yalnızca ilk PDF'ten yazıldı; iki PDF aynı sürüme karışmadı.
        assert {t for v, t in store.written if v == 2} == {FIRST_TEXT}
        assert {t for v, t in store.written if v == 3} == {SECOND_TEXT}
    finally:
        gated_embedder.release.set()
        with Session(db_engine) as cleanup:
            if term_id is not None:
                cleanup.execute(
                    delete(CourseDocument).where(
                        CourseDocument.course_id.in_(
                            select(Course.id).where(Course.term_id == term_id)
                        )
                    )
                )
            if community_id is not None:
                cleanup.execute(
                    text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
                )
            if term_id is not None:
                cleanup.execute(delete(Term).where(Term.id == term_id))
            if user_id is not None:
                cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()
