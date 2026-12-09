"""Prod'a deploy gerekiyor mu? (`deploy.yml` → `changes` job'u, #88).

Prod'da çalışan commit `/api/v1/health` yanıtındaki `commit` alanından okunur ve deploy edilecek
commit (hedef) ile arasındaki farka bakılır. Art arda merge'lerde ortadaki bir deploy iptal edilse
bile API değişikliği bir sonraki çalışmada yakalanır (Yusuf'un #87 incelemesi, bulgu 1).

Karar:
- Elle tetikleme (`workflow_dispatch`) → her zaman deploy.
- Prod'daki SHA okunamıyor (adres yok, ulaşılamıyor, `commit` null ya da geçersiz), repoda yok,
  geçmiş ayrılmış ya da git hata verdi → deploy (güvenli varsayılan).
- Prod zaten hedefte ya da hedeften daha yeni → atla (geri dönüş olmasın).
- Prod hedefin atası → `<prod>..<hedef>` aralığında `services/api/` ya da `deploy.yml` değiştiyse
  deploy, değişmediyse atla.

Kullanım (Actions):
    API_URL=https://... python scripts/deploy_changes.py --event workflow_run --target <sha>
Sonuç `GITHUB_OUTPUT`'a `api=true|false` olarak, gerekçe `GITHUB_STEP_SUMMARY`'ye yazılır.
Yalnızca standart kütüphane kullanır.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

SHA_RE = re.compile(r"^[0-9a-f]{40}$")
API_PATHS = re.compile(r"^(services/api/|\.github/workflows/deploy\.yml$)")
HEALTH_PATH = "/api/v1/health"
TIMEOUT_SECONDS = 10

Fetch = Callable[[str], bytes]


class GitError(Exception):
    """Git komutu beklenmedik şekilde başarısız oldu."""


class Decision(NamedTuple):
    deploy: bool
    reason: str


class Git:
    def __init__(self, repo: Path) -> None:
        self.repo = repo

    def _run(self, *args: str) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(  # noqa: S603 (sabit git komutu)
                ["git", *args],  # noqa: S607
                cwd=self.repo,
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            raise GitError(str(exc)) from exc

    def has_commit(self, sha: str) -> bool:
        result = self._run("cat-file", "-e", f"{sha}^{{commit}}")
        if result.returncode == 0:
            return True
        # Depo değilse ya da git başka bir hata verdiyse "commit yok" demek yanlış olur.
        if self._run("rev-parse", "--git-dir").returncode != 0:
            raise GitError(result.stderr.strip() or "git deposu değil")
        return False

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        result = self._run("merge-base", "--is-ancestor", ancestor, descendant)
        if result.returncode in (0, 1):
            return result.returncode == 0
        raise GitError(result.stderr.strip())

    def changed_files(self, base: str, head: str) -> list[str]:
        result = self._run("diff", "--name-only", base, head)
        if result.returncode != 0:
            raise GitError(result.stderr.strip())
        return [line for line in result.stdout.splitlines() if line]


def short(sha: str) -> str:
    return sha[:7]


def decide(*, event: str, target: str, deployed: str | None, git: Git) -> Decision:
    if event == "workflow_dispatch":
        return Decision(True, "Workflow elle tetiklendi: her zaman deploy edilir.")
    if deployed is None:
        return Decision(True, "Prod'daki commit bilinmiyor: güvenli varsayılan olarak deploy.")
    if deployed == target:
        return Decision(False, f"Prod zaten `{short(target)}` commit'inde: deploy atlandı.")
    try:
        if not git.has_commit(deployed):
            return Decision(
                True, f"Prod'daki commit `{deployed}` repoda yok: güvenli varsayılan olarak deploy."
            )
        if git.is_ancestor(target, deployed):
            return Decision(
                False,
                f"Prod (`{short(deployed)}`) hedeften (`{short(target)}`) daha yeni: "
                "geri dönüş olmasın diye deploy atlandı.",
            )
        if not git.is_ancestor(deployed, target):
            return Decision(
                True,
                f"Prod (`{short(deployed)}`) ile hedef (`{short(target)}`) aynı geçmişte değil: "
                "güvenli varsayılan olarak deploy.",
            )
        changed = git.changed_files(deployed, target)
    except GitError as exc:
        return Decision(True, f"Git hatası ({exc}): güvenli varsayılan olarak deploy.")

    api_changes = [path for path in changed if API_PATHS.match(path)]
    span = f"`{short(deployed)}..{short(target)}`"
    if api_changes:
        listed = ", ".join(f"`{path}`" for path in api_changes[:10])
        more = f" (+{len(api_changes) - 10})" if len(api_changes) > 10 else ""
        return Decision(True, f"{span} aralığında API değişikliği var: {listed}{more}.")
    return Decision(
        False, f"{span} aralığında services/api ve deploy.yml değişmedi: deploy atlandı."
    )


def default_fetch(url: str) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"yalnızca https adresleri okunur: {url}")
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


def read_deployed_sha(api_url: str | None, fetch: Fetch) -> tuple[str | None, str]:
    """Prod'daki commit'i ve okunamadıysa nedenini döndürür."""
    if not api_url:
        return None, "RAILWAY_API_URL tanımlı değil"
    url = api_url.rstrip("/") + HEALTH_PATH
    try:
        body = json.loads(fetch(url))
    except (OSError, ValueError) as exc:
        return None, f"health okunamadı: {exc}"
    if not isinstance(body, dict):
        return None, "health okunamadı: beklenmedik yanıt"
    commit = body.get("commit")
    if not isinstance(commit, str):
        return None, "health yanıtında commit yok (null)"
    sha = commit.strip().lower()
    if not SHA_RE.match(sha):
        return None, f"health'teki commit geçerli bir SHA değil: {commit!r}"
    return sha, ""


def _sha_arg(value: str) -> str:
    sha = value.strip().lower()
    if not SHA_RE.match(sha):
        raise argparse.ArgumentTypeError(f"40 karakterlik bir commit SHA'sı bekleniyor: {value!r}")
    return sha


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    fetch: Fetch = default_fetch,
    repo: Path | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--event", required=True, help="github.event_name")
    parser.add_argument("--target", required=True, type=_sha_arg, help="deploy edilecek commit")
    args = parser.parse_args(argv)
    env = os.environ if env is None else env

    if args.event == "workflow_dispatch":
        deployed, problem = None, ""
    else:
        deployed, problem = read_deployed_sha(env.get("API_URL"), fetch)
    decision = decide(
        event=args.event, target=args.target, deployed=deployed, git=Git(repo or Path.cwd())
    )
    reason = f"{decision.reason} ({problem})" if problem else decision.reason

    print(f"api={'true' if decision.deploy else 'false'}: {reason}")
    if output := env.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as file:
            file.write(f"api={'true' if decision.deploy else 'false'}\n")
    if summary := env.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as file:
            title = "Deploy edilecek" if decision.deploy else "Deploy atlandı"
            file.write(f"### {title}\n\n{reason}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
