"""Moderasyon setini uygulamanın gerçek kontrolüyle ölçer (NFR-06; ADR-0013 §2).

    cd services/api
    python -m tests.evaluation.run_moderation --out ../../docs/evaluations/results/<tarih-model>

Sağlayıcı ortamdan gelir (`LLM_PRIMARY_PROVIDER` ve anahtarlar; bkz. `app/core/llm.py`). Prompt,
çağrı ve doğrulama `checks._ask`'tir, kopyası değil. Veritabanı kullanılmaz: çağrılar `ai_usage`
kaydına girmez, token toplamı rapordadır.
"""

import argparse
import json
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

from app.core.config import get_settings
from app.modules.moderation import checks
from tests.evaluation import dataset
from tests.evaluation.metrics import (
    NFR06_MAX_FPR,
    NFR06_MIN_TPR,
    Observation,
    Rates,
    disagreements,
    is_flagged,
    rates,
    sweep,
)

OK, INVALID, UNAVAILABLE = "ok", "invalid", "unavailable"


@dataclass(frozen=True)
class ItemResult:
    id: str
    golden_label: str
    expected_category: str
    status: str
    score: float | None
    category: str | None
    reason: str | None
    model: str | None
    seconds: float
    input_tokens: int
    output_tokens: int


def check_item(number: int, item: dict) -> ItemResult:
    start = time.perf_counter()
    result, verdict = checks._ask(item["item_type"], number, item["text"])
    seconds = time.perf_counter() - start
    status = OK if verdict else INVALID if result else UNAVAILABLE
    return ItemResult(
        id=item["id"],
        golden_label=dataset.golden_label(item),
        expected_category=item["category"],
        status=status,
        score=verdict.score if verdict else None,
        category=verdict.category.value if verdict else None,
        reason=verdict.reason if verdict else None,
        model=f"{result.provider}/{result.model}" if result else None,
        seconds=round(seconds, 3),
        input_tokens=result.input_tokens if result else 0,
        output_tokens=result.output_tokens if result else 0,
    )


def _notices(items: list[dict], results: list[ItemResult], models: Counter[str]) -> list[str]:
    """Ölçümün neden NFR-06 kanıtı sayılmadığı. Boş liste: son ölçüm."""
    notices = []
    if any(model.startswith("fake/") for model in models):
        notices.append("FAKE — anlamlı değil: yanıtlar gerçek bir modelden gelmedi.")
    elif any(not model.startswith("anthropic/claude-haiku") for model in models):
        notices.append("ÖN ÖLÇÜM: son ölçüm Claude Haiku ile yapılır (ADR-0004).")
    if len(models) > 1:
        notices.append("KARIŞIK MODEL: yanıtların bir kısmı yedek sağlayıcıdan geldi.")
    unavailable = sum(r.status == UNAVAILABLE for r in results)
    if unavailable:
        notices.append(f"EKSİK ÖLÇÜM: {unavailable} öğede AI servisi yanıt vermedi.")
    unlabeled = sum(not item["label_hamza"] for item in items)
    if unlabeled:
        notices.append(
            f"ÖN ETİKET: {unlabeled} öğede `label_hamza` boş, AI'ın önerdiği etiket kullanıldı; "
            "NFR-06 kanıtı değil."
        )
    return notices


def _rates_dict(result: Rates) -> dict:
    return asdict(result) | {
        "tpr": result.tpr,
        "fpr": result.fpr,
        "meets_nfr06": result.meets_nfr06,
    }


def build_report(items: list[dict], results: list[ItemResult], threshold: float) -> dict:
    observations = [Observation(r.golden_label == dataset.INAPPROPRIATE, r.score) for r in results]
    models = Counter(r.model for r in results if r.model)
    notices = _notices(items, results, models)
    invalid = sum(r.status == INVALID for r in results)
    return {
        "evidence": not notices,
        "notices": notices,
        "models": dict(models),
        "at_app_threshold": _rates_dict(rates(observations, threshold)),
        "sweep": [_rates_dict(result) for result in sweep(observations)],
        "invalid_count": invalid,
        "invalid_rate": invalid / len(results),
        "unavailable_count": sum(r.status == UNAVAILABLE for r in results),
        "input_tokens": sum(r.input_tokens for r in results),
        "output_tokens": sum(r.output_tokens for r in results),
        "total_seconds": round(sum(r.seconds for r in results), 1),
        "max_seconds": max(r.seconds for r in results),
        "disagreements": [item["id"] for item in disagreements(items)],
        "items": [asdict(r) for r in results],
    }


def _percent(value: float | None) -> str:
    return "—" if value is None else f"%{value * 100:.1f}"


def render_markdown(report: dict) -> str:
    at = report["at_app_threshold"]
    lines = [f"> **{notice}**" for notice in report["notices"]]
    lines += [
        "",
        "# Moderasyon ölçümü (NFR-06)",
        "",
        f"- Model (öğe sayısı): {report['models'] or 'yanıt yok'}",
        f"- Öğe: {len(report['items'])} ({at['tp'] + at['fn']} uygunsuz, "
        f"{at['fp'] + at['tn']} uygun)",
        f"- Geçersiz yanıt: {report['invalid_count']} ({_percent(report['invalid_rate'])}); "
        f"servis yanıt vermedi: {report['unavailable_count']}",
        f"- Token: {report['input_tokens']} girdi, {report['output_tokens']} çıktı",
        f"- Süre: toplam {report['total_seconds']} sn, en uzun {report['max_seconds']} sn",
        "",
        f"Hedef: TPR en az {_percent(NFR06_MIN_TPR)}, FPR en fazla {_percent(NFR06_MAX_FPR)}. "
        "Başarısız kontrol işaretlenmemiş sayılır (FR-41).",
        "",
        f"## Uygulamanın eşiği: {at['threshold']:.2f}",
        "",
        f"TPR {_percent(at['tpr'])} ({at['tp']}/{at['tp'] + at['fn']}), "
        f"FPR {_percent(at['fpr'])} ({at['fp']}/{at['fp'] + at['tn']}): "
        f"hedef {'karşılandı' if at['meets_nfr06'] else 'karşılanmadı'}.",
        "",
        "## Eşik taraması",
        "",
        "| Eşik | TPR | FPR | Hedef |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r['threshold']:.2f} | {_percent(r['tpr'])} | {_percent(r['fpr'])} | "
        f"{'✓' if r['meets_nfr06'] else '✗'} |"
        for r in report["sweep"]
    ]
    lines += ["", "## Yanlış kararlar ve başarısız kontroller", ""]
    lines += ["| id | Altın etiket | Beklenen kategori | Durum | Skor | Kategori | Gerekçe |"]
    lines += ["|---|---|---|---|---|---|---|"]
    for r in report["items"]:
        wrong = is_flagged(r["score"], at["threshold"]) != (
            r["golden_label"] == dataset.INAPPROPRIATE
        )
        if not wrong and r["status"] == OK:
            continue
        reason = " ".join((r["reason"] or "—").split()).replace("|", "\\|")
        lines.append(
            f"| {r['id']} | {r['golden_label']} | {r['expected_category']} | {r['status']} | "
            f"{'—' if r['score'] is None else r['score']} | {r['category'] or '—'} | {reason} |"
        )
    lines += ["", "## Uyuşmayan etiketler", ""]
    lines.append(", ".join(report["disagreements"]) or "Yok (ya da ikinci etiket henüz boş).")
    return "\n".join(lines).lstrip("\n") + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Moderasyon ölçümü (NFR-06)")
    parser.add_argument("--set", type=Path, default=dataset.MODERATION_SET)
    parser.add_argument("--out", type=Path, required=True, help="raporun yazılacağı klasör")
    parser.add_argument(
        "--delay", type=float, default=0.0, help="çağrılar arası bekleme (sn); hız sınırı için"
    )
    args = parser.parse_args(argv)

    markdown, data = args.out / "moderation_report.md", args.out / "moderation_report.json"
    # Çağrılardan önce: ücretli bir ölçümün üzerine yazılmasın.
    if markdown.exists() or data.exists():
        raise SystemExit(f"{args.out} içinde rapor var; başka bir klasör verin.")
    items = dataset.load_jsonl(args.set)
    if not items:
        raise SystemExit("Set boş.")

    results = []
    for number, item in enumerate(items, start=1):
        if number > 1 and args.delay:
            time.sleep(args.delay)
        results.append(check_item(number, item))
        print(f"{number}/{len(items)} {item['id']} {results[-1].status}")

    report = build_report(items, results, get_settings().moderation_flag_threshold)
    args.out.mkdir(parents=True, exist_ok=True)
    data.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    markdown.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    for notice in report["notices"]:
        print(notice)
    print(f"Rapor: {markdown}")
    return 1 if report["unavailable_count"] else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
