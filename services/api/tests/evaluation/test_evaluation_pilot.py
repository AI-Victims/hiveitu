"""Ön deneme (#305): benzer soruların önbellek eşiğini geçme oranı. AI ve ağ yok (`conftest.py`)."""

import hashlib
import json
from contextlib import nullcontext
from pathlib import Path

import pytest
from fpdf import FPDF

from app.modules.slides.documents import Index
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore
from tests.evaluation import dataset, pilot_similarity

DOC, OTHER = "test.pdf", "other.pdf"
PAGES = [
    "transmission delay equals packet length divided by link rate",
    "propagation delay equals distance divided by propagation speed",
    "caravan toll booth example takes sixty two minutes",
]


def _item(item_id: str, kind: str, question: str, pages: list[int], document: str = DOC) -> dict:
    return {
        "id": item_id,
        "course": "Networks" if document == DOC else "Other",
        "document": document,
        "question": question,
        "kind": kind,
        "expected_answer": "Beklenen" if kind == "in_scope" else "",
        "expected_pages": pages,
        "note": "",
    }


SET = [
    _item("asst-001", "in_scope", "what is transmission delay packet length link rate", [1]),
    _item("asst-002", "in_scope", "how is propagation delay distance speed computed", [2]),
    _item("asst-003", "in_scope", "caravan toll booth example minutes", [3]),
    _item("asst-004", "out_of_scope", "kidem tazminati hesaplama", []),
    _item("asst-005", "paraphrase_of:asst-001", "transmission delay packet length rate", []),
    _item("asst-010", "in_scope", "packet length link rate what is transmission delay", [1], OTHER),
]
# 16 Aralık ölçümünün kayıtlı cevapları: sayfa kontrolü bunlarla yapılır.
ANSWERS = {
    "asst-001": {"pages": [1], "not_covered": False, "error": None, "source": "new"},
    "asst-002": {"pages": [2], "not_covered": False, "error": None, "source": "new"},
    "asst-003": {"pages": [], "not_covered": False, "error": "LLM_UNAVAILABLE", "source": None},
    "asst-004": {"pages": [], "not_covered": True, "error": None, "source": "new"},
    "asst-005": {"pages": [1], "not_covered": False, "error": None, "source": "similar"},
    "asst-010": {"pages": [1], "not_covered": False, "error": None, "source": "new"},
}


def _draft(item_id: str, kind: str, question: str, document: str = DOC) -> dict:
    return {
        "id": item_id,
        "course": "Networks" if document == DOC else "Other",
        "document": document,
        "question": question,
        "kind": kind,
        "note": "",
    }


DRAFT = [
    # asst-001 ile aynı kelimeler, farklı sıra: benzerlik 1,0 (FakeEmbedder kelime torbasıdır).
    _draft(
        "pil-001", "paraphrase_of:asst-001", "packet length link rate what is transmission delay"
    ),
    _draft("pil-002", "paraphrase_of:asst-002", "propagation delay formula please"),
    _draft("pil-003", "confusable_with:asst-001", "what is transmission delay packet length link"),
    _draft("pil-004", "paraphrase_of:asst-001", "kidem tazminati hesaplama nasil"),
]


@pytest.fixture
def files(tmp_path: Path) -> dict[str, Path]:
    set_path, draft_path = tmp_path / "set.jsonl", tmp_path / "draft.jsonl"
    dataset.write_jsonl(set_path, SET)
    dataset.write_jsonl(draft_path, DRAFT)
    answers = {
        "documents": {},
        "results": [
            {"id": item["id"], "kind": item["kind"], "document": item["document"]}
            | {"first": ANSWERS[item["id"]] | {"answer": "GIZLI CEVAP METNI"}}
            for item in SET
        ],
    }
    answers_path = tmp_path / "assistant_answers.json"
    answers_path.write_text(json.dumps(answers), encoding="utf-8")
    return {"set": set_path, "draft": draft_path, "answers": answers_path}


def _pdf(folder: Path, name: str, texts: list[str]) -> bytes:
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in texts:
        pdf.add_page()
        pdf.multi_cell(0, 8, text)
    pdf.output(str(folder / name))
    return (folder / name).read_bytes()


@pytest.fixture
def documents(tmp_path: Path, files: dict[str, Path]) -> Path:
    """PDF'ler ve onların özetleri ölçümün `documents` alanına yazılır."""
    folder = tmp_path / "pdf"
    folder.mkdir()
    found = {DOC: _pdf(folder, DOC, PAGES), OTHER: _pdf(folder, OTHER, PAGES[:1])}
    answers = json.loads(files["answers"].read_text(encoding="utf-8"))
    answers["documents"] = {
        name: {"sha256": hashlib.sha256(data).hexdigest()} for name, data in found.items()
    }
    files["answers"].write_text(json.dumps(answers), encoding="utf-8")
    return folder


def _index() -> Index:
    return Index(embedder=FakeEmbedder(), store=InMemoryStore())


def _rows(result: dict) -> dict[str, dict]:
    return {row["id"]: row for row in result["rows"]}


# ---------------------------------------------------------------------------
# Taslak biçimi
# ---------------------------------------------------------------------------
def test_valid_draft_has_no_errors() -> None:
    assert pilot_similarity.draft_errors(DRAFT, SET) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"kind": "in_scope"}, "kind"),
        ({"kind": "paraphrase_of:asst-004"}, "kapsam içi"),
        ({"kind": "confusable_with:asst-999"}, "kapsam içi"),
        ({"document": OTHER}, "aynı doküman"),
        ({"question": "What is transmission delay, packet length link rate?"}, "normalize"),
        ({"question": "ali@example.com transmission delay nedir"}, "kişisel veri"),
        ({"id": "pil-002"}, "yineleniyor"),
    ],
)
def test_draft_errors_are_reported(change: dict, expected: str) -> None:
    draft = [DRAFT[0] | change, *DRAFT[1:]]
    errors = pilot_similarity.draft_errors(draft, SET)
    assert any(expected in error for error in errors), errors


def test_draft_needs_exactly_its_fields() -> None:
    errors = pilot_similarity.draft_errors([DRAFT[0] | {"expected_pages": []}], SET)
    assert errors and "alanlar" in errors[0]


def test_committed_draft_is_valid() -> None:
    draft = dataset.load_jsonl(pilot_similarity.PILOT_DRAFT)
    assert pilot_similarity.draft_errors(draft, dataset.load_jsonl(dataset.ASSISTANT_SET)) == []


# ---------------------------------------------------------------------------
# Hesap
# ---------------------------------------------------------------------------
def test_wilson_lower_bound() -> None:
    assert pilot_similarity.wilson_lower(12, 40) == pytest.approx(0.1966, abs=1e-3)
    assert pilot_similarity.wilson_lower(0, 40) == 0
    assert pilot_similarity.wilson_lower(0, 0) is None
    assert pilot_similarity.wilson_lower(40, 40) < 1


def test_sizing_uses_the_rate_and_its_lower_bound() -> None:
    plan = pilot_similarity.sizing(target=65, existing=2, reused=12, asked=40)
    assert plan["remaining"] == 51
    assert plan["rate"] == pytest.approx(0.30)
    assert plan["needed_at_rate"] == 170
    assert plan["needed_at_lower_bound"] == 260


def test_sizing_when_the_target_is_already_met_or_unknown() -> None:
    met = pilot_similarity.sizing(target=10, existing=2, reused=12, asked=40)
    assert met["remaining"] == 0 and met["needed_at_rate"] == 0
    none = pilot_similarity.sizing(target=65, existing=2, reused=0, asked=40)
    assert none["needed_at_rate"] is None and none["needed_at_lower_bound"] is None


def test_stored_answers_skip_failed_questions_and_count_existing_reuses(
    files: dict[str, Path],
) -> None:
    stored = pilot_similarity.load_stored(files["answers"])
    assert set(stored.pages) == {"asst-001", "asst-002", "asst-004", "asst-010"}
    assert stored.pages["asst-004"] == ([], True)
    assert stored.existing_reuses == 1


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
def test_similarity_only_against_stored_questions_of_the_same_document(
    files: dict[str, Path],
) -> None:
    stored = pilot_similarity.load_stored(files["answers"])
    result = pilot_similarity.measure(SET, DRAFT, stored, _index(), page_texts=None)
    rows = _rows(result)
    assert rows["pil-001"]["best"] == "asst-001"  # asst-010 başka dokümanda
    assert rows["pil-001"]["similarity"] == pytest.approx(1.0)
    assert rows["pil-001"]["target_similarity"] == pytest.approx(1.0)
    assert rows["pil-001"]["page_check"] is None
    assert rows["pil-001"]["reused"] is True and rows["pil-001"]["best_is_target"] is True
    assert rows["pil-002"]["reused"] is False
    assert rows["pil-004"]["best"] == "asst-004"  # kapsam dışı asıl soru da kayıtlıdır
    assert rows["pil-004"]["best_is_target"] is False
    # asst-003'ün cevabı yoktu, asst-005 benzer sorudur: ikisi de kayıtlı değildir.
    assert {row["best"] for row in result["rows"]} <= {"asst-001", "asst-002", "asst-004"}
    assert result["page_checked"] is False


def test_summary_counts_by_kind_and_threshold(files: dict[str, Path]) -> None:
    stored = pilot_similarity.load_stored(files["answers"])
    result = pilot_similarity.measure(SET, DRAFT, stored, _index(), page_texts=None)
    paraphrases, confusables = result["summary"]["paraphrase"], result["summary"]["confusable"]
    assert paraphrases["asked"] == 3 and confusables["asked"] == 1
    assert paraphrases["reused"] == sum(
        row["reused"] for row in result["rows"] if row["kind"] == "paraphrase"
    )
    assert set(paraphrases["by_threshold"]) == {f"{t:.2f}" for t in pilot_similarity.THRESHOLDS}
    assert list(paraphrases["buckets"]) == list(pilot_similarity.BUCKET_LABELS)
    assert sum(paraphrases["buckets"].values()) == 3
    assert paraphrases["buckets"][">=0.95"] == 1  # pil-001, benzerlik 1,0
    assert result["threshold"] == pytest.approx(0.90)


def test_page_check_uses_the_stored_pages_and_local_retrieval(
    files: dict[str, Path], documents: Path
) -> None:
    stored = pilot_similarity.load_stored(files["answers"])
    page_texts = pilot_similarity.read_pages(SET, documents, files["answers"])
    result = pilot_similarity.measure(SET, DRAFT, stored, _index(), page_texts=page_texts)
    rows = _rows(result)
    assert result["page_checked"] is True
    assert rows["pil-001"]["page_check"] is True  # sayfa 1 bulunur, kayıtlı cevap sayfa 1
    assert rows["pil-001"]["reused"] is True
    # Kapsam dışı aday: yeni soru da hiçbir parçayı eşiğin üstüne çıkarmamalı.
    assert rows["pil-004"]["best"] == "asst-004" and rows["pil-004"]["page_check"] is True


def test_other_pdf_version_is_refused(files: dict[str, Path], documents: Path) -> None:
    (documents / DOC).write_bytes((documents / DOC).read_bytes() + b"\n%degisti")
    with pytest.raises(SystemExit, match=DOC):
        pilot_similarity.read_pages(SET, documents, files["answers"])


# ---------------------------------------------------------------------------
# Komut
# ---------------------------------------------------------------------------
def _main(files: dict[str, Path], out: Path, *extra: str) -> int:
    return pilot_similarity.main(
        ["--set", str(files["set"]), "--draft", str(files["draft"])]
        + ["--answers", str(files["answers"]), "--out", str(out), *extra]
    )


def test_command_writes_the_report_without_answers(
    files: dict[str, Path], documents: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pilot_similarity, "open_index", lambda: nullcontext(_index()))
    out = tmp_path / "out"
    assert _main(files, out, "--documents", str(documents), "--target", "10") == 0
    report = json.loads((out / "pilot_report.json").read_text(encoding="utf-8"))
    markdown = (out / "pilot_report.md").read_text(encoding="utf-8")
    assert report["page_checked"] is True and report["sizing"]["target"] == 10
    assert report["sizing"]["existing"] == 1
    assert "pil-001" in markdown and "0,90" in markdown
    for text in (markdown, json.dumps(report)):
        assert "GIZLI CEVAP METNI" not in text
        assert PAGES[0] not in text  # slayt metni yazılmaz


def test_command_never_overwrites_a_report(
    files: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pilot_similarity, "open_index", lambda: nullcontext(_index()))
    out = tmp_path / "out"
    out.mkdir()
    (out / "pilot_report.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="ön deneme var"):
        _main(files, out)


def test_command_refuses_an_invalid_draft(files: dict[str, Path], tmp_path: Path) -> None:
    dataset.write_jsonl(files["draft"], [DRAFT[0] | {"kind": "in_scope"}])
    with pytest.raises(SystemExit, match="Taslak geçersiz"):
        _main(files, tmp_path / "out")
