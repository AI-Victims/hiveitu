"""PR açıklamalarındaki zorunlu AI Kullanım Raporu'nu doğrular ve özetler.

Kullanım:
  python scripts/ai_usage_report.py --check-env PR_BODY     # CI'da PR gövdesini doğrular
  python scripts/ai_usage_report.py --check-file body.md    # Dosyadan PR gövdesini doğrular
  python scripts/ai_usage_report.py --summary               # Merge edilmiş PR'lardan özet rapor üretir
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

REQUIRED_FIELDS = [
    "AI Aracı",
    "Model",
    "Token Kullanımı (toplam)",
    "İnsan İnceleme Süresi (dk)",
    "Hedef AI / İnsan Oranı",
    "İnceleyen İnsan Onayı",
]


def parse_ai_table(body: str) -> dict[str, str]:
    clean = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    result: dict[str, str] = {}
    for line in clean.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) >= 2 and parts[0] in REQUIRED_FIELDS:
            result[parts[0]] = parts[1]
    return result


def validate_pr_body(body: str) -> list[str]:
    errors: list[str] = []
    fields = parse_ai_table(body)
    for req in REQUIRED_FIELDS:
        val = fields.get(req, "").strip()
        if not val or val in ("-", "TODO", "TBD"):
            errors.append(f"Eksik veya boş AI raporu alanı: '{req}'")

    minutes = fields.get("İnsan İnceleme Süresi (dk)", "")
    if minutes and not re.search(r"\d+", minutes):
        errors.append("'İnsan İnceleme Süresi (dk)' sayısal bir değer içermelidir (ör. 20).")

    tokens = fields.get("Token Kullanımı (toplam)", "")
    if tokens and not re.search(r"\d+", tokens):
        errors.append("'Token Kullanımı (toplam)' sayısal bir değer içermelidir (ör. 45000 veya ~45k).")

    return errors


def _parse_number(raw: str) -> int:
    raw = raw.lower().replace(",", "").replace(".", "").strip()
    m = re.search(r"(\d+)\s*(k)?", raw)
    if not m:
        return 0
    val = int(m.group(1))
    return val * 1000 if m.group(2) == "k" else val


def summary_from_gh() -> int:
    res = subprocess.run(
        ["gh", "pr", "list", "--state", "merged", "--limit", "300", "--json", "number,title,author,body"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if res.returncode != 0:
        print("[HATA] `gh pr list` çalıştırılamadı.", file=sys.stderr)
        return 1
    prs = json.loads(res.stdout)
    total_tokens = 0
    total_minutes = 0
    print("# 📊 HiveITU AI Kullanım ve İnceleme Raporu\n")
    print("| PR | Başlık | Geliştirici | AI Aracı | Oran | Token | İnceleme (dk) |")
    print("|---|---|---|---|---|---:|---:|")
    for pr in prs:
        fields = parse_ai_table(pr.get("body") or "")
        tok = _parse_number(fields.get("Token Kullanımı (toplam)", "0"))
        mins = _parse_number(fields.get("İnsan İnceleme Süresi (dk)", "0"))
        total_tokens += tok
        total_minutes += mins
        author = pr.get("author", {}).get("login", "-")
        tool = fields.get("AI Aracı", "-")
        ratio = fields.get("Hedef AI / İnsan Oranı", "-")
        print(f"| #{pr['number']} | {pr['title']} | @{author} | {tool} | {ratio} | {tok:,} | {mins} |")
    print(f"\n**Toplam PR:** {len(prs)} · **Toplam Token:** {total_tokens:,} · **Toplam İnsan İnceleme Süresi:** {total_minutes} dk")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Kullanım Raporu doğrulayıcı ve özetleyici")
    parser.add_argument("--check-env", help="PR gövdesini belirtilen ortam değişkeninden oku ve doğrula")
    parser.add_argument("--check-file", type=Path, help="PR gövdesini dosyadan oku ve doğrula")
    parser.add_argument("--summary", action="store_true", help="Merge edilmiş PR'lardan özet tablo üret")
    args = parser.parse_args()

    if args.summary:
        return summary_from_gh()

    body = ""
    if args.check_env:
        body = os.environ.get(args.check_env, "")
    elif args.check_file:
        body = args.check_file.read_text(encoding="utf-8")
    else:
        parser.print_help()
        return 1

    errors = validate_pr_body(body)
    if errors:
        for e in errors:
            print(f"::error::{e}", file=sys.stderr)
        return 1
    print("✅ AI Kullanım Raporu geçerli.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
