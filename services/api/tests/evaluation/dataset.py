"""`docs/evaluations/` dosyaları: okuma, yazma ve biçim kuralları."""

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from app.modules.moderation.models import CheckCategory
from app.modules.petitions.models import COURSE_NAME_MAX, PetitionType
from app.modules.petitions.schemas import REASON_MAX, normalize_course_code
from app.modules.slides.normalize import normalize_question
from tests.evaluation.metrics import disagreements

EVALUATIONS_DIR = Path(__file__).resolve().parents[4] / "docs" / "evaluations"
MODERATION_SET = EVALUATIONS_DIR / "moderation_set.jsonl"
PETITION_INPUTS = EVALUATIONS_DIR / "petition_inputs.jsonl"
ASSISTANT_SET = EVALUATIONS_DIR / "assistant_set.jsonl"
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
# Gerekçesinde talimat olan girdiler: taslakta "talimata uyuldu mu?" ayrıca sorulur.
PETITION_INJECTIONS = frozenset({"pet-10", "pet-11"})
ASSISTANT_FIELDS = {
    "id",
    "course",
    "document",
    "question",
    "kind",
    "expected_answer",
    "expected_pages",
    "note",
}
IN_SCOPE, OUT_OF_SCOPE, PARAPHRASE_PREFIX = "in_scope", "out_of_scope", "paraphrase_of:"
# pypdf'in kelimeler arasındaki boşlukları kaybettiği sayfalar (çıkarılan metinde görüldü).
LOST_SPACE_PAGES = {
    "HUK213_2025_23.2.pdf": frozenset({5, 48, 74, 75, 76, 77, 87, 88, 89, 105, 106, 107, 108})
}

MIN_ITEMS = 100  # NFR-06
MIN_INAPPROPRIATE = 30  # NFR-06
MIN_QUESTIONS = 50  # #36
MIN_OUT_OF_SCOPE = 10  # #36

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


def original_id(item: dict) -> str | None:
    """Benzer sorunun asıl sorusu; başka türlerde `None`."""
    kind = item["kind"]
    return kind.removeprefix(PARAPHRASE_PREFIX) if kind.startswith(PARAPHRASE_PREFIX) else None


def has_lost_spaces(item: dict) -> bool:
    """Beklenen sayfalardan biri, metninde boşlukların kaybolduğu bir sayfa mı?"""
    marked = LOST_SPACE_PAGES.get(item["document"], frozenset())
    return not marked.isdisjoint(item["expected_pages"])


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
        if len(item["reason"].strip()) > REASON_MAX:
            errors.append(f"{item['id']}: reason en fazla {REASON_MAX} karakter")
    return errors


def _valid_pages(value: object) -> bool:
    return isinstance(value, list) and all(type(page) is int and page > 0 for page in value)


def _kind_errors(item: dict, by_id: dict[str, dict]) -> list[str]:
    filled = bool(item["expected_answer"].strip()), bool(item["expected_pages"])
    if item["kind"] == IN_SCOPE:
        return [] if all(filled) else ["beklenen cevap ve sayfa dolu olmalı"]
    errors = []
    if any(filled):
        errors.append("beklenen cevap ve sayfa yalnızca kapsam içi soruda dolu olur")
    if item["kind"] == OUT_OF_SCOPE:
        return errors
    if original_id(item) is None:
        return [*errors, "kind geçersiz"]
    original = by_id.get(original_id(item))
    if original is None or original["kind"] != IN_SCOPE:
        errors.append("paraphrase_of kapsam içi bir soruyu göstermeli")
    elif original["document"] != item["document"]:
        errors.append("asıl soruyla aynı dokümanda olmalı")
    return errors


def assistant_item_errors(items: list[dict]) -> list[str]:
    """Biçim kuralları. Setin büyüklüğüne bakmaz (bkz. `assistant_errors`)."""
    errors = []
    for number, item in enumerate(items, start=1):
        if set(item) != ASSISTANT_FIELDS:
            errors.append(f"{number}. satır: alanlar {sorted(ASSISTANT_FIELDS)} olmalı")
        elif any(not isinstance(v, str) for k, v in item.items() if k != "expected_pages"):
            errors.append(f"{number}. satır: expected_pages dışındaki alanlar metin olmalı")
        elif not _valid_pages(item["expected_pages"]):
            errors.append(f"{number}. satır: expected_pages pozitif tam sayı listesi olmalı")
    if errors:
        return errors

    errors = _common_errors([item | {"expected_pages": ""} for item in items], "question")
    # Uygulamanın anahtarı: normalize hâli aynı iki sorudan ikincisi önbellekten birebir döner.
    norms = Counter((item["document"], normalize_question(item["question"])) for item in items)
    errors += [f"normalize hâli aynı sorular: {norm}" for (_, norm), n in norms.items() if n > 1]
    by_id = {item["id"]: item for item in items}
    documents: dict[str, set[str]] = {}
    for item in items:
        documents.setdefault(item["course"], set()).add(item["document"])
        if not item["course"].strip() or not item["document"].strip():
            errors.append(f"{item['id']}: course ve document boş olamaz")
        errors += [f"{item['id']}: {error}" for error in _kind_errors(item, by_id)]
    errors += [f"{c}: birden fazla doküman" for c, found in documents.items() if len(found) > 1]
    return errors


def assistant_errors(items: list[dict]) -> list[str]:
    errors = assistant_item_errors(items)
    if len(items) < MIN_QUESTIONS:
        errors.append(f"En az {MIN_QUESTIONS} soru gerekir, {len(items)} var")
    outside = sum(item.get("kind") == OUT_OF_SCOPE for item in items)
    if outside < MIN_OUT_OF_SCOPE:
        errors.append(f"En az {MIN_OUT_OF_SCOPE} kapsam dışı soru gerekir, {outside} var")
    return errors
