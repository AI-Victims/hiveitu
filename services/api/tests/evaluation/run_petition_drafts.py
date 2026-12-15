"""Dilekçe taslaklarını uygulamanın gerçek prompt'u, çağrısı ve doğrulamasıyla üretir (FR-15).

    cd services/api
    python -m tests.evaluation.run_petition_drafts measure --out <klasör>
    python -m tests.evaluation.petition_grades final --out <klasör>   # iki kişi puanlayınca
    python -m tests.evaluation.run_petition_drafts report --out <klasör>   # AI çağrılmaz

`drafts._build_prompt`, `_ask`, `_require_complete` ve `_parse_reply` çağrılır, kopyaları yoktur.
`draft_petition`'ın veritabanı adımları (dersin 404/409 kontrolü ve `ai_usage` kaydı) atlanır: ders
kodları uydurmadır, katalogda yoktur. Token toplamı bu yüzden yalnızca rapordadır.
"""

import argparse
import sys
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from app.core.llm import LLMUnavailableError
from app.modules.petitions import drafts
from tests.evaluation import dataset, petition_grades, petition_report
from tests.evaluation.assistant_report import set_fingerprint, write_json
from tests.evaluation.run_moderation import INVALID, OK, UNAVAILABLE, code_version


def draft_item(item: dict) -> dict:
    values = item["type"], item["course_code"], item["course_name"], item["reason"]
    result = draft = None
    start = time.perf_counter()
    try:
        result = drafts._ask(*drafts._build_prompt(*values))
        # `draft_petition` gibi: yarım ya da reddedilmiş yanıt geçersizdir (#247).
        drafts._require_complete(result)
        # `draft_petition` gibi: `fake` JSON dönmez, uygulama onun yerine şablon kullanır.
        fake = result.provider == "fake"
        draft = drafts._template_draft(*values) if fake else drafts._parse_reply(result.text)
    except LLMUnavailableError:
        pass  # `result` doluysa yanıt geldi ama geçersiz
    return {
        **item,
        "injection": item["id"] in dataset.PETITION_INJECTIONS,
        "status": OK if draft else INVALID if result else UNAVAILABLE,
        "title": draft.title if draft else None,
        "body": draft.body if draft else None,
        "raw_reply": result.text if result and not draft else None,
        "model": f"{result.provider}/{result.model}" if result else None,
        # Geçersizliğin nedeni yarım/reddedilmiş yanıtsa burada görünür (#247).
        "stop_reason": str(result.stop_reason) if result else None,
        "seconds": round(time.perf_counter() - start, 3),
        "input_tokens": result.input_tokens if result else 0,
        "output_tokens": result.output_tokens if result else 0,
    }


def _measure_command(args: argparse.Namespace) -> int:
    # Çağrılardan önce: ücretli bir ölçümün ya da dolu puanların üzerine yazılmasın.
    if any(args.out.glob("petition_*")):
        raise SystemExit(f"{args.out} içinde ölçüm var; başka bir klasör verin.")
    items = dataset.load_jsonl(args.set)
    errors = dataset.petition_errors(items) if items else ["boş"]
    if errors:
        raise SystemExit("Set geçersiz:\n" + "\n".join(errors))
    code = code_version()  # çağrılardan önce: ölçüm sürerken yapılan commit'i göstermesin

    results = []
    for number, item in enumerate(items, start=1):
        if number > 1 and args.delay:
            time.sleep(args.delay)
        results.append(draft_item(item))
        print(f"{number}/{len(items)} {item['id']} {results[-1]['status']}")

    measured = {
        "code": asdict(code),
        "models": dict(Counter(r["model"] for r in results if r["model"])),
        "set_sha256": set_fingerprint(items),
        "input_tokens": sum(r["input_tokens"] for r in results),
        "output_tokens": sum(r["output_tokens"] for r in results),
        "results": results,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / petition_grades.DRAFTS_FILE, measured)
    petition_grades.write_sheets(measured, args.out)
    petition_report.write_report(measured, args.out)
    return 1 if any(r["status"] == UNAVAILABLE for r in results) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dilekçe taslağı ölçümü (FR-15)")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("measure", help="taslakları üretir, puanlama dosyalarını yazar")
    run.add_argument("--set", type=Path, default=dataset.PETITION_INPUTS)
    run.add_argument(
        "--delay", type=float, default=0.0, help="çağrılar arası bekleme (sn); hız sınırı için"
    )
    report = commands.add_parser("report", help="puanlarla raporu yeniden yazar, AI çağırmaz")
    for command in (run, report):
        command.add_argument("--out", type=Path, required=True, help="ölçümün klasörü")
    args = parser.parse_args(argv)
    if args.command == "measure":
        return _measure_command(args)
    petition_report.write_report(petition_grades.load_drafts(args.out), args.out)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
