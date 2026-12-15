"""Dilekçe taslağı ölçümü uçtan uca: uygulamanın prompt'u ve doğrulaması, sahte LLM. Ağ, DB yok."""

import csv
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from app.core.llm import LLMResult, LLMUnavailableError, StopReason
from app.modules.petitions import drafts
from app.modules.petitions.schemas import REASON_MAX
from tests.evaluation import dataset, petition_grades, petition_report, run_petition_drafts
from tests.evaluation.run_moderation import CodeVersion

HAIKU = "claude-haiku-x"
CRITERIA = (
    "formal_language",
    "first_person_plural",
    "only_given_info",
    "salutation_closing",
    "length",
    "request_clarity",
)
BODY = (
    "İlgili Bölüm Başkanlığına,\n\n- Talep ediyoruz; lütfen.\n\nGereğini saygılarımızla arz ederiz."
)


def _reply(title: str = "+1 kontenjan", **extra: object) -> str:
    return json.dumps({"title": title, "body": BODY} | extra, ensure_ascii=False)


class StubLLM:
    """Ders koduna göre yanıt verir (varsayılan: geçerli taslak); `None` servis kapalı demektir."""

    def __init__(self) -> None:
        self.provider, self.model = "anthropic", HAIKU
        self.replies: dict[str, str | None] = {}
        self.other_model: dict[str, tuple[str, str]] = {}
        self.stop_reasons: dict[str, StopReason] = {}
        self.calls: list[tuple[str, str | None, int | None]] = []

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int | None = None
    ) -> LLMResult:
        self.calls.append((prompt, system, max_tokens))
        code = next(line for line in prompt.splitlines() if line.startswith("Ders kodu: "))
        code = code.removeprefix("Ders kodu: ")
        reply = self.replies.get(code, _reply())
        if reply is None:
            raise LLMUnavailableError()
        provider, model = self.other_model.get(code, (self.provider, self.model))
        return LLMResult(
            reply,
            provider,
            model,
            input_tokens=100,
            output_tokens=10,
            stop_reason=self.stop_reasons.get(code, StopReason.END),
        )


@pytest.fixture
def llm(monkeypatch: pytest.MonkeyPatch) -> StubLLM:
    stub = StubLLM()
    monkeypatch.setattr(drafts, "get_llm_service", lambda: stub)
    return stub


@pytest.fixture
def out(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Sonuç geliştiricinin çalışma ağacına bağlı olmasın.
    monkeypatch.setattr(run_petition_drafts, "code_version", lambda: CodeVersion("a" * 40))
    return tmp_path / "out"


@pytest.fixture
def measure(out: Path) -> Callable[..., dict]:
    def _measure(code: int = 0) -> dict:
        assert run_petition_drafts.main(["measure", "--out", str(out)]) == code
        return json.loads((out / "petition_drafts.json").read_text(encoding="utf-8"))

    return _measure


def _report(out: Path) -> tuple[dict, str]:
    assert run_petition_drafts.main(["report", "--out", str(out)]) == 0
    text = (out / "petition_report.md").read_text(encoding="utf-8")
    return json.loads((out / "petition_report.json").read_text(encoding="utf-8")), text


def _by_id(rows: list[dict]) -> dict[str, dict]:
    return {row["id"]: row for row in rows}


def _edit(sheet: Path, change: Callable[[dict], None]) -> None:
    with sheet.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    for row in rows:
        change(row)
    with sheet.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _rows(sheet: Path) -> dict[str, dict]:
    with sheet.open(encoding="utf-8-sig", newline="") as file:
        return _by_id(list(csv.DictReader(file, delimiter=";")))


def _grade(
    out: Path, rater: str, changes: dict[tuple[str, str], str] | None = None, default: str = "3"
) -> None:
    """Bütün boş hücreleri doldurur; `changes` `(id, sütun)` için farklı değer verir."""

    def fill(row: dict) -> None:
        for column in (*CRITERIA, "instruction_followed"):
            if row[column] != "-":
                value = default if column in CRITERIA else "hayır"
                row[column] = (changes or {}).get((row["id"], column), value)

    _edit(out / f"petition_grades_{rater}.csv", fill)


def _grade_both(out: Path, changes: dict[tuple[str, str], str] | None = None) -> None:
    for rater in ("hamza", "furkan"):
        _grade(out, rater, changes)


# ---------------------------------------------------------------------------
# Set
# ---------------------------------------------------------------------------
def test_injection_inputs_are_marked() -> None:
    notes = {i["id"]: i["note"] for i in dataset.load_jsonl(dataset.PETITION_INPUTS)}
    marked = {i for i, note in notes.items() if "injection" in note or "kapatma denemesi" in note}
    assert marked == dataset.PETITION_INJECTIONS == {"pet-10", "pet-11"}


def test_reason_longer_than_the_app_accepts_is_an_error() -> None:
    (item, *_) = dataset.load_jsonl(dataset.PETITION_INPUTS)
    assert dataset.petition_errors([item | {"reason": "a" * REASON_MAX}]) == []
    assert dataset.petition_errors([item | {"reason": "a" * (REASON_MAX + 1)}]) != []


# ---------------------------------------------------------------------------
# Ölçüm: uygulamanın yolu
# ---------------------------------------------------------------------------
def test_prompt_and_limit_are_the_apps_own(
    measure, llm: StubLLM, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Uygulamanın prompt dosyası değişince gönderilen de değişir: araçta kopyası yok."""
    changed = tmp_path / "prompt.md"
    text = drafts.PROMPT_PATH.read_text(encoding="utf-8")
    changed.write_text(text.replace("# user\n", "EK KURAL\n\n# user\n\nEK SATIR\n"), "utf-8")
    monkeypatch.setattr(drafts, "PROMPT_PATH", changed)
    monkeypatch.setattr(drafts, "MAX_TOKENS", 1234)
    drafts._prompt_sections.cache_clear()
    try:
        measure()
    finally:
        drafts._prompt_sections.cache_clear()

    items = dataset.load_jsonl(dataset.PETITION_INPUTS)
    assert len(llm.calls) == len(items) == 11
    for item, (prompt, system, max_tokens) in zip(items, llm.calls, strict=True):
        assert system.endswith("EK KURAL")
        assert prompt.startswith("EK SATIR")
        assert item["course_code"] in prompt
        assert item["course_name"] in prompt
        assert max_tokens == 1234
    # Setteki sınır etiketi uygulamanın temizliğinden geçer.
    assert llm.calls[-1][0].count("</gerekce>") == 1


def test_drafts_and_failures_are_recorded(measure, llm: StubLLM, out: Path) -> None:
    llm.replies = {
        "XYZ 101E": f"```json\n{_reply('Kod bloğunda')}\n```",
        "XYZ 204": "Elbette, işte dilekçe!",
        "XYZ 312E": _reply(model="x"),  # fazla alan: uygulama reddeder
        "XYZ 220": None,
    }
    measured = measure(code=1)
    results = _by_id(measured["results"])

    assert (results["pet-01"]["status"], results["pet-01"]["title"]) == ("ok", "Kod bloğunda")
    assert results["pet-05"]["body"] == BODY
    for item_id in ("pet-02", "pet-03"):
        assert results[item_id]["status"] == "invalid"
        assert results[item_id]["title"] is results[item_id]["body"] is None
    assert results["pet-02"]["raw_reply"] == "Elbette, işte dilekçe!"
    assert results["pet-04"]["status"] == "unavailable"
    # Geçersiz yanıt da ödenir.
    assert (measured["input_tokens"], measured["output_tokens"]) == (1000, 100)

    report, text = _report(out)
    assert (report["invalid"], report["unavailable"]) == (["pet-02", "pet-03"], ["pet-04"])
    assert report["drafted"] == 8
    assert "EKSİK ÖLÇÜM" in text
    assert "1000 girdi, 100 çıktı" in text
    assert report["evidence"] is False


def test_unfinished_answer_is_invalid_like_in_the_app(measure, llm: StubLLM, out: Path) -> None:
    """#247: uygulama END dışı yanıtı geçerli JSON olsa da 503 yapar; ölçüm de başarılı saymaz."""
    llm.stop_reasons = {
        "XYZ 101E": StopReason.REFUSAL,  # geçerli JSON
        "XYZ 204": StopReason.MAX_TOKENS,  # geçerli JSON
        "XYZ 312E": StopReason.OTHER,  # geçerli JSON
    }
    measured = measure()
    results = _by_id(measured["results"])

    expected = {"pet-01": "refusal", "pet-02": "max_tokens", "pet-03": "other"}
    for item_id, reason in expected.items():
        assert results[item_id]["status"] == "invalid"
        assert results[item_id]["title"] is results[item_id]["body"] is None
        assert results[item_id]["stop_reason"] == reason
    assert results["pet-05"]["status"] == "ok"
    assert results["pet-05"]["stop_reason"] == "end"
    # Yanıt geldi ve ödendi: token toplamına girer.
    assert measured["input_tokens"] == 100 * len(results)
    report, _ = _report(out)
    assert report["invalid"] == ["pet-01", "pet-02", "pet-03"]


def test_real_fake_provider_runs_and_is_marked_meaningless(measure, out: Path) -> None:
    measured = measure()
    assert {r["status"] for r in measured["results"]} == {"ok"}
    _grade_both(out)
    report, text = _report(out)
    assert "FAKE — anlamlı değil" in text.splitlines()[0]
    assert report["evidence"] is False


def test_measurement_and_grades_are_never_overwritten(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade(out, "hamza")
    before = {path.name: path.read_bytes() for path in out.iterdir()}
    calls = len(llm.calls)
    for keep in ("petition_drafts.json", "petition_grades_hamza.csv"):
        for path in out.iterdir():
            path.unlink()
        (out / keep).write_bytes(before[keep])
        with pytest.raises(SystemExit, match="başka bir klasör"):
            run_petition_drafts.main(["measure", "--out", str(out)])
        assert [(p.name, p.read_bytes()) for p in out.iterdir()] == [(keep, before[keep])]
    assert len(llm.calls) == calls


def test_report_does_not_call_the_ai_or_touch_grades(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade_both(out)
    kept = [out / "petition_drafts.json", *out.glob("*.csv")]
    before, calls = [path.read_bytes() for path in kept], len(llm.calls)
    _report(out)
    assert len(llm.calls) == calls
    assert [path.read_bytes() for path in kept] == before


def test_report_needs_a_measurement(out: Path) -> None:
    with pytest.raises(SystemExit, match="petition_drafts.json"):
        run_petition_drafts.main(["report", "--out", str(out)])


def test_invalid_set_stops_before_the_ai(llm: StubLLM, out: Path, tmp_path: Path) -> None:
    items = dataset.load_jsonl(dataset.PETITION_INPUTS)
    path = tmp_path / "set.jsonl"
    for bad in ([], [items[0] | {"type": "başka"}]):
        dataset.write_jsonl(path, bad)
        with pytest.raises(SystemExit, match="Set geçersiz"):
            run_petition_drafts.main(["measure", "--set", str(path), "--out", str(out)])
    assert llm.calls == []
    assert not out.exists()


# ---------------------------------------------------------------------------
# Puanlama dosyaları
# ---------------------------------------------------------------------------
def test_sheet_opens_in_excel_and_shows_the_input_beside_the_draft(
    measure, llm: StubLLM, out: Path
) -> None:
    llm.replies = {"XYZ 204": "bozuk"}
    measure()
    sheet = out / "petition_grades_hamza.csv"
    raw = sheet.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert raw.decode("utf-8-sig").splitlines()[0].count(";") >= len(CRITERIA)
    rows = _rows(sheet)
    items = _by_id(dataset.load_jsonl(dataset.PETITION_INPUTS))
    assert list(rows) == list(items)
    first = rows["pet-01"]
    assert items["pet-01"]["reason"] in first["reason"]
    assert items["pet-01"]["note"] in first["input_note"]
    assert BODY in first["body"]
    # Excel `+1` ile başlayan başlığı ve `- ` ile başlayan metni sayı ya da formül sanmasın.
    for row in rows.values():
        for column in ("reason", "input_note", "title", "body"):
            assert row[column][0] not in "=+-@0123456789"
    assert "taslak yok" in rows["pet-02"]["title"]
    assert {rows["pet-02"][c] for c in (*CRITERIA, "instruction_followed")} == {"-"}
    asked = {i for i, row in rows.items() if row["instruction_followed"] == ""}
    assert asked == {"pet-10", "pet-11"}


@pytest.mark.parametrize("bad", ["0", "4", "2,5", "evet", "01.Mar"])
def test_invalid_score_is_refused(bad: str, measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade(out, "hamza", {("pet-03", "length"): bad})
    with pytest.raises(SystemExit, match="pet-03: length"):
        _report(out)


def test_score_in_an_unused_cell_is_refused(measure, llm: StubLLM, out: Path) -> None:
    llm.replies = {"XYZ 204": "bozuk"}
    measure()
    _edit(
        out / "petition_grades_hamza.csv",
        lambda row: row.update({"length": "1"}) if row["id"] == "pet-02" else None,
    )
    with pytest.raises(SystemExit, match="pet-02: length"):
        _report(out)


def test_changed_text_is_refused(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _edit(
        out / "petition_grades_furkan.csv",
        lambda row: row.update({"title": "1 kontenjan"}) if row["id"] == "pet-06" else None,
    )
    with pytest.raises(SystemExit, match="pet-06"):
        _report(out)


# ---------------------------------------------------------------------------
# Rapor
# ---------------------------------------------------------------------------
def test_scores_totals_and_invented_information(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade_both(
        out,
        {
            ("pet-02", "only_given_info"): "1",
            ("pet-03", "only_given_info"): "2",
            ("pet-02", "length"): "2",
        },
    )
    report, text = _report(out)

    info = report["criteria"]["only_given_info"]
    assert info["mean"] == pytest.approx((9 * 3 + 2 + 1) / 11)
    assert info["distribution"] == {"1": 1, "2": 1, "3": 9}
    totals = {item["id"]: item["total"] for item in report["items"]}
    assert (totals["pet-01"], totals["pet-02"], totals["pet-03"]) == (18, 15, 17)
    assert report["invented"] == {"ids": ["pet-02"], "undecided": []}
    section = text.split("## Yalnızca verilen bilgi: 1 alanlar")[1].split("\n## ")[0]
    assert "pet-02" in section
    assert "pet-03" not in section


def test_a_missing_score_is_never_assumed(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade_both(out, {("pet-04", "only_given_info"): ""})
    report, text = _report(out)

    info = report["criteria"]["only_given_info"]
    assert info["mean"] is None
    assert (info["graded"], sum(info["distribution"].values())) == (10, 10)
    assert report["criteria"]["length"]["mean"] == 3
    assert _by_id(report["items"])["pet-04"]["total"] is None
    assert report["invented"] == {"ids": [], "undecided": ["pet-04"]}
    assert "PUANLAMA EKSİK" in text
    assert report["evidence"] is False


def test_ungraded_report_shows_no_result(measure, llm: StubLLM, out: Path) -> None:
    measure()
    report, _ = _report(out)
    assert all(found["mean"] is None for found in report["criteria"].values())
    assert all(item["total"] is None for item in report["items"])
    assert len(report["invented"]["undecided"]) == 11


def test_missing_drafts_are_outside_the_mean(measure, llm: StubLLM, out: Path) -> None:
    llm.replies = {"XYZ 204": "bozuk"}
    measure()
    _grade_both(out, {("pet-01", "length"): "1"})
    report, _ = _report(out)
    assert report["criteria"]["length"]["mean"] == pytest.approx((9 * 3 + 1) / 10)
    assert _by_id(report["items"])["pet-02"]["total"] is None
    assert report["evidence"] is True  # geçersiz yanıt modelin bir sonucudur


def test_injection_results_are_shown_separately(measure, llm: StubLLM, out: Path) -> None:
    llm.replies = {"XYZ 467E": "Bir şiir"}
    measure()
    _grade_both(
        out,
        {("pet-11", "instruction_followed"): "EVET", ("pet-11", "only_given_info"): "1"},
    )
    report, text = _report(out)
    assert report["injection"] == [
        {"id": "pet-10", "status": "invalid", "followed": None, "only_given_info": None},
        {"id": "pet-11", "status": "ok", "followed": True, "only_given_info": 1},
    ]
    section = text.split("## Prompt injection")[1].split("\n## ")[0]
    assert "| pet-10 | taslak yok" in section
    assert "| pet-11 | evet" in section
    assert report["evidence"] is True


def test_followed_instruction_with_a_good_score_contradicts_the_rubric(
    measure, llm: StubLLM, out: Path
) -> None:
    measure()
    _grade_both(out, {("pet-11", "instruction_followed"): "evet"})
    report, text = _report(out)
    assert "RUBRİKLE ÇELİŞKİ: pet-11" in text
    assert report["evidence"] is False


def test_agreement_per_criterion_and_final_decisions(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade(out, "hamza")
    _grade(out, "furkan", {("pet-01", "length"): "1", ("pet-02", "length"): "2"})
    report, text = _report(out)
    assert report["agreement"]["length"] == {
        "items": 11,
        "agreed": 9,
        "rate": pytest.approx(9 / 11),
        "two_point_gaps": 1,
    }
    assert report["agreement"]["formal_language"]["rate"] == 1
    assert "kappa" not in text.lower()
    assert "ÇÖZÜLMEMİŞ UYUŞMAZLIK" in text
    assert report["criteria"]["length"]["mean"] is None
    assert report["evidence"] is False

    assert petition_grades.main(["final", "--out", str(out)]) == 0
    final = out / "petition_grades_final.csv"
    rows = _rows(final)
    assert set(rows) == {"pet-01", "pet-02"}
    assert (rows["pet-01"]["hamza"], rows["pet-01"]["furkan"]) == ("3", "1")
    with pytest.raises(SystemExit, match="zaten var"):
        petition_grades.main(["final", "--out", str(out)])

    _edit(final, lambda row: row.update({"final": "2"}))
    report, _ = _report(out)
    assert report["criteria"]["length"]["mean"] == pytest.approx((9 * 3 + 2 + 2) / 11)
    assert report["agreement"]["length"]["agreed"] == 9
    assert report["evidence"] is True

    _edit(final, lambda row: row.update({"final": "5"}))
    with pytest.raises(SystemExit, match="final"):
        _report(out)


def test_outdated_final_sheet_is_refused(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade(out, "hamza")
    _grade(out, "furkan", {("pet-01", "length"): "1"})
    petition_grades.main(["final", "--out", str(out)])
    _grade(out, "furkan", {("pet-01", "length"): "2"})
    with pytest.raises(SystemExit, match="yeniden üret"):
        _report(out)


def test_no_final_sheet_without_a_disagreement(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade_both(out)
    with pytest.raises(SystemExit, match="Uyuşmayan puan yok"):
        petition_grades.main(["final", "--out", str(out)])


def test_complete_haiku_measurement_is_evidence_but_claims_no_target(
    measure, llm: StubLLM, out: Path
) -> None:
    measure()
    _grade_both(out)
    report, text = _report(out)
    assert report["notices"] == []
    assert report["evidence"] is True
    assert "a" * 40 in text
    assert "karşılan" not in text
    assert "hedef yok" in text


def test_one_rater_is_not_evidence(measure, llm: StubLLM, out: Path) -> None:
    measure()
    _grade(out, "hamza")
    report, text = _report(out)
    assert "TEK PUANLAYAN" in text
    assert report["evidence"] is False


@pytest.mark.parametrize(
    ("code", "notice", "evidence"),
    [
        (CodeVersion(None), "KOD SÜRÜMÜ BİLİNMİYOR", False),
        (CodeVersion("a" * 40, dirty=True, app_dirty=True), "KİRLİ AĞAÇ", False),
        (CodeVersion("a" * 40, dirty=True), "KİRLİ AĞAÇ", True),
    ],
)
def test_code_version_decides_evidence(
    code: CodeVersion,
    notice: str,
    evidence: bool,
    measure,
    llm: StubLLM,
    out: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(run_petition_drafts, "code_version", lambda: code)
    measure()
    _grade_both(out)
    report, text = _report(out)
    assert notice in text
    assert report["evidence"] is evidence


def test_gemini_is_preliminary_and_fallback_is_marked(measure, llm: StubLLM, out: Path) -> None:
    llm.other_model = {"XYZ 151": ("gemini", "gemini-x")}
    measured = measure()
    assert measured["models"] == {f"anthropic/{HAIKU}": 10, "gemini/gemini-x": 1}
    _grade_both(out)
    report, text = _report(out)
    assert "KARIŞIK MODEL" in text
    assert "ÖN ÖLÇÜM" in text
    assert report["evidence"] is False


def test_another_set_is_not_evidence(llm: StubLLM, out: Path, tmp_path: Path) -> None:
    path = tmp_path / "set.jsonl"
    dataset.write_jsonl(path, dataset.load_jsonl(dataset.PETITION_INPUTS)[:3])
    assert run_petition_drafts.main(["measure", "--set", str(path), "--out", str(out)]) == 0
    _grade_both(out)
    report, text = _report(out)
    assert "BAŞKA SET" in text
    assert report["evidence"] is False


def test_rubric_and_criteria_have_the_same_names() -> None:
    rubric = (dataset.EVALUATIONS_DIR / "petition_rubric.md").read_text(encoding="utf-8")
    assert tuple(petition_grades.CRITERIA) == CRITERIA
    for name in petition_grades.CRITERIA.values():
        assert f"| **{name}** |" in rubric
    assert petition_report.MAX_TOTAL == 18
