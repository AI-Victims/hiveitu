"""Dilekçe taslaklarının iki kişi tarafından rubriğe göre puanlanması (`petition_rubric.md`).

Ölçüm her puanlayana aynı satırları içeren ayrı bir CSV yazar. Boş hücrelere 1, 2 ya da 3,
`instruction_followed` sütununa `evet` ya da `hayır` yazılır; `-` olan hücreler puanlanmaz. `final`,
yalnızca iki kişinin ayrıştığı hücreleri karar dosyasına yazar.

    cd services/api
    python -m tests.evaluation.petition_grades final --out <ölçüm klasörü>
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from tests.evaluation.assistant_grades import NO, UNUSED, YES, Cell, _refuse
from tests.evaluation.assistant_grades import _grade as _yes_no
from tests.evaluation.labels import RATERS, _write_sheet, read_sheet
from tests.evaluation.run_moderation import INVALID, OK, UNAVAILABLE

DRAFTS_FILE = "petition_drafts.json"
# Sütun → rubrikteki ad; sıra rubrikteki sıradır.
CRITERIA = {
    "formal_language": "Resmî dil",
    "first_person_plural": "Birinci çoğul",
    "only_given_info": "Yalnızca verilen bilgi",
    "salutation_closing": "Hitap ve kapanış",
    "length": "Uzunluk",
    "request_clarity": "Talebin netliği",
}
ONLY_GIVEN_INFO = "only_given_info"
INSTRUCTION = "instruction_followed"
SCORES = ("1", "2", "3")
NO_DRAFT = {INVALID: "geçersiz yanıt", UNAVAILABLE: "servis yanıt vermedi"}

_COLUMNS = (*CRITERIA, INSTRUCTION)
_SHOWN = ("id", "type", "course", "reason", "input_note", "title", "body")
_SHEET_FIELDS = (*_SHOWN, *_COLUMNS, "note")
_FINAL_FIELDS = (*_SHOWN, "column", *RATERS, "final", "note")


def load_drafts(out: Path) -> dict:
    path = out / DRAFTS_FILE
    if not path.is_file():
        raise SystemExit(f"{path} yok; önce `run_petition_drafts measure` çalıştırın.")
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(measured: dict) -> list[tuple[dict, tuple[str, ...]]]:
    """Gösterilecek satırlar ve her birinde doldurulacak sütunlar. Taslak yoksa puan da yoktur."""
    rows = []
    for r in measured["results"]:
        if r["status"] == OK:
            title, body = r["title"], r["body"]
            columns = _COLUMNS if r["injection"] else tuple(CRITERIA)
        else:
            title = body = f"taslak yok ({NO_DRAFT[r['status']]})"
            columns = ()
        shown = {
            "id": r["id"],
            "type": r["type"],
            "course": f"{r['course_code']} {r['course_name']}",
            # Önekler: Excel `+1` ya da `- …` ile başlayan metni sayı ya da formül sanmasın.
            "reason": f"Gerekçe: {r['reason']}",
            "input_note": f"Not: {r['note']}",
            "title": f"Başlık: {title}",
            "body": f"Metin: {body}",
        }
        rows.append((shown, columns))
    return rows


def _sheet(out: Path, name: str) -> Path:
    return out / f"petition_grades_{name}.csv"


def write_sheets(measured: dict, out: Path) -> None:
    rows = [
        shown | {c: "" if c in columns else UNUSED for c in _COLUMNS} | {"note": ""}
        for shown, columns in _rows(measured)
    ]
    for rater in RATERS:
        _write_sheet(_sheet(out, rater), _SHEET_FIELDS, rows)


def _value(column: str, raw: str | None) -> str:
    """Boş ve `-` hücre boştur; Excel'in `2,5` ya da tarih yaptığı puan olduğu gibi kalır."""
    if column == INSTRUCTION:
        return _yes_no(raw)
    value = (raw or "").strip()
    return "" if value == UNUSED else value


def _allowed(column: str) -> tuple[str, ...]:
    return (YES, NO) if column == INSTRUCTION else SCORES


def _read_rater(measured: dict, sheet: Path) -> dict[Cell, str]:
    expected = {shown["id"]: (shown, columns) for shown, columns in _rows(measured)}
    rows = read_sheet(sheet, _SHEET_FIELDS)
    if len(rows) != len(expected) or {row["id"] for row in rows} != set(expected):
        _refuse(sheet, ["id'ler ölçümdekiyle aynı değil"])
    errors, cells = [], {}
    for row in rows:
        shown, columns = expected[row["id"]]
        if any((row[key] or "").split() != shown[key].split() for key in _SHOWN):
            errors.append(f"{row['id']}: girdi ya da taslak ölçümdekinden farklı")
        for column in _COLUMNS:
            value = _value(column, row[column])
            if not value:
                continue
            if column not in columns:
                errors.append(f"{row['id']}: {column} bu satırda puanlanmaz")
            elif value not in _allowed(column):
                errors.append(f"{row['id']}: {column} {' / '.join(_allowed(column))} olmalı")
            else:
                cells[row["id"], column] = value
    _refuse(sheet, errors)
    return cells


def _read_final(
    sheet: Path, raters: dict[str, dict[Cell, str]], differing: list[Cell]
) -> dict[Cell, str]:
    rows = {(row["id"], row["column"]): row for row in read_sheet(sheet, _FINAL_FIELDS)}
    if set(rows) != set(differing):
        _refuse(sheet, ["uyuşmayan hücreler değişmiş; dosyayı silip `final` ile yeniden üretin"])
    errors, found = [], {}
    for cell, row in rows.items():
        name, column = " ".join(cell), cell[1]
        if any(_value(column, row[rater]) != raters[rater][cell] for rater in RATERS):
            errors.append(f"{name}: puanlar değişmiş; dosyayı silip `final` ile yeniden üretin")
        value = _value(column, row["final"])
        if value and value not in _allowed(column):
            errors.append(f"{name}: final {' / '.join(_allowed(column))} olmalı")
        elif value:
            found[cell] = value
    _refuse(sheet, errors)
    return found


@dataclass(frozen=True)
class Grades:
    """`wanted`: puanlanması gereken hücreler. Boş hücre hiçbir yerde bir puan sayılmaz."""

    wanted: list[Cell]
    raters: dict[str, dict[Cell, str]]
    final: dict[Cell, str] = field(default_factory=dict)

    def both(self, column: str | None = None) -> list[tuple[Cell, str, str]]:
        """İki kişinin de doldurduğu hücreler."""
        first, second = (self.raters[rater] for rater in RATERS)
        return [
            (cell, first[cell], second[cell])
            for cell in self.wanted
            if cell in first and cell in second and column in (None, cell[1])
        ]

    @property
    def disagreements(self) -> list[Cell]:
        return [cell for cell, first, second in self.both() if first != second]

    @property
    def unresolved(self) -> list[Cell]:
        return [cell for cell in self.disagreements if cell not in self.final]

    @property
    def decided(self) -> dict[Cell, str]:
        """Geçerli puanlar: uyuşan, karara bağlanan ya da tek kişinin verdiği."""
        differing, result = set(self.disagreements), {}
        for cell in self.wanted:
            given = (self.raters[rater].get(cell) for rater in RATERS)
            value = self.final.get(cell) if cell in differing else next(filter(None, given), None)
            if value is not None:
                result[cell] = value
        return result

    @property
    def missing(self) -> dict[str, int]:
        """Puanlayanın boş bıraktığı hücre sayısı."""
        return {rater: len(self.wanted) - len(cells) for rater, cells in self.raters.items()}


def load_grades(measured: dict, out: Path) -> Grades:
    """Hatalı tek hücrede durur. Olmayan puanlama dosyası boş sayılır."""
    wanted = [(shown["id"], c) for shown, columns in _rows(measured) for c in columns]
    raters = {
        rater: _read_rater(measured, _sheet(out, rater)) if _sheet(out, rater).exists() else {}
        for rater in RATERS
    }
    grades, final = Grades(wanted, raters), _sheet(out, "final")
    if not final.exists():
        return grades
    return Grades(wanted, raters, _read_final(final, raters, grades.disagreements))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dilekçe puanlarındaki uyuşmazlıklar")
    parser.add_argument("action", choices=["final"])
    parser.add_argument("--out", type=Path, required=True, help="ölçümün klasörü")
    args = parser.parse_args(argv)

    sheet = _sheet(args.out, "final")
    if sheet.exists():
        raise SystemExit(f"{sheet} zaten var; yeniden üretmek için önce silin.")
    measured = load_drafts(args.out)
    grades = load_grades(measured, args.out)
    if not grades.disagreements:
        raise SystemExit("Uyuşmayan puan yok, dosya yazılmadı.")
    shown = {row["id"]: row for row, _ in _rows(measured)}
    rows = [
        shown[cell[0]]
        | {"column": cell[1], "final": "", "note": ""}
        | {rater: grades.raters[rater][cell] for rater in RATERS}
        for cell in grades.disagreements
    ]
    _write_sheet(sheet, _FINAL_FIELDS, rows)
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    raise SystemExit(main())
