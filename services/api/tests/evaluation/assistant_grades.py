"""Asistan cevaplarının iki kişi tarafından puanlanması.

Ölçüm her puanlayana aynı satırları içeren ayrı bir CSV yazar. Boş hücrelere `evet` ya da `hayır`
yazılır; `-` olan hücreler o satırda puanlanmaz. `final`, yalnızca iki kişinin ayrıştığı hücreleri
karar dosyasına yazar.

    cd services/api
    python -m tests.evaluation.assistant_grades final --out <ölçüm klasörü>
"""

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from app.modules.slides.normalize import normalize_question
from tests.evaluation import dataset
from tests.evaluation.labels import _write_sheet, read_sheet
from tests.evaluation.metrics import Agreement, agreement

# Asistanı Furkan yerine Yusuf puanladı; moderasyon ve dilekçede `labels.RATERS` geçerli.
RATERS = ("hamza", "yusuf")
ANSWERS_FILE = "assistant_answers.json"
YES, NO, UNUSED = "evet", "hayır", "-"
GRADE_COLUMNS = ("answer_correct", "pages_correct", "not_covered", "reuse_ok")
_SHOWN = (
    "id",
    "question",
    "stored_question",
    "answer",
    "pages",
    "expected_answer",
    "expected_pages",
)
_SHEET_FIELDS = (*_SHOWN, *GRADE_COLUMNS, "note")
_FINAL_FIELDS = (*_SHOWN, "column", *RATERS, "final", "note")

Cell = tuple[str, str]  # (satır id'si, sütun)


def load_answers(out: Path) -> dict:
    path = out / ANSWERS_FILE
    if not path.is_file():
        raise SystemExit(f"{path} yok; önce `run_assistant measure` çalıştırın.")
    return json.loads(path.read_text(encoding="utf-8"))


def _pages(numbers: list[int]) -> str:
    # Önek: Excel "4, 5"i sayıya ya da tarihe çevirmesin.
    return f"s. {', '.join(map(str, numbers))}" if numbers else "yok"


def _rows(measured: dict) -> list[tuple[dict, tuple[str, ...]]]:
    """Puanlanacak satırlar ve her birinde doldurulacak sütunlar."""
    rows = []
    for r in measured["results"]:
        if r["kind"] not in (dataset.IN_SCOPE, dataset.OUT_OF_SCOPE) or r["first"]["error"]:
            continue
        inside = r["kind"] == dataset.IN_SCOPE
        shown = {
            "question": r["question"],
            "stored_question": "",
            "answer": r["first"]["answer"],
            "pages": _pages(r["first"]["pages"]),
            "expected_answer": r["expected_answer"] if inside else "(dokümanda yok)",
            "expected_pages": _pages(r["expected_pages"]),
        }
        columns = ("answer_correct", "pages_correct") if inside else ("not_covered",)
        rows.append((r["id"], shown, columns))
    for pair in measured["pairs"]:
        shown = {key: pair[key] for key in ("question", "stored_question", "answer")} | {
            "pages": _pages(pair["pages"]),
            "expected_answer": "",
            "expected_pages": "",
        }
        rows.append((pair["id"], shown, ("reuse_ok",)))
    # Önek: madde imiyle ("- …") başlayan cevabı Excel formül sanmasın.
    return [
        ({"id": row_id} | shown | {"answer": f"Cevap: {shown['answer']}"}, columns)
        for row_id, shown, columns in rows
    ]


def _sheet(out: Path, name: str) -> Path:
    return out / f"assistant_grades_{name}.csv"


def write_sheets(measured: dict, out: Path) -> None:
    rows = [
        shown | {c: "" if c in columns else UNUSED for c in GRADE_COLUMNS} | {"note": ""}
        for shown, columns in _rows(measured)
    ]
    for rater in RATERS:
        _write_sheet(_sheet(out, rater), _SHEET_FIELDS, rows)


def _grade(value: str | None) -> str:
    found = normalize_question(value or "")  # Türkçe küçük harf: HAYIR → hayır; `-` → boş
    return NO if found == "hayir" else found


def _refuse(sheet: Path, errors: list[str]) -> None:
    if errors:
        raise SystemExit(f"{sheet.name} okunamadı:\n" + "\n".join(errors))


def _read_rater(measured: dict, sheet: Path) -> dict[Cell, str]:
    expected = {shown["id"]: (shown, columns) for shown, columns in _rows(measured)}
    rows = read_sheet(sheet, _SHEET_FIELDS)
    if len(rows) != len(expected) or {row["id"] for row in rows} != set(expected):
        _refuse(sheet, ["id'ler ölçümdekiyle aynı değil"])
    errors, cells = [], {}
    for row in rows:
        shown, columns = expected[row["id"]]
        if any((row[key] or "").split() != shown[key].split() for key in _SHOWN):
            errors.append(f"{row['id']}: soru, cevap ya da sayfa ölçümdekinden farklı")
        for column in GRADE_COLUMNS:
            grade = _grade(row[column])
            if column not in columns:
                if grade:
                    errors.append(f"{row['id']}: {column} bu satırda puanlanmaz")
            elif grade not in ("", YES, NO):
                errors.append(f"{row['id']}: {column} `{YES}` ya da `{NO}` olmalı")
            elif grade:
                cells[row["id"], column] = grade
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
        if any(_grade(row[rater]) != raters[rater][cell] for rater in RATERS):
            errors.append(f"{cell[0]} {cell[1]}: puanlar değişmiş; dosyayı silip yeniden üretin")
        grade = _grade(row["final"])
        if grade not in ("", YES, NO):
            errors.append(f"{cell[0]} {cell[1]}: final `{YES}` ya da `{NO}` olmalı")
        elif grade:
            found[cell] = grade
    _refuse(sheet, errors)
    return found


@dataclass(frozen=True)
class Grades:
    wanted: list[Cell]
    raters: dict[str, dict[Cell, str]]
    final: dict[Cell, str] = field(default_factory=dict)

    def _both(self) -> list[tuple[Cell, str, str]]:
        first, second = (self.raters[rater] for rater in RATERS)
        return [(c, first[c], second[c]) for c in self.wanted if c in first and c in second]

    @property
    def disagreements(self) -> list[Cell]:
        return [cell for cell, first, second in self._both() if first != second]

    @property
    def unresolved(self) -> list[Cell]:
        return [cell for cell in self.disagreements if cell not in self.final]

    @property
    def cells(self) -> dict[Cell, bool]:
        """Geçerli kararlar. Boş ya da uyuşmazlığı çözülmemiş hücre burada yoktur."""
        differing, result = set(self.disagreements), {}
        for cell in self.wanted:
            given = (self.raters[rater].get(cell) for rater in RATERS)
            grade = self.final.get(cell) if cell in differing else next(filter(None, given), None)
            if grade is not None:
                result[cell] = grade == YES
        return result

    @property
    def missing(self) -> dict[str, int]:
        """Puanlayanın boş bıraktığı hücre sayısı."""
        return {rater: len(self.wanted) - len(cells) for rater, cells in self.raters.items()}

    def agreement(self) -> Agreement:
        return agreement([(first, second) for _, first, second in self._both()])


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
    parser = argparse.ArgumentParser(description="Asistan puanlarındaki uyuşmazlıklar")
    parser.add_argument("action", choices=["final"])
    parser.add_argument("--out", type=Path, required=True, help="ölçümün klasörü")
    args = parser.parse_args(argv)

    sheet = _sheet(args.out, "final")
    if sheet.exists():
        raise SystemExit(f"{sheet} zaten var; yeniden üretmek için önce silin.")
    measured = load_answers(args.out)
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
