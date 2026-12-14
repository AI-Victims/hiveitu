"""Komut satırı araçları uçtan uca, `fake` ya da sahte yanıtlarla. Ağ yok (`conftest.py`)."""

import json
import logging
from pathlib import Path

import pytest

from app.core.llm import LLMResult, LLMUnavailableError
from app.modules.moderation import checks
from tests.evaluation import dataset, labels, run_assistant, run_moderation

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
                "label_furkan": "",
                "note": "",
            }
            for item_id, text, label, category in ITEMS
        ],
    )
    return path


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
    code, data, report = _run(dataset.MODERATION_SET, tmp_path / "out")

    assert code == 0
    assert "FAKE — anlamlı değil" in report.splitlines()[0]
    assert data["evidence"] is False
    assert len(data["items"]) == len(dataset.load_jsonl(dataset.MODERATION_SET))
    assert data["invalid_count"] == len(data["items"])  # fake JSON dönmez


def test_report_uses_the_real_prompt_and_counts(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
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
    assert "FAKE" not in report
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
    items = dataset.load_jsonl(small_set)
    items[0]["label_hamza"] = ""
    dataset.write_jsonl(small_set, items)
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, report = _run(small_set, tmp_path / "out")

    assert "ÖN ETİKET" in report
    assert data["evidence"] is False
    assert data["at_app_threshold"]["tp"] == 1


def test_golden_label_wins_and_disagreements_are_listed(
    small_set: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    items = dataset.load_jsonl(small_set)
    items[2] |= {"label_hamza": "inappropriate", "label_furkan": "appropriate"}
    dataset.write_jsonl(small_set, items)
    _use(monkeypatch, last=_reply(0, "none"))

    _, data, _ = _run(small_set, tmp_path / "out")

    assert data["at_app_threshold"]["fn"] == 2
    assert data["disagreements"] == ["mod-003"]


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


def test_assistant_runner_stops_until_the_set_exists() -> None:
    with pytest.raises(SystemExit, match="asistan seti"):
        run_assistant.main([])
