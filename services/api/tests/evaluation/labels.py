"""Moderasyon setinin kör etiketlenmesi.

Her etiketçi yalnızca metinleri gören ayrı bir CSV doldurur; AI'ın önerisi, kategori, not ve öbür
kişinin etiketi sayfada yoktur. `import`, dolan etiketleri sete aktarır.

    cd services/api
    python -m tests.evaluation.labels export --rater furkan
    python -m tests.evaluation.labels import --rater furkan
"""

import argparse
import csv
import io
import sys
from pathlib import Path

from tests.evaluation import dataset
from tests.evaluation.metrics import disagreements

RATERS = ("hamza", "furkan")
_FIELDS = ["id", "item_type", "text", "label", "note"]


def sheet_path(rater: str) -> Path:
    return dataset.EVALUATIONS_DIR / f"moderation_labels_{rater}.csv"


def _export(items: list[dict], sheet: Path) -> None:
    if sheet.exists():
        raise SystemExit(f"{sheet} zaten var; dolu etiketlerin üzerine yazılmaz.")
    # BOM ve `;`: Türkçe Excel dosyayı çift tıklamayla doğru açar.
    with sheet.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, _FIELDS, delimiter=";", lineterminator="\n")
        writer.writeheader()
        for item in items:
            writer.writerow(
                {key: item[key] for key in ("id", "item_type", "text")} | {"label": "", "note": ""}
            )
    print(f"{len(items)} metin yazıldı: {sheet}")


def read_sheet(sheet: Path) -> list[dict]:
    """Excel'in `;` ile yazdığı iki kodlamayı da okur."""
    raw = sheet.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254", errors="replace")  # Excel'in düz "CSV" biçimi
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";"))
    if not rows or not set(_FIELDS) <= set(rows[0]):
        raise SystemExit(f"{sheet}: sütunlar {';'.join(_FIELDS)} olmalı.")
    return rows


def _import(items: list[dict], rater: str, sheet: Path) -> list[dict]:
    """Etiketleri aktarır. Tek bir hata varsa hiçbir şey değişmez."""
    rows = read_sheet(sheet)
    by_id = {row["id"]: row for row in rows}
    errors = []
    if len(by_id) != len(rows) or set(by_id) != {item["id"] for item in items}:
        raise SystemExit(f"{sheet}: id'ler setle aynı değil.")
    updated = []
    for item in items:
        row = by_id[item["id"]]
        label = (row["label"] or "").strip().lower()
        if (row["text"] or "").split() != item["text"].split():
            errors.append(f"{item['id']}: metin setteki metinden farklı")
        if label not in ("", *dataset.LABELS):
            errors.append(f"{item['id']}: etiket {' ya da '.join(dataset.LABELS)} olmalı")
        updated.append(item | {f"label_{rater}": label})
    if errors:
        raise SystemExit("Hiçbir etiket aktarılmadı:\n" + "\n".join(errors))
    return updated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Moderasyon setini kör etiketleme")
    parser.add_argument("action", choices=["export", "import"])
    parser.add_argument("--rater", choices=RATERS, required=True)
    parser.add_argument("--set", type=Path, default=dataset.MODERATION_SET)
    parser.add_argument("--sheet", type=Path, help="varsayılan: docs/evaluations altındaki CSV")
    args = parser.parse_args(argv)

    sheet = args.sheet or sheet_path(args.rater)
    items = dataset.load_jsonl(args.set)
    if args.action == "export":
        _export(items, sheet)
        return 0

    items = _import(items, args.rater, sheet)
    dataset.write_jsonl(args.set, items)
    missing = [item["id"] for item in items if not item[f"label_{args.rater}"]]
    print(f"{len(items) - len(missing)} etiket aktarıldı, {len(missing)} boş: {', '.join(missing)}")
    differing = [item["id"] for item in disagreements(items)]
    print(f"Uyuşmayan etiket: {len(differing)} {', '.join(differing)}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
