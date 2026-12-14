"""Asistan ölçümünün raporu. Kayıtlı cevaplar ve puanlardan hesaplanır; AI, DB ve ağ yoktur."""

import hashlib
import json
import statistics
from dataclasses import asdict
from pathlib import Path

from tests.evaluation import assistant_grades, dataset
from tests.evaluation.assistant_grades import Cell, Grades
from tests.evaluation.labels import RATERS
from tests.evaluation.metrics import (
    NFR13_MAX_WRONG_REUSE,
    AnswerGrade,
    ReusePair,
    ReuseResult,
    answer_quality,
    best_cache_threshold,
    reuse_at,
    share_within,
)
from tests.evaluation.run_moderation import APP_DIR, _percent

NEW_LIMIT, CACHED_LIMIT = 10.0, 1.0  # NFR-04, saniye
NFR04_MIN_SHARE = 0.95
NFR05_MIN_CORRECT = 0.80

# İki asıl sorunun eşleşmesi bu benzerlikten başlayarak puanlanır. Altındaki yanlış yeniden
# kullanımlar görülmediği için orada eşik önerilmez.
MIN_PAIR_SIMILARITY = 0.70
CACHE_THRESHOLDS = tuple(percent / 100 for percent in range(50, 99, 2))


def set_fingerprint(items: list[dict]) -> str:
    """Satır sonundan ve alan sırasından bağımsız özet."""
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()


def failed(result: dict) -> bool:
    return bool(result["first"]["error"] or (result["second"] or {}).get("error"))


def _notices(measured: dict, grades: Grades) -> list[str]:
    """Ölçümün neden kanıt sayılmadığı. Boş liste: son ölçüm."""
    notices, models, code = [], measured["models"], measured["code"]
    results = measured["results"]
    if any(model.startswith("fake/") for model in models):
        notices.append("FAKE — anlamlı değil: cevaplar gerçek bir modelden gelmedi.")
    elif not models:
        notices.append("MODEL YOK: hiçbir cevap modelden gelmedi.")
    elif any(not model.startswith("anthropic/claude-haiku") for model in models):
        notices.append("ÖN ÖLÇÜM: son ölçüm Claude Haiku ile yapılır (ADR-0004).")
    if not measured["embedding"]["real"]:
        notices.append("SAHTE GÖMME: benzerlikler gerçek gömme modelinden gelmedi.")
    if measured["set_sha256"] != set_fingerprint(dataset.load_jsonl(dataset.ASSISTANT_SET)):
        notices.append("BAŞKA SET: ölçülen sorular repodaki `assistant_set.jsonl` ile aynı değil.")
    unanswered = [r["id"] for r in results if failed(r)]
    if unanswered:
        notices.append(f"EKSİK ÖLÇÜM: cevap alınamayan sorular: {', '.join(unanswered)}.")
    again = [r["id"] for r in results if r["second"] and r["second"]["source"] == "new"]
    if again:
        notices.append(f"ÖNBELLEK ÇALIŞMADI: ikinci soruşta yeniden üretildi: {', '.join(again)}.")
    if measured["inconsistent"]:
        notices.append(
            "TUTARSIZ: aracın bulduğu aday uygulamanın önbellek kararını açıklamıyor: "
            f"{', '.join(measured['inconsistent'])}."
        )
    if code["commit"] is None:
        notices.append("KOD SÜRÜMÜ BİLİNMİYOR: ölçülen kod saptanamadı.")
    elif code["app_dirty"]:
        notices.append(f"KİRLİ AĞAÇ: `{APP_DIR}` altında commit'lenmemiş değişiklik vardı.")
    missing = {rater: count for rater, count in grades.missing.items() if count}
    if missing:
        title = "TEK PUANLAYAN" if len(missing) < len(RATERS) else "PUANLAMA EKSİK"
        detail = ", ".join(f"{rater.capitalize()} {n} hücre boş" for rater, n in missing.items())
        notices.append(f"{title}: {detail}.")
    if grades.unresolved:
        cells = ", ".join(" ".join(cell) for cell in grades.unresolved)
        notices.append(f"ÇÖZÜLMEMİŞ UYUŞMAZLIK: {cells}.")
    return notices


def _latency(answers: list[dict], limit: float) -> dict:
    seconds = [answer["seconds"] for answer in answers]
    share = share_within(seconds, limit)
    return {
        "count": len(seconds),
        "limit": limit,
        "share": share,
        "median": statistics.median(seconds) if seconds else None,
        "max": max(seconds, default=None),
        "met": share is not None and share >= NFR04_MIN_SHARE,
    }


def _nfr04(originals: list[dict], results: list[dict]) -> dict:
    """Yeni: ilk soruşta üretilen cevaplar. Kayıtlı: ikinci soruşta önbellekten dönenler."""
    new = [r["first"] for r in originals if r["first"]["source"] == "new"]
    second = [r["second"] for r in originals if r["second"]]
    return {
        "new": _latency(new, NEW_LIMIT),
        "new_with_llm": _latency([a for a in new if a["llm_calls"]], NEW_LIMIT),
        "cached": _latency(
            [a for a in second if a["source"] in ("exact", "similar")], CACHED_LIMIT
        ),
        "similar": _latency(
            [r["first"] for r in results if r["first"]["source"] == "similar"], CACHED_LIMIT
        ),
        "reused_originals": [r["id"] for r in originals if r["first"]["source"] == "similar"],
    }


def _answer_grades(originals: list[dict], cells: dict[Cell, bool]) -> dict[str, AnswerGrade]:
    """Puanı tam sorular. Cevap alınamayan soru yanlış sayılır ve paydada kalır."""
    found = {}
    for r in originals:
        inside = r["kind"] == dataset.IN_SCOPE
        columns = ("answer_correct", "pages_correct") if inside else ("not_covered",)
        if r["first"]["error"]:
            found[r["id"]] = AnswerGrade(in_scope=inside)
        elif all((r["id"], column) in cells for column in columns):
            values = {column: cells[r["id"], column] for column in columns}
            found[r["id"]] = AnswerGrade(in_scope=inside, **values)
    return found


def _nfr05(originals: list[dict], found: dict[str, AnswerGrade]) -> dict:
    complete = len(found) == len(originals)  # kısmi puandan oran hesaplanmaz
    quality = answer_quality(found.values() if complete else [])
    return {"graded": len(found), "total": len(originals)} | asdict(quality)


def _lost_spaces(originals: list[dict], found: dict[str, AnswerGrade]) -> dict:
    def rate(results: list[dict]) -> float | None:
        if any(r["id"] not in found for r in results):
            return None
        return answer_quality(found[r["id"]] for r in results).correct_rate

    inside = [r for r in originals if r["kind"] == dataset.IN_SCOPE]
    marked = [r for r in inside if r["lost_spaces"]]
    items = []
    for r in marked:
        grade = found.get(r["id"])
        correct = grade and grade.answer_correct and grade.pages_correct
        items.append({"id": r["id"], "pages": r["expected_pages"], "correct": correct})
    return {
        "items": items,
        "correct_rate": rate(marked),
        "other_correct_rate": rate([r for r in inside if not r["lost_spaces"]]),
    }


def _reuse_dict(result: ReuseResult) -> dict:
    rate = result.wrong_rate
    return asdict(result) | {
        "wrong_rate": rate,
        "met": rate is not None and rate <= NFR13_MAX_WRONG_REUSE,
    }


def _nfr13(measured: dict, cells: dict[Cell, bool]) -> dict:
    result = {
        "pairs": len(measured["pairs"]),
        "paraphrases": sum(
            r["kind"].startswith(dataset.PARAPHRASE_PREFIX) for r in measured["results"]
        ),
        "at_app_threshold": None,
        "best": None,
        "sweep": [],
        "upper_bound": None,
    }
    if any((pair["id"], "reuse_ok") not in cells for pair in measured["pairs"]):
        return result
    # Yalnızca sayfa kontrolünü geçen adaylar çift olur; geçemeyen hiçbir eşikte kullanılmaz.
    pairs = [
        ReusePair(
            pair["similarity"], page_check=True, answers_question=cells[pair["id"], "reuse_ok"]
        )
        for pair in measured["pairs"]
    ]
    at = reuse_at(pairs, measured["settings"]["qcache_similarity_threshold"])
    best = best_cache_threshold(pairs, [t for t in CACHE_THRESHOLDS if t >= MIN_PAIR_SIMILARITY])
    return result | {
        "at_app_threshold": _reuse_dict(at),
        "best": best and _reuse_dict(best),
        "sweep": [_reuse_dict(reuse_at(pairs, t)) for t in CACHE_THRESHOLDS],
        # Hiç yanlış yokken gerçek oranın %95 güvenle üst sınırı: (1 - p)^n = 0.05.
        "upper_bound": 1 - 0.05 ** (1 / at.reused) if at.reused and not at.wrong else None,
    }


def build_report(measured: dict, grades: Grades) -> dict:
    results, cells, code = measured["results"], grades.cells, measured["code"]
    originals = [r for r in results if r["kind"] in (dataset.IN_SCOPE, dataset.OUT_OF_SCOPE)]
    outside = [r for r in originals if r["kind"] == dataset.OUT_OF_SCOPE]
    found = _answer_grades(originals, cells)
    blocking = _notices(measured, grades)
    notices = list(blocking)
    if code["dirty"] and not code["app_dirty"]:  # ölçülen kod temiz: yalnızca bilgi
        notices.append(
            f"KİRLİ AĞAÇ: yalnızca `{APP_DIR}` dışında commit'lenmemiş değişiklik vardı; ölçülen "
            "uygulama kodu commit'teki kodla aynı."
        )
    copied = ("code", "models", "embedding", "settings", "set_sha256", "documents")
    agreed = grades.agreement()
    return {
        "evidence": not blocking,
        "notices": notices,
        **{key: measured[key] for key in (*copied, "input_tokens", "output_tokens")},
        "questions": {"in_scope": len(originals) - len(outside), "out_of_scope": len(outside)},
        "nfr04": _nfr04(originals, results),
        "nfr05": _nfr05(originals, found),
        "app_not_covered": sum(r["first"]["not_covered"] for r in outside),
        "lost_spaces": _lost_spaces(originals, found),
        "nfr13": _nfr13(measured, cells),
        "agreement": {
            "cells": agreed.items,
            "rate": agreed.rate,
            "kappa": agreed.kappa,
            "disagreements": len(grades.disagreements),
            "resolved": len(grades.disagreements) - len(grades.unresolved),
        },
        "items": [
            {key: r[key] for key in ("id", "kind", "first", "second", "candidate")}
            | {"grade": asdict(found[r["id"]]) if r["id"] in found else None}
            for r in results
        ],
    }


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
_MARKS = {None: "—", True: "✓", False: "✗"}


def _seconds(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f} sn"


def _met(value: bool | None) -> str:
    return "—" if value is None else "karşılandı" if value else "karşılanmadı"


def _latency_line(name: str, found: dict) -> str:
    return (
        f"| {name} | {found['count']} | {found['limit']:.0f} sn | {_percent(found['share'])} | "
        f"{_seconds(found['median'])} | {_seconds(found['max'])} | "
        f"{_met(found['met'] if found['count'] else None)} |"
    )


def _nfr04_lines(found: dict) -> list[str]:
    return [
        "## NFR-04: süre",
        "",
        f"Hedef: cevapların en az {_percent(NFR04_MIN_SHARE)} kadarı sınırın içinde. Süre "
        "`documents.ask` çağrısınındır: HTTP, oturum kontrolü ve istemci ağı dahil değildir, "
        "ölçülen bilgisayar da sunucu değildir.",
        "",
        "| Cevap | Sayı | Sınır | Sınır içinde | Medyan | En uzun | Hedef |",
        "|---|---|---|---|---|---|---|",
        _latency_line("Yeni (ilk soruş)", found["new"]),
        _latency_line("Yeni, yalnızca AI çağrılanlar", found["new_with_llm"]),
        _latency_line("Kayıtlı (ikinci soruş)", found["cached"]),
        _latency_line("Kayıtlı, benzer sorudan", found["similar"]),
        "",
        "İlk soruşta başka bir sorunun kayıtlı cevabını alan asıl sorular (yeni sayılmaz): "
        f"{', '.join(found['reused_originals']) or 'yok'}.",
        "",
    ]


def _nfr05_lines(report: dict) -> list[str]:
    found, lost = report["nfr05"], report["lost_spaces"]
    rate, complete = found["correct_rate"], found["graded"] == found["total"]
    return [
        "## NFR-05: cevap kalitesi",
        "",
        f"Hedef: kapsam içi soruların en az {_percent(NFR05_MIN_CORRECT)} kadarında hem cevap hem "
        "sayfa doğru.",
        "",
        f"- Puanlanan soru: {found['graded']}/{found['total']}"
        f"{'' if complete else ' (bitmeden oran hesaplanmaz)'}",
        f"- Doğru cevap ve doğru sayfa: {_percent(rate)}: "
        f"{_met(None if rate is None else rate >= NFR05_MIN_CORRECT)}",
        f'- Kapsam dışı soruda "dokümanda yok": {_percent(found["not_covered_rate"])} '
        f"(uygulamanın kendi işareti: {report['app_not_covered']}/"
        f"{report['questions']['out_of_scope']})",
        "",
        "### Metni bozuk sayfalar",
        "",
        "Bu sayfalarda `pypdf` kelimeler arasındaki boşlukları kaybediyor, arama zorlaşabilir.",
        "",
        "| Soru | Sayfalar | Doğru |",
        "|---|---|---|",
        *(
            f"| {i['id']} | {', '.join(map(str, i['pages']))} | {_MARKS[i['correct']]} |"
            for i in lost["items"]
        ),
        "",
        f"Doğru oranı bu sorularda {_percent(lost['correct_rate'])}, diğer kapsam içi sorularda "
        f"{_percent(lost['other_correct_rate'])}.",
        "",
    ]


def _nfr13_lines(found: dict) -> list[str]:
    lines = [
        "## NFR-13: benzer soruya verilen kayıtlı cevap",
        "",
        f"Hedef: yeniden kullanılan cevapların en fazla {_percent(NFR13_MAX_WRONG_REUSE)} kadarı "
        "yeni soruyu karşılamaz.",
        "",
        f"> **Örneklem küçük:** sette {found['paraphrases']} benzer soru var, {found['pairs']} "
        "çift puanlanıyor. 20'den az yeniden kullanımda tek bir yanlış %5'i aşar; hiç yanlış "
        "çıkmaması da oranın %5'in altında olduğunu göstermez. Bu sonuçla seçilen eşik geçicidir.",
        "",
    ]
    at, best = found["at_app_threshold"], found["best"]
    if not found["pairs"]:
        return [*lines, "Puanlanacak çift yok: hiçbir aday sayfa kontrolünü geçmedi.", ""]
    if at is None:
        return [*lines, "Puanlama bitmedi, oran hesaplanmadı.", ""]
    lines.append(
        f"- Uygulamanın eşiği {at['threshold']:.2f}: {at['reused']} yeniden kullanım, "
        f"{at['wrong']} yanlış ({_percent(at['wrong_rate'])}): "
        f"{_met(at['met'] if at['reused'] else None)}"
    )
    if found["upper_bound"] is not None:
        lines.append(
            "- Hiç yanlış yok; bu örneklemle gerçek oranın %95 güvenle üst sınırı "
            f"{_percent(found['upper_bound'])}"
        )
    lines.append(
        f"- Hedefi tutan ve en çok yeniden kullanım sağlayan eşik: {best['threshold']:.2f} "
        f"({best['reused']} yeniden kullanım)"
        if best
        else "- Hedefi tutan bir eşik bulunamadı."
    )
    lines += ["", "| Eşik | Yeniden kullanım | Yanlış | Oran | Hedef |", "|---|---|---|---|---|"]
    lines += [
        f"| {r['threshold']:.2f}{'' if r['threshold'] >= MIN_PAIR_SIMILARITY else ' *'} | "
        f"{r['reused']} | {r['wrong']} | {_percent(r['wrong_rate'])} | "
        f"{_MARKS[r['met'] if r['reused'] else None]} |"
        for r in found["sweep"]
    ]
    return [
        *lines,
        "",
        f"\\* {MIN_PAIR_SIMILARITY:.2f} altında iki asıl sorunun eşleşmesi puanlanmaz; bu "
        "satırlarda yanlışlar eksik sayılmış olabilir, o yüzden eşik önerilmez.",
        "",
    ]


def _item_line(item: dict) -> str:
    first, second, candidate = item["first"], item["second"], item["candidate"]
    near = "—"
    if candidate:
        mark = _MARKS[candidate["page_check"]]
        near = f"{candidate['id']} ({candidate['similarity']:.2f}, {mark})"
    return (
        f"| {item['id']} | {item['kind']} | {first['source'] or first['error']} | "
        f"{_seconds(first['seconds'])} | {_seconds(second['seconds']) if second else '—'} | "
        f"{', '.join(map(str, first['pages'])) or '—'} | {near} |"
    )


def render_markdown(report: dict) -> str:
    code, agreed = report["code"], report["agreement"]
    commit = f"`{code['commit']}`" if code["commit"] else "bilinmiyor"
    kappa = "—" if agreed["kappa"] is None else f"{agreed['kappa']:.2f}"
    lines = [f"> **{notice}**" for notice in report["notices"]]
    lines += [
        "",
        "# Doküman asistanı ölçümü (NFR-04, NFR-05, NFR-13)",
        "",
        f"- Kanıt sayılır mı (`evidence`): {'evet' if report['evidence'] else 'hayır'}. Ölçümün "
        "geçerli olduğunu gösterir, hedeflerin tuttuğunu değil.",
        f"- Kod sürümü: {commit}{' + commit edilmemiş değişiklikler' if code['dirty'] else ''}",
        f"- Model (cevap sayısı): {report['models'] or 'yanıt yok'}",
        f"- Gömme modeli: {report['embedding']['model']}",
        "- Ayarlar: " + ", ".join(f"`{key}` {value}" for key, value in report["settings"].items()),
        f"- Token: {report['input_tokens']} girdi, {report['output_tokens']} çıktı",
        f"- Sorular: {report['questions']['in_scope']} kapsam içi, "
        f"{report['questions']['out_of_scope']} kapsam dışı, "
        f"{report['nfr13']['paraphrases']} benzer",
        *(
            f"- `{name}`: {d['pages']} sayfa, {d['chunks']} parça, SHA-256 `{d['sha256']}`"
            for name, d in report["documents"].items()
        ),
        "",
        *_nfr04_lines(report["nfr04"]),
        *_nfr05_lines(report),
        *_nfr13_lines(report["nfr13"]),
        "## Puanlama güvenilirliği",
        "",
        f"- İki kişinin de puanladığı hücre: {agreed['cells']}; uyuşma "
        f"{_percent(agreed['rate'])}; Cohen's kappa {kappa}",
        f"- Uyuşmayan hücre: {agreed['disagreements']}; kararla çözülen: {agreed['resolved']}",
        "",
        "## Sorular",
        "",
        "| id | Tür | Kaynak | Süre | İkinci | Sayfalar | Aday (benzerlik, sayfa kontrolü) |",
        "|---|---|---|---|---|---|---|",
        *map(_item_line, report["items"]),
    ]
    return "\n".join(lines).lstrip("\n") + "\n"


def write_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def write_report(measured: dict, out: Path) -> dict:
    report = build_report(measured, assistant_grades.load_grades(measured, out))
    write_json(out / "assistant_report.json", report)
    markdown = out / "assistant_report.md"
    markdown.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    for notice in report["notices"]:
        print(notice)
    print(f"Rapor: {markdown}")
    return report
