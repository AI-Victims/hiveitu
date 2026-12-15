"""#41: soru önbelleğine eşzamanlı yazma ve okuma (ADR-0006 §4.5 ve uygulama notu (b)).

Gerçek MySQL, ayrı bağlantı ve thread'lerle (#107, #134, #137'deki kalıp). Her testte bir
isteğin gerçekten beklediği ya da iki isteğin gerçekten aynı anda girdiği kontrol edilir; aksi
hâlde yarış sınanmamış olur.

- `CommitGate`: adı verilen thread soru önbelleğine yazdıktan sonra commit'ten önce bekler; satır
  kilidini tutar. Bu sırada ikinci istek aynı satıra yazmak isterse beklemelidir.
- `StatementBarrier`: iki thread de aynı ifadeden (isabet UPDATE'i ya da miss INSERT'i) hemen önce
  buluşur ve birlikte devam eder.

Testler DB'ye gerçekten yazar ve sonunda satırları, dokümanı, topluluğu, dersi, dönemi ve
kullanıcıyı siler.
"""

import threading
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, event, select, text
from sqlalchemy.orm import Session

from app.core.llm import LLMResult
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.communities.public import ensure_community_for_course
from app.modules.courses.models import Course, Term
from app.modules.slides import documents
from app.modules.slides.chunking import Chunk
from app.modules.slides.documents import Index, UploadedPdf
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.models import CourseDocument, DocumentQA
from app.modules.slides.public import remove_answer
from app.modules.slides.vector_store import InMemoryStore
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

PDF_HEADER = b"%PDF-1.7\n"
PAGE_BREAK = "\n---\n"
PAGES = ("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
QUESTION = "TCP el sıkışması nasıl yapılır?"
WAIT = 1.0  # ikinci isteğin kilide ulaşması için süre


def _make_pdf(*page_texts: str) -> bytes:
    return PDF_HEADER + PAGE_BREAK.join(page_texts).encode()


class _Page:
    def __init__(self, text_: str) -> None:
        self._text = text_

    def extract_text(self) -> str:
        return self._text


def fake_pdf_reader(stream):
    reader = type("Reader", (), {})()
    data = stream.read()[len(PDF_HEADER) :].decode()
    reader.pages = [_Page(t) for t in data.split(PAGE_BREAK)]
    return reader


class LockedStore(InMemoryStore):
    """İki thread'den güvenle çağrılan bellek içi depo."""

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()

    def upsert(self, course_id: int, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        with self._lock:
            super().upsert(course_id, chunks, vectors)

    def delete(self, course_id: int, **kwargs) -> None:
        with self._lock:
            super().delete(course_id, **kwargs)

    def query(self, *args, **kwargs):
        with self._lock:
            return super().query(*args, **kwargs)


class ReplyLLM:
    """Sabit cevap döner ve çağrıları sayar."""

    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.calls = 0

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int | None = None
    ) -> LLMResult:
        self.calls += 1
        return LLMResult(
            text=self.reply, provider="fake", model="fake-1", input_tokens=1, output_tokens=1
        )


class GatedEmbedder(FakeEmbedder):
    """İlk çağrıda `entered`'ı işaretler ve `release` gelene kadar bekler."""

    def __init__(self) -> None:
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.entered.set()
        assert self.release.wait(30), "değiştirme serbest bırakılmadı"
        return super().embed(texts)


def _writes_qa(statement: str) -> bool:
    head = statement.lstrip().upper()
    return "SLIDES_DOCUMENT_QA" in head and head.startswith(("INSERT", "UPDATE"))


class CommitGate:
    """`thread_name` adlı thread soru önbelleğine yazdıktan sonra commit'ten önce bekler."""

    def __init__(self, engine: Engine, thread_name: str) -> None:
        self.engine = engine
        self.thread_name = thread_name
        self.entered = threading.Event()
        self.release = threading.Event()
        self._wrote = False

    def _mine(self) -> bool:
        return threading.current_thread().name == self.thread_name

    def _on_execute(self, conn, cursor, statement, parameters, context, executemany) -> None:
        if self._mine() and _writes_qa(statement):
            self._wrote = True

    def _before_commit(self, session: Session) -> None:
        if self._mine() and self._wrote:
            self._wrote = False
            self.entered.set()
            assert self.release.wait(30), "ilk istek serbest bırakılmadı"

    def __enter__(self) -> "CommitGate":
        event.listen(self.engine, "before_cursor_execute", self._on_execute)
        event.listen(Session, "before_commit", self._before_commit)
        return self

    def __exit__(self, *exc) -> None:
        self.release.set()
        event.remove(self.engine, "before_cursor_execute", self._on_execute)
        event.remove(Session, "before_commit", self._before_commit)


class StatementBarrier:
    """Adı verilen thread'ler `prefix` ile başlayan ifadeden hemen önce buluşur."""

    def __init__(self, engine: Engine, thread_names: set[str], prefix: str) -> None:
        self.engine = engine
        self.thread_names = thread_names
        self.prefix = prefix.upper()
        self.barrier = threading.Barrier(len(thread_names), timeout=10)
        self.arrived: list[str] = []

    def _on_execute(self, conn, cursor, statement, parameters, context, executemany) -> None:
        name = threading.current_thread().name
        if name in self.thread_names and statement.lstrip().upper().startswith(self.prefix):
            self.arrived.append(name)
            self.barrier.wait()

    def __enter__(self) -> "StatementBarrier":
        event.listen(self.engine, "before_cursor_execute", self._on_execute)
        return self

    def __exit__(self, *exc) -> None:
        self.barrier.abort()
        event.remove(self.engine, "before_cursor_execute", self._on_execute)


@dataclass
class Env:
    engine: Engine
    user_id: int
    course_id: int
    document_id: int
    store: LockedStore
    embedder: FakeEmbedder


@pytest.fixture
def env(db_engine: Engine) -> Iterator[Env]:
    tag = uuid.uuid4().hex[:8]
    store = LockedStore()
    embedder = FakeEmbedder()
    term_id = community_id = user_id = None
    try:
        with Session(db_engine) as setup:
            user = create_user(
                setup, email=f"qcache-{tag}@itu.edu.tr", full_name="Yönetici", password_hash="x"
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            setup.flush()
            user_id = user.id
            set_user_roles(setup, user_id, [Role.ADMIN])
            term = Term(code=f"qc-{tag}", name="Önbellek dönemi")
            setup.add(term)
            setup.flush()
            term_id = term.id
            course = Course(term_id=term_id, code=f"QC{tag[:6]}", name="Önbellek")
            setup.add(course)
            setup.flush()
            course_id = course.id
            community_id = ensure_community_for_course(setup, course_id=course_id).id
            setup.commit()
            document_id = documents.add_document(
                setup,
                user_id,
                course_id,
                title="Önbellek",
                upload=UploadedPdf("v1.pdf", _make_pdf(*PAGES)),
                share_consent=True,
                index=Index(embedder=embedder, store=store, reader_factory=fake_pdf_reader),
            ).id
        yield Env(db_engine, user_id, course_id, document_id, store, embedder)
    finally:
        with Session(db_engine) as cleanup:
            if term_id is not None:
                in_term = CourseDocument.course_id.in_(
                    select(Course.id).where(Course.term_id == term_id)
                )
                cleanup.execute(
                    delete(DocumentQA).where(
                        DocumentQA.document_id.in_(select(CourseDocument.id).where(in_term))
                    )
                )
                # Gerçek commit'ler AI kullanım kaydı da bırakır (#124).
                cleanup.execute(
                    delete(AIUsageRecord).where(
                        AIUsageRecord.subject_type == "document",
                        AIUsageRecord.subject_id.in_(select(CourseDocument.id).where(in_term)),
                    )
                )
                cleanup.execute(delete(CourseDocument).where(in_term))
            if community_id is not None:
                cleanup.execute(
                    text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
                )
            if term_id is not None:
                cleanup.execute(delete(Term).where(Term.id == term_id))
            if user_id is not None:
                cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


def _ask_in_thread(env: Env, name: str, llm, outcome: dict, question: str = QUESTION):
    def run() -> None:
        with Session(env.engine) as own:
            try:
                outcome[name] = documents.ask(
                    own,
                    env.user_id,
                    env.document_id,
                    question,
                    embedder=env.embedder,
                    store=env.store,
                    llm=llm,
                )
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome[name] = exc

    return threading.Thread(target=run, name=name)


def _ask_now(env: Env, llm, question: str = QUESTION):
    with Session(env.engine) as own:
        return documents.ask(
            own,
            env.user_id,
            env.document_id,
            question,
            embedder=env.embedder,
            store=env.store,
            llm=llm,
        )


def _rows(env: Env) -> list[DocumentQA]:
    with Session(env.engine) as check:
        return list(
            check.scalars(select(DocumentQA).where(DocumentQA.document_id == env.document_id))
        )


def _join(*threads: threading.Thread, outcome: dict) -> None:
    for thread in threads:
        thread.join(30)
        assert not thread.is_alive(), outcome
    # Hata (ör. 1213 Deadlock) mesajda görünsün.
    failed = {name: repr(value) for name, value in outcome.items() if isinstance(value, Exception)}
    assert not failed, failed


# --- (1) aynı soru aynı anda iki kez miss --------------------------------------------------------
def test_concurrent_identical_misses_keep_one_row(env: Env) -> None:
    outcome: dict[str, object] = {}
    first_llm = ReplyLLM("İlk cevap: üç yollu el sıkışma [Slayt #2].")
    second_llm = ReplyLLM("İkinci cevap: SYN ve ACK [Slayt #2].")

    with CommitGate(env.engine, "first") as gate:
        first = _ask_in_thread(env, "first", first_llm, outcome)
        first.start()
        # İlk istek satırı yazdı ve commit etmeden bekliyor (satır kilidi onda).
        assert gate.entered.wait(30), outcome
        second = _ask_in_thread(env, "second", second_llm, outcome)
        second.start()
        time.sleep(WAIT)
        # İkinci istek de miss oldu, LLM'i çağırdı ve ODKU'da kilidi bekliyor olmalı.
        assert second.is_alive(), outcome
        assert second_llm.calls == 1
        gate.release.set()
        _join(first, second, outcome=outcome)

    assert outcome["first"].answer_text == first_llm.reply, outcome
    assert outcome["second"].answer_text == first_llm.reply, outcome  # saklanan cevap döner
    (row,) = _rows(env)
    assert row.ask_count == 2
    assert row.answer_version == 1
    assert row.answer_text == first_llm.reply


def test_simultaneous_identical_misses_do_not_deadlock(env: Env) -> None:
    """İkisi de miss olur ve satırı aynı anda yazmaya girer (satır yokken gap lock tutulmamalı)."""
    outcome: dict[str, object] = {}
    first_llm = ReplyLLM("İlk cevap [Slayt #2].")
    second_llm = ReplyLLM("İkinci cevap [Slayt #2].")

    with StatementBarrier(
        env.engine, {"first", "second"}, "INSERT INTO slides_document_qa"
    ) as meeting:
        first = _ask_in_thread(env, "first", first_llm, outcome)
        second = _ask_in_thread(env, "second", second_llm, outcome)
        first.start()
        second.start()
        _join(first, second, outcome=outcome)

    assert sorted(meeting.arrived) == ["first", "second"], outcome
    assert first_llm.calls == second_llm.calls == 1
    (row,) = _rows(env)
    assert outcome["first"].answer_text == outcome["second"].answer_text == row.answer_text
    assert row.ask_count == 2
    assert row.answer_version == 1


# --- (2) kaldırılmış cevap aynı anda iki kez yeniden üretilir ------------------------------------
def test_concurrent_regeneration_of_removed_answer_bumps_version_once(env: Env) -> None:
    _ask_now(env, ReplyLLM("Eski cevap [Slayt #2]."))
    with Session(env.engine) as moderation:
        (row,) = moderation.scalars(
            select(DocumentQA).where(DocumentQA.document_id == env.document_id)
        )
        assert remove_answer(moderation, qa_id=row.qa_id, answer_version=1) is not None
        moderation.commit()

    outcome: dict[str, object] = {}
    first_llm = ReplyLLM("Yeni cevap bir [Slayt #2].")
    second_llm = ReplyLLM("Yeni cevap iki [Slayt #2].")
    with CommitGate(env.engine, "first") as gate:
        first = _ask_in_thread(env, "first", first_llm, outcome)
        first.start()
        assert gate.entered.wait(30), outcome
        second = _ask_in_thread(env, "second", second_llm, outcome)
        second.start()
        time.sleep(WAIT)
        # İkinci istek satırı hâlâ kaldırılmış görür (commit yok), LLM'i çağırır ve kilidi bekler.
        assert second.is_alive(), outcome
        assert second_llm.calls == 1
        gate.release.set()
        _join(first, second, outcome=outcome)

    assert outcome["first"].answer_text == first_llm.reply, outcome
    assert outcome["second"].answer_text == first_llm.reply, outcome
    (row,) = _rows(env)
    assert row.answer_version == 2
    assert row.is_removed is False
    assert row.answer_text == first_llm.reply
    assert row.ask_count == 3


# --- (3) aynı satıra aynı anda iki isabet --------------------------------------------------------
def test_concurrent_hits_wait_for_each_other(env: Env) -> None:
    stored = _ask_now(env, ReplyLLM("Saklanan cevap [Slayt #2]."))
    no_llm = ReplyLLM("çağrılmamalı")
    outcome: dict[str, object] = {}

    with CommitGate(env.engine, "first") as gate:
        first = _ask_in_thread(env, "first", no_llm, outcome)
        first.start()
        assert gate.entered.wait(30), outcome  # isabet UPDATE'i yapıldı, commit bekliyor
        second = _ask_in_thread(env, "second", no_llm, outcome)
        second.start()
        time.sleep(WAIT)
        assert second.is_alive(), outcome  # ikinci isabet satır kilidini bekliyor
        gate.release.set()
        _join(first, second, outcome=outcome)

    assert outcome["first"].answer_text == stored.answer_text, outcome
    assert outcome["second"].answer_text == stored.answer_text, outcome
    assert no_llm.calls == 0
    (row,) = _rows(env)
    assert row.ask_count == 3


def test_simultaneous_hits_do_not_deadlock(env: Env) -> None:
    stored = _ask_now(env, ReplyLLM("Saklanan cevap [Slayt #2]."))
    no_llm = ReplyLLM("çağrılmamalı")
    outcome: dict[str, object] = {}

    with StatementBarrier(env.engine, {"first", "second"}, "UPDATE slides_document_qa") as meeting:
        first = _ask_in_thread(env, "first", no_llm, outcome)
        second = _ask_in_thread(env, "second", no_llm, outcome)
        first.start()
        second.start()
        _join(first, second, outcome=outcome)

    # İkisi de isabet UPDATE'ine birlikte girdi; yarış gerçekten oldu.
    assert sorted(meeting.arrived) == ["first", "second"], outcome
    assert outcome["first"].answer_text == stored.answer_text, outcome
    assert outcome["second"].answer_text == stored.answer_text, outcome
    assert no_llm.calls == 0
    (row,) = _rows(env)
    assert row.ask_count == 3


# --- (4) değiştirme kilidi tutarken gelen miss ---------------------------------------------------
def _replace_in_thread(env: Env, embedder: FakeEmbedder, outcome: dict) -> threading.Thread:
    """Dokümanı sürüm 2 ile değiştirir; indeksleme `embedder` ile yapılır."""
    replace_index = Index(embedder=embedder, store=env.store, reader_factory=fake_pdf_reader)

    def replace() -> None:
        with Session(env.engine) as own:
            try:
                documents.replace_document(
                    own,
                    env.user_id,
                    env.document_id,
                    upload=UploadedPdf("v2.pdf", _make_pdf("Yeni sürüm", *PAGES[1:])),
                    share_consent=True,
                    title=None,
                    index=replace_index,
                )
                outcome["replace"] = "ok"
            except Exception as exc:  # noqa: BLE001
                own.rollback()
                outcome["replace"] = exc

    return threading.Thread(target=replace, name="replace")


def test_miss_during_replace_waits_and_is_stored_stale(env: Env) -> None:
    gated_embedder = GatedEmbedder()
    outcome: dict[str, object] = {}

    llm = ReplyLLM("Sürüm 1'den cevap [Slayt #2].")
    replacer = _replace_in_thread(env, gated_embedder, outcome)
    try:
        replacer.start()
        # Değiştirme dokümanı FOR UPDATE ile kilitledi ve indekslemede bekliyor.
        assert gated_embedder.entered.wait(30), outcome
        asker = _ask_in_thread(env, "ask", llm, outcome)
        asker.start()
        time.sleep(WAIT)
        # Miss sürüm 1'den cevap üretti ve doküman FOR SHARE'de bekliyor olmalı.
        assert llm.calls == 1, outcome
        assert asker.is_alive(), outcome
    finally:
        gated_embedder.release.set()
    _join(replacer, asker, outcome=outcome)

    assert outcome["replace"] == "ok", outcome
    assert outcome["ask"].answer_text == llm.reply, outcome  # cevap yine döner
    (row,) = _rows(env)
    assert row.document_version == 1
    assert row.is_stale is True
    with Session(env.engine) as check:
        assert check.get(CourseDocument, env.document_id).document_version == 2


# --- (5) değiştirme indekslerken gelen exact isabet ----------------------------------------------
def test_exact_hit_during_replace_does_not_wait(env: Env) -> None:
    """Eski sürüm commit'e kadar güncel sürümdür: isabet beklemeden eski cevabı döner.

    Eski satırlar değiştirmenin commit'inden hemen önce eskimiş işaretlenir. Daha erken
    işaretlenirse satır kilidi indeksleme boyunca tutulur ve isabet bekler (#147 incelemesi,
    madde 1).
    """
    stored = _ask_now(env, ReplyLLM("Sürüm 1 cevabı [Slayt #2]."))
    gated_embedder = GatedEmbedder()
    no_llm = ReplyLLM("çağrılmamalı")
    outcome: dict[str, object] = {}

    replacer = _replace_in_thread(env, gated_embedder, outcome)
    try:
        replacer.start()
        # Değiştirme dokümanı FOR UPDATE ile kilitledi ve indekslemede bekliyor.
        assert gated_embedder.entered.wait(30), outcome
        asker = _ask_in_thread(env, "ask", no_llm, outcome)
        asker.start()
        time.sleep(WAIT)
        # İsabet değiştirmenin bitmesini beklememeli.
        assert not asker.is_alive(), outcome
        assert outcome["ask"].answer_text == stored.answer_text, outcome
        assert outcome["ask"].document_version == 1
        assert no_llm.calls == 0
    finally:
        gated_embedder.release.set()
    _join(replacer, asker, outcome=outcome)
    assert outcome["replace"] == "ok", outcome

    (old,) = _rows(env)
    assert old.document_version == 1
    assert old.is_stale is True
    # Aynı soru yeni sürümde miss olur.
    new_llm = ReplyLLM("Sürüm 2 cevabı [Slayt #2].")
    fresh = _ask_now(env, new_llm)
    assert new_llm.calls == 1
    assert fresh.answer_text == new_llm.reply
    assert fresh.document_version == 2
