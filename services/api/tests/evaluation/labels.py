"""Moderasyon setinin kör etiketlenmesi ve uyuşmazlıkların karara bağlanması.

Her etiketçi yalnızca metinleri gören ayrı bir CSV doldurur; AI'ın önerisi, kategori, not ve öbür
kişinin etiketi sayfada yoktur. `import`, dolan etiketleri sete aktarır. İkisi de bitince `--final`
yalnızca uyuşmayan öğeleri iki etiketle birlikte yazar (AI'ın önerisi yine yoktur); konuşulan karar
`label_final`'a aktarılır.

    cd services/api
    python -m tests.evaluation.labels export --rater furkan
    python -m tests.evaluation.labels import --rater furkan
    python -m tests.evaluation.labels export --final
    python -m tests.evaluation.labels import --final
"""

import argparse
import csv
import io
import sys
from collections.abc import Iterable
from pathlib import Path

from tests.evaluation import dataset
from tests.evaluation.metrics import disagreements

RATERS = ("hamza", "furkan")
_RATER_FIELDS = ("id", "item_type", "text", "label", "note")
_FINAL_FIELDS = ("id", "text", "label_hamza", "label_furkan", "label_final")


def sheet_path(name: str) -> Path:
    return dataset.EVALUATIONS_DIR / f"moderation_labels_{name}.csv"


def _write_sheet(sheet: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    if sheet.exists():
        raise SystemExit(f"{sheet} zaten var; dolu etiketlerin üzerine yazılmaz.")
    # BOM ve `;`: Türkçe Excel dosyayı çift tıklamayla doğru açar.
    with sheet.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fields, delimiter=";", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} metin yazıldı: {sheet}")


def _export_rater(items: list[dict], sheet: Path) -> None:
    rows = [
        {key: item[key] for key in ("id", "item_type", "text")} | {"label": "", "note": ""}
        for item in items
    ]
    _write_sheet(sheet, _RATER_FIELDS, rows)


def _export_final(items: list[dict], sheet: Path) -> None:
    rows = [{key: item[key] for key in _FINAL_FIELDS} for item in disagreements(items)]
    if not rows:
        raise SystemExit("Uyuşmayan etiket yok, dosya yazılmadı.")
    _write_sheet(sheet, _FINAL_FIELDS, rows)


def read_sheet(sheet: Path, fields: tuple[str, ...] = _RATER_FIELDS) -> list[dict]:
    """Excel'in `;` ile yazdığı iki kodlamayı da okur."""
    raw = sheet.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254", errors="replace")  # Excel'in düz "CSV" biçimi
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=";"))
    if not rows or not set(fields) <= set(rows[0]):
        raise SystemExit(f"{sheet}: sütunlar {';'.join(fields)} olmalı.")
    return rows


def _label(value: str | None) -> str:
    return (value or "").strip().lower()


def _read_labels(
    items: list[dict], sheet: Path, fields: tuple[str, ...], column: str, same: Iterable[str] = ()
) -> dict[str, str]:
    """`items`'ın sayfadaki etiketleri. Tek bir hata varsa hiçbiri dönmez.

    `same`: sayfada setteki değerle aynı kalması gereken etiket sütunları.
    """
    rows = read_sheet(sheet, fields)
    by_id = {row["id"]: row for row in rows}
    if len(by_id) != len(rows) or set(by_id) != {item["id"] for item in items}:
        raise SystemExit(f"{sheet}: id'ler beklenenle aynı değil. Hiçbir etiket aktarılmadı.")
    errors = []
    for item in items:
        row = by_id[item["id"]]
        # Excel'in değiştirdiği metni de yakalar: `+1` sayı sanılıp `1` olarak kaydedilir.
        if (row["text"] or "").split() != item["text"].split():
            errors.append(f"{item['id']}: metin setteki metinden farklı")
        for field in same:
            if _label(row[field]) != item[field]:
                errors.append(f"{item['id']}: {field} setteki etiketten farklı")
        if _label(row[column]) not in ("", *dataset.LABELS):
            errors.append(f"{item['id']}: etiket {' ya da '.join(dataset.LABELS)} olmalı")
    if errors:
        raise SystemExit("Hiçbir etiket aktarılmadı:\n" + "\n".join(errors))
    return {item_id: _label(row[column]) for item_id, row in by_id.items()}


def _import_rater(items: list[dict], rater: str, sheet: Path) -> list[dict]:
    found = _read_labels(items, sheet, _RATER_FIELDS, "label")
    updated = [item | {f"label_{rater}": found[item["id"]]} for item in items]
    missing = [item_id for item_id, label in found.items() if not label]
    print(f"{len(items) - len(missing)} etiket aktarıldı, {len(missing)} boş: {', '.join(missing)}")

    # Uyuşmazlık kalktıysa eski karar geçersizdir; `label_final` yalnızca uyuşmazlıkta dolu olur.
    stale = [item["id"] for item in updated if item["label_final"] and not disagreements([item])]
    if stale:
        print(f"Artık uyuşmazlık yok, label_final temizlendi: {', '.join(stale)}")
    return [item | {"label_final": ""} if item["id"] in stale else item for item in updated]


def _import_final(items: list[dict], sheet: Path) -> list[dict]:
    found = _read_labels(
        disagreements(items), sheet, _FINAL_FIELDS, "label_final", ("label_hamza", "label_furkan")
    )
    print(f"{sum(bool(label) for label in found.values())} karar aktarıldı.")
    return [
        item | {"label_final": found[item["id"]]} if item["id"] in found else item for item in items
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Moderasyon setini kör etiketleme")
    parser.add_argument("action", choices=["export", "import"])
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--rater", choices=RATERS)
    target.add_argument("--final", action="store_true", help="uyuşmayan öğelerin ortak kararı")
    parser.add_argument("--set", type=Path, default=dataset.MODERATION_SET)
    parser.add_argument("--sheet", type=Path, help="varsayılan: docs/evaluations altındaki CSV")
    args = parser.parse_args(argv)

    sheet = args.sheet or sheet_path("final" if args.final else args.rater)
    items = dataset.load_jsonl(args.set)
    if args.action == "export":
        if args.final:
            _export_final(items, sheet)
        else:
            _export_rater(items, sheet)
        return 0

    items = _import_final(items, sheet) if args.final else _import_rater(items, args.rater, sheet)
    dataset.write_jsonl(args.set, items)
    open_ids = [item["id"] for item in dataset.unresolved(items)]
    print(
        f"Uyuşmayan etiket: {len(disagreements(items))}, "
        f"çözülmemiş: {len(open_ids)} {', '.join(open_ids)}"
    )
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
