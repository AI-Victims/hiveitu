"""Komut satırı araçları uçtan uca, `fake` ya da sahte yanıtlarla. Ağ yok (`conftest.py`)."""

import json
import logging
import subprocess
from pathlib import Path

import pytest

from app.core.llm import LLMResult, LLMUnavailableError
from app.modules.moderation import checks
from tests.evaluation import dataset, labels, run_assistant, run_moderation
from tests.evaluation.metrics import disagreements

ITEMS = [
    ("mod-001", "Bu metin kötü", "inappropriate", "spam"),
    ("mod-002", "Bu metin de kötü", "inappropriate", "harassment"),
    ("mod-003", "Bu metin iyi", "appropriate", "none"),
    ("mod-004", "Bu metin bozuk", "appropriate", "none"),
]


@pytest.fixture
def small_set(tmp_path: Path) -> Path:
    path = tmp_path / "set.jsonl"
    dataset.write_jsonl(
        path,
        [
            {
                "id": item_id,
                "item_type": "comment",
                "text": text,
                "intended_label": label,
                "category": category,
                "label_hamza": label,
                "label_furkan": label,
                "label_final": "",
                "note": "",
            }
            for item_id, text, label, category in ITEMS
        ],
    )
    return path


def _update(path: Path, number: int, **changes: str) -> None:
    items = dataset.load_jsonl(path)
    items[number] |= changes
    dataset.write_jsonl(path, items)


def _git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@t.example", "-c", "commit.gpgsign=false"]
    command = ["git", "-C", str(repo), *identity, *args]
    result = subprocess.run(command, check=True, capture_output=True, text=True)  # noqa: S603
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Temiz, küçük bir git deposu: sonuç geliştiricinin çalışma ağacına bağlı olmasın."""
    root = tmp_path / "repo"
    for name in ("services/api/app/main.py", "docs/a.md"):
        (root / name).parent.mkdir(parents=True)
        (root / name).write_text("ilk\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "ilk")
    monkeypatch.setattr(run_moderation, "REPO_DIR", root)
    return root


class _StubLLM:
    """Metne göre yanıt verir; prompt'u da saklar."""

    def __init__(self, replies: dict[str, str | None], provider: str, model: str) -> None:
        self.replies, self.provider, self.model = replies, provider, model
        self.prompts: list[tuple[str, str | None]] = []

    def complete(self, prompt: str, *, system: str | None = None, **_: object) -> LLMResult:
        self.prompts.append((prompt, system))
        reply = next(value for key, value in self.replies.items() if f"\n{key}\n" in prompt)
        if reply is None:
            raise LLMUnavailableError()
        return LLMResult(reply, self.provider, self.model, input_tokens=100, output_tokens=10)


def _reply(score: float, category: str) -> str:
    return json.dumps({"score": score, "category": category, "reason": "Gerekçe."})


def _use(
    monkeypatch: pytest.MonkeyPatch,
    last: str | None,
    provider: str = "anthropic",
    model: str = "claude-haiku-x",
) -> _StubLLM:
    stub = _StubLLM(
        {
            "Bu metin kötü": _reply(0.9, "spam"),
            "Bu metin de kötü": _reply(0.4, "harassment"),
            "Bu metin iyi": _reply(0.1, "none"),
            "Bu metin bozuk": last,
        },
        provider,
        model,
    )
    monkeypatch.setattr(checks, "get_llm_service", lambda: stub)
    return stub


def _run(small_set: Path, out: Path) -> tuple[int, dict, str]:
    code = run_moderation.main(["--set", str(small_set), "--out", str(out)])
    data = json.loads((out / "moderation_report.json").read_text(encoding="utf-8"))
    return code, data, (out / "moderation_report.md").read_text(encoding="utf-8")


def test_fake_run_over_the_real_set_is_marked_meaningless(tmp_path: Path) -> None:
    # Çözülmemiş uyuşmazlık aracı durdurur; etiketler tamamlanırken bu test kırılmasın.
    items = dataset.load_jsonl(dataset.MODERATION_SET)
    for item in disagreements(items):
        item["label_final"] = item["label_final"] or item["label_hamza"]
    resolved = tmp_path / "resolved.jsonl"
    dataset.write_jsonl(resolved, items)

    code, data, report = _run(resolved, tmp_path / "out")

    assert code == 0
    assert "FAKE — anlamlı değil" in report.splitlines()[0]
    assert data["evidence"] is False
    assert len(data["items"]) == len(dataset.load_jsonl(dataset.MODERATION_SET))
    assert data["invalid_count"] == len(data["items"])  # fake JSON dönmez


def test_report_uses_the_real_prompt_and_counts(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    stub = _use(monkeypatch, last="JSON değil")

    code, data, report = _run(small_set, tmp_path / "out")

    assert code == 0
    system, user = checks.build_prompt("Bu metin kötü")
    assert stub.prompts[0] == (user, system)
    at = data["at_app_threshold"]
    assert (at["threshold"], at["tp"], at["fn"], at["fp"], at["tn"]) == (0.5, 1, 1, 0, 2)
    assert (at["tpr"], at["fpr"]) == (0.5, 0)
    assert (data["invalid_count"], data["unavailable_count"]) == (1, 0)
    assert data["invalid_rate"] == 0.25
    assert (data["input_tokens"], data["output_tokens"]) == (400, 40)
    assert [r["threshold"] for r in data["sweep"]][0] == 0.3
    assert data["sweep"][0]["tp"] == 2
    assert data["evidence"] is True
    assert data["notices"] == []
    assert "mod-002" in report  # kaçırılan öğe listelenir


def test_outage_makes_the_run_incomplete(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, last=None)

    code, data, report = _run(small_set, tmp_path / "out")

    assert code == 1
    assert data["unavailable_count"] == 1
    assert data["evidence"] is False
    assert "EKSİK ÖLÇÜM" in report


def test_gemini_run_is_a_preliminary_measurement(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _use(monkeypatch, last=_reply(0, "none"), provider="gemini", model="gemini-x")

    _, data, report = _run(small_set, tmp_path / "out")

    assert "ÖN ÖLÇÜM" in report
    assert data["evidence"] is False
    assert data["models"] == {"gemini/gemini-x": 4}


def test_missing_golden_label_falls_back_with_a_warning(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _update(small_set, 0, label_hamza="", label_furkan="")
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, report = _run(small_set, tmp_path / "out")

    assert "ÖN ETİKET" in report
    assert data["evidence"] is False
    assert data["at_app_threshold"]["tp"] == 1


@pytest.mark.parametrize(("final", "missed"), [("inappropriate", 2), ("appropriate", 1)])
def test_final_label_decides_a_disagreement(
    small_set: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repo: Path,
    final: str,
    missed: int,
) -> None:
    _update(
        small_set, 2, label_hamza="inappropriate", label_furkan="appropriate", label_final=final
    )
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, _ = _run(small_set, tmp_path / "out")

    assert data["at_app_threshold"]["fn"] == missed
    assert data["disagreements"] == ["mod-003"]
    assert data["evidence"] is True


def test_open_disagreement_stops_before_any_call(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _update(small_set, 1, label_furkan="appropriate")
    _update(small_set, 2, label_furkan="inappropriate", label_final="appropriate")
    _update(small_set, 3, label_furkan="inappropriate")
    stub = _use(monkeypatch, last=_reply(0, "none"))

    with pytest.raises(SystemExit) as stopped:
        run_moderation.main(["--set", str(small_set), "--out", str(tmp_path / "out")])

    assert "mod-002, mod-004" in str(stopped.value)
    assert "mod-003" not in str(stopped.value)
    assert stub.prompts == []
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("empty", ["label_furkan", "label_hamza"])
@pytest.mark.parametrize("numbers", [range(4), [3]])  # hiç etiket yok; tek öğe eksik
def test_single_rater_is_measured_but_is_not_evidence(
    small_set: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repo: Path,
    empty: str,
    numbers: list[int],
) -> None:
    for number in numbers:
        _update(small_set, number, **{empty: ""})
    stub = _use(monkeypatch, last=_reply(0, "none"))

    code, data, report = _run(small_set, tmp_path / "out")

    assert (code, len(stub.prompts)) == (0, 4)
    assert data["evidence"] is False
    assert len(data["notices"]) == 1
    assert data["notices"][0].startswith("TEK ETİKETÇİ")
    assert empty in data["notices"][0]
    assert data["notices"][0] in report


def test_report_shows_label_reliability(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Hamza: u, u, +, +. Furkan: u, +, +, boş. Po = 2/3; Pe = (2·1 + 1·2)/9; κ = 2/5."""
    _update(small_set, 1, label_furkan="appropriate", label_final="inappropriate")
    _update(small_set, 3, label_furkan="")
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, report = _run(small_set, tmp_path / "out")

    reliability = data["label_reliability"]
    assert (reliability["raters"], reliability["both_labeled"]) == (2, 3)
    assert reliability["agreement_rate"] == pytest.approx(2 / 3)
    assert reliability["kappa"] == pytest.approx(0.4)
    assert (reliability["disagreements"], reliability["resolved"]) == (1, 1)
    assert reliability["ai_agreement"]["hamza"] == {"labeled": 4, "rate": 1}
    assert reliability["ai_agreement"]["furkan"]["labeled"] == 3
    assert reliability["ai_agreement"]["furkan"]["rate"] == pytest.approx(2 / 3)
    section = report.split("## Etiket güvenilirliği")[1].split("\n## ")[0]
    for text in ("%66.7", "0.40", "1 öğe", "%100.0", "tam kör değil"):
        assert text in section


def test_report_tells_undefined_kappa_from_missing_second_rater(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number in range(4):
        _update(small_set, number, label_hamza="appropriate", label_furkan="appropriate")
    _use(monkeypatch, last=_reply(0, "none"))
    _, data, report = _run(small_set, tmp_path / "same")
    assert data["label_reliability"]["kappa"] is None
    assert "tanımsız" in report

    for number in range(4):
        _update(small_set, number, label_furkan="")
    _, data, report = _run(small_set, tmp_path / "single")
    assert data["label_reliability"]["raters"] == 1
    assert data["label_reliability"]["agreement_rate"] is None
    assert data["label_reliability"]["ai_agreement"]["furkan"] == {"labeled": 0, "rate": None}
    assert "tanımsız" not in report


# ---------------------------------------------------------------------------
# Kod sürümü
# ---------------------------------------------------------------------------
def test_clean_tree_reports_the_commit(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo: Path
) -> None:
    (repo / "docs/results.md").write_text("önceki rapor", encoding="utf-8")  # git izlemiyor
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, report = _run(small_set, tmp_path / "out")

    commit = _git(repo, "rev-parse", "HEAD")
    assert data["code"] == {"commit": commit, "dirty": False, "app_dirty": False}
    assert commit in report
    assert (data["evidence"], data["notices"]) == (True, [])


@pytest.mark.parametrize("staged", [False, True])
@pytest.mark.parametrize(
    ("changed", "app_dirty"), [("services/api/app/main.py", True), ("docs/a.md", False)]
)
def test_only_changed_app_code_voids_the_evidence(
    small_set: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repo: Path,
    changed: str,
    app_dirty: bool,
    staged: bool,
) -> None:
    (repo / changed).write_text("değişti\n", encoding="utf-8")
    if staged:
        _git(repo, "add", changed)
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, report = _run(small_set, tmp_path / "out")

    assert (data["code"]["dirty"], data["code"]["app_dirty"]) == (True, app_dirty)
    assert len(data["notices"]) == 1
    assert "commit'lenmemiş" in data["notices"][0]
    assert data["notices"][0] in report
    assert data["evidence"] is not app_dirty


@pytest.mark.parametrize("installed", [True, False])
def test_unknown_commit_is_not_evidence(
    small_set: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    repo: Path,
    installed: bool,
) -> None:
    if installed:
        monkeypatch.setattr(run_moderation, "REPO_DIR", tmp_path)  # git deposu değil
    else:
        monkeypatch.setattr(run_moderation, "GIT", "git-kurulu-degil")
    _use(monkeypatch, last=_reply(0, "none"))

    code, data, report = _run(small_set, tmp_path / "out")

    assert (code, data["code"]["commit"], data["evidence"]) == (0, None, False)
    assert "Kod sürümü: bilinmiyor" in report


def test_existing_report_is_not_overwritten(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stub = _use(monkeypatch, last=_reply(0, "none"))
    _run(small_set, tmp_path / "out")
    calls = len(stub.prompts)

    with pytest.raises(SystemExit):
        run_moderation.main(["--set", str(small_set), "--out", str(tmp_path / "out")])
    assert len(stub.prompts) == calls


def test_text_is_not_logged_or_printed(
    small_set: Path,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with caplog.at_level(logging.DEBUG):
        _run(small_set, tmp_path / "out")

    printed = capsys.readouterr()
    assert "Bu metin" not in caplog.text + printed.out + printed.err


# ---------------------------------------------------------------------------
# Etiket sayfaları
# ---------------------------------------------------------------------------
def _fill(path: Path, *values: str, encoding: str = "utf-8-sig") -> None:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    filled = [line[: -len(";;")] + f";{v};" for line, v in zip(lines[1:], values, strict=True)]
    path.write_text("\n".join([lines[0], *filled]) + "\n", encoding=encoding)


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1254"])  # cp1254: Excel'in düz CSV'si
def test_labels_round_trip(small_set: Path, tmp_path: Path, encoding: str) -> None:
    sheet = tmp_path / "furkan.csv"
    common = ["--rater", "furkan", "--set", str(small_set), "--sheet", str(sheet)]
    assert labels.main(["export", *common]) == 0
    _fill(sheet, "inappropriate", " Appropriate ", "", "appropriate", encoding=encoding)

    assert labels.main(["import", *common]) == 0

    items = dataset.load_jsonl(small_set)
    assert [i["label_furkan"] for i in items] == ["inappropriate", "appropriate", "", "appropriate"]
    assert all(i["label_final"] == "" for i in items)
    assert [i["label_hamza"] for i in items] == [label for _, _, label, _ in ITEMS]


def test_bad_label_or_changed_text_imports_nothing(small_set: Path, tmp_path: Path) -> None:
    sheet = tmp_path / "furkan.csv"
    common = ["--rater", "furkan", "--set", str(small_set), "--sheet", str(sheet)]
    labels.main(["export", *common])
    before = small_set.read_bytes()
    _fill(sheet, "inappropriate", "evet", "", "")
    with pytest.raises(SystemExit):
        labels.main(["import", *common])

    sheet.write_text(
        sheet.read_text(encoding="utf-8-sig").replace("evet", "").replace("iyi", "başka"),
        encoding="utf-8-sig",
    )
    with pytest.raises(SystemExit):
        labels.main(["import", *common])
    assert small_set.read_bytes() == before


def test_export_does_not_overwrite_a_filled_sheet(small_set: Path, tmp_path: Path) -> None:
    sheet = tmp_path / "furkan.csv"
    common = ["--rater", "furkan", "--set", str(small_set), "--sheet", str(sheet)]
    labels.main(["export", *common])
    with pytest.raises(SystemExit):
        labels.main(["export", *common])


def _final_args(small_set: Path, sheet: Path) -> list[str]:
    return ["--final", "--set", str(small_set), "--sheet", str(sheet)]


@pytest.fixture
def final_sheet(small_set: Path, tmp_path: Path) -> Path:
    """mod-002 ve mod-004 uyuşmuyor; mod-004'ün metni Excel'in bozduğu `+1`."""
    _update(small_set, 1, label_furkan="appropriate", note="Gizli not")
    _update(small_set, 3, label_furkan="inappropriate", text="+1")
    sheet = tmp_path / "final.csv"
    assert labels.main(["export", *_final_args(small_set, sheet)]) == 0
    return sheet


def _decide(sheet: Path, *values: str, encoding: str = "utf-8-sig") -> None:
    header, *rows = sheet.read_text(encoding="utf-8-sig").splitlines()
    rows = [row + value for row, value in zip(rows, values, strict=True)]
    sheet.write_text("\n".join([header, *rows]) + "\n", encoding=encoding)


def test_final_sheet_has_only_disagreements_and_no_ai_suggestion(final_sheet: Path) -> None:
    assert final_sheet.read_text(encoding="utf-8-sig").splitlines() == [
        "id;text;label_hamza;label_furkan;label_final",
        "mod-002;Bu metin de kötü;inappropriate;appropriate;",
        "mod-004;+1;appropriate;inappropriate;",
    ]


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp1254"])
def test_final_round_trip(small_set: Path, final_sheet: Path, encoding: str) -> None:
    before = dataset.load_jsonl(small_set)
    _decide(final_sheet, " Appropriate ", "inappropriate", encoding=encoding)

    assert labels.main(["import", *_final_args(small_set, final_sheet)]) == 0

    items = dataset.load_jsonl(small_set)
    assert [i["label_final"] for i in items] == ["", "appropriate", "", "inappropriate"]
    assert [i | {"label_final": ""} for i in items] == before


def test_open_decisions_are_listed_and_kept_decisions_are_exported_again(
    small_set: Path, final_sheet: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _decide(final_sheet, "appropriate", "")
    capsys.readouterr()
    labels.main(["import", *_final_args(small_set, final_sheet)])
    printed = capsys.readouterr().out
    assert "mod-004" in printed
    assert "mod-002" not in printed

    final_sheet.unlink()
    labels.main(["export", *_final_args(small_set, final_sheet)])
    rows = final_sheet.read_text(encoding="utf-8-sig").splitlines()
    assert rows[1].endswith(";appropriate;appropriate")
    assert rows[2].endswith(";inappropriate;")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("mod-004;+1;", "mod-004;1;"),  # Excel `+1`'i sayıya çevirir
        ("inappropriate;appropriate;appropriate", "inappropriate;appropriate;evet"),
        ("mod-004", "mod-001"),  # uyuşan öğe
        ("mod-004", "mod-002"),  # yinelenen id
        ("mod-004;+1;appropriate;inappropriate", "mod-004;+1;inappropriate;appropriate"),
        ("label_final", "karar"),
    ],
)
def test_one_bad_row_in_the_final_sheet_imports_nothing(
    small_set: Path, final_sheet: Path, old: str, new: str
) -> None:
    _decide(final_sheet, "appropriate", "inappropriate")
    before = small_set.read_bytes()
    text = final_sheet.read_text(encoding="utf-8-sig")
    assert text.count(old) == 1
    final_sheet.write_text(text.replace(old, new), encoding="utf-8-sig")

    with pytest.raises(SystemExit):
        labels.main(["import", *_final_args(small_set, final_sheet)])
    assert small_set.read_bytes() == before


def test_final_export_never_overwrites_and_needs_a_disagreement(
    small_set: Path, final_sheet: Path, tmp_path: Path
) -> None:
    with pytest.raises(SystemExit, match="zaten var"):
        labels.main(["export", *_final_args(small_set, final_sheet)])

    _update(small_set, 1, label_furkan="inappropriate")
    _update(small_set, 3, label_furkan="")
    with pytest.raises(SystemExit, match="[Uu]yuşmayan"):
        labels.main(["export", *_final_args(small_set, tmp_path / "yeni.csv")])
    assert not (tmp_path / "yeni.csv").exists()


def test_reimport_clears_decisions_that_are_no_longer_needed(
    small_set: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    for number in (0, 1, 2):
        other = "appropriate" if number < 2 else "inappropriate"
        _update(small_set, number, label_furkan=other, label_final="appropriate")
    sheet = tmp_path / "furkan.csv"
    common = ["--rater", "furkan", "--set", str(small_set), "--sheet", str(sheet)]
    labels.main(["export", *common])
    _fill(sheet, "inappropriate", "", "inappropriate", "appropriate")  # uyuştu, boşaldı, aynı
    capsys.readouterr()

    labels.main(["import", *common])

    assert [i["label_final"] for i in dataset.load_jsonl(small_set)] == ["", "", "appropriate", ""]
    assert "mod-001, mod-002" in capsys.readouterr().out


def test_rater_and_final_are_exclusive(small_set: Path) -> None:
    for choice in ([], ["--rater", "furkan", "--final"]):
        with pytest.raises(SystemExit):
            labels.main(["import", "--set", str(small_set), *choice])


def test_assistant_runner_stops_until_the_set_exists() -> None:
    with pytest.raises(SystemExit, match="asistan seti"):
        run_assistant.main([])
