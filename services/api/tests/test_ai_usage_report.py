"""`scripts/ai_usage_report.py` için testler (#76).

Betik `services/api` paketinin parçası değildir; `verify.py` yalnızca bu klasördeki testleri
çalıştırdığı için testi burada tutup betiği dosya yolundan yüklüyoruz.
"""

import argparse
import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ai_usage_report.py"


@pytest.fixture
def report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("ai_usage_report", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Gerçek docs/ dosyalarına dokunma: çıktıları geçici klasöre yönlendir.
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "SESSIONS_JSON", tmp_path / "docs" / "ai-sessions.json")
    monkeypatch.setattr(module, "REPORT_MD", tmp_path / "docs" / "AI_USAGE_REPORT.md")
    return module


def _log_args(**overrides: object) -> argparse.Namespace:
    values: dict[str, object] = {
        "date": "2026-12-04",
        "member": "M-03 (@itu-itis23-canha22)",
        "task": "#76",
        "tool": "Claude Code (AI-01)",
        "model": "claude-opus-5-5",
        "source": "ccusage",
        "ratio": "80/20",
        "input_tokens": 1000,
        "output_tokens": 20,
        "total_tokens": None,
        "review_minutes": 5,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def test_log_keeps_log_retention_line(report: ModuleType) -> None:
    report.log_session(_log_args())
    report.log_session(_log_args(task="#77", input_tokens=500, output_tokens=5))

    text = report.REPORT_MD.read_text(encoding="utf-8")
    assert text.count("**Log Saklama Kuralı:**") == 1
    assert '"cleanupPeriodDays": 365' in text


def test_log_appends_entry_and_recomputes_totals(report: ModuleType) -> None:
    report.log_session(_log_args())
    report.log_session(_log_args(task="#77", input_tokens=500, output_tokens=5, review_minutes=2))

    sessions = json.loads(report.SESSIONS_JSON.read_text(encoding="utf-8"))["sessions"]
    assert [s["task"] for s in sessions] == ["#76", "#77"]
    assert sessions[0]["total_tokens"] == 1020

    text = report.REPORT_MD.read_text(encoding="utf-8")
    assert "**Kayıtlı Oturum / Görev Sayısı:** `2`" in text
    assert "**Genel Toplam Token:** `1,525`" in text
    assert "**Toplam İnsan İnceleme Süresi:** `7` dk" in text
