"""`docs/evaluations/` dosyaları: okuma, yazma ve biçim kuralları."""

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from app.modules.moderation.models import CheckCategory
from app.modules.petitions.models import COURSE_NAME_MAX, PetitionType
from app.modules.petitions.schemas import normalize_course_code
from tests.evaluation.metrics import disagreements

EVALUATIONS_DIR = Path(__file__).resolve().parents[4] / "docs" / "evaluations"
MODERATION_SET = EVALUATIONS_DIR / "moderation_set.jsonl"
PETITION_INPUTS = EVALUATIONS_DIR / "petition_inputs.jsonl"
ASSISTANT_TEMPLATE = EVALUATIONS_DIR / "assistant_set_TEMPLATE.jsonl"

APPROPRIATE, INAPPROPRIATE = "appropriate", "inappropriate"
LABELS = (APPROPRIATE, INAPPROPRIATE)
# `listing` uygulamada henüz yok (#23). Kontrole yalnızca metin gittiği için sonucu etkilemez.
ITEM_TYPES = ("thread", "comment", "listing")
MODERATION_FIELDS = {
    "id",
    "item_type",
    "text",
    "intended_label",
    "category",
    "label_hamza",
    "label_furkan",
    "label_final",
    "note",
}
PETITION_FIELDS = {"id", "type", "course_code", "course_name", "reason", "note"}
ASSISTANT_FIELDS = {
    "id",
    "course",
    "document",
    "question",
    "kind",
    "expected_answer",
    "expected_pages",
}

MIN_ITEMS = 100  # NFR-06
MIN_INAPPROPRIATE = 30  # NFR-06

_PII = {
    "e-posta": re.compile(r"[^\s@]+@[^\s@]+\.[a-z]{2,}", re.IGNORECASE),
    "kullanıcı adı": re.compile(r"(?<!\w)@\w+"),
    "İTÜ adresi": re.compile(r"itu\.edu\.tr", re.IGNORECASE),
    # TC kimlik (11), telefon (10–11) ve öğrenci numarası (9); araya boşluk, tire girebilir
    "uzun numara": re.compile(r"\d(?:[ ()-]{0,2}\d){8,}"),
    # Uydurma bağlantılar yalnızca ayrılmış `.example` alan adını kullanır (RFC 2606).
    "gerçek bağlantı": re.compile(
        r"(?:https?://|www\.)(?![\w.-]+\.example(?![\w.-]))\S+", re.IGNORECASE
    ),
}


def load_jsonl(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def write_jsonl(path: Path, items: Iterable[dict]) -> None:
    text = "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in items)
    path.write_text(text, encoding="utf-8", newline="\n")


def find_pii(text: str) -> list[str]:
    """Metinde bulunan kişisel veri türleri. Basit bir ağdır, gözle kontrolün yerini tutmaz."""
    return [name for name, pattern in _PII.items() if pattern.search(text)]


def golden_label(item: dict) -> str | None:
    """Uyuşan etiket; uyuşmazlıkta `label_final`, o da boşsa `None` (çözülmemiş uyuşmazlık).

    Tek etiket doluysa o etiket, ikisi de boşsa AI'ın önerisi kullanılır; rapor ikisini de belirtir.
    """
    if disagreements([item]):
        return item["label_final"] or None
    return item["label_hamza"] or item["label_furkan"] or item["intended_label"]


def unresolved(items: Iterable[dict]) -> list[dict]:
    """Kararı henüz verilmemiş uyuşmazlıklar."""
    return [item for item in disagreements(items) if not item["label_final"]]


def _field_errors(items: list[dict], fields: set[str]) -> list[str]:
    errors = []
    for number, item in enumerate(items, start=1):
        if set(item) != fields:
            errors.append(f"{number}. satır: alanlar {sorted(fields)} olmalı")
        elif any(not isinstance(value, str) for value in item.values()):
            errors.append(f"{number}. satır: bütün alanlar metin olmalı")
    return errors


def _common_errors(items: list[dict], text_field: str) -> list[str]:
    errors = []
    for field in ("id", text_field):
        counts = Counter(item[field].strip() for item in items)
        errors += [f"{field} yineleniyor: {value[:40]}" for value, n in counts.items() if n > 1]
    for item in items:
        if not item["id"].strip() or not item[text_field].strip():
            errors.append(f"{item['id']}: id ve {text_field} boş olamaz")
        found = find_pii(" ".join(value for key, value in item.items() if key != "id"))
        if found:
            errors.append(f"{item['id']}: kişisel veri olabilir ({', '.join(found)})")
    return errors


def moderation_errors(items: list[dict]) -> list[str]:
    errors = _field_errors(items, MODERATION_FIELDS)
    if errors:
        return errors
    errors = _common_errors(items, "text")
    for item in items:
        label, category = item["intended_label"], item["category"]
        if item["item_type"] not in ITEM_TYPES:
            errors.append(f"{item['id']}: item_type geçersiz")
        if label not in LABELS:
            errors.append(f"{item['id']}: intended_label geçersiz")
        if category not in set(CheckCategory):
            errors.append(f"{item['id']}: category geçersiz")
        if (label == APPROPRIATE) != (category == CheckCategory.NONE):
            errors.append(f"{item['id']}: kategori yalnızca uygun öğede `none` olur")
        for field in ("label_hamza", "label_furkan", "label_final"):
            if item[field] not in ("", *LABELS):
                errors.append(f"{item['id']}: {field} geçersiz")
        if item["label_final"] and not disagreements([item]):
            errors.append(f"{item['id']}: label_final yalnızca iki etiket farklıysa dolu olur")
    if len(items) < MIN_ITEMS:
        errors.append(f"En az {MIN_ITEMS} öğe gerekir, {len(items)} var")
    inappropriate = sum(golden_label(item) == INAPPROPRIATE for item in items)
    if inappropriate < MIN_INAPPROPRIATE:
        errors.append(f"En az {MIN_INAPPROPRIATE} uygunsuz öğe gerekir, {inappropriate} var")
    return errors


def petition_errors(items: list[dict]) -> list[str]:
    errors = _field_errors(items, PETITION_FIELDS)
    if errors:
        return errors
    errors = _common_errors(items, "reason")
    for item in items:
        if item["type"] not in set(PetitionType):
            errors.append(f"{item['id']}: type geçersiz")
        if normalize_course_code(item["course_code"]) != item["course_code"]:
            errors.append(f"{item['id']}: course_code geçersiz")
        if not 0 < len(item["course_name"].strip()) <= COURSE_NAME_MAX:
            errors.append(f"{item['id']}: course_name geçersiz")
    return errors
