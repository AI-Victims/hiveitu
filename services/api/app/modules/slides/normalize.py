"""Soru normalizasyonu ve önbellek anahtarı (#41, ADR-0006 §3 ve uygulama notu (a)).

`question_norm` = NFKC → Türkçe küçük harf (`İ`→`i`, `I`→`ı`, sonra `lower()`) → Unicode
noktalama (P*) silinir → boşluklar birleştirilir ve kırpılır.

`question_hash` = `question_norm`'un SHA-256'sı (64 karakter hex, ASCII). Unique key bu hash
üzerindedir: uzun soru InnoDB index sınırını aşar ve sunucu collation'ı aksan duyarsızdır.
"""

import hashlib
import unicodedata

_TURKISH_UPPER = str.maketrans({"İ": "i", "I": "ı"})


def turkish_lower(text: str) -> str:
    """NFKC, ardından Türkçe küçük harf (`İ`→`i`, `I`→`ı`, sonra `lower()`)."""
    return unicodedata.normalize("NFKC", text).translate(_TURKISH_UPPER).lower()


def normalize_question(question: str) -> str:
    text = turkish_lower(question)
    text = "".join(ch for ch in text if not unicodedata.category(ch).startswith("P"))
    return " ".join(text.split())


def question_hash(question_norm: str) -> str:
    return hashlib.sha256(question_norm.encode("utf-8")).hexdigest()
