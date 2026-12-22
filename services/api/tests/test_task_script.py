"""`scripts/task.py` için testler (#52, Cenk'in #53 incelemesi madde 3).

Betik `services/api` paketinin parçası değildir; `verify.py` yalnızca bu klasördeki testleri
çalıştırdığı için testi burada tutup betiği dosya yolundan yüklüyoruz.
"""

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "task.py"


@pytest.fixture(scope="module")
def task() -> ModuleType:
    spec = importlib.util.spec_from_file_location("task_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("body", "nums", "codes"),
    [
        ("- **Depends-On:** None", [], []),
        ("- **Depends-On:** #21, #40", [21, 40], []),
        ("- **Depends-On:** T-06.1", [], ["T-06.1"]),
        ("- **Depends-On:** #3 (F-03), #13 (T-02.1)", [3, 13], ["F-03", "T-02.1"]),
        ("### Goal\nNo dependency line here.", [], []),
        ("- **Depends-On:** None\n- **Related:** #21", [], []),
        # Issue formu (`feature_task.yml`, #172): başlık ve altındaki ilk değer satırı.
        (
            "### Bağımlılıklar (Depends-On)\n#17 (T-04.1, dilekçe modeli ve uçları)\n\n"
            "### Kabul Kriterleri\n- [ ] #99",
            [17],
            ["T-04.1"],
        ),
        (
            "### Bağımlılıklar (Depends-On)\n\n#17 (PR #157). "
            "**#157 merge olduktan sonra** başlanır.",
            [17, 157],
            [],
        ),
        ("### Bağımlılıklar (Depends-On)\n\nYok\n\n### Kabul Kriterleri\n- [ ] #12", [], []),
        ("### Bağımlılıklar (Depends-On)\n\nNone", [], []),
        ("### Bağımlılıklar (Depends-On)\n\n_No response_", [], []),
        ("### Bağımlılıklar (Depends-On)\n\n### Kabul Kriterleri\n- [ ] #12", [], []),
    ],
    ids=[
        "none",
        "issue-numbers",
        "task-code",
        "mixed",
        "no-line",
        "next-line-ignored",
        "form-heading-with-next-section",
        "form-heading-pr-number",
        "form-heading-yok",
        "form-heading-none",
        "form-heading-no-response",
        "form-heading-empty-before-next-heading",
    ],
)
def test_parse_depends_on(task: ModuleType, body: str, nums: list[int], codes: list[str]) -> None:
    assert task.parse_depends_on(body) == (nums, codes)


# --- `next`: hangi issue'lar başlanabilir (#172) ----------------------------------------------

FORM = "### Bağımlılıklar (Depends-On)\n\n{}\n\n### Kabul Kriterleri\n- [ ] #999"


def _issue(number: int, state: str, body: str = "", assignees: tuple[str, ...] = ()) -> dict:
    return {
        "number": number,
        "title": f"[F-{number}] görev {number}",
        "state": state,
        "assignees": [{"login": a} for a in assignees],
        "labels": [],
        "body": body,
    }


@pytest.fixture
def fake_gh(task: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    """`gh issue list` ve `gh pr list --state merged` sahte JSON döndürür (ağ yok)."""
    issues = [
        _issue(300, "CLOSED"),
        _issue(310, "OPEN", assignees=("someone",)),
        # Form biçimi; kapanmış issue'ya ve merge edilmiş PR'a bağlı: başlanabilir.
        _issue(301, "OPEN", FORM.format("#300 (PR #157). **#157 merge olduktan sonra** başlanır.")),
        # Form biçimi; açık issue'ya bağlı: beklemede.
        _issue(302, "OPEN", FORM.format("#310")),
        # Satır biçimi; merge edilmemiş (açık) PR'a bağlı: beklemede.
        _issue(303, "OPEN", "- **Depends-On:** #158"),
        # Bağımlılık yok.
        _issue(304, "OPEN", FORM.format("Yok")),
    ]
    merged_prs = [{"number": 157}]
    real_run = subprocess.run

    def run(cmd: list[str], *args: object, **kwargs: object) -> object:
        if cmd[:3] == ["gh", "issue", "list"]:
            return SimpleNamespace(returncode=0, stdout=json.dumps(issues), stderr="")
        if cmd[:3] == ["gh", "pr", "list"]:
            assert "merged" in cmd, cmd
            return SimpleNamespace(returncode=0, stdout=json.dumps(merged_prs), stderr="")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(task, "_gh_available", lambda: True)
    monkeypatch.setattr(task.subprocess, "run", run)


def test_next_reads_form_dependencies_and_merged_prs(
    task: ModuleType, fake_gh: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """Form biçimindeki bağımlılık okunur; merge edilmiş PR bitmiş sayılır (#172)."""
    assert task.cmd_next(None, None, False) == 0

    listed = {int(n) for n in re.findall(r"#(\d+) ", capsys.readouterr().out)}
    assert listed == {301, 304}


# --- `start`: branch nereden açılır (#141) ---------------------------------------------------
# Yeni branch o anki HEAD'den değil `origin/main`'den açılır; yerelde var olan branch sıfırlanmaz,
# yalnızca uzakta olan branch onu izleyerek açılır.

BRANCH = "feat/141"  # `gh` yokken `start 141` bu adı verir
WT_DIR = Path("/repo/.worktrees/feat-141")


@pytest.mark.parametrize(
    ("local", "remote", "worktree_dir", "expected"),
    [
        (False, False, None, ["git", "checkout", "--no-track", "-b", BRANCH, "origin/main"]),
        (False, True, None, ["git", "checkout", "--track", "-b", BRANCH, f"origin/{BRANCH}"]),
        (True, False, None, ["git", "checkout", BRANCH]),
        (True, True, None, ["git", "checkout", BRANCH]),
        (
            False,
            False,
            WT_DIR,
            ["git", "worktree", "add", "--no-track", "-b", BRANCH, str(WT_DIR), "origin/main"],
        ),
        (
            False,
            True,
            WT_DIR,
            ["git", "worktree", "add", "--track", "-b", BRANCH, str(WT_DIR), f"origin/{BRANCH}"],
        ),
        (True, False, WT_DIR, ["git", "worktree", "add", str(WT_DIR), BRANCH]),
    ],
    ids=["new", "remote-only", "local", "local-and-remote", "wt-new", "wt-remote-only", "wt-local"],
)
def test_branch_commands(
    task: ModuleType,
    local: bool,
    remote: bool,
    worktree_dir: Path | None,
    expected: list[str],
) -> None:
    assert (
        task.branch_commands(BRANCH, local=local, remote=remote, worktree_dir=worktree_dir)
        == expected
    )


needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git gerekir")


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def _commit(cwd: Path, name: str) -> str:
    (cwd / f"{name}.txt").write_text(name, encoding="utf-8")
    _git(cwd, "add", f"{name}.txt")
    _git(cwd, "commit", "-q", "-m", name)
    return _git(cwd, "rev-parse", "HEAD")


@pytest.fixture
def repo(task: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Çıplak bir `origin`, ona push eden `seed` ve `start`'ın çalıştığı `clone` (ağ yok)."""
    config = tmp_path / "gitconfig"
    config.write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))  # kullanıcının git ayarlarından yalıt
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(key, "Test")
    for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(key, "test@example.com")

    origin = tmp_path / "origin.git"
    seed = tmp_path / "seed"
    clone = tmp_path / "clone"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _git(tmp_path, "init", "-q", "-b", "main", str(seed))
    _git(seed, "remote", "add", "origin", str(origin))
    _commit(seed, "first")
    _git(seed, "push", "-q", "origin", "main")
    _git(tmp_path, "clone", "-q", str(origin), str(clone))

    monkeypatch.setattr(task, "ROOT", clone)
    monkeypatch.setattr(task, "_gh_available", lambda: False)
    return SimpleNamespace(origin=origin, seed=seed, clone=clone)


def _start(task: ModuleType, worktree: bool) -> None:
    assert task.cmd_start("141", worktree, False) == 0


def _worktree(clone: Path) -> Path:
    return clone / ".worktrees" / "feat-141"


@needs_git
@pytest.mark.parametrize("worktree", [False, True], ids=["checkout", "worktree"])
def test_new_branch_starts_from_origin_main_not_head(
    task: ModuleType, repo: SimpleNamespace, worktree: bool
) -> None:
    """Başka bir görev branch'indeyken açılan branch o branch'in commit'lerini taşımaz (#126)."""
    _git(repo.clone, "checkout", "-q", "-b", "feat/other")
    _commit(repo.clone, "other-work")

    _start(task, worktree)

    main = _git(repo.clone, "rev-parse", "origin/main")
    assert _git(repo.clone, "rev-parse", BRANCH) == main
    where = _worktree(repo.clone) if worktree else repo.clone
    assert _git(where, "branch", "--show-current") == BRANCH
    # Upstream `origin/main` olmaz: ilk push yine `git push -u origin HEAD` ile yapılır.
    upstream = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--abbrev-ref", f"{BRANCH}@{{upstream}}"],  # noqa: S607
        cwd=repo.clone,
        capture_output=True,
        text=True,
    )
    assert upstream.returncode != 0, upstream.stdout


@needs_git
def test_new_branch_includes_what_was_pushed_to_main_after_the_clone(
    task: ModuleType, repo: SimpleNamespace
) -> None:
    """`start` önce `git fetch origin` yapar; yerel `origin/main` eski kalmaz."""
    latest = _commit(repo.seed, "pushed-later")
    _git(repo.seed, "push", "-q", "origin", "main")

    _start(task, worktree=False)

    assert _git(repo.clone, "rev-parse", BRANCH) == latest


@needs_git
@pytest.mark.parametrize("worktree", [False, True], ids=["checkout", "worktree"])
def test_existing_local_branch_is_not_reset(
    task: ModuleType, repo: SimpleNamespace, worktree: bool
) -> None:
    """Yerelde var olan branch'e geçilir; `checkout -B` gibi o anki HEAD'e sıfırlanmaz."""
    _git(repo.clone, "checkout", "-q", "-b", BRANCH)
    mine = _commit(repo.clone, "my-work")
    _git(repo.clone, "checkout", "-q", "main")

    _start(task, worktree)

    assert _git(repo.clone, "rev-parse", BRANCH) == mine
    where = _worktree(repo.clone) if worktree else repo.clone
    assert _git(where, "branch", "--show-current") == BRANCH


@needs_git
def test_remote_only_branch_is_tracked(task: ModuleType, repo: SimpleNamespace) -> None:
    """Devir notuyla devralınan iş: uzaktaki branch'in commit'leriyle devam edilir."""
    _git(repo.seed, "checkout", "-q", "-b", BRANCH)
    theirs = _commit(repo.seed, "their-work")
    _git(repo.seed, "push", "-q", "origin", BRANCH)

    _start(task, worktree=False)

    assert _git(repo.clone, "rev-parse", BRANCH) == theirs
    assert _git(repo.clone, "rev-parse", "--abbrev-ref", f"{BRANCH}@{{upstream}}") == (
        f"origin/{BRANCH}"
    )


# --- `start`: kirli çalışma ağacı ve başarısız branch komutu (#217) ---------------------------


@needs_git
def test_uncommitted_changes_stop_start_before_the_issue_is_claimed(
    task: ModuleType,
    repo: SimpleNamespace,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Takip edilen dosyada değişiklik varken `gh`'a hiç gidilmez; issue sahiplenilmez."""
    (repo.clone / "first.txt").write_text("changed", encoding="utf-8")

    def no_gh() -> bool:
        raise AssertionError("issue sahiplenilmeden önce durmalıydı")

    monkeypatch.setattr(task, "_gh_available", no_gh)

    assert task.cmd_start("141", False, False) == 1

    err = capsys.readouterr().err
    assert "[DUR]" in err
    assert "first.txt" in err
    missing = subprocess.run(  # noqa: S603
        ["git", "rev-parse", "--verify", "--quiet", BRANCH],  # noqa: S607
        cwd=repo.clone,
        capture_output=True,
    )
    assert missing.returncode != 0


@needs_git
def test_untracked_files_do_not_stop_start(task: ModuleType, repo: SimpleNamespace) -> None:
    """Takip edilmeyen dosyalar (ör. yerel notlar) engel değildir."""
    (repo.clone / "notes.txt").write_text("local", encoding="utf-8")

    _start(task, worktree=False)

    assert _git(repo.clone, "rev-parse", BRANCH) == _git(repo.clone, "rev-parse", "origin/main")


@needs_git
def test_failing_branch_command_ends_with_a_message_not_a_traceback(
    task: ModuleType,
    repo: SimpleNamespace,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Branch başka bir worktree'de açıksa `git checkout` başarısız olur; betik 1 ile biter."""
    _git(repo.clone, "branch", BRANCH, "origin/main")
    _git(repo.clone, "worktree", "add", "-q", str(tmp_path / "elsewhere"), BRANCH)

    assert task.cmd_start("141", False, False) == 1

    assert "[HATA] Branch açılamadı" in capsys.readouterr().err


@needs_git
@pytest.mark.parametrize("worktree", [False, True], ids=["checkout", "worktree"])
def test_start_says_that_no_pr_was_opened(
    task: ModuleType,
    repo: SimpleNamespace,
    capsys: pytest.CaptureFixture[str],
    worktree: bool,
) -> None:
    """#94: `start` PR açmaz. Bunu yazmazsa agent'lar PR'ın açıldığını varsayıyor."""
    _start(task, worktree)

    out = capsys.readouterr().out
    assert "PR açılmadı" in out
    assert "gh pr create --draft" in out
