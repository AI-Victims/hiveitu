"""Soru önbelleği, benzer eşleşme ve qcache vektörleri (#41 PR B; ADR-0006 §2, §4.3, §5).

Embedder sahtedir ve her metne elle seçilmiş bir vektör verir (`VECTORS`): soru–soru benzerliği
ve hangi slaydın getirileceği böylece testte kontrol edilir. Boyutlar:
`[konu, slayt 1, slayt 2, slayt 3, kapsam dışı, ikiz]`. Slayt vektörleri birim eksenlerdir;
getirme eşiği 0.35 (`service.SIMILARITY_THRESHOLD`), soru eşiği `QCACHE_SIMILARITY_THRESHOLD`.

Soru vektörleri `store.question_vectors()`'tan gelir (bellek içi, depo başına tek örnek). Hata
ve çağrı sayımı için `SpyQuestionVectors` o metodun yerine konur.
"""

import logging
import math

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.ai_usage.public import record_usage
from app.modules.slides.models import DocumentQA
from app.modules.slides.public import delete_answer_vector, remove_answer
from app.modules.slides.vector_store import InMemoryQuestionVectors, _cosine

API = "/api/v1/slides"
INTRO = "Giriş"
PAGE_ADVANTAGES = "TCP avantajları: güvenilir ve sıralı teslim"
PAGE_DISADVANTAGES = "TCP dezavantajları: bağlantı kurma gecikmesi"

ADV = "TCP'nin avantajları nelerdir?"
ADV_REPHRASED = "TCP hangi açılardan avantajlıdır?"
ADV_TWIN = "TCP neden tercih edilir?"
DIS = "TCP'nin dezavantajları nelerdir?"
NC = "Fotosentez hangi organelde olur?"
NC_REPHRASED = "Bitkilerde fotosentez nerede gerçekleşir?"
NC_COVERED = "Fotosentez ile TCP avantajları arasında ilişki var mı?"
PUNCT = "?"  # normalize hâli boş

VECTORS: dict[str, list[float]] = {
    INTRO: [0, 1, 0, 0, 0, 0],
    PAGE_ADVANTAGES: [0, 0, 1, 0, 0, 0],
    PAGE_DISADVANTAGES: [0, 0, 0, 1, 0, 0],
    # Slayt 2'yi getirir (0.40), slayt 3'ü getirmez (0.30).
    ADV: [0.866, 0, 0.40, 0.30, 0, 0],
    # ADV ile benzerlik ≈ 0.99 ama yalnızca slayt 3'ü getirir: sayfa kontrolü ayırmalı.
    DIS: [0.866, 0, 0.30, 0.40, 0, 0],
    # ADV ile ≈ 0.994, ADV_TWIN ile ≈ 0.934; slayt 2'yi getirir.
    ADV_REPHRASED: [0.866, 0, 0.45, 0.20, 0, 0],
    # ADV ile aynı slayt; ADV_REPHRASED'e ADV'den uzak (ikinci aday).
    ADV_TWIN: [0.866, 0, 0.40, 0, 0, 0.30],
    # Hiçbir slaytı getirmez: kapsam dışı.
    NC: [0, 0, 0, 0, 1, 0],
    NC_REPHRASED: [0.3, 0, 0, 0, 0.954, 0],
    # NC ile ≈ 0.917 ama slayt 2'yi getirir (kapsam içi).
    NC_COVERED: [0, 0, 0.40, 0, 0.9165, 0],
    # ADV ile aynı vektör: önbellek atlanmasa benzer isabet olurdu.
    PUNCT: [0.866, 0, 0.40, 0.30, 0, 0],
}
REPLY = "TCP güvenilir ve sıralı teslim sağlar [Slayt #2]."


def _unit(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector]


def _similarity(a: str, b: str) -> float:
    return _cosine(_unit(VECTORS[a]), _unit(VECTORS[b]))


class MappedEmbedder:
    """Metne `VECTORS`'taki vektörü verir; bilinmeyen metin testin hatasıdır."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts += texts
        return [_unit(VECTORS[t]) for t in texts]


class SpyQuestionVectors:
    """Gerçek bellek içi depoyu sarar; çağrıları sayar, istenen işlemde çöker."""

    def __init__(self, inner: InMemoryQuestionVectors) -> None:
        self.inner = inner
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.forced: list[tuple[int, float]] | None = None

    def _call(self, name: str) -> None:
        self.calls.append(name)
        if name in self.fail:
            raise RuntimeError(f"qcache {name} kapalı")

    def upsert(self, *args, **kwargs) -> None:
        self._call("upsert")
        self.inner.upsert(*args, **kwargs)

    def query(self, *args, **kwargs) -> list[tuple[int, float]]:
        self._call("query")
        if self.forced is not None:
            return self.forced  # depo filtresini atlayan "sızan" adaylar
        return self.inner.query(*args, **kwargs)

    def delete(self, *args, **kwargs) -> None:
        self._call("delete")
        self.inner.delete(*args, **kwargs)


@pytest.fixture
def embedder() -> MappedEmbedder:
    return MappedEmbedder()


@pytest.fixture
def spy(store) -> SpyQuestionVectors:
    spy = SpyQuestionVectors(store.question_vectors())
    store.question_vectors = lambda: spy
    return spy


@pytest.fixture
def qcache_settings(monkeypatch: pytest.MonkeyPatch):
    def _set(**values) -> None:
        for name, value in values.items():
            monkeypatch.setattr(get_settings(), f"qcache_{name}", value)

    _set(similarity_threshold=0.90, top_k=3, min_page_overlap=1)
    return _set


def _pdf(make_pdf) -> bytes:
    return make_pdf(INTRO, PAGE_ADVANTAGES, PAGE_DISADVANTAGES)


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm, qcache_settings) -> dict:
    response = upload(as_moderator, course_id, _pdf(make_pdf))
    assert response.status_code == 201, response.text
    fake_llm.reply = REPLY
    return response.json()


def _ask(client, document_id: int, question: str):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _rows(db: Session, document_id: int) -> list[DocumentQA]:
    db.expire_all()
    return list(
        db.scalars(
            select(DocumentQA)
            .where(DocumentQA.document_id == document_id)
            .order_by(DocumentQA.qa_id)
        )
    )


def _row(db: Session, document_id: int, question: str) -> DocumentQA:
    (row,) = [r for r in _rows(db, document_id) if r.question_text == question]
    return row


def _similar_hits(caplog) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.getMessage().startswith("qcache hit kind=similar")
    ]


def _stored_vectors(store, course_id: int, document_id: int, version: int) -> list[int]:
    hits = store.question_vectors().query(
        course_id, _unit(VECTORS[ADV]), document_id=document_id, document_version=version, k=50
    )
    return sorted(qa_id for qa_id, _ in hits)


# --- Benzer isabet (FR-24, ADR-0006 §4.3–4.4) ----------------------------------------------------
def test_similar_question_on_same_pages_reuses_the_answer(
    db, as_member, document, fake_llm, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    first = _ask(as_member, document["id"], ADV)
    fake_llm.reply = "Bu cevap üretilmemeli [Slayt #2]."

    second = _ask(as_member, document["id"], ADV_REPHRASED)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert fake_llm.calls == 1
    (row,) = _rows(db, document["id"])  # yeni ifade için satır açılmaz
    assert row.question_text == ADV
    assert row.ask_count == 2
    usage = [r for r in caplog.records if "AI kullanımı" in r.getMessage()]
    assert len(usage) == 1
    (hit,) = _similar_hits(caplog)
    assert hit == (
        f"qcache hit kind=similar qa_id={row.qa_id} "
        f"similarity={_similarity(ADV, ADV_REPHRASED):.4f}"
    )
    assert "avantaj" not in caplog.text


def test_similar_hit_does_not_store_a_new_vector(db, as_member, document, spy, store) -> None:
    _ask(as_member, document["id"], ADV)
    upserts = spy.calls.count("upsert")

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert spy.calls.count("upsert") == upserts
    assert len(_stored_vectors(store, document["course_id"], document["id"], 1)) == 1


def test_similar_hit_writes_no_usage_row(db, as_member, document, fake_llm) -> None:
    """#124: benzer isabette LLM çağrılmaz, AI kullanım kaydı da yazılmaz (NFR-12)."""
    _ask(as_member, document["id"], ADV)

    response = _ask(as_member, document["id"], ADV_REPHRASED)

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1
    db.expire_all()
    rows = db.scalars(
        select(AIUsageRecord.id).where(AIUsageRecord.subject_id == document["id"])
    ).all()
    assert len(rows) == 1  # yalnızca ilk sorunun cevabı


def test_question_is_embedded_once_for_qcache_and_retrieval(
    as_member, document, embedder, fake_llm
) -> None:
    _ask(as_member, document["id"], ADV)
    embedder.texts.clear()

    _ask(as_member, document["id"], DIS)  # benzer aday var ama sayfa tutmuyor: miss

    assert embedder.texts == [DIS]
    assert fake_llm.calls == 2


# --- Sayfa kontrolü: "TCP avantajları" / "dezavantajları" (ADR-0006, NFR-13) --------------------
def test_similar_but_different_pages_is_a_miss(db, as_member, document, fake_llm) -> None:
    assert _similarity(ADV, DIS) >= 0.9
    _ask(as_member, document["id"], ADV)
    fake_llm.reply = "Bağlantı kurma gecikmesi vardır [Slayt #3]."

    response = _ask(as_member, document["id"], DIS)

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == "Bağlantı kurma gecikmesi vardır [Slayt #3]."
    assert response.json()["page_refs"] == [3]
    assert fake_llm.calls == 2
    assert [r.question_text for r in _rows(db, document["id"])] == [ADV, DIS]
    assert _row(db, document["id"], ADV).ask_count == 1


def test_min_page_overlap_setting_is_applied(db, as_member, document, fake_llm, qcache_settings):
    _ask(as_member, document["id"], ADV)  # page_refs [2]
    qcache_settings(min_page_overlap=2)

    _ask(as_member, document["id"], ADV_REPHRASED)  # tek ortak sayfa

    assert fake_llm.calls == 2
    assert len(_rows(db, document["id"])) == 2


# --- Eşik (≥) ------------------------------------------------------------------------------------
def test_below_threshold_is_a_miss(db, as_member, document, fake_llm, qcache_settings) -> None:
    _ask(as_member, document["id"], ADV)
    qcache_settings(similarity_threshold=_similarity(ADV, ADV_REPHRASED) + 1e-6)

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 2
    assert len(_rows(db, document["id"])) == 2


def test_similarity_equal_to_threshold_is_a_hit(
    db, as_member, document, fake_llm, qcache_settings
) -> None:
    _ask(as_member, document["id"], ADV)
    qcache_settings(similarity_threshold=_similarity(ADV, ADV_REPHRASED))

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 1
    (row,) = _rows(db, document["id"])
    assert row.ask_count == 2


def test_default_threshold_rejects_a_loosely_related_question(
    db, as_member, document, fake_llm, qcache_settings
) -> None:
    assert _similarity(ADV_TWIN, ADV_REPHRASED) < 0.95
    _ask(as_member, document["id"], ADV_TWIN)
    qcache_settings(similarity_threshold=0.95)

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 2


# --- "Not covered" adaylar -----------------------------------------------------------------------
def test_not_covered_candidate_is_reused_for_not_covered_question(
    db, as_member, document, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    first = _ask(as_member, document["id"], NC)

    second = _ask(as_member, document["id"], NC_REPHRASED)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert second.json()["is_not_covered"] is True
    (row,) = _rows(db, document["id"])
    assert row.ask_count == 2
    assert len(_similar_hits(caplog)) == 1


def test_not_covered_candidate_is_not_used_for_covered_question(
    db, as_member, document, fake_llm
) -> None:
    assert _similarity(NC, NC_COVERED) >= 0.9
    _ask(as_member, document["id"], NC)

    response = _ask(as_member, document["id"], NC_COVERED)

    assert response.status_code == 200, response.text
    assert response.json()["is_not_covered"] is False
    assert fake_llm.calls == 1
    assert len(_rows(db, document["id"])) == 2
    assert _row(db, document["id"], NC).ask_count == 1


# --- top_k ---------------------------------------------------------------------------------------
@pytest.fixture
def best_candidate_removed(db, as_member, document, qcache_settings) -> None:
    """ADV (en yakın aday) kaldırılmış ama vektörü depoda; ADV_TWIN ikinci aday ve geçerli."""
    qcache_settings(similarity_threshold=1.0)  # ADV_TWIN ADV'ye benzer: ayrı satır olsun
    _ask(as_member, document["id"], ADV)
    _ask(as_member, document["id"], ADV_TWIN)
    qcache_settings(similarity_threshold=0.90)
    assert remove_answer(db, qa_id=_row(db, document["id"], ADV).qa_id, answer_version=1)
    db.commit()
    assert _similarity(ADV, ADV_REPHRASED) > _similarity(ADV_TWIN, ADV_REPHRASED) >= 0.9


def test_top_k_limits_the_candidates_tried(
    db, as_member, document, fake_llm, qcache_settings, best_candidate_removed
) -> None:
    qcache_settings(top_k=1)

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 3  # ikinci aday denenmedi
    assert _row(db, document["id"], ADV_TWIN).ask_count == 1


def test_next_candidate_within_top_k_is_used(
    db, as_member, document, fake_llm, qcache_settings, best_candidate_removed
) -> None:
    qcache_settings(top_k=2)

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 2
    assert _row(db, document["id"], ADV_TWIN).ask_count == 2


# --- Sızan vektör: MySQL satırı doğrular ---------------------------------------------------------
@pytest.mark.parametrize("flag", ["is_removed", "is_stale"])
def test_vector_of_removed_or_stale_row_is_not_used(
    db, as_member, document, fake_llm, flag
) -> None:
    _ask(as_member, document["id"], ADV)
    db.execute(update(DocumentQA).where(DocumentQA.document_id == document["id"]).values({flag: 1}))
    db.commit()

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 2
    assert _row(db, document["id"], ADV).ask_count == 1


def test_vector_of_other_version_is_not_used(
    db, as_member, as_moderator, document, make_pdf, fake_llm, spy
) -> None:
    _ask(as_member, document["id"], ADV)
    old = _row(db, document["id"], ADV)
    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={"file": ("v2.pdf", _pdf(make_pdf), "application/pdf")},
    )
    assert replaced.status_code == 200, replaced.text
    # Satır eskimemiş gibi kalsa da sürümü farklı: depo onu döndürse bile kullanılmaz.
    db.execute(update(DocumentQA).where(DocumentQA.qa_id == old.qa_id).values(is_stale=0))
    db.commit()
    spy.forced = [(old.qa_id, 0.99)]

    response = _ask(as_member, document["id"], ADV_REPHRASED)

    assert response.json()["document_version"] == 2
    assert fake_llm.calls == 2
    assert _row(db, document["id"], ADV).ask_count == 1


def test_vector_of_other_document_is_not_used(
    db, as_member, as_moderator, document, course_id, upload, make_pdf, fake_llm, spy
) -> None:
    other = upload(as_moderator, course_id, _pdf(make_pdf)).json()
    _ask(as_member, other["id"], ADV)
    spy.forced = [(_row(db, other["id"], ADV).qa_id, 0.99)]

    _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 2
    assert _row(db, other["id"], ADV).ask_count == 1


def test_vector_without_row_is_not_used(db, as_member, document, fake_llm, spy) -> None:
    spy.forced = [(999_999_999, 0.99)]

    response = _ask(as_member, document["id"], ADV_REPHRASED)

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1


# --- Hatalar ve NFR-09 ---------------------------------------------------------------------------
def test_qcache_query_failure_falls_back_to_a_miss(
    db, as_member, document, fake_llm, spy, caplog
) -> None:
    _ask(as_member, document["id"], ADV)
    spy.fail.add("query")

    response = _ask(as_member, document["id"], ADV_REPHRASED)

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 2
    assert len(_rows(db, document["id"])) == 2
    assert any("qcache" in r.getMessage() and r.levelno >= logging.WARNING for r in caplog.records)


def test_vector_upsert_failure_still_answers(db, as_member, document, spy, caplog) -> None:
    spy.fail.add("upsert")

    response = _ask(as_member, document["id"], ADV)

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == REPLY
    assert len(_rows(db, document["id"])) == 1
    assert spy.calls.count("upsert") == 1
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_miss_stores_the_question_vector(db, as_member, document, store) -> None:
    _ask(as_member, document["id"], ADV)

    (row,) = _rows(db, document["id"])
    assert _stored_vectors(store, document["course_id"], document["id"], 1) == [row.qa_id]


def test_llm_down_similar_hit_still_answers(db, as_member, document, fake_llm) -> None:
    first = _ask(as_member, document["id"], ADV)
    fake_llm.fail = True

    second = _ask(as_member, document["id"], ADV_REPHRASED)

    assert second.status_code == 200, second.text
    assert second.json() == first.json()
    assert _rows(db, document["id"])[0].ask_count == 2


def test_exact_hit_does_not_touch_question_vectors(as_member, document, spy) -> None:
    _ask(as_member, document["id"], ADV)
    calls = list(spy.calls)

    response = _ask(as_member, document["id"], ADV)

    assert response.status_code == 200, response.text
    assert spy.calls == calls


def test_punctuation_only_question_skips_question_vectors(
    db, as_member, document, spy, fake_llm, caplog
) -> None:
    """Normalize hâli boş soru benzer adıma girmez, vektörü yazılmaz (#147 incelemesi, madde 2)."""
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    _ask(as_member, document["id"], ADV)
    spy.calls.clear()
    fake_llm.reply = "Noktalama cevabı [Slayt #2]."

    response = _ask(as_member, document["id"], PUNCT)

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == "Noktalama cevabı [Slayt #2]."
    assert spy.calls == []
    assert fake_llm.calls == 2
    assert [r.question_text for r in _rows(db, document["id"])] == [ADV]
    assert _similar_hits(caplog) == []


# --- Vektör silme: değiştirme, kaldırma, moderasyon (ADR-0006 §5) -------------------------------
def test_replace_deletes_old_version_vectors(
    db, as_member, as_moderator, document, make_pdf, store
) -> None:
    _ask(as_member, document["id"], ADV)
    assert len(_stored_vectors(store, document["course_id"], document["id"], 1)) == 1

    replaced = as_moderator.put(
        f"{API}/documents/{document['id']}/file",
        data={"share_consent": "true"},
        files={"file": ("v2.pdf", _pdf(make_pdf), "application/pdf")},
    )
    assert replaced.status_code == 200, replaced.text
    assert _stored_vectors(store, document["course_id"], document["id"], 1) == []

    _ask(as_member, document["id"], ADV)
    assert len(_stored_vectors(store, document["course_id"], document["id"], 2)) == 1


def test_remove_document_deletes_its_vectors(
    db, as_member, as_moderator, document, course_id, upload, make_pdf, store
) -> None:
    other = upload(as_moderator, course_id, _pdf(make_pdf)).json()
    _ask(as_member, document["id"], ADV)
    _ask(as_member, other["id"], ADV)

    assert as_moderator.delete(f"{API}/documents/{document['id']}").status_code == 204

    assert _stored_vectors(store, course_id, document["id"], 1) == []
    assert len(_stored_vectors(store, course_id, other["id"], 1)) == 1


@pytest.mark.parametrize("action", ["replace", "remove"])
def test_vector_delete_failure_is_logged_not_raised(
    as_member, as_moderator, document, make_pdf, spy, caplog, action
) -> None:
    _ask(as_member, document["id"], ADV)
    spy.fail.add("delete")

    if action == "replace":
        response = as_moderator.put(
            f"{API}/documents/{document['id']}/file",
            data={"share_consent": "true"},
            files={"file": ("v2.pdf", _pdf(make_pdf), "application/pdf")},
        )
        assert response.status_code == 200, response.text
    else:
        assert as_moderator.delete(f"{API}/documents/{document['id']}").status_code == 204
    assert "delete" in spy.calls
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_delete_answer_vector_removes_only_that_answer(
    db, as_member, document, store, monkeypatch
) -> None:
    from app.modules.slides import service

    monkeypatch.setattr(service, "get_vector_store", lambda: store)
    _ask(as_member, document["id"], ADV)
    _ask(as_member, document["id"], DIS)
    adv, dis = _row(db, document["id"], ADV), _row(db, document["id"], DIS)

    delete_answer_vector(document["course_id"], adv.qa_id)

    assert _stored_vectors(store, document["course_id"], document["id"], 1) == [dis.qa_id]


def test_delete_answer_vector_failure_is_logged(document, store, monkeypatch, caplog) -> None:
    from app.modules.slides import service

    monkeypatch.setattr(service, "get_vector_store", lambda: store)
    spy = SpyQuestionVectors(store.question_vectors())
    spy.fail.add("delete")
    store.question_vectors = lambda: spy

    delete_answer_vector(document["course_id"], 123)  # yükseltmez

    assert spy.calls == ["delete"]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_delete_answer_vector_uses_the_given_store(db, as_member, document, store) -> None:
    _ask(as_member, document["id"], ADV)
    _ask(as_member, document["id"], DIS)
    adv, dis = _row(db, document["id"], ADV), _row(db, document["id"], DIS)

    delete_answer_vector(document["course_id"], adv.qa_id, store=store)

    assert _stored_vectors(store, document["course_id"], document["id"], 1) == [dis.qa_id]


# --- Aylık AI bütçesi doldu (#216, NFR-09, NFR-12, ADR-0013 §3) --------------------------------
def _use_up_budget(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Bu ayın bütçesini gerçek bir sağlayıcının kaydıyla doldurur (`fake` kayıtları sayılmaz)."""
    monkeypatch.setattr(get_settings(), "ai_monthly_token_budget", 100)
    used = LLMResult("", "anthropic", "claude-haiku-5-5", input_tokens=60, output_tokens=40)
    record_usage(db, used, module="moderation", operation="check")
    db.commit()


def _usage_modules(db: Session) -> list[str]:
    db.expire_all()
    return list(db.scalars(select(AIUsageRecord.module).order_by(AIUsageRecord.id)))


def test_stored_answers_are_served_when_the_budget_is_used_up(
    db, as_member, document, fake_llm, monkeypatch
) -> None:
    first = _ask(as_member, document["id"], ADV)
    _use_up_budget(db, monkeypatch)

    exact = _ask(as_member, document["id"], ADV)
    similar = _ask(as_member, document["id"], ADV_REPHRASED)

    assert (exact.status_code, similar.status_code) == (200, 200), similar.text
    assert exact.json() == similar.json() == first.json()
    assert fake_llm.calls == 1


def test_not_covered_question_is_answered_when_the_budget_is_used_up(
    db, as_member, document, fake_llm, monkeypatch
) -> None:
    _use_up_budget(db, monkeypatch)

    response = _ask(as_member, document["id"], NC)

    assert response.status_code == 200, response.text
    assert response.json()["is_not_covered"] is True
    assert fake_llm.calls == 0


def test_new_question_is_503_without_asking_the_ai_when_the_budget_is_used_up(
    db, as_member, document, fake_llm, spy, monkeypatch, caplog
) -> None:
    caplog.set_level(logging.INFO, logger="app.modules.slides")
    _use_up_budget(db, monkeypatch)

    response = _ask(as_member, document["id"], ADV)

    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert fake_llm.calls == 0
    assert _rows(db, document["id"]) == []  # cevap saklanmaz
    assert "upsert" not in spy.calls  # soru vektörü yazılmaz
    assert _usage_modules(db) == ["moderation"]  # yeni kullanım kaydı yok
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == [
        f"Slayt sorusu AI'a gönderilmedi: aylık AI bütçesi doldu document_id={document['id']}"
    ]
    assert "avantaj" not in caplog.text


def test_used_up_budget_does_not_hide_access_errors(
    db, as_outsider, document, fake_llm, monkeypatch
) -> None:
    _use_up_budget(db, monkeypatch)

    response = _ask(as_outsider, document["id"], ADV)

    assert response.status_code == 403, response.text
    assert fake_llm.calls == 0


def test_similar_answer_is_served_when_the_user_limit_is_full(
    db, member, as_member, document, fake_llm, monkeypatch
) -> None:
    """#364: benzer isabet AI çağırmaz; kullanıcının günlük sınırı dolu olsa da döner."""
    first = _ask(as_member, document["id"], ADV)
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", 100)
    used = LLMResult("", "anthropic", "claude-haiku-5-5", input_tokens=60, output_tokens=40)
    record_usage(db, used, module="slides", operation="answer", user_id=member.id)
    db.commit()

    similar = _ask(as_member, document["id"], ADV_REPHRASED)

    assert similar.status_code == 200, similar.text
    assert similar.json() == first.json()
    assert fake_llm.calls == 1


# --- #140: benzer isabette alıntı ----------------------------------------------------------------
def test_similar_hit_returns_quote_from_current_version(as_member, document, fake_llm) -> None:
    _ask(as_member, document["id"], ADV)

    second = _ask(as_member, document["id"], ADV_REPHRASED)

    assert fake_llm.calls == 1
    assert second.json()["citations"] == [{"slide_number": 2, "quote": PAGE_ADVANTAGES}]
