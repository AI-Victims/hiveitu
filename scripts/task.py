"""HiveITU görev ve paralel çalışma yöneticisi (`python scripts/task.py`).

Komutlar:
  python scripts/task.py next [--area backend|web|mobile|shared] [--module T-01]
      Bağımlılıkları tamamlanmış, kimseye atanmamış "başlanabilir" görevleri listeler.
      `gh` kurulu ve repoya bağlıysa GitHub Issues'dan, değilse `docs/backlog.json` dosyasından okur.

  python scripts/task.py status
      5 kişilik ekipte kimin hangi görevde çalıştığını gösterir.

  python scripts/task.py start <issue_no> [--worktree]
      Görevi sahiplenir, branch (veya `.worktrees/` altında izole git worktree) açar,
      issue'yu atar. PR AÇMAZ: PR'ı iş push edilince `finish-task` skill'i açar (#94).
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

ROOT = Path(__file__).resolve().parents[1]
BACKLOG_FILE = ROOT / "docs" / "backlog.json"

# Bağımlılıklar board senkronizasyonuyla aynı kurallarla okunur (#170, #172): `Depends-On:`
# satırı ya da issue formundaki `### Bağımlılıklar (Depends-On)` başlığının altındaki satır.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project_sync import parse_depends_on  # noqa: E402


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:40].rstrip("-") or "task"


def _gh_available() -> bool:
    if not shutil.which("gh"):
        return False
    res = subprocess.run(["gh", "issue", "list", "-L", "1"], cwd=ROOT, capture_output=True)
    return res.returncode == 0


def _load_local_backlog() -> list[dict[str, Any]]:
    if not BACKLOG_FILE.exists():
        return []
    data = json.loads(BACKLOG_FILE.read_text(encoding="utf-8"))
    return list(data.get("tasks", []))


def cmd_next(area: str | None, module: str | None, offline: bool) -> int:
    if not offline and _gh_available():
        res = subprocess.run(
            [
                "gh",
                "issue",
                "list",
                "--state",
                "all",
                "--limit",
                "1000",
                "--json",
                "number,title,state,assignees,labels,body",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        issues = json.loads(res.stdout)
        # `PR #157` gibi bağımlılıklar: merge edilmiş PR bitmiş sayılır (project_sync ile aynı).
        prs = subprocess.run(
            ["gh", "pr", "list", "--state", "merged", "--limit", "1000", "--json", "number"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        merged_nums = (
            {p["number"] for p in json.loads(prs.stdout)} if prs.returncode == 0 else set()
        )
        if prs.returncode != 0:
            print("[UYARI] Merge edilmiş PR'lar okunamadı; PR bağımlılıkları açık sayılıyor.")
        closed_nums = {i["number"] for i in issues if i["state"] == "CLOSED"} | merged_nums
        closed_codes = set()
        for i in issues:
            m = re.match(r"\[([A-Z]+-\d+(?:\.\d+)?)\]", i["title"])
            if m and i["state"] == "CLOSED":
                closed_codes.add(m.group(1))

        print("📋 GitHub Issues — Başlanabilir Görevler:\n")
        count = 0
        for i in sorted(issues, key=lambda x: x["number"]):
            if i["state"] != "OPEN" or i["assignees"]:
                continue
            labels = {lb["name"] for lb in i.get("labels", [])}
            if area and f"area:{area}" not in labels:
                continue
            if module and f"module:{module}" not in labels:
                continue
            dep_nums, dep_codes = parse_depends_on(i.get("body") or "")
            if any(n not in closed_nums for n in dep_nums) or any(
                c not in closed_codes for c in dep_codes
            ):
                continue
            print(f"  #{i['number']:<3} {i['title']}  [{', '.join(sorted(labels))}]")
            count += 1
        if count == 0:
            print("  Uygun açık görev bulunamadı.")
        return 0

    tasks = _load_local_backlog()
    done_ids = {t["id"] for t in tasks if t.get("status") == "done"}
    print("📋 Yerel Backlog (`docs/backlog.json`) — Başlanabilir Görevler:\n")
    print(f"  {'Kod':<8} {'Alan':<10} {'Önerilen':<8} {'AI/İnsan':<8} Başlık")
    print("  " + "-" * 78)
    for t in tasks:
        if t.get("status", "ready") != "ready":
            continue
        if area and t.get("area") != area:
            continue
        if module and t.get("module") != module:
            continue
        deps = t.get("depends_on", [])
        blocking = [d for d in deps if d not in done_ids]
        state_tag = "HAZIR" if not blocking else f"BEKLİYOR({','.join(blocking)})"
        if not blocking:
            print(
                f"  {t['id']:<8} {t['area']:<10} {t.get('owner_slot', '-'):<8} "
                f"{t.get('ai_effort', '80/20'):<8} {t['title']} [{state_tag}]"
            )
    print(
        "\n💡 Bağımlı görevleri de görmek için `docs/backlog.md` dosyasına bakın."
        "\n💡 GitHub'a aktarmak için: `python scripts/github_bootstrap.py`"
    )
    return 0


def cmd_status() -> int:
    if not _gh_available():
        print("ℹ️  `gh` CLI bağlı değil. Yerel git branch/worktree durumu:\n")
        subprocess.run(["git", "branch", "-a"], cwd=ROOT, check=False)
        subprocess.run(["git", "worktree", "list"], cwd=ROOT, check=False)
        return 0
    res = subprocess.run(
        [
            "gh",
            "issue",
            "list",
            "--state",
            "open",
            "--json",
            "number,title,assignees,labels",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    issues = json.loads(res.stdout)
    active = [i for i in issues if i.get("assignees")]
    print("👥 Aktif Görevler (Atanmış Açık Issue'lar):\n")
    for i in active:
        who = ", ".join(a["login"] for a in i["assignees"])
        print(f"  #{i['number']:<3} @{who:<18} {i['title']}")
    if not active:
        print("  Şu anda kimseye atanmış açık issue yok.")
    return 0


def cmd_start(issue_ref: str, use_worktree: bool, force: bool) -> int:
    # Branch `origin/main`'den açıldığı için değişiklikler yeni branch'e taşınamayabilir (#217).
    # Issue sahiplenilmeden önce durulur.
    dirty = _uncommitted_tracked_files()
    if dirty:
        shown = "\n".join(f"  {line}" for line in dirty[:5])
        more = f"\n  … ve {len(dirty) - 5} dosya daha" if len(dirty) > 5 else ""
        print(
            "[DUR] Çalışma ağacında commit'lenmemiş değişiklik var; commit edin ya da "
            f"'git stash' ile saklayın.\n{shown}{more}",
            file=sys.stderr,
        )
        return 1

    slug = _slugify(issue_ref)
    branch = f"feat/{slug}"

    if _gh_available() and issue_ref.isdigit():
        res = subprocess.run(
            ["gh", "issue", "view", issue_ref, "--json", "number,title,assignees,state"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if res.returncode != 0:
            print(f"[HATA] Issue #{issue_ref} bulunamadı.", file=sys.stderr)
            return 1
        info = json.loads(res.stdout)
        me = subprocess.run(
            ["gh", "api", "user", "--jq", ".login"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout.strip()
        assignees = [a["login"] for a in info.get("assignees", [])]
        if assignees and me not in assignees and not force:
            print(
                f"[DUR] Issue #{issue_ref} zaten @{', @'.join(assignees)} üzerinde! "
                "Çakışmayı önlemek için başka bir görev seçin.",
                file=sys.stderr,
            )
            return 2
        slug = _slugify(info["title"])
        branch = f"feat/{issue_ref}-{slug}"
        subprocess.run(
            [
                "gh",
                "issue",
                "edit",
                issue_ref,
                "--add-assignee",
                "@me",
                "--add-label",
                "status:in-progress",
                "--remove-label",
                "status:ready",
            ],
            cwd=ROOT,
            check=False,
        )

    fetched = subprocess.run(["git", "fetch", "origin"], cwd=ROOT, check=False).returncode == 0
    if not fetched:
        print("[UYARI] git fetch başarısız; yereldeki origin/main kullanılıyor.", file=sys.stderr)
    local = _ref_exists(f"refs/heads/{branch}")
    remote = _ref_exists(f"refs/remotes/origin/{branch}")
    wt_dir = ROOT / ".worktrees" / branch.replace("/", "-") if use_worktree else None
    if wt_dir is not None:
        wt_dir.parent.mkdir(parents=True, exist_ok=True)
    command = branch_commands(branch, local=local, remote=remote, worktree_dir=wt_dir)
    if subprocess.run(command, cwd=ROOT, check=False).returncode != 0:
        print(
            f"[HATA] Branch açılamadı (git'in mesajı yukarıda): {' '.join(command)}",
            file=sys.stderr,
        )
        return 1
    if local:
        origin_note = "yereldeki branch'ten devam (sıfırlanmadı)"
    elif remote:
        origin_note = f"origin/{branch} izleniyor"
    else:
        origin_note = "origin/main'den açıldı"
    if wt_dir is not None:
        print(f"✅ İzole worktree oluşturuldu: {wt_dir} ({origin_note})")
    else:
        print(f"✅ Branch hazır: {branch} ({origin_note})")
    print("ℹ️  PR açılmadı. Açık PR yoksa push'tan sonra: gh pr create --draft")

    return 0


def _uncommitted_tracked_files() -> list[str]:
    """Takip edilen dosyalardaki commit'lenmemiş değişiklikler (`git status --porcelain`)."""
    res = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=no"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in res.stdout.splitlines() if line.strip()]


def _ref_exists(ref: str) -> bool:
    res = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", ref], cwd=ROOT, capture_output=True
    )
    return res.returncode == 0


def branch_commands(
    branch: str, *, local: bool, remote: bool, worktree_dir: Path | None
) -> list[str]:
    """`start`'ın branch'i açan git komutu (#141).

    Yerelde varsa ona geçilir (sıfırlanmaz), yalnızca uzakta varsa izlenir, hiçbir yerde
    yoksa o anki HEAD'den değil `origin/main`'den açılır. `--no-track`: yeni branch'in
    upstream'i `origin/main` olmaz; ilk push `git push -u origin HEAD` ile yapılır.
    """
    if worktree_dir is not None:
        add = ["git", "worktree", "add"]
        if local:
            return [*add, str(worktree_dir), branch]
        if remote:
            return [*add, "--track", "-b", branch, str(worktree_dir), f"origin/{branch}"]
        return [*add, "--no-track", "-b", branch, str(worktree_dir), "origin/main"]
    if local:
        return ["git", "checkout", branch]
    if remote:
        return ["git", "checkout", "--track", "-b", branch, f"origin/{branch}"]
    return ["git", "checkout", "--no-track", "-b", branch, "origin/main"]


def main() -> int:
    parser = argparse.ArgumentParser(description="HiveITU görev yöneticisi")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_next = sub.add_parser("next", help="Başlanabilir görevleri listele")
    p_next.add_argument("--area", choices=["backend", "web", "mobile", "shared", "infra", "qa"])
    p_next.add_argument("--module", help="Ör. F, T-01, T-06, Q")
    p_next.add_argument("--offline", action="store_true", help="Her zaman docs/backlog.json kullan")

    sub.add_parser("status", help="Takımda kimin ne üzerinde çalıştığını göster")

    p_start = sub.add_parser("start", help="Görevi sahiplen ve branch/worktree aç")
    p_start.add_argument("issue", help="Issue numarası (ör. 14) veya görev kodu (ör. T-02.1)")
    p_start.add_argument("--worktree", action="store_true", help="İzole git worktree aç")
    p_start.add_argument("--force", action="store_true", help="Atanmış olsa bile zorla devral")

    args = parser.parse_args()
    if args.cmd == "next":
        return cmd_next(args.area, args.module, args.offline)
    if args.cmd == "status":
        return cmd_status()
    if args.cmd == "start":
        return cmd_start(args.issue, args.worktree, args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
