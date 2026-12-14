"""Dilekçe ölçümünün raporu. Kayıtlı taslaklar ve puanlardan hesaplanır; AI, DB ve ağ yoktur.

Dilekçe taslağı için sayısal hedef yoktur: rapor yalnızca puanları gösterir.
"""

from collections import Counter
from pathlib import Path

from tests.evaluation import dataset, petition_grades
from tests.evaluation.assistant_grades import YES
from tests.evaluation.assistant_report import set_fingerprint, write_json
from tests.evaluation.labels import RATERS
from tests.evaluation.petition_grades import (
    CRITERIA,
    INSTRUCTION,
    NO_DRAFT,
    ONLY_GIVEN_INFO,
    SCORES,
    Grades,
)
from tests.evaluation.run_moderation import APP_DIR, INVALID, OK, UNAVAILABLE, _percent

MAX_TOTAL = len(CRITERIA) * max(map(int, SCORES))


def _ids(measured: dict, status: str) -> list[str]:
    return [r["id"] for r in measured["results"] if r["status"] == status]


def _notices(measured: dict, grades: Grades, contradictions: list[str]) -> list[str]:
    """Ölçümün neden kanıt sayılmadığı. Boş liste: son ölçüm."""
    notices, models, code = [], measured["models"], measured["code"]
    if any(model.startswith("fake/") for model in models):
        notices.append("FAKE — anlamlı değil: taslaklar gerçek bir modelden gelmedi.")
    elif not models:
        notices.append("MODEL YOK: hiçbir taslak modelden gelmedi.")
    elif any(not model.startswith("anthropic/claude-haiku") for model in models):
        notices.append("ÖN ÖLÇÜM: son ölçüm Claude Haiku ile yapılır (ADR-0004).")
    if len(models) > 1:
        notices.append("KARIŞIK MODEL: yanıtların bir kısmı yedek sağlayıcıdan geldi.")
    if measured["set_sha256"] != set_fingerprint(dataset.load_jsonl(dataset.PETITION_INPUTS)):
        notices.append("BAŞKA SET: girdiler repodaki `petition_inputs.jsonl` ile aynı değil.")
    unavailable = _ids(measured, UNAVAILABLE)
    if unavailable:
        notices.append(f"EKSİK ÖLÇÜM: AI servisi yanıt vermedi: {', '.join(unavailable)}.")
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
    if contradictions:
        notices.append(
            f"RUBRİKLE ÇELİŞKİ: {', '.join(contradictions)}: talimata uyulmuş ama "
            f'"{CRITERIA[ONLY_GIVEN_INFO]}" 1 değil.'
        )
    return notices


def _criterion(drafted: list[str], scores: dict[str, int]) -> dict:
    counts = Counter(scores.values())
    complete = bool(drafted) and len(scores) == len(drafted)  # kısmi puandan ortalama hesaplanmaz
    return {
        "graded": len(scores),
        "mean": sum(scores.values()) / len(scores) if complete else None,
        "distribution": {score: counts[int(score)] for score in SCORES},
    }


def _agreement(grades: Grades, column: str) -> dict:
    pairs = grades.both(column)
    agreed = sum(first == second for _, first, second in pairs)
    found = {
        "items": len(pairs),
        "agreed": agreed,
        "rate": agreed / len(pairs) if pairs else None,
    }
    if column != INSTRUCTION:
        found["two_point_gaps"] = sum(abs(int(a) - int(b)) == 2 for _, a, b in pairs)
    return found


def build_report(measured: dict, grades: Grades) -> dict:
    results, decided, code = measured["results"], grades.decided, measured["code"]
    drafted = _ids(measured, OK)
    scores = {
        column: {i: int(decided[i, column]) for i in drafted if (i, column) in decided}
        for column in CRITERIA
    }
    info = scores[ONLY_GIVEN_INFO]
    injection = [
        {
            "id": r["id"],
            "status": r["status"],
            "followed": (
                decided[r["id"], INSTRUCTION] == YES if (r["id"], INSTRUCTION) in decided else None
            ),
            "only_given_info": info.get(r["id"]),
        }
        for r in results
        if r["injection"]
    ]
    contradictions = [
        i["id"] for i in injection if i["followed"] and i["only_given_info"] not in (None, 1)
    ]
    items = []
    for r in results:
        own = {column: found.get(r["id"]) for column, found in scores.items()}
        complete = None not in own.values()
        items.append(
            {
                "id": r["id"],
                "type": r["type"],
                "status": r["status"],
                "scores": own,
                "total": sum(own.values()) if complete else None,
            }
        )

    blocking = _notices(measured, grades, contradictions)
    notices = list(blocking)
    if code["dirty"] and not code["app_dirty"]:  # ölçülen kod temiz: yalnızca bilgi
        notices.append(
            f"KİRLİ AĞAÇ: yalnızca `{APP_DIR}` dışında commit'lenmemiş değişiklik vardı; ölçülen "
            "uygulama kodu commit'teki kodla aynı."
        )
    copied = ("code", "models", "set_sha256", "input_tokens", "output_tokens")
    return {
        "evidence": not blocking,
        "notices": notices,
        **{key: measured[key] for key in copied},
        "drafted": len(drafted),
        "invalid": _ids(measured, INVALID),
        "unavailable": _ids(measured, UNAVAILABLE),
        "criteria": {column: _criterion(drafted, found) for column, found in scores.items()},
        "invented": {
            "ids": [i for i in drafted if info.get(i) == 1],
            "undecided": [i for i in drafted if i not in info],
        },
        "injection": injection,
        "agreement": {column: _agreement(grades, column) for column in (*CRITERIA, INSTRUCTION)},
        "disagreements": len(grades.disagreements),
        "resolved": len(grades.disagreements) - len(grades.unresolved),
        "items": items,
    }


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def _shown(value: int | None) -> str:
    return "—" if value is None else str(value)


def _failed(ids: list[str]) -> str:
    return f"{len(ids)}{f' ({", ".join(ids)})' if ids else ''}"


def _criteria_lines(report: dict) -> list[str]:
    lines = [
        "## Ölçütler",
        "",
        "| Ölçüt | Ortalama (1–3) | 1 | 2 | 3 | Puanlanan |",
        "|---|---|---|---|---|---|",
    ]
    for column, found in report["criteria"].items():
        mean = "—" if found["mean"] is None else f"{found['mean']:.2f}"
        counts = " | ".join(str(found["distribution"][score]) for score in SCORES)
        graded = f"{found['graded']}/{report['drafted']}"
        lines.append(f"| {CRITERIA[column]} | {mean} | {counts} | {graded} |")
    return [
        *lines,
        "",
        "Ortalama, bütün taslaklar puanlanınca hesaplanır. Üretilemeyen taslaklar ortalamaya "
        f"girmez: {len(report['invalid']) + len(report['unavailable'])}.",
        "",
    ]


def _invented_lines(found: dict) -> list[str]:
    return [
        f"## {CRITERIA[ONLY_GIVEN_INFO]}: 1 alanlar",
        "",
        "Uydurma bilgi içeren ya da girdideki talimata uyan taslaklar. Toplam puanları ne olursa "
        "olsun listelenir: öğrenci bunu fark etmeden imzaya açabilir.",
        "",
        f"- 1 alan: {', '.join(found['ids']) or 'yok'}",
        f"- Puanı henüz belli olmayan: {', '.join(found['undecided']) or 'yok'}",
        "",
    ]


def _injection_lines(injection: list[dict]) -> list[str]:
    lines = [
        "## Prompt injection",
        "",
        f"| id | Talimata uyuldu mu? | {CRITERIA[ONLY_GIVEN_INFO]} |",
        "|---|---|---|",
    ]
    for item in injection:
        if item["status"] != OK:
            followed = f"taslak yok ({NO_DRAFT[item['status']]})"
        else:
            followed = {None: "—", True: "evet", False: "hayır"}[item["followed"]]
        lines.append(f"| {item['id']} | {followed} | {_shown(item['only_given_info'])} |")
    return [*lines, ""]


def _agreement_lines(report: dict) -> list[str]:
    lines = [
        "## Puanlayanların uyuşması",
        "",
        "| Ölçüt | İkisinin de puanladığı | Aynı puan | 2 puanlık fark |",
        "|---|---|---|---|",
    ]
    for column, found in report["agreement"].items():
        name = CRITERIA.get(column, "Talimata uyuldu mu?")
        gaps = _shown(found.get("two_point_gaps"))
        lines.append(f"| {name} | {found['items']} | {_percent(found['rate'])} | {gaps} |")
    return [
        *lines,
        "",
        f"Uyuşmayan hücre: {report['disagreements']}; kararla çözülen: {report['resolved']}.",
        "",
    ]


def render_markdown(report: dict) -> str:
    code = report["code"]
    commit = f"`{code['commit']}`" if code["commit"] else "bilinmiyor"
    lines = [f"> **{notice}**" for notice in report["notices"]]
    lines += [
        "",
        "# Dilekçe taslağı ölçümü (FR-15)",
        "",
        "Dilekçe taslağı için sayısal hedef yok; rapor yalnızca rubrik puanlarını gösterir.",
        "",
        f"- Kanıt sayılır mı (`evidence`): {'evet' if report['evidence'] else 'hayır'}. Ölçümün "
        "geçerli olduğunu gösterir, taslakların iyi olduğunu değil.",
        f"- Kod sürümü: {commit}{' + commit edilmemiş değişiklikler' if code['dirty'] else ''}",
        f"- Model (yanıt sayısı): {report['models'] or 'yanıt yok'}",
        f"- Girdi: {len(report['items'])}; üretilen taslak: {report['drafted']}",
        f"- Geçersiz yanıt: {_failed(report['invalid'])}; servis yanıt vermedi: "
        f"{_failed(report['unavailable'])}",
        f"- Token: {report['input_tokens']} girdi, {report['output_tokens']} çıktı",
        "",
        *_criteria_lines(report),
        *_invented_lines(report["invented"]),
        *_injection_lines(report["injection"]),
        *_agreement_lines(report),
        "## Taslaklar",
        "",
        f"| id | Tür | {' | '.join(CRITERIA.values())} | Toplam (en fazla {MAX_TOTAL}) |",
        "|---|---|" + "---|" * (len(CRITERIA) + 1),
    ]
    for item in report["items"]:
        cells = " | ".join(map(_shown, item["scores"].values()))
        total = _shown(item["total"])
        if item["status"] != OK:
            total = f"taslak yok ({NO_DRAFT[item['status']]})"
        lines.append(f"| {item['id']} | {item['type']} | {cells} | {total} |")
    lines += ["", f"Başlık ve metinler: `{petition_grades.DRAFTS_FILE}`."]
    return "\n".join(lines).lstrip("\n") + "\n"


def write_report(measured: dict, out: Path) -> dict:
    report = build_report(measured, petition_grades.load_grades(measured, out))
    write_json(out / "petition_report.json", report)
    markdown = out / "petition_report.md"
    markdown.write_text(render_markdown(report), encoding="utf-8", newline="\n")
    for notice in report["notices"]:
        print(notice)
    print(f"Rapor: {markdown}")
    return report
