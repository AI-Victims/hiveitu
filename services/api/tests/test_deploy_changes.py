"""`scripts/deploy_changes.py` için testler (#88, Yusuf'un #87 incelemesi bulgu 1).

`deploy.yml`'ın `changes` job'u, prod'da çalışan commit'i (health `commit`) okuyup o commit ile
deploy edilecek commit arasındaki farka bakar. Art arda merge'lerde ortadaki deploy iptal edilse
bile API değişikliği bir sonraki çalışmada yakalanır. Prod'daki SHA okunamazsa deploy edilir.

Betik `services/api` paketinin parçası değildir; `test_task_script.py`'deki gibi dosya yolundan
yüklenir. Git kararları gerçek bir geçici depoda, gerçek commit'lerle sınanır.
"""

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "deploy_changes.py"


@pytest.fixture(scope="module")
def dc() -> ModuleType:
    spec = importlib.util.spec_from_file_location("deploy_changes_script", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Repo:
    """Commit'leri dosya yollarıyla kuran küçük bir geçici git deposu."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._git("init", "-q", "-b", "main")

    def _git(self, *args: str) -> str:
        result = subprocess.run(  # noqa: S603 (sabit git komutu, test deposu)
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],  # noqa: S607
            cwd=self.path,
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def commit(self, *paths: str) -> str:
        for rel in paths:
            file = self.path / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(file.read_text() + "x" if file.exists() else "x")
            self._git("add", rel)
        self._git("commit", "-q", "--allow-empty", "-m", " ".join(paths) or "empty")
        return self._git("rev-parse", "HEAD")

    def checkout(self, ref: str, *, new_branch: str | None = None) -> None:
        if new_branch:
            self._git("checkout", "-q", "-b", new_branch, ref)
        else:
            self._git("checkout", "-q", ref)


@pytest.fixture
def repo(tmp_path: Path) -> Repo:
    return Repo(tmp_path)


def decide(dc: ModuleType, repo: Repo, target: str, deployed: str | None, event="workflow_run"):
    return dc.decide(event=event, target=target, deployed=deployed, git=dc.Git(repo.path))


# --- Karar: prod'daki SHA ile hedef arasındaki fark ---------------------------------------------


def test_manual_dispatch_always_deploys(dc, repo) -> None:
    sha = repo.commit("docs/a.md")

    decision = decide(dc, repo, sha, sha, event="workflow_dispatch")

    assert decision.deploy is True
    assert "elle" in decision.reason


def test_unknown_prod_sha_deploys(dc, repo) -> None:
    sha = repo.commit("docs/a.md")

    decision = decide(dc, repo, sha, None)

    assert decision.deploy is True


def test_prod_sha_missing_from_repo_deploys(dc, repo) -> None:
    sha = repo.commit("docs/a.md")

    decision = decide(dc, repo, sha, "f" * 40)

    assert decision.deploy is True
    assert "f" * 40 in decision.reason


def test_prod_already_at_target_skips(dc, repo) -> None:
    sha = repo.commit("services/api/app/main.py")

    decision = decide(dc, repo, sha, sha)

    assert decision.deploy is False
    assert "zaten" in decision.reason


def test_docs_only_range_skips(dc, repo) -> None:
    deployed = repo.commit("services/api/app/main.py")
    repo.commit("docs/a.md")
    target = repo.commit("apps/web/src/x.ts")

    decision = decide(dc, repo, target, deployed)

    assert decision.deploy is False
    assert "services/api" in decision.reason


def test_api_change_in_the_middle_of_the_range_deploys(dc, repo) -> None:
    """Yusuf'un senaryosu: A deploy edildi, B (API) iptal edildi, C (doküman) geldi."""
    deployed = repo.commit("services/api/app/a.py")  # A
    repo.commit("services/api/app/b.py")  # B: deploy'u iptal edildi
    target = repo.commit("docs/c.md")  # C: yalnızca doküman

    decision = decide(dc, repo, target, deployed)

    assert decision.deploy is True
    assert "services/api/app/b.py" in decision.reason


def test_deploy_workflow_change_deploys(dc, repo) -> None:
    deployed = repo.commit("docs/a.md")
    target = repo.commit(".github/workflows/deploy.yml")

    assert decide(dc, repo, target, deployed).deploy is True


def test_similar_paths_do_not_count_as_api_changes(dc, repo) -> None:
    deployed = repo.commit("docs/a.md")
    target = repo.commit("services/api-docs/x.md", ".github/workflows/deploy.yml.bak")

    assert decide(dc, repo, target, deployed).deploy is False


def test_prod_newer_than_target_skips(dc, repo) -> None:
    target = repo.commit("services/api/app/a.py")
    deployed = repo.commit("services/api/app/b.py")

    decision = decide(dc, repo, target, deployed)

    assert decision.deploy is False
    assert "daha yeni" in decision.reason


def test_diverged_history_deploys(dc, repo) -> None:
    base = repo.commit("docs/a.md")
    deployed = repo.commit("docs/b.md")
    repo.checkout(base, new_branch="other")
    target = repo.commit("docs/c.md")

    decision = decide(dc, repo, target, deployed)

    assert decision.deploy is True


def test_git_failure_deploys(dc, tmp_path) -> None:
    """Git deposu değilse (ya da git hata verirse) güvenli varsayılan: deploy."""
    decision = dc.decide(
        event="workflow_run", target="a" * 40, deployed="b" * 40, git=dc.Git(tmp_path)
    )

    assert decision.deploy is True


# --- Prod'daki SHA'yı health'ten okumak --------------------------------------------------------

SHA = "0123456789abcdef0123456789abcdef01234567"


def fetch_returning(body: bytes):
    def fetch(url: str) -> bytes:
        assert url == "https://api.example.test/api/v1/health"
        return body

    return fetch


def test_reads_the_commit_from_health(dc) -> None:
    body = f'{{"status":"ok","env":"prod","commit":"{SHA.upper()}"}}'.encode()

    sha, problem = dc.read_deployed_sha("https://api.example.test", fetch_returning(body))

    assert sha == SHA
    assert problem == ""


@pytest.mark.parametrize(
    ("api_url", "body", "expected"),
    [
        (None, b"", "RAILWAY_API_URL"),
        ("", b"", "RAILWAY_API_URL"),
        ("https://api.example.test", b"not json", "okunamadı"),
        ("https://api.example.test", b'{"status":"ok"}', "commit"),
        ("https://api.example.test", b'{"commit":null}', "commit"),
        ("https://api.example.test", b'{"commit":"dev"}', "geçerli"),
        ("https://api.example.test", b'{"commit":"' + b"a" * 39 + b'"}', "geçerli"),
        ("https://api.example.test", b"[1, 2]", "okunamadı"),
    ],
)
def test_unusable_health_gives_no_sha(dc, api_url, body, expected) -> None:
    sha, problem = dc.read_deployed_sha(api_url, fetch_returning(body))

    assert sha is None
    assert expected in problem


def test_unreachable_health_gives_no_sha(dc) -> None:
    def fetch(url: str) -> bytes:
        raise OSError("connection refused")

    sha, problem = dc.read_deployed_sha("https://api.example.test", fetch)

    assert sha is None
    assert "connection refused" in problem


# --- Komut satırı: GitHub Actions çıktıları -----------------------------------------------------


def run_main(dc, repo, tmp_path, *, target, health, event="workflow_run"):
    output = tmp_path / "output.txt"
    summary = tmp_path / "summary.md"
    env = {
        "API_URL": "https://api.example.test",
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    code = dc.main(
        ["--event", event, "--target", target],
        env=env,
        fetch=fetch_returning(health),
        repo=repo.path,
    )
    return code, output.read_text(), summary.read_text()


def test_main_writes_skip_with_reason(dc, repo, tmp_path) -> None:
    deployed = repo.commit("services/api/app/a.py")
    target = repo.commit("docs/b.md")

    code, output, summary = run_main(
        dc, repo, tmp_path, target=target, health=f'{{"commit":"{deployed}"}}'.encode()
    )

    assert code == 0
    assert output == "api=false\n"
    assert deployed[:7] in summary and target[:7] in summary


def test_main_deploys_when_health_has_no_commit(dc, repo, tmp_path) -> None:
    target = repo.commit("docs/b.md")

    code, output, summary = run_main(dc, repo, tmp_path, target=target, health=b'{"commit":null}')

    assert code == 0
    assert output == "api=true\n"
    assert "commit" in summary


def test_main_rejects_an_invalid_target(dc, repo, tmp_path) -> None:
    with pytest.raises(SystemExit):
        run_main(dc, repo, tmp_path, target="main", health=b"{}")


# --- Web servisi (#243) ---------------------------------------------------------------------------
# Web, API ile aynı kurallarla deploy edilir; yalnızca yollar ve prod'daki commit'in okunduğu yer
# farklı: `/version.json` (apps/web/Dockerfile yazar).

DOCKERFILE = SCRIPT.parents[1] / "apps" / "web" / "Dockerfile"


def decide_web(dc: ModuleType, repo: Repo, target: str, deployed: str | None, **kwargs):
    return dc.decide(
        target=target, deployed=deployed, git=dc.Git(repo.path), service="web", **kwargs
    )


@pytest.mark.parametrize(
    "path",
    [
        "apps/web/src/main.tsx",
        "apps/web/Dockerfile",
        "apps/web/Caddyfile",
        "packages/shared/src/client/index.ts",
        "packages/tokens/src/colors.ts",
        "package.json",
        "pnpm-lock.yaml",
        "pnpm-workspace.yaml",
        ".github/workflows/deploy.yml",
    ],
)
def test_web_change_deploys_web(dc, repo, path) -> None:
    deployed = repo.commit("docs/a.md")
    target = repo.commit(path)

    decision = decide_web(dc, repo, target, deployed, event="workflow_run")

    assert decision.deploy is True
    assert path in decision.reason


@pytest.mark.parametrize(
    "path",
    [
        "services/api/app/main.py",
        "apps/mobile/app/index.tsx",
        "docs/a.md",
        "apps/web-docs/x.md",
        "packages/shared-old/x.ts",
        "package.json.bak",
    ],
)
def test_other_changes_skip_web(dc, repo, path) -> None:
    deployed = repo.commit("docs/a.md")
    target = repo.commit(path)

    decision = decide_web(dc, repo, target, deployed, event="workflow_run")

    assert decision.deploy is False
    assert "apps/web" in decision.reason


def test_web_paths_cover_everything_the_web_image_copies(dc) -> None:
    """Dockerfile'ın build bağlamından kopyaladığı her yol web deploy'unu tetikler."""
    sources = []
    for line in DOCKERFILE.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if parts[:1] == ["COPY"] and not any(p.startswith("--from") for p in parts):
            sources.extend(parts[1:-1])
    assert sources, "Dockerfile'da COPY bulunamadı"

    for source in sources:
        probe = source.rstrip("/") + ("/x" if not source.endswith((".json", ".yaml")) else "")
        assert dc.SERVICES["web"].paths.match(probe), source


def test_api_paths_are_unchanged(dc) -> None:
    assert dc.SERVICES["api"].paths is dc.API_PATHS
    assert dc.SERVICES["api"].health_path == "/api/v1/health"


def test_web_reads_the_commit_from_version_json(dc) -> None:
    def fetch(url: str) -> bytes:
        assert url == "https://web.example.test/version.json"
        return f'{{"commit": "{SHA}"}}'.encode()

    sha, problem = dc.read_deployed_sha("https://web.example.test/", fetch, service="web")

    assert (sha, problem) == (SHA, "")


@pytest.mark.parametrize(("url", "expected"), [(None, "RAILWAY_WEB_URL"), ("", "RAILWAY_WEB_URL")])
def test_web_without_an_address_gives_no_sha(dc, url, expected) -> None:
    sha, problem = dc.read_deployed_sha(url, fetch_returning(b""), service="web")

    assert sha is None
    assert expected in problem


# --- Elle tetikleme: hangi servis (#243) ----------------------------------------------------------


@pytest.mark.parametrize(
    ("requested", "api", "web"),
    [("all", True, True), ("api", True, False), ("web", False, True)],
)
def test_manual_dispatch_deploys_the_requested_services(dc, repo, requested, api, web) -> None:
    sha = repo.commit("docs/a.md")
    git = dc.Git(repo.path)

    for service, expected in (("api", api), ("web", web)):
        decision = dc.decide(
            event="workflow_dispatch",
            target=sha,
            deployed=sha,
            git=git,
            service=service,
            requested=requested,
        )
        assert decision.deploy is expected, (service, decision.reason)


def run_main_web(dc, repo, tmp_path, *, target, body, event="workflow_run", extra=()):
    output = tmp_path / "output.txt"
    summary = tmp_path / "summary.md"
    env = {
        "WEB_URL": "https://web.example.test",
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
    }

    def fetch(url: str) -> bytes:
        assert url == "https://web.example.test/version.json"
        return body

    code = dc.main(
        ["--service", "web", "--event", event, "--target", target, *extra],
        env=env,
        fetch=fetch,
        repo=repo.path,
    )
    return code, output.read_text(), summary.read_text()


def test_main_writes_the_web_output(dc, repo, tmp_path) -> None:
    deployed = repo.commit("services/api/app/a.py")
    target = repo.commit("apps/web/src/b.tsx")

    code, output, summary = run_main_web(
        dc, repo, tmp_path, target=target, body=f'{{"commit": "{deployed}"}}'.encode()
    )

    assert code == 0
    assert output == "web=true\n"
    assert "web" in summary and "apps/web/src/b.tsx" in summary


def test_main_skips_web_on_manual_api_deploy(dc, repo, tmp_path) -> None:
    target = repo.commit("apps/web/src/b.tsx")

    code, output, _ = run_main_web(
        dc,
        repo,
        tmp_path,
        target=target,
        body=b"{}",
        event="workflow_dispatch",
        extra=("--requested", "api"),
    )

    assert code == 0
    assert output == "web=false\n"


def test_main_rejects_an_unknown_service(dc, repo, tmp_path) -> None:
    target = repo.commit("docs/a.md")
    with pytest.raises(SystemExit):
        dc.main(["--service", "mobile", "--event", "workflow_run", "--target", target], env={})
