"""`docs/backlog.json` içindeki etiketleri ve görevleri GitHub Issues'a aktarır.

Kullanım:
  python scripts/github_bootstrap.py --dry-run   # Ne oluşturulacağını önizle
  python scripts/github_bootstrap.py             # Etiketleri ve issue'ları GitHub'da oluştur
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

ROOT = Path(__file__).resolve().parents[1]
BACKLOG_FILE = ROOT / "docs" / "backlog.json"

LABELS: list[tuple[str, str, str]] = [
    ("status:ready", "0e8a16", "Bağımlılıkları hazır, sahiplenilebilir"),
    ("status:in-progress", "fbca04", "Üzerinde çalışılıyor"),
    ("status:review", "1d76db", "PR açıldı, incelemede"),
    ("status:blocked", "d93f0b", "Bağımlılık veya karar bekliyor"),
    ("area:backend", "5319e7", "services/api (FastAPI, DB, AI)"),
    ("area:web", "006b75", "apps/web (React, Vite, MUI)"),
    ("area:mobile", "0052cc", "apps/mobile (Expo, React Native)"),
    ("area:shared", "bfd4f2", "packages/shared & packages/tokens"),
    ("area:infra", "cfd3d7", "Docker, CI/CD, Railway"),
    ("area:qa", "e99695", "E2E, yük testi, güvenlik, saha testi"),
    ("type:contract", "d4c5f9", "OpenAPI sözleşme değişikliği"),
    ("type:bug", "d73a4a", "Hata düzeltmesi"),
    ("ai-effort:80-20", "c2e0c6", "%80 AI / %20 İnsan (Kod & Test)"),
    ("ai-effort:50-50", "fef2c0", "%50 AI / %50 İnsan (Rapor, UI/UX, Değerlendirme)"),
    ("ai-effort:25-75", "f9d0c4", "%25 AI / %75 İnsan (Release hazırlığı)"),
    ("ai-effort:0-100", "e6e6e6", "%0 AI / %100 İnsan (PM, TA, Saha testi)"),
]


def render_issue_body(task: dict, code_to_num: dict[str, int]) -> str:
    deps = task.get("depends_on", [])
    if deps:
        dep_refs = [f"#{code_to_num[d]} ({d})" if d in code_to_num else d for d in deps]
        dep_line = ", ".join(dep_refs)
    else:
        dep_line = "Yok"

    scope_lines = "\n".join(f"- `{p}`" for p in task.get("scope", []))
    acc_lines = "\n".join(f"- [ ] {a}" for a in task.get("acceptance", []))

    return (
        f"### Amaç\n{task['goal']}\n\n"
        f"- **Modül:** `{task['module']}`\n"
        f"- **Alan:** `{task['area']}`\n"
        f"- **Önerilen Ekip Rolü:** `{task.get('owner_slot', '-')}`\n"
        f"- **AI-Effort:** `{task.get('ai_effort', '80/20')}`\n"
        f"- **Depends-On:** {dep_line}\n\n"
        f"### Kapsam (Scope — yalnızca bu yollara dokunulabilir)\n{scope_lines}\n\n"
        f"### Kabul Kriterleri\n{acc_lines}\n"
        f"- [ ] `python scripts/verify.py` yeşil ve PR'da AI Kullanım Raporu dolduruldu\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="GitHub etiket ve backlog oluşturucu")
    parser.add_argument("--dry-run", action="store_true", help="GitHub'a yazmadan önizle")
    args = parser.parse_args()

    data = json.loads(BACKLOG_FILE.read_text(encoding="utf-8"))
    tasks = data["tasks"]
    modules = sorted({t["module"] for t in tasks})
    all_labels = LABELS + [(f"module:{m}", "ededed", f"Modül {m}") for m in modules]

    print(f"🏷️  {len(all_labels)} etiket ve 📋 {len(tasks)} görev hazırlandı.")
    if args.dry_run:
        sample = tasks[0]
        print("\n--- Örnek Issue Gövdesi ---\n")
        print(f"Başlık: [{sample['id']}] {sample['title']}")
        print(render_issue_body(sample, {}))
        return 0

    for name, color, desc in all_labels:
        subprocess.run(
            ["gh", "label", "create", name, "--color", color, "--description", desc, "--force"],
            cwd=ROOT,
            check=True,
        )

    code_to_num: dict[str, int] = {}
    for task in tasks:
        title = f"[{task['id']}] {task['title']}"
        body = render_issue_body(task, code_to_num)
        effort_label = f"ai-effort:{task.get('ai_effort', '80/20').replace('/', '-')}"
        labels = [
            "status:ready",
            f"area:{task['area']}",
            f"module:{task['module']}",
            effort_label,
        ]
        res = subprocess.run(
            ["gh", "issue", "create", "--title", title, "--body", body, "--label", ",".join(labels)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        url = res.stdout.strip().splitlines()[-1]
        num = int(url.rstrip("/").split("/")[-1])
        code_to_num[task["id"]] = num
        print(f"  Oluşturuldu: #{num} -> {title}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
