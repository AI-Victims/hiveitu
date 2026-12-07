"""HiveITU AI Token & Efor Takip Aracı (`scripts/ai_usage_report.py`).

Hocanın duyurusundaki kuralları uygular:
1. `--setup-logs`: `~/.claude/settings.json` içine `"cleanupPeriodDays": 365` ekler (30 günlük silmeyi engeller).
2. `--check-env PR_BODY` / `--check-file`: CI'da PR açıklamasındaki AI Kullanım Raporunu doğrular.
   - Tahmini (`~50k`) değerleri reddeder; `ccusage` / `tokscale` / `online` kaynaklı tam sayı zorunlu kılar.
3. `log`: YALNIZCA PR'ı olmayan AI kullanımını (rapor, wireframe, araştırma, AI destekli PR incelemesi)
   `docs/ai-sessions.json` ve `docs/AI_USAGE_REPORT.md` dosyalarına kaydeder. PR'lı işlerin token'ı
   PR açıklamasındaki tabloda kalır; JSON'a da yazılırsa `--summary` onu iki kez sayar (#76).
4. `--import-ccusage <dosya.json>`: `npx ccusage@latest session --json` çıktısından YALNIZCA bu projeye
   (`hiveitu` veya `SoftwareEng-ai-magdurlari`) ait oturumları filtreler; diğer projeleri hariç tutar.
5. `--summary [--repo owner/repo]`: Merge edilmiş PR'ların tablolarını ve `docs/ai-sessions.json`'daki
   PR'sız kayıtları toplayıp tek özet üretir.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

ROOT = Path(__file__).resolve().parents[1]
SESSIONS_JSON = ROOT / "docs" / "ai-sessions.json"
REPORT_MD = ROOT / "docs" / "AI_USAGE_REPORT.md"

PROJECT_KEYWORDS = ("hiveitu", "softwareeng-ai-magdurlari")

# Raporun başlığındaki kural satırı. Şablonda olmalı; yoksa her `log` çalıştırması siler (#76).
LOG_RETENTION_LINE = (
    "> - **Log Saklama Kuralı:** Tüm ekip üyelerinde `~/.claude/settings.json` içinde "
    '`"cleanupPeriodDays": 365` aktiftir (`python scripts/ai_usage_report.py --setup-logs`).'
)

REQUIRED_FIELDS = [
    "AI Aracı",
    "Model",
    "Ölçüm Kaynağı",
    "Proje Filtresi Doğrulaması",
    "Token Kullanımı (toplam)",
    "İnsan İnceleme Süresi (dk)",
    "Hedef AI / İnsan Oranı",
    "İnceleyen İnsan Onayı",
]


def setup_claude_logs() -> int:
    """~/.claude/settings.json dosyasına cleanupPeriodDays: 365 ekler."""
    claude_dir = Path.home() / ".claude"
    settings_path = claude_dir / "settings.json"
    claude_dir.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {}
    if settings_path.exists():
        try:
            data = json.loads(settings_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"[UYARI] {settings_path} geçerli JSON değil, yedeklenip yenileniyor.")
            settings_path.rename(settings_path.with_suffix(".json.bak"))

    old_val = data.get("cleanupPeriodDays")
    data["cleanupPeriodDays"] = 365
    settings_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"✅ Claude Code log saklama süresi ayarlandı: {settings_path}")
    print(f"   cleanupPeriodDays: {old_val!r} -> 365 (Loglar 1 yıl boyunca silinmeyecek)")
    return 0


def parse_ai_table(body: str) -> dict[str, str]:
    clean = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    result: dict[str, str] = {}
    for line in clean.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) >= 2:
            result[parts[0]] = parts[1]
    return result


def validate_pr_body(body: str) -> list[str]:
    errors: list[str] = []
    fields = parse_ai_table(body)
    for req in REQUIRED_FIELDS:
        val = fields.get(req, "").strip()
        if not val or val in ("-", "TODO", "TBD"):
            errors.append(f"Eksik veya boş AI raporu alanı: '{req}'")

    source = fields.get("Ölçüm Kaynağı", "").lower()
    if source and not any(k in source for k in ("ccusage", "tokscale", "online", "dashboard", "yok")):
        errors.append(
            "'Ölçüm Kaynağı' alanında 'ccusage', 'tokscale' veya 'Online Usage Page' belirtilmelidir."
        )

    tokens = fields.get("Token Kullanımı (toplam)", "").strip()
    if tokens:
        if "~" in tokens or re.search(r"\d+\s*k\b", tokens.lower()):
            errors.append(
                "'Token Kullanımı (toplam)' alanında '~' veya 'k' gibi yaklaşık değer kullanmayın; "
                "ccusage / tokscale / online usage sayfasındaki tam sayıyı yazın (ör. 142770)."
            )
        elif not re.fullmatch(r"[\d,._\s]+", tokens):
            errors.append(
                f"'Token Kullanımı (toplam)' yalnızca tam sayı olmalıdır (girilen: '{tokens}')."
            )

    minutes = fields.get("İnsan İnceleme Süresi (dk)", "")
    if minutes and not re.search(r"\d+", minutes):
        errors.append("'İnsan İnceleme Süresi (dk)' sayısal bir değer içermelidir (ör. 25).")

    return errors


def _parse_int(raw: str) -> int:
    digits = re.sub(r"[^\d]", "", raw or "")
    return int(digits) if digits else 0


def _load_sessions() -> list[dict[str, Any]]:
    if not SESSIONS_JSON.exists():
        return []
    data = json.loads(SESSIONS_JSON.read_text(encoding="utf-8"))
    return list(data.get("sessions", []))


def _save_sessions(sessions: list[dict[str, Any]]) -> None:
    SESSIONS_JSON.parent.mkdir(parents=True, exist_ok=True)
    SESSIONS_JSON.write_text(
        json.dumps({"project": "HiveITU", "sessions": sessions}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )


def render_markdown_report(sessions: list[dict[str, Any]]) -> None:
    total_in = sum(int(s.get("input_tokens", 0)) for s in sessions)
    total_out = sum(int(s.get("output_tokens", 0)) for s in sessions)
    total_all = sum(int(s.get("total_tokens", 0)) for s in sessions)
    total_min = sum(int(s.get("review_minutes", 0)) for s in sessions)

    lines = [
        "# 📊 HiveITU — Şeffaf AI Token ve İnsan İnceleme Süresi Raporu",
        "",
        "> Bu dosya hem özel geliştirme repomuz (`hiveitu`) hem de hocanın izlediği resmi ders repomuz",
        "> (`SoftwareEng-ai-magdurlari`) üzerinde her görev/oturum sonunda güncellenir.",
        "> - **Ölçüm Araçları:** [`ccusage`](https://ccusage.com/) / [`tokscale`](https://github.com/junhoyeo/tokscale) / Online Account Usage",
        "> - **Kapsam Kuralı:** Yalnızca bu dersin projesine (`hiveitu` / `SoftwareEng-ai-magdurlari`) ait oturumlar dahil edilmiştir; diğer ders/kişisel projeler filtrelenerek hariç tutulmuştur.",
        LOG_RETENTION_LINE,
        "",
        "## 1. Genel Toplam",
        "",
        f"- **Kayıtlı Oturum / Görev Sayısı:** `{len(sessions)}`",
        f"- **Toplam Input + Cache Token:** `{total_in:,}`",
        f"- **Toplam Output Token:** `{total_out:,}`",
        f"- **Genel Toplam Token:** `{total_all:,}`",
        f"- **Toplam İnsan İnceleme Süresi:** `{total_min}` dk",
        "",
        "## 2. Görev / Oturum Bazlı Ayrıntılı Kayıtlar",
        "",
        "| Tarih | Üye | Görev / Issue | AI Aracı & Model | Kaynak | AI/İnsan | Input+Cache | Output | Toplam Token | İnceleme (dk) |",
        "|---|---|---|---|---|---|---:|---:|---:|---:|",
    ]
    for s in sessions:
        lines.append(
            f"| {s.get('date', '-')} | {s.get('member', '-')} | {s.get('task', '-')} | "
            f"{s.get('tool', '-')} ({s.get('model', '-')}) | {s.get('source', '-')} | "
            f"{s.get('ratio', '80/20')} | {int(s.get('input_tokens', 0)):,} | "
            f"{int(s.get('output_tokens', 0)):,} | **{int(s.get('total_tokens', 0)):,}** | "
            f"{int(s.get('review_minutes', 0))} |"
        )

    lines.append("")
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def log_session(args: argparse.Namespace) -> int:
    sessions = _load_sessions()
    total = args.total_tokens if args.total_tokens is not None else (args.input_tokens + args.output_tokens)
    entry = {
        "date": args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "member": args.member,
        "task": args.task,
        "tool": args.tool,
        "model": args.model,
        "source": args.source,
        "ratio": args.ratio,
        "input_tokens": args.input_tokens,
        "output_tokens": args.output_tokens,
        "total_tokens": total,
        "review_minutes": args.review_minutes,
    }
    sessions.append(entry)
    _save_sessions(sessions)
    render_markdown_report(sessions)
    print(f"✅ Oturum kaydedildi ve {REPORT_MD.relative_to(ROOT)} güncellendi (Toplam: {total:,} token).")
    return 0


def import_ccusage(path: Path) -> int:
    raw = json.loads(path.read_text(encoding="utf-8"))
    items = raw.get("sessions") or raw.get("blocks") or (raw if isinstance(raw, list) else [])
    matched = []
    for item in items:
        proj = str(item.get("project") or item.get("projectPath") or item.get("sessionId") or "").lower()
        if any(k in proj for k in PROJECT_KEYWORDS):
            matched.append(item)

    print(f"🔍 Toplam {len(items)} oturum tarandı; yalnızca bu projeye ait {len(matched)} oturum seçildi:\n")
    tot = 0
    for m in matched:
        inp = int(m.get("inputTokens", 0)) + int(m.get("cacheCreationTokens", 0)) + int(m.get("cacheReadTokens", 0))
        out = int(m.get("outputTokens", 0))
        t = int(m.get("totalTokens", inp + out))
        tot += t
        sid = m.get("sessionId") or m.get("id") or "-"
        print(f"  - Oturum: {sid} | Input+Cache: {inp:,} | Output: {out:,} | Toplam: {t:,}")
    print(f"\n📊 Seçilen Proje Oturumları Genel Toplamı: {tot:,} token")
    return 0


def summary_from_gh(repo: str | None) -> int:
    cmd = ["gh", "pr", "list", "--state", "merged", "--limit", "300", "--json", "number,title,author,body"]
    if repo:
        cmd.extend(["--repo", repo])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        print("[UYARI] `gh pr list` çalıştırılamadı, yerel `docs/ai-sessions.json` özeti gösteriliyor.")
        sessions = _load_sessions()
        render_markdown_report(sessions)
        print(REPORT_MD.read_text(encoding="utf-8"))
        return 0

    prs = json.loads(res.stdout)
    print(build_summary(prs, _load_sessions(), repo))
    return 0


def build_summary(prs: list[dict[str, Any]], sessions: list[dict[str, Any]], repo: str | None) -> str:
    """PR tablolarını ve `ai-sessions.json`'daki PR'sız kayıtları tek özette toplar.

    JSON yalnızca PR'ı olmayan AI kullanımını tutar (#76); PR'lı işler PR tablolarından sayılır.
    """
    pr_tokens = 0
    pr_minutes = 0
    lines = [
        f"# 📊 GitHub PR AI Kullanım Raporu ({repo or 'varsayılan repo'})",
        "",
        "## 1. PR'lar",
        "",
        "| PR | Başlık | Geliştirici | AI Aracı | Kaynak | Oran | Token | İnceleme (dk) |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for pr in prs:
        fields = parse_ai_table(pr.get("body") or "")
        tok = _parse_int(fields.get("Token Kullanımı (toplam)", "0"))
        mins = _parse_int(fields.get("İnsan İnceleme Süresi (dk)", "0"))
        pr_tokens += tok
        pr_minutes += mins
        author = pr.get("author", {}).get("login", "-")
        tool = fields.get("AI Aracı", "-")
        src = fields.get("Ölçüm Kaynağı", "-")
        ratio = fields.get("Hedef AI / İnsan Oranı", "-")
        lines.append(
            f"| #{pr['number']} | {pr['title']} | @{author} | {tool} | {src} | {ratio} | {tok:,} | {mins} |"
        )

    log_tokens = sum(int(s.get("total_tokens", 0)) for s in sessions)
    log_minutes = sum(int(s.get("review_minutes", 0)) for s in sessions)
    lines += [
        "",
        "## 2. PR'sız Kullanım (`docs/ai-sessions.json`)",
        "",
        "| Tarih | Üye | Görev | AI Aracı | Kaynak | Oran | Token | İnceleme (dk) |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for s in sessions:
        lines.append(
            f"| {s.get('date', '-')} | {s.get('member', '-')} | {s.get('task', '-')} | "
            f"{s.get('tool', '-')} | {s.get('source', '-')} | {s.get('ratio', '-')} | "
            f"{int(s.get('total_tokens', 0)):,} | {int(s.get('review_minutes', 0))} |"
        )

    lines += [
        "",
        f"**PR:** {len(prs)} · {pr_tokens:,} token · {pr_minutes} dk",
        f"**PR'sız kayıt:** {len(sessions)} · {log_tokens:,} token · {log_minutes} dk",
        f"**Genel Toplam:** {pr_tokens + log_tokens:,} token · {pr_minutes + log_minutes} dk",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="HiveITU AI Token & Efor Takip Aracı")
    parser.add_argument("--setup-logs", action="store_true", help="~/.claude/settings.json içine cleanupPeriodDays: 365 ekle")
    parser.add_argument("--check-env", help="PR gövdesini belirtilen ortam değişkeninden oku ve doğrula")
    parser.add_argument("--check-file", type=Path, help="PR gövdesini dosyadan oku ve doğrula")
    parser.add_argument("--summary", action="store_true", help="Merge edilmiş PR'lardan ve yerel kayıtlardan özet üret")
    parser.add_argument("--repo", help="Özet için hedef GitHub reposu (ör. itu-itis23-bastugy22/SoftwareEng-ai-magdurlari)")
    parser.add_argument("--import-ccusage", type=Path, help="ccusage JSON çıktısından sadece bu projenin oturumlarını filtrele")

    sub = parser.add_subparsers(dest="subcmd")
    p_log = sub.add_parser("log", help="PR'ı olmayan bir AI kullanımını docs/AI_USAGE_REPORT.md içine kaydet")
    p_log.add_argument("--member", required=True, help="Ör. M-02 (@itu-itis22-saglamc22)")
    p_log.add_argument("--task", required=True, help="Ör. #2 veya F-01 veya Wireframe Tasarımı")
    p_log.add_argument("--tool", required=True, help="Ör. Claude Code (AI-01) veya Antigravity (AI-02)")
    p_log.add_argument("--model", required=True, help="Ör. claude-sonnet-4-6")
    p_log.add_argument("--source", default="ccusage", help="ccusage | tokscale | Online Usage Page")
    p_log.add_argument("--ratio", default="80/20", help="80/20 | 50/50 | 25/75 | 0/100")
    p_log.add_argument("--input-tokens", type=int, default=0)
    p_log.add_argument("--output-tokens", type=int, default=0)
    p_log.add_argument("--total-tokens", type=int, default=None)
    p_log.add_argument("--review-minutes", type=int, required=True)
    p_log.add_argument("--date", default=None)

    args = parser.parse_args()

    if args.setup_logs:
        return setup_claude_logs()
    if args.import_ccusage:
        return import_ccusage(args.import_ccusage)
    if args.subcmd == "log":
        return log_session(args)
    if args.summary:
        return summary_from_gh(args.repo)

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
