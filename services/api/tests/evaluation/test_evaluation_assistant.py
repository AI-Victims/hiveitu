"""Doküman asistanı ölçümü uçtan uca: gerçek `documents.ask`, sahte gömme ve sahte LLM.

PDF test sırasında üretilir. Ağ yok; `db` testleri yalnızca test DB'sine bağlanır (`conftest.py`).
"""

import copy
import csv
import json
import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from fpdf import FPDF
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.llm import LLMResult, LLMUnavailableError
from app.core.logging import APP_LOGGER, configure_logging
from app.modules.slides import qcache, service
from app.modules.slides.documents import Index
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore
from tests.evaluation import assistant_grades, assistant_report, dataset, run_assistant

PAGES = [
    "transmission delay equals packet length divided by link rate",
    "propagation delay equals distance divided by propagation speed",
    "caravan toll booth example takes sixty two minutes",
]
QUESTIONS = [
    ("asst-001", "in_scope", "what is transmission delay packet length link rate", [1]),
    ("asst-002", "in_scope", "what is transmission delay packet length link speed", [1]),
    ("asst-003", "in_scope", "caravan toll booth example minutes", [3]),
    ("asst-004", "out_of_scope", "kidem tazminati hesaplama", []),
    (
        "asst-005",
        "paraphrase_of:asst-001",
        "what is the transmission delay packet length link rate",
        [],
    ),
    ("asst-006", "paraphrase_of:asst-003", "how long toll booth caravan", []),
]
LLM_SECONDS, EMBED_SECONDS = 3.0, 0.5
HAIKU = "claude-haiku-x"


class Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def perf_counter(self) -> float:
        return self.now


class SlowEmbedder(FakeEmbedder):
    def __init__(self, clock: Clock) -> None:
        super().__init__()
        self.clock = clock

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.clock.now += EMBED_SECONDS
        return super().embed(texts)


class StubLLM:
    """İlk parçanın slaytına dayanan bir cevap döner."""

    def __init__(self, clock: Clock, provider: str = "anthropic", model: str = HAIKU) -> None:
        self.clock, self.name, self.model = clock, provider, model
        self.fail_on: str | None = None
        self.calls = 0
        self.max_tokens: list[int] = []

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult:
        self.calls += 1
        self.max_tokens.append(max_tokens)
        self.clock.now += LLM_SECONDS
        if self.fail_on and self.fail_on in prompt.split("<soru>")[1]:
            raise RuntimeError("kapalı")
        page = re.search(r'slayt="(\d+)"', prompt)
        assert page
        return LLMResult(f"Cevap [Slayt #{page[1]}].", self.name, self.model, 100, 10)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(run_assistant, "time", SimpleNamespace(perf_counter=clock.perf_counter))
    return clock


@pytest.fixture
def small_set(tmp_path: Path) -> Path:
    path = tmp_path / "set.jsonl"
    dataset.write_jsonl(
        path,
        [
            {
                "id": item_id,
                "course": "Networks",
                "document": "test.pdf",
                "question": question,
                "kind": kind,
                "expected_answer": "Beklenen" if pages else "",
                "expected_pages": pages,
                "note": "",
            }
            for item_id, kind, question, pages in QUESTIONS
        ],
    )
    return path


@pytest.fixture
def documents_dir(tmp_path: Path) -> Path:
    folder = tmp_path / "pdf"
    folder.mkdir()
    pdf = FPDF()
    pdf.set_font("Helvetica", size=12)
    for text in PAGES:
        pdf.add_page()
        pdf.multi_cell(0, 8, text)
    pdf.output(str(folder / "test.pdf"))
    return folder


@pytest.fixture
def run(
    db: Session,
    clock: Clock,
    small_set: Path,
    documents_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[..., tuple[int, dict]]:
    """`run(llm)`: `measure` komutu; ölçüm DB'si yerine testin geri alınan oturumu."""

    def _run(llm: StubLLM) -> tuple[int, dict]:
        index = Index(embedder=SlowEmbedder(clock), store=InMemoryStore())
        monkeypatch.setattr(run_assistant, "eval_database", lambda: _sessions(db))
        monkeypatch.setattr(run_assistant, "open_index", lambda: nullcontext(index))
        monkeypatch.setattr(run_assistant, "build_llm", lambda _s: run_assistant.MeteredLLM(llm))
        out = tmp_path / "out"
        code = run_assistant.main(
            ["measure", "--set", str(small_set), "--documents", str(documents_dir)]
            + ["--out", str(out)]
        )
        return code, json.loads((out / "assistant_answers.json").read_text(encoding="utf-8"))

    return _run


@contextmanager
def _sessions(db: Session):
    yield lambda: nullcontext(db)


def _by_id(measured: dict) -> dict[str, dict]:
    return {r["id"]: r for r in measured["results"]}


# ---------------------------------------------------------------------------
# Sağlayıcı: ders slaytı Gemini'ye gitmez
# ---------------------------------------------------------------------------
def _settings(provider: str, **values: str) -> Settings:
    return Settings(_env_file=None, llm_primary_provider=provider, **values)


def test_gemini_is_refused_before_anything_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PRIMARY_PROVIDER", "gemini")
    get_settings.cache_clear()

    # Yalnızca "gemini" aranmaz: geçici klasörün yolunda da geçer, test boşa geçerdi.
    with pytest.raises(SystemExit, match="^LLM_PRIMARY_PROVIDER=gemini ile çalışmaz"):
        run_assistant.main(
            ["measure", "--documents", str(tmp_path / "yok"), "--out", str(tmp_path / "out")]
        )
    assert not (tmp_path / "out").exists()


def test_gemini_is_refused_even_with_a_claude_key() -> None:
    with pytest.raises(SystemExit, match="^LLM_PRIMARY_PROVIDER=gemini ile çalışmaz"):
        run_assistant.build_llm(
            _settings("gemini", gemini_api_key="g", gemini_model="x", anthropic_api_key="a")
        )


def test_claude_runs_without_the_gemini_fallback() -> None:
    """Uygulamada Claude hata verirse Gemini denenir; ölçümde yedek yoktur."""
    settings = _settings(
        "anthropic", anthropic_api_key="a", gemini_api_key="g", gemini_model="gemini-x"
    )
    assert run_assistant.build_llm(settings).provider.name == "anthropic"

    class Broken:
        name, model = "anthropic", HAIKU

        def generate(self, *_: object, **__: object) -> LLMResult:
            raise RuntimeError("kapalı")

    llm = run_assistant.build_llm(settings)
    llm.provider = Broken()
    with pytest.raises(LLMUnavailableError):
        llm.complete("soru")


def test_claude_without_a_key_is_refused() -> None:
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        run_assistant.build_llm(_settings("anthropic"))


def test_fake_provider_is_allowed() -> None:
    assert run_assistant.build_llm(_settings("fake")).complete("x").provider == "fake"


# ---------------------------------------------------------------------------
# Veritabanı: yalnızca `_eval_test`
# ---------------------------------------------------------------------------
class _FakeEngine:
    def __init__(self, url: object, log: list[str]) -> None:
        self.url, self.log = url, log

    def connect(self):
        return nullcontext(SimpleNamespace(execute=lambda sql: self.log.append(str(sql))))

    def dispose(self) -> None:
        pass


@pytest.fixture
def sql(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    log: list[str] = []
    monkeypatch.setattr(run_assistant, "create_engine", lambda url, **_: _FakeEngine(url, log))
    monkeypatch.setattr(run_assistant, "_upgrade_schema", lambda: log.append("upgrade"))
    return log


def _use_database(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    monkeypatch.setenv("DATABASE_URL", f"mysql+pymysql://u:gizli@127.0.0.1:1/{name}")
    get_settings.cache_clear()


@pytest.mark.parametrize(
    "name",
    ["hiveitu", "hiveitu_test", "hiveitu_b_test", "hiveitu_eval", "x_eval_test_2", "a`b_eval_test"]
    + ["_eval_test", ""],
)
def test_other_databases_are_never_touched(
    name: str, sql: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _use_database(monkeypatch, name)

    with pytest.raises(SystemExit, match="_eval_test") as error, run_assistant.eval_database():
        pass
    assert sql == []
    assert "gizli" not in str(error.value)


def test_database_is_rebuilt_and_dropped_even_after_an_error(
    sql: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _use_database(monkeypatch, "hiveitu_eval_test")

    with pytest.raises(KeyError), run_assistant.eval_database():
        sql.append("ölçüm")
        raise KeyError
    assert [line.split(" `")[0] for line in sql] == [
        "DROP DATABASE IF EXISTS",
        "CREATE DATABASE",
        "upgrade",
        "ölçüm",
        "DROP DATABASE IF EXISTS",
    ]
    assert all("`hiveitu_eval_test`" in line for line in sql if "DATABASE" in line)


def test_index_folder_is_closed_and_deleted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Klasörde slayt metni vardır; istemci kapanmazsa Windows'ta silinemez."""
    folders: list[Path] = []
    closed: list[bool] = []

    class Store:
        def __init__(self, path: str) -> None:
            folders.append(Path(path))

        def client(self) -> SimpleNamespace:
            return SimpleNamespace(close=lambda: closed.append(folders[0].exists()))

    monkeypatch.setattr(run_assistant, "ChromaStore", Store)
    with pytest.raises(KeyError), run_assistant.open_index():
        raise KeyError
    assert closed == [True]
    assert not folders[0].exists()


# ---------------------------------------------------------------------------
# Ölçüm
# ---------------------------------------------------------------------------
def test_sources_and_times_of_first_and_second_answers(run, clock: Clock) -> None:
    llm = StubLLM(clock)
    code, measured = run(llm)
    results = _by_id(measured)

    assert code == 0
    first = {
        item_id: (r["first"]["source"], r["first"]["seconds"]) for item_id, r in results.items()
    }
    assert first == {
        "asst-001": ("new", LLM_SECONDS + EMBED_SECONDS),
        "asst-002": ("new", LLM_SECONDS + EMBED_SECONDS),
        "asst-003": ("new", LLM_SECONDS + EMBED_SECONDS),
        "asst-004": ("new", EMBED_SECONDS),  # eşik üstü parça yok, LLM çağrılmaz
        "asst-005": ("similar", EMBED_SECONDS),
        "asst-006": ("new", LLM_SECONDS + EMBED_SECONDS),
    }
    second = {i: r["second"] and r["second"]["source"] for i, r in results.items()}
    assert second == dict.fromkeys(["asst-001", "asst-002", "asst-003", "asst-004"], "exact") | {
        "asst-005": None,
        "asst-006": None,
    }
    assert {r["second"]["seconds"] for r in results.values() if r["second"]} == {0.0}
    assert llm.calls == 4
    assert results["asst-003"]["first"]["pages"] == [3]
    assert results["asst-004"]["first"]["not_covered"] is True
    assert (measured["input_tokens"], measured["output_tokens"]) == (400, 40)
    assert measured["models"] == {f"anthropic/{HAIKU}": 4}


def test_measurement_uses_the_apps_answer_limit(run, clock: Clock) -> None:
    """#247: ölçülen cevap uygulamanınkiyle aynı çıkış sınırıyla üretilir (düşünme de sayılır)."""
    llm = StubLLM(clock)

    code, _ = run(llm)

    assert code == 0
    assert llm.max_tokens
    assert set(llm.max_tokens) == {service.MAX_ANSWER_TOKENS}


def test_candidates_are_recorded_below_the_threshold_too(run, clock: Clock) -> None:
    _, measured = run(StubLLM(clock))
    results = _by_id(measured)

    hit, miss = results["asst-005"]["candidate"], results["asst-006"]["candidate"]
    assert (hit["id"], hit["page_check"]) == ("asst-001", True)
    assert hit["similarity"] >= 0.90
    assert (miss["id"], miss["page_check"]) == ("asst-003", True)
    assert 0.5 < miss["similarity"] < 0.90
    assert results["asst-001"]["candidate"] is None  # önbellek boştu
    # İki asıl soru birbirine çok benziyor ama aynı şeyi sormuyor: o çift de puanlanır.
    assert [p["id"] for p in measured["pairs"]] == [
        "asst-002~asst-001",
        "asst-005~asst-001",
        "asst-006~asst-003",
    ]
    assert [p["paraphrase"] for p in measured["pairs"]] == [False, True, True]


def test_answer_generated_again_is_not_counted_as_cached(
    run, clock: Clock, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Önbellek bozulursa `qa_id` yine aynıdır (satır aynı); kaynak buna rağmen `new` olmalı."""
    monkeypatch.setattr(qcache, "reuse_exact", lambda *_a, **_k: None)
    monkeypatch.setattr(qcache, "reuse_similar", lambda *_a, **_k: None)

    _, measured = run(StubLLM(clock))
    report = json.loads((tmp_path / "out/assistant_report.json").read_text(encoding="utf-8"))

    assert {r["second"]["source"] for r in measured["results"] if r["second"]} == {"new"}
    assert report["nfr04"]["cached"]["count"] == 0
    assert report["nfr04"]["cached"]["share"] is None
    assert any("ÖNBELLEK" in notice for notice in report["notices"])
    assert report["evidence"] is False


def test_unavailable_service_marks_the_measurement_incomplete(
    run, clock: Clock, tmp_path: Path
) -> None:
    llm = StubLLM(clock)
    llm.fail_on = "caravan"

    code, measured = run(llm)
    report = (tmp_path / "out/assistant_report.md").read_text(encoding="utf-8")

    failed = _by_id(measured)["asst-003"]
    assert code == 1
    assert failed["first"]["error"] == "LLM_UNAVAILABLE"
    assert failed["second"] is None
    assert "EKSİK ÖLÇÜM" in report


def test_fake_run_is_marked_meaningless(run, clock: Clock, tmp_path: Path) -> None:
    run(StubLLM(clock, "fake", "fake-1"))
    report = (tmp_path / "out/assistant_report.md").read_text(encoding="utf-8")
    assert "FAKE — anlamlı değil" in report.splitlines()[0]


def test_measurement_is_never_overwritten(run, clock: Clock) -> None:
    llm = StubLLM(clock)
    run(llm)
    calls = llm.calls
    with pytest.raises(SystemExit, match="başka bir klasör"):
        run(llm)
    assert llm.calls == calls


@pytest.mark.parametrize("change", ["missing", "short"])
def test_wrong_pdf_stops_before_the_database(
    change: str, small_set: Path, documents_dir: Path, tmp_path: Path, sql: list[str]
) -> None:
    if change == "missing":
        (documents_dir / "test.pdf").unlink()
    else:
        items = dataset.load_jsonl(small_set)
        items[0]["expected_pages"] = [4]
        dataset.write_jsonl(small_set, items)

    with pytest.raises(SystemExit, match="test.pdf"):
        run_assistant.main(
            ["measure", "--set", str(small_set), "--documents", str(documents_dir)]
            + ["--out", str(tmp_path / "out")]
        )
    assert sql == []


# ---------------------------------------------------------------------------
# Uygulamanın logları (#261): hatanın nedeni ölçüm sırasında görünsün
# ---------------------------------------------------------------------------
@pytest.fixture
def app_logger() -> Iterator[logging.Logger]:
    """`app` logger'ı yapılandırılmamış başlar (CLI gibi); sonunda eski haline döner."""
    logger = logging.getLogger(APP_LOGGER)
    handlers, level = logger.handlers[:], logger.level
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)
    try:
        yield logger
    finally:
        logger.handlers[:] = handlers
        logger.setLevel(level)


def _break_first_search(monkeypatch: pytest.MonkeyPatch) -> None:
    query, calls = InMemoryStore.query, []

    def broken(*args: object, **kwargs: object):
        calls.append(None)
        if len(calls) == 1:
            raise RuntimeError("depo kapalı")
        return query(*args, **kwargs)

    monkeypatch.setattr(InMemoryStore, "query", broken)


def _assert_no_question_or_answer(output: str) -> None:
    for _, _, question, _ in QUESTIONS:
        assert question not in output
    assert "Cevap [" not in output


@pytest.mark.parametrize("app_configured", [False, True], ids=["komut", "create_app"])
def test_search_error_is_shown_once_with_its_traceback(
    app_configured: bool,
    run,
    clock: Clock,
    app_logger: logging.Logger,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if app_configured:
        configure_logging()  # `create_app`'in eklediği stdout handler'ı
    _break_first_search(monkeypatch)

    code, measured = run(StubLLM(clock))
    out, err = capsys.readouterr()

    assert err.count("Slayt araması yapılamadı") == 1
    assert "Slayt araması yapılamadı" not in out
    assert "Traceback (most recent call last)" in err
    assert "RuntimeError: depo kapalı" in err
    _assert_no_question_or_answer(out + err)
    # Ölçüm durmadı; soru eskisi gibi kaydedildi.
    results = _by_id(measured)
    assert code == 1
    assert results["asst-001"]["first"]["error"] == "SLIDES_INDEX_UNAVAILABLE"
    assert len(results) == len(QUESTIONS)
    assert results["asst-002"]["first"]["error"] is None


@pytest.mark.parametrize("app_configured", [False, True], ids=["komut", "create_app"])
def test_info_lines_stay_hidden_and_cache_hits_are_still_counted(
    app_configured: bool,
    run,
    clock: Clock,
    app_logger: logging.Logger,
    capsys: pytest.CaptureFixture[str],
) -> None:
    if app_configured:
        configure_logging()

    _, measured = run(StubLLM(clock))
    out, err = capsys.readouterr()

    for line in ("qcache hit", "LLM çağrısı", "AI kullanımı", "input_tokens="):
        assert line not in out + err
    _assert_no_question_or_answer(out + err)
    results = _by_id(measured)
    assert results["asst-001"]["second"]["source"] == "exact"
    assert results["asst-005"]["first"]["source"] == "similar"


@pytest.mark.parametrize("app_configured", [False, True], ids=["komut", "create_app"])
def test_loggers_are_restored_after_the_measurement(
    app_configured: bool, run, clock: Clock, app_logger: logging.Logger
) -> None:
    if app_configured:
        configure_logging()
    loggers = (app_logger, logging.getLogger("app.modules.slides.documents"))
    before = [(logger.handlers[:], logger.level) for logger in loggers]

    run(StubLLM(clock))

    assert [(logger.handlers, logger.level) for logger in loggers] == before


# ---------------------------------------------------------------------------
# Puanlama ve rapor: elle kurulmuş ölçüm, DB yok
# ---------------------------------------------------------------------------
def _answer(source: str = "new", seconds: float = 2.0, **changes: object) -> dict:
    return {
        "source": source,
        "seconds": seconds,
        "answer": "Cevap [Slayt #1].",
        "pages": [1],
        "not_covered": False,
        "llm_calls": 1 if source == "new" else 0,
        "error": None,
    } | changes


def _result(item_id: str, kind: str, **changes: object) -> dict:
    inside = kind == "in_scope"
    return {
        "id": item_id,
        "kind": kind,
        "document": "test.pdf",
        "question": f"Soru {item_id}",
        "expected_answer": "Beklenen" if inside else "",
        "expected_pages": [1] if inside else [],
        "lost_spaces": False,
        "first": _answer(),
        "second": None if kind.startswith("paraphrase") else _answer("exact", 0.1),
        "candidate": None,
    } | changes


@pytest.fixture
def measured() -> dict:
    similar = {"id": "asst-001", "similarity": 0.95, "page_check": True}
    return {
        "code": {"commit": "a" * 40, "dirty": False, "app_dirty": False},
        "models": {f"anthropic/{HAIKU}": 4},
        "embedding": {"model": "m", "real": True},
        "settings": {"qcache_similarity_threshold": 0.90},
        "set_sha256": assistant_report.set_fingerprint(dataset.load_jsonl(dataset.ASSISTANT_SET)),
        "documents": {"test.pdf": {"sha256": "b" * 64, "pages": 3, "chunks": 3}},
        "input_tokens": 400,
        "output_tokens": 40,
        "inconsistent": [],
        "results": [
            _result("asst-001", "in_scope"),
            _result("asst-002", "in_scope", lost_spaces=True),
            _result("asst-003", "out_of_scope"),
            _result(
                "asst-004", "paraphrase_of:asst-001", first=_answer("similar"), candidate=similar
            ),
        ],
        "pairs": [
            {
                "id": "asst-004~asst-001",
                "question": "Soru asst-004",
                "stored_question": "Soru asst-001",
                "answer": "Cevap [Slayt #1].",
                "pages": [1],
                "similarity": 0.95,
                "paraphrase": True,
            }
        ],
    }


ALL_YES = {
    ("asst-001", "answer_correct"): "evet",
    ("asst-001", "pages_correct"): "evet",
    ("asst-002", "answer_correct"): "evet",
    ("asst-002", "pages_correct"): "evet",
    ("asst-003", "not_covered"): "evet",
    ("asst-004~asst-001", "reuse_ok"): "evet",
}


def _fill(path: Path, grades: dict[tuple[str, str], str]) -> None:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    for (row_id, column), value in grades.items():
        next(row for row in rows if row["id"] == row_id)[column] = value
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _graded(measured: dict, out: Path, hamza: dict | None = None, furkan: dict | None = None):
    out.mkdir()
    assistant_grades.write_sheets(measured, out)
    for rater, changes in (("hamza", hamza), ("furkan", furkan)):
        if changes is not None:
            _fill(out / f"assistant_grades_{rater}.csv", ALL_YES | changes)
    return assistant_grades.load_grades(measured, out)


def _report(measured: dict, out: Path, hamza: dict | None = None, furkan: dict | None = None):
    grades = _graded(measured, out, hamza, furkan)
    return assistant_report.build_report(measured, grades)


def test_complete_claude_measurement_with_two_raters_is_evidence(
    measured: dict, tmp_path: Path
) -> None:
    report = _report(measured, tmp_path / "out", {}, {})

    assert report["evidence"] is True
    assert report["nfr05"] == {
        "graded": 3,
        "total": 3,
        "correct_rate": 1.0,
        "not_covered_rate": 1.0,
    }
    assert report["nfr13"]["at_app_threshold"]["wrong_rate"] == 0.0
    assert report["nfr13"]["upper_bound"] == pytest.approx(0.95)  # tek çift: 1 - 0.05
    text = assistant_report.render_markdown(report)
    assert "örneklem" in text.lower()
    assert "a" * 40 in text


@pytest.mark.parametrize(
    "change",
    [
        {"code": {"commit": None, "dirty": False, "app_dirty": False}},
        {"code": {"commit": "a" * 40, "dirty": True, "app_dirty": True}},
        {"models": {"fake/fake-1": 4}},
        {"models": {"anthropic/claude-sonnet-x": 4}},
        {"models": {}},
        {"embedding": {"model": "m", "real": False}},
        {"set_sha256": "0" * 64},
        {"inconsistent": ["asst-001"]},
    ],
)
def test_measurements_that_are_not_evidence(change: dict, measured: dict, tmp_path: Path) -> None:
    report = _report(measured | change, tmp_path / "out", {}, {})
    assert report["evidence"] is False
    assert report["notices"]


def test_dirty_files_outside_the_app_are_only_a_note(measured: dict, tmp_path: Path) -> None:
    measured["code"] = {"commit": "a" * 40, "dirty": True, "app_dirty": False}
    report = _report(measured, tmp_path / "out", {}, {})
    assert report["evidence"] is True
    assert any("KİRLİ AĞAÇ" in notice for notice in report["notices"])


def test_one_rater_is_not_evidence(measured: dict, tmp_path: Path) -> None:
    report = _report(measured, tmp_path / "out", {}, None)
    assert report["nfr05"]["correct_rate"] == 1.0
    assert report["evidence"] is False
    assert any("TEK PUANLAYAN" in notice for notice in report["notices"])


def test_missing_grades_are_never_assumed(measured: dict, tmp_path: Path) -> None:
    report = _report(measured, tmp_path / "out", None, None)
    assert report["nfr05"] == {
        "graded": 0,
        "total": 3,
        "correct_rate": None,
        "not_covered_rate": None,
    }
    assert report["nfr13"]["at_app_threshold"] is None
    assert report["evidence"] is False


@pytest.mark.parametrize("column", ["answer_correct", "pages_correct"])
def test_a_right_answer_needs_the_right_page_too(
    column: str, measured: dict, tmp_path: Path
) -> None:
    wrong = {("asst-001", column): "hayır"}
    report = _report(measured, tmp_path / "out", wrong, wrong)
    assert report["nfr05"]["correct_rate"] == 0.5
    assert report["nfr05"]["not_covered_rate"] == 1.0


def test_out_of_scope_answers_are_counted_apart(measured: dict, tmp_path: Path) -> None:
    wrong = {("asst-003", "not_covered"): "hayır"}
    report = _report(measured, tmp_path / "out", wrong, wrong)
    assert report["nfr05"]["correct_rate"] == 1.0
    assert report["nfr05"]["not_covered_rate"] == 0.0


def test_failed_question_counts_as_wrong(measured: dict, tmp_path: Path) -> None:
    measured["results"][0] |= {
        "first": _answer(answer=None, pages=[], error="LLM_UNAVAILABLE", source=None),
        "second": None,
    }
    grades = {key: "" for key in ALL_YES if key[0] == "asst-001"}
    out = tmp_path / "out"
    out.mkdir()
    assistant_grades.write_sheets(measured, out)
    for rater in ("hamza", "furkan"):
        _fill(
            out / f"assistant_grades_{rater}.csv",
            {key: value for key, value in ALL_YES.items() if key not in grades},
        )
    report = assistant_report.build_report(measured, assistant_grades.load_grades(measured, out))
    assert report["nfr05"]["correct_rate"] == 0.5
    assert report["evidence"] is False


def test_pages_with_lost_spaces_are_shown_apart(measured: dict, tmp_path: Path) -> None:
    wrong = {("asst-002", "answer_correct"): "hayır"}
    report = _report(measured, tmp_path / "out", wrong, wrong)
    assert report["lost_spaces"] == {
        "items": [{"id": "asst-002", "pages": [1], "correct": False}],
        "correct_rate": 0.0,
        "other_correct_rate": 1.0,
    }


def test_latency_shares(measured: dict, tmp_path: Path) -> None:
    measured["results"][0]["first"]["seconds"] = 10.0  # sınır dahil
    measured["results"][1]["first"]["seconds"] = 10.1
    measured["results"][0]["second"]["seconds"] = 1.1
    # Benzer sorudan dönen kayıtlı cevap "yeni cevap" süresine karışmaz.
    measured["results"][2]["first"] = _answer("similar", 0.2)

    found = _report(measured, tmp_path / "out", {}, {})["nfr04"]

    assert (found["new"]["count"], found["new"]["share"]) == (2, 0.5)
    assert (found["cached"]["count"], found["cached"]["share"]) == (3, pytest.approx(2 / 3))
    assert found["new"]["met"] is found["cached"]["met"] is False


def test_wrong_reuse_and_threshold(measured: dict, tmp_path: Path) -> None:
    other = copy.deepcopy(measured["pairs"][0])
    measured["pairs"].append(
        other | {"id": "asst-002~asst-001", "similarity": 0.91, "paraphrase": False}
    )
    wrong = {("asst-002~asst-001", "reuse_ok"): "hayır"}

    found = _report(measured, tmp_path / "out", wrong, wrong)["nfr13"]

    assert (found["at_app_threshold"]["reused"], found["at_app_threshold"]["wrong"]) == (2, 1)
    assert found["best"]["reused"] == 1
    assert found["best"]["threshold"] > 0.91


def test_best_threshold_is_never_below_the_recorded_range(measured: dict, tmp_path: Path) -> None:
    """Asıl soru çiftleri 0.70 altında kaydedilmez; oradaki yanlışlar görülmediği için önerilmez."""
    measured["pairs"][0]["similarity"] = 0.55
    found = _report(measured, tmp_path / "out", {}, {})["nfr13"]
    assert found["best"] is None


def test_no_pair_is_not_reported_as_a_failed_threshold(measured: dict, tmp_path: Path) -> None:
    measured["pairs"] = []
    report = _report(measured, tmp_path / "out", None, None)
    text = assistant_report.render_markdown(report)
    assert "Puanlanacak çift yok" in text
    assert "eşik bulunamadı" not in text


# ---------------------------------------------------------------------------
# İki puanlayan
# ---------------------------------------------------------------------------
def test_sheet_shows_what_to_grade_and_hides_the_rest(measured: dict, tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.mkdir()
    assistant_grades.write_sheets(measured, out)
    with (out / "assistant_grades_furkan.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = {row["id"]: row for row in csv.DictReader(file, delimiter=";")}

    assert list(rows) == ["asst-001", "asst-002", "asst-003", "asst-004~asst-001"]
    assert {c for c in rows["asst-001"] if rows["asst-001"][c] == ""} >= {
        "answer_correct",
        "pages_correct",
    }
    assert rows["asst-001"]["not_covered"] == "-"  # bu satırda puanlanmaz
    assert rows["asst-003"]["answer_correct"] == "-"
    assert rows["asst-004~asst-001"]["stored_question"] == "Soru asst-001"


def test_disagreement_needs_a_decision(measured: dict, tmp_path: Path) -> None:
    out = tmp_path / "out"
    grades = _graded(measured, out, {}, {("asst-001", "pages_correct"): "HAYIR"})
    report = assistant_report.build_report(measured, grades)

    assert grades.unresolved == [("asst-001", "pages_correct")]
    assert report["nfr05"]["correct_rate"] is None
    assert report["evidence"] is False
    assert report["agreement"]["rate"] == pytest.approx(5 / 6)
    assert report["agreement"]["kappa"] == 0.0

    (out / "assistant_answers.json").write_text(json.dumps(measured), encoding="utf-8")
    assert assistant_grades.main(["final", "--out", str(out)]) == 0
    final = out / "assistant_grades_final.csv"
    text = final.read_text(encoding="utf-8-sig").replace(";evet;hayır;;", ";evet;hayır;hayır;")
    final.write_text(text, encoding="utf-8-sig")

    decided = assistant_report.build_report(measured, assistant_grades.load_grades(measured, out))
    assert decided["nfr05"]["correct_rate"] == 0.5
    assert decided["evidence"] is True


@pytest.mark.parametrize(
    "bad",
    [
        {("asst-001", "answer_correct"): "belki"},
        {("asst-001", "not_covered"): "evet"},  # kapsam içi soruda bu sütun yok
        {("asst-001", "answer"): "başka cevap"},
        {("asst-001", "id"): "asst-777"},
    ],
)
def test_bad_sheet_is_refused(bad: dict, measured: dict, tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="assistant_grades_hamza"):
        _graded(measured, tmp_path / "out", bad, None)


def test_grades_are_read_without_asking_again(
    run, clock: Clock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    llm = StubLLM(clock)
    _, data = run(llm)
    calls, out = llm.calls, tmp_path / "out"
    for rater in ("hamza", "furkan"):
        sheet = out / f"assistant_grades_{rater}.csv"
        with sheet.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file, delimiter=";"))
        columns = assistant_grades.GRADE_COLUMNS
        _fill(sheet, {(r["id"], c): "evet" for r in rows for c in columns if r[c] == ""})

    assert run_assistant.main(["report", "--out", str(out)]) == 0

    report = json.loads((out / "assistant_report.json").read_text(encoding="utf-8"))
    assert report["nfr05"]["correct_rate"] == 1.0
    assert report["code"] == data["code"]
    assert llm.calls == calls
