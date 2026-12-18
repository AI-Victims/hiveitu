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


def test_report_header_names_only_the_main_repo(report: ModuleType) -> None:
    # Ana repo hiveitu oldu (#57); başlık iki repoyu anlatmamalı (#310).
    report.REPORT_MD.parent.mkdir(parents=True)
    report.render_markdown_report([])

    text = report.REPORT_MD.read_text(encoding="utf-8")
    header = text.split("**Kapsam Kuralı:**")[0]
    assert "`AI-Victims/hiveitu`" in header
    assert "SoftwareEng-ai-magdurlari" not in header


def test_report_scope_rule_still_names_both_folders(report: ModuleType) -> None:
    # Eski oturumlar SoftwareEng-ai-magdurlari klasöründe çalıştı; kapsam ikisini de saymalı.
    report.REPORT_MD.parent.mkdir(parents=True)
    report.render_markdown_report([])

    scope = next(
        line
        for line in report.REPORT_MD.read_text(encoding="utf-8").splitlines()
        if "**Kapsam Kuralı:**" in line
    )
    assert "`hiveitu`" in scope
    assert "`SoftwareEng-ai-magdurlari`" in scope


def test_cli_repo_example_is_the_main_repo(
    report: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["ai_usage_report.py", "--help"])
    with pytest.raises(SystemExit):
        report.main()

    out = capsys.readouterr().out
    assert "AI-Victims/hiveitu" in out
    assert "SoftwareEng-ai-magdurlari" not in out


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


def test_summary_adds_pr_less_sessions_to_pr_totals(report: ModuleType) -> None:
    pr_body = "| Token Kullanımı (toplam) | 1000 |\n| İnsan İnceleme Süresi (dk) | 10 |\n"
    prs = [{"number": 55, "title": "API temeli", "author": {"login": "dev"}, "body": pr_body}]
    sessions = [
        {
            "date": "2026-12-07",
            "member": "M-03",
            "task": "PR incelemesi",
            "total_tokens": 250,
            "review_minutes": 3,
        },
    ]

    text = report.build_summary(prs, sessions, None)

    assert "| #55 | API temeli |" in text
    assert "| 2026-12-07 | M-03 | PR incelemesi |" in text
    assert "**PR:** 1 · 1,000 token · 10 dk" in text
    assert "**PR'sız kayıt:** 1 · 250 token · 3 dk" in text
    assert "**Genel Toplam:** 1,250 token · 13 dk" in text


# --import-ccusage (#59). Tüm kimlikler ve klasör adları uydurmadır.

ID_MAIN = "00000000-0000-4000-8000-000000000001"
ID_WORKTREE = "00000000-0000-4000-8000-000000000002"
ID_OTHER = "00000000-0000-4000-8000-000000000003"
ID_NO_LOG = "00000000-0000-4000-8000-000000000004"


@pytest.fixture(autouse=True)
def _isolated_claude_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Testler geliştiricinin gerçek `~/.claude` klasörünü okumasın."""
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))


def _add_log(projects: Path, folder: str, session_id: str) -> None:
    (projects / folder).mkdir(parents=True, exist_ok=True)
    (projects / folder / f"{session_id}.jsonl").write_text("{}\n", encoding="utf-8")


def _record(total: int | None = 1000, **ids: str) -> dict[str, object]:
    record: dict[str, object] = {
        "inputTokens": 1,
        "cacheCreationTokens": 20,
        "cacheReadTokens": 300,
        "outputTokens": 4000,
        **ids,
    }
    if total is not None:
        record["totalTokens"] = total
    return record


def _export(tmp_path: Path, data: object, encoding: str = "utf-8") -> Path:
    path = tmp_path / "ccusage.json"
    path.write_text(json.dumps(data), encoding=encoding)
    return path


def test_import_matches_new_shape_by_period(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    projects = tmp_path / "projects"
    _add_log(projects, "C--work-hiveitu", ID_MAIN)
    _add_log(projects, "C--work-hiveitu-b", ID_WORKTREE)
    _add_log(projects, "C--work-other-course", ID_OTHER)
    export = _export(
        tmp_path,
        {
            "session": [
                _record(1000, period=ID_MAIN),
                _record(None, period=ID_WORKTREE),  # totalTokens yok: 1+20+300+4000
                _record(500_000, period=ID_OTHER),
                _record(70_000, period=ID_NO_LOG),
            ],
            "totals": {},
        },
    )

    assert report.import_ccusage(export, projects) == 0

    out, err = capsys.readouterr()
    assert "Toplam 4 oturum tarandı; yalnızca bu projeye ait 2 oturum" in out
    assert f"{ID_MAIN} | Input+Cache: 321 | Output: 4,000 | Toplam: 1,000" in out
    assert "Genel Toplamı: 5,321 token" in out
    assert ID_OTHER not in out
    assert "1 oturumun projesi belirlenemedi" in err


def test_import_reads_old_shape(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    export = _export(
        tmp_path,
        {
            "sessions": [
                _record(1000, sessionId="-work-hiveitu", projectPath="Unknown Project"),
                _record(20, sessionId=ID_MAIN, project="SoftwareEng-ai-magdurlari"),
                _record(500_000, sessionId="-work-other-course"),
            ]
        },
    )

    assert report.import_ccusage(export, tmp_path / "projects") == 0

    out = capsys.readouterr().out
    assert "yalnızca bu projeye ait 2 oturum" in out
    assert "Genel Toplamı: 1,020 token" in out


def test_import_prefers_project_field_over_log_folder(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    projects = tmp_path / "projects"
    _add_log(projects, "C--work-hiveitu", ID_OTHER)
    _add_log(projects, "C--ders-SoftwareEng-ai-magdurlari", ID_MAIN)
    export = _export(
        tmp_path,
        {
            "session": [
                _record(1000, period=ID_MAIN),
                _record(500_000, period=ID_OTHER, projectPath="/work/other-course"),
            ]
        },
    )

    assert report.import_ccusage(export, projects) == 0

    assert "Genel Toplamı: 1,000 token" in capsys.readouterr().out


def test_import_warns_and_fails_when_nothing_matches(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    projects = tmp_path / "projects"
    _add_log(projects, "C--work-other-course", ID_OTHER)
    export = _export(tmp_path, {"session": [_record(period=ID_OTHER)]})

    assert report.import_ccusage(export, projects) == 1

    out, err = capsys.readouterr()
    assert "[UYARI] Bu projeye ait oturum bulunamadı" in err
    assert "Genel Toplamı" not in out


@pytest.mark.parametrize(
    "content",
    ['{"session": {"a": 1}}', '{"totals": {}}', '"text"', '{"session": [1]}', "not json"],
)
def test_import_rejects_unexpected_input(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], content: str
) -> None:
    export = tmp_path / "ccusage.json"
    export.write_text(content, encoding="utf-8")

    assert report.import_ccusage(export, tmp_path / "projects") == 1

    out, err = capsys.readouterr()
    assert "[HATA]" in err
    assert "Genel Toplamı" not in out


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_import_reads_powershell_redirect_encodings(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], encoding: str
) -> None:
    projects = tmp_path / "projects"
    _add_log(projects, "C--work-hiveitu", ID_MAIN)
    export = _export(tmp_path, {"session": [_record(period=ID_MAIN)]}, encoding)

    assert report.import_ccusage(export, projects) == 0
    assert "bu projeye ait 1 oturum" in capsys.readouterr().out


def test_import_searches_claude_config_dirs(
    report: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _add_log(tmp_path / "second" / "projects", "C--work-hiveitu", ID_MAIN)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", f"{tmp_path / 'first'},{tmp_path / 'second'}")
    export = _export(tmp_path, {"session": [_record(period=ID_MAIN)]})

    assert report.import_ccusage(export) == 0
    assert "bu projeye ait 1 oturum" in capsys.readouterr().out


@pytest.mark.parametrize("config_dir", [".claude", ".config/claude"])
def test_import_searches_default_claude_dirs(
    report: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str], config_dir: str
) -> None:
    _add_log(tmp_path / "home" / config_dir / "projects", "C--work-hiveitu", ID_MAIN)
    export = _export(tmp_path, {"session": [_record(period=ID_MAIN)]})

    assert report.import_ccusage(export) == 0
    assert "bu projeye ait 1 oturum" in capsys.readouterr().out


def test_cli_passes_claude_projects_dir(
    report: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    projects = tmp_path / "projects"
    _add_log(projects, "C--work-hiveitu", ID_MAIN)
    export = _export(tmp_path, {"session": [_record(period=ID_MAIN)]})
    argv = ["ai_usage_report.py", "--import-ccusage", str(export)]
    monkeypatch.setattr("sys.argv", [*argv, "--claude-projects-dir", str(projects)])

    assert report.main() == 0


def test_annotations_are_deferred_for_python_39(report: ModuleType) -> None:
    # `str | None` imzaları 3.9'da yalnızca ertelenmiş (metin) annotation ile yüklenir.
    assert isinstance(report.summary_from_gh.__annotations__["repo"], str)
