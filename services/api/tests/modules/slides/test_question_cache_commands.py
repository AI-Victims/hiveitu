"""Komutlu soruların önbelleği (#358, ADR-0006): komut imzası, birebir ve benzer eşleşme.

- Birebir anahtar: komutlu soruda `sha256("komut:<imza>|<norm>")`, komutsuz soruda bugünkü
  `sha256(norm)`. `question_norm` aynı önekli metni saklar; imza bu önekten okunur.
- Benzer eşleşme yalnızca aynı imzalı saklı cevaplar arasında yapılır. İmza soru vektörünün
  metadata'sındadır; komutsuz vektörlerde alan yoktur (prod'daki eski vektörler gibi) ve boş imza
  sayılır. Her aday MySQL'de imzasıyla yeniden doğrulanır.
- Yalnızca `[slayt N]` (soru yok) benzer aramaya girmez. `[yeni]` hiçbir şey saklamaz.
"""

import hashlib

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.models import DocumentQA
from app.modules.slides.vector_store import InMemoryQuestionVectors

API = "/api/v1/slides"
PAGE_INTRO = "Giriş"
PAGE_TCP = "TCP üç yollu el sıkışması kullanır"
PAGE_UDP = "UDP bağlantısız iletişim"
Q = "TCP el sıkışması nasıl yapılır"
# Q ile benzerlik (kelime torbası): 5 / sqrt(5 * 6) ≈ 0.91; aynı slaytı (2) getirir.
Q_SIMILAR = "TCP el sıkışması nasıl yapılır acaba"
# AI bölümü başlıklı: `[ai]` cevabı başlıksızsa saklanmaz (PR #360 incelemesi), komutsuz ve
# `[basit]` cevaplarda bölüm atılır. Böylece her komutlu cevap saklanır ve önbellek test edilir.
REPLY = (
    "TCP üç yollu el sıkışma kullanır [Slayt #2].\n\n"
    "### AI açıklaması (slaytta yok)\n\nTelefonda 'alo' demek gibidir."
)


class SpyQuestionVectors:
    """Gerçek bellek içi depoyu sarar; çağrıları kaydeder, istenirse aday listesini zorlar."""

    def __init__(self, inner: InMemoryQuestionVectors) -> None:
        self.inner = inner
        self.queries: list[dict] = []
        self.upserts: list[dict] = []
        self.forced: list[tuple[int, float]] | None = None

    def upsert(self, *args, **kwargs) -> None:
        self.upserts.append(kwargs)
        self.inner.upsert(*args, **kwargs)

    def query(self, *args, **kwargs) -> list[tuple[int, float]]:
        self.queries.append(kwargs)
        if self.forced is not None:
            return self.forced  # depo süzgecini atlayan "sızan" adaylar
        return self.inner.query(*args, **kwargs)

    def delete(self, *args, **kwargs) -> None:
        self.inner.delete(*args, **kwargs)


@pytest.fixture
def spy(store) -> SpyQuestionVectors:
    spy = SpyQuestionVectors(store.question_vectors())
    store.question_vectors = lambda: spy
    return spy


@pytest.fixture(autouse=True)
def qcache_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "qcache_similarity_threshold", 0.80)
    monkeypatch.setattr(settings, "qcache_top_k", 3)
    monkeypatch.setattr(settings, "qcache_min_page_overlap", 1)


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    response = upload(as_moderator, course_id, make_pdf(PAGE_INTRO, PAGE_TCP, PAGE_UDP))
    assert response.status_code == 201, response.text
    fake_llm.reply = REPLY
    return response.json()


def _ask(client, document_id: int, question: str) -> dict:
    response = client.post(f"{API}/documents/{document_id}/questions", json={"question": question})
    assert response.status_code == 200, response.text
    return response.json()


def _rows(db: Session, document_id: int) -> list[DocumentQA]:
    db.expire_all()
    return list(
        db.scalars(
            select(DocumentQA)
            .where(DocumentQA.document_id == document_id)
            .order_by(DocumentQA.qa_id)
        )
    )


def _row(db: Session, document_id: int, question_text: str) -> DocumentQA:
    (row,) = [r for r in _rows(db, document_id) if r.question_text == question_text]
    return row


# --- Anahtar ve saklama ---------------------------------------------------------------------------
def test_commanded_key_has_the_signature_prefix(db, as_member, document) -> None:
    _ask(as_member, document["id"], f"[ai] [basit] {Q}?")

    row = _row(db, document["id"], f"[ai] [basit] {Q}?")
    expected = "komut:biçim=ai,basit|tcp el sıkışması nasıl yapılır"
    assert row.question_norm == expected
    assert row.question_hash == hashlib.sha256(expected.encode("utf-8")).hexdigest()


def test_plain_key_is_unchanged(db, as_member, document) -> None:
    _ask(as_member, document["id"], f"{Q}?")

    row = _row(db, document["id"], f"{Q}?")
    assert row.question_norm == "tcp el sıkışması nasıl yapılır"
    assert row.question_hash == hashlib.sha256(row.question_norm.encode("utf-8")).hexdigest()


# --- Birebir eşleşme ------------------------------------------------------------------------------
@pytest.mark.parametrize("question", [f"[basit] {Q}", f"[slayt 2] {Q}", "[slayt 2]", f"[ai] {Q}"])
def test_repeated_commanded_request_does_not_call_the_ai(
    as_member, document, fake_llm, question
) -> None:
    first = _ask(as_member, document["id"], question)
    second = _ask(as_member, document["id"], question)

    assert fake_llm.calls == 1
    assert second["qa_id"] == first["qa_id"] is not None


def test_command_order_returns_the_same_row(as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"], f"[ai] [basit] [slayt 2] {Q}")
    second = _ask(as_member, document["id"], f"{Q} [slayt 2][basit] [AI]")

    assert fake_llm.calls == 1
    assert second["qa_id"] == first["qa_id"]


def test_plain_and_commanded_exact_questions_do_not_share_answers(
    as_member, document, fake_llm
) -> None:
    plain = _ask(as_member, document["id"], Q)
    simple = _ask(as_member, document["id"], f"[basit] {Q}")
    plain_again = _ask(as_member, document["id"], Q)

    assert fake_llm.calls == 2
    assert simple["qa_id"] != plain["qa_id"]
    assert plain_again["qa_id"] == plain["qa_id"]


def test_old_unprefixed_row_matches_plain_but_not_commanded_exact(
    db, as_member, document, fake_llm
) -> None:
    """Eski satır: `question_norm` öneksiz, hash `sha256(norm)` (bugünkü komutsuz satırla aynı)."""
    old = _ask(as_member, document["id"], Q)
    assert not _row(db, document["id"], Q).question_norm.startswith("komut:")

    assert _ask(as_member, document["id"], f"{Q}?")["qa_id"] == old["qa_id"]
    assert _ask(as_member, document["id"], f"[basit] {Q}")["qa_id"] != old["qa_id"]
    assert fake_llm.calls == 2


# --- Benzer eşleşme -------------------------------------------------------------------------------
def test_same_signature_similar_question_reuses_the_answer(as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"], f"[basit] {Q}")
    second = _ask(as_member, document["id"], f"{Q_SIMILAR} [basit]")

    assert fake_llm.calls == 1
    assert second["qa_id"] == first["qa_id"]


@pytest.mark.parametrize(
    ("stored", "asked"),
    [
        (f"[basit] {Q}", f"[ai] {Q_SIMILAR}"),
        (f"[basit] {Q}", Q_SIMILAR),
        (Q, f"[basit] {Q_SIMILAR}"),
        (f"[slayt 2] {Q}", Q_SIMILAR),
        (f"[slayt 2] [basit] {Q}", f"[basit] {Q_SIMILAR}"),
    ],
)
def test_different_signature_similar_question_is_not_reused(
    as_member, document, fake_llm, stored, asked
) -> None:
    first = _ask(as_member, document["id"], stored)
    second = _ask(as_member, document["id"], asked)

    assert fake_llm.calls == 2
    assert second["qa_id"] != first["qa_id"]


def test_commanded_vector_filter_uses_the_signature(as_member, document, spy) -> None:
    _ask(as_member, document["id"], f"[ai] [basit] {Q}")

    assert spy.queries[-1]["command_signature"] == "biçim=ai,basit"
    assert spy.upserts[-1]["command_signature"] == "biçim=ai,basit"


def test_plain_vector_is_written_without_a_signature_field(as_member, document, spy) -> None:
    _ask(as_member, document["id"], Q)

    assert "command_signature" not in spy.upserts[-1]  # eski vektörlerle aynı biçim
    assert spy.queries[-1]["command_signature"] == ""


def test_wrong_signature_vector_is_rejected_by_mysql(
    db, as_member, document, fake_llm, spy
) -> None:
    """Depo süzgecini atlayan aday (yanlış imzalı vektör) MySQL'de imzasıyla elenir."""
    ai = _ask(as_member, document["id"], f"[ai] {Q}")
    spy.forced = [(ai["qa_id"], 0.99)]

    simple = _ask(as_member, document["id"], f"[basit] {Q_SIMILAR}")
    plain = _ask(as_member, document["id"], Q_SIMILAR)

    assert fake_llm.calls == 3
    assert ai["qa_id"] not in (simple["qa_id"], plain["qa_id"])
    assert _row(db, document["id"], f"[ai] {Q}").ask_count == 1


def test_old_vector_without_signature_matches_plain_but_not_commanded(
    db, as_member, document, fake_llm, store, course_id
) -> None:
    """Prod'daki eski soru vektörü: metadata'da `command_signature` alanı yok."""
    old = _ask(as_member, document["id"], Q)
    vectors = store.question_vectors()
    vectors.delete(course_id, qa_id=old["qa_id"])
    (vector,) = FakeEmbedder().embed([Q])
    vectors.upsert(course_id, old["qa_id"], vector, document_id=document["id"], document_version=1)

    plain = _ask(as_member, document["id"], Q_SIMILAR)
    commanded = _ask(as_member, document["id"], f"[basit] {Q_SIMILAR}")

    assert plain["qa_id"] == old["qa_id"]
    assert commanded["qa_id"] != old["qa_id"]
    assert fake_llm.calls == 2


def test_plain_answer_is_found_even_when_commanded_vectors_fill_the_top(
    as_member, document, fake_llm, spy
) -> None:
    """QCACHE_TOP_K = 3: üç komutlu kayıt (benzerlik 1.0) ilk adayları doldursa da komutsuz saklı
    cevap (≈0.91) bulunur; komutsuz sorguda depodan fazla aday istenip imzasızlar süzülür."""
    plain = _ask(as_member, document["id"], Q_SIMILAR)
    for command in ("[basit]", "[ai]", "[slayt 2]"):
        _ask(as_member, document["id"], f"{command} {Q}")
    assert fake_llm.calls == 4

    again = _ask(as_member, document["id"], Q)

    assert again["qa_id"] == plain["qa_id"]
    assert fake_llm.calls == 4


def test_slide_alone_never_enters_similar_search(as_member, document, fake_llm, spy) -> None:
    first = _ask(as_member, document["id"], "[slayt 2]")
    second = _ask(as_member, document["id"], "[SLAYT 2]")

    assert spy.queries == []
    assert spy.upserts == []  # soru metni yok: vektör de yok
    assert second["qa_id"] == first["qa_id"]
    assert fake_llm.calls == 1


def test_fresh_neither_reads_nor_writes_the_cache(db, as_member, document, fake_llm, spy) -> None:
    _ask(as_member, document["id"], f"[basit] {Q}")
    queries, upserts = len(spy.queries), len(spy.upserts)

    fresh = _ask(as_member, document["id"], f"[yeni] [basit] {Q}")

    assert fresh["qa_id"] is None
    assert fake_llm.calls == 2
    assert (len(spy.queries), len(spy.upserts)) == (queries, upserts)
    assert len(_rows(db, document["id"])) == 1


# --- Depo süzgeci (bellek içi; Chroma ile aynı kural) ---------------------------------------------
def test_in_memory_signature_filter_treats_a_missing_field_as_empty() -> None:
    vectors = InMemoryQuestionVectors()
    vectors.upsert(5, 1, [1.0, 0.0], document_id=10, document_version=1)  # alan yok (eski)
    vectors.upsert(
        5, 2, [1.0, 0.0], document_id=10, document_version=1, command_signature="biçim=basit"
    )
    vectors.upsert(
        5, 3, [0.9, 0.1], document_id=10, document_version=1, command_signature="biçim=ai"
    )

    def ids(signature: str) -> list[int]:
        hits = vectors.query(
            5, [1.0, 0.0], document_id=10, document_version=1, k=3, command_signature=signature
        )
        return [qa_id for qa_id, _ in hits]

    assert ids("") == [1]
    assert ids("biçim=basit") == [2]
    assert ids("biçim=ai") == [3]
    # İmza verilmezse süzgeç yok (eski davranış).
    assert {
        i for i, _ in vectors.query(5, [1.0, 0.0], document_id=10, document_version=1, k=3)
    } == {1, 2, 3}


def test_in_memory_plain_query_skips_commanded_vectors_before_taking_k() -> None:
    vectors = InMemoryQuestionVectors()
    for qa_id in (1, 2, 3):
        vectors.upsert(
            5, qa_id, [1.0, 0.0], document_id=10, document_version=1, command_signature="biçim=ai"
        )
    vectors.upsert(5, 4, [0.8, 0.6], document_id=10, document_version=1)

    hits = vectors.query(
        5, [1.0, 0.0], document_id=10, document_version=1, k=3, command_signature=""
    )

    assert [qa_id for qa_id, _ in hits] == [4]
