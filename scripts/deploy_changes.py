"""Prod'a deploy gerekiyor mu? (`deploy.yml` → `changes` job'u, #88; web: #243).

Her servis için ayrı karar verilir: `api` ve `web`. Prod'da çalışan commit API'de
`/api/v1/health`, web'de `/version.json` yanıtındaki `commit` alanından okunur ve deploy edilecek
commit (hedef) ile arasındaki farka bakılır. Art arda merge'lerde ortadaki bir deploy iptal edilse
bile API değişikliği bir sonraki çalışmada yakalanır (Yusuf'un #87 incelemesi, bulgu 1).

Karar:
- Elle tetikleme (`workflow_dispatch`) → istenen servis (`--requested all|api|web`) her zaman
  deploy edilir, diğeri atlanır.
- Prod'daki SHA okunamıyor (adres yok, ulaşılamıyor, `commit` null ya da geçersiz), repoda yok,
  geçmiş ayrılmış ya da git hata verdi → deploy (güvenli varsayılan).
- Prod zaten hedefte ya da hedeften daha yeni → atla (geri dönüş olmasın).
- Prod hedefin atası → `<prod>..<hedef>` aralığında servisin yolları değiştiyse deploy,
  değişmediyse atla. API: `services/api/`. Web: `apps/web/Dockerfile`'ın kopyaladığı her şey
  (`apps/web/`, `packages/shared/`, `packages/tokens/`, kökteki `package.json`, `pnpm-lock.yaml`,
  `pnpm-workspace.yaml`). İkisinde de `deploy.yml`.

Kullanım (Actions):
    API_URL=https://... python scripts/deploy_changes.py --event workflow_run --target <sha>
    WEB_URL=https://... python scripts/deploy_changes.py --service web --event ... --target <sha>
Sonuç `GITHUB_OUTPUT`'a `<servis>=true|false` olarak, gerekçe `GITHUB_STEP_SUMMARY`'ye yazılır.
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
WEB_PATHS = re.compile(
    r"^(apps/web/|packages/shared/|packages/tokens/"
    r"|(package\.json|pnpm-lock\.yaml|pnpm-workspace\.yaml|\.github/workflows/deploy\.yml)$)"
)
HEALTH_PATH = "/api/v1/health"
TIMEOUT_SECONDS = 10

Fetch = Callable[[str], bytes]


class GitError(Exception):
    """Git komutu beklenmedik şekilde başarısız oldu."""


class Decision(NamedTuple):
    deploy: bool
    reason: str


class Service(NamedTuple):
    paths: re.Pattern[str]
    health_path: str  # prod'daki commit'in okunduğu yol (`commit` alanı)
    source: str  # mesajlarda o yolun adı
    url_var: str  # adresin geldiği repo değişkeni (mesajlar için)
    env_var: str  # betiğe adresin verildiği ortam değişkeni
    described: str  # "değişmedi" mesajında yolların özeti


SERVICES = {
    "api": Service(
        API_PATHS, HEALTH_PATH, "health", "RAILWAY_API_URL", "API_URL", "services/api ve deploy.yml"
    ),
    "web": Service(
        WEB_PATHS,
        "/version.json",
        "version.json",
        "RAILWAY_WEB_URL",
        "WEB_URL",
        "apps/web, packages/shared, packages/tokens, pnpm dosyaları ve deploy.yml",
    ),
}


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


def decide(
    *,
    event: str,
    target: str,
    deployed: str | None,
    git: Git,
    service: str = "api",
    requested: str = "all",
) -> Decision:
    if event == "workflow_dispatch":
        if requested not in ("all", service):
            return Decision(False, f"Workflow elle tetiklendi, yalnızca `{requested}` istendi.")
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

    config = SERVICES[service]
    relevant = [path for path in changed if config.paths.match(path)]
    span = f"`{short(deployed)}..{short(target)}`"
    if relevant:
        listed = ", ".join(f"`{path}`" for path in relevant[:10])
        more = f" (+{len(relevant) - 10})" if len(relevant) > 10 else ""
        return Decision(True, f"{span} aralığında {service} değişikliği var: {listed}{more}.")
    return Decision(False, f"{span} aralığında {config.described} değişmedi: deploy atlandı.")


def default_fetch(url: str) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"yalnızca https adresleri okunur: {url}")
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


def read_deployed_sha(
    base_url: str | None, fetch: Fetch, *, service: str = "api"
) -> tuple[str | None, str]:
    """Prod'daki commit'i ve okunamadıysa nedenini döndürür."""
    config = SERVICES[service]
    if not base_url:
        return None, f"{config.url_var} tanımlı değil"
    source = config.source
    url = base_url.rstrip("/") + config.health_path
    try:
        body = json.loads(fetch(url))
    except (OSError, ValueError) as exc:
        return None, f"{source} okunamadı: {exc}"
    if not isinstance(body, dict):
        return None, f"{source} okunamadı: beklenmedik yanıt"
    commit = body.get("commit")
    if not isinstance(commit, str):
        return None, f"{source} yanıtında commit yok (null)"
    sha = commit.strip().lower()
    if not SHA_RE.match(sha):
        return None, f"{source} içindeki commit geçerli bir SHA değil: {commit!r}"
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
    parser.add_argument("--service", choices=sorted(SERVICES), default="api")
    parser.add_argument("--event", required=True, help="github.event_name")
    parser.add_argument(
        "--requested",
        choices=["all", *sorted(SERVICES)],
        default="all",
        help="elle tetiklemede deploy edilecek servis",
    )
    parser.add_argument("--target", required=True, type=_sha_arg, help="deploy edilecek commit")
    args = parser.parse_args(argv)
    env = os.environ if env is None else env

    service = args.service
    if args.event == "workflow_dispatch":
        deployed, problem = None, ""
    else:
        deployed, problem = read_deployed_sha(
            env.get(SERVICES[service].env_var), fetch, service=service
        )
    decision = decide(
        event=args.event,
        target=args.target,
        deployed=deployed,
        git=Git(repo or Path.cwd()),
        service=service,
        requested=args.requested,
    )
    reason = f"{decision.reason} ({problem})" if problem else decision.reason
    value = "true" if decision.deploy else "false"

    print(f"{service}={value}: {reason}")
    if output := env.get("GITHUB_OUTPUT"):
        with open(output, "a", encoding="utf-8") as file:
            file.write(f"{service}={value}\n")
    if summary := env.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as file:
            title = "Deploy edilecek" if decision.deploy else "Deploy atlandı"
            file.write(f"### {service}: {title}\n\n{reason}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
