"""Soru normalizasyonu ve anahtar hash'i (#41, ADR-0006 §3 ve uygulama notu (a)).

`question_norm` = NFKC → `İ`→`i`, `I`→`ı` → küçük harf → Unicode noktalama (P*) silinir →
boşluklar birleştirilir ve kırpılır. `question_hash` = `question_norm`'un SHA-256'sı (hex).
"""

import hashlib

import pytest

from app.modules.slides.normalize import normalize_question, question_hash


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("İSTANBUL", "istanbul"),
        ("istanbul", "istanbul"),
        ("IŞIK", "ışık"),
        ("ışık", "ışık"),
        ("ISIK", "ısık"),
        ("ÇĞÖŞÜ", "çğöşü"),
        ("TCP El Sıkışması", "tcp el sıkışması"),
    ],
)
def test_turkish_case_folding(question: str, expected: str) -> None:
    assert normalize_question(question) == expected


def test_dotless_and_dotted_i_stay_apart() -> None:
    assert normalize_question("ı") != normalize_question("i")
    assert normalize_question("ISIK") != normalize_question("isik")
    assert normalize_question("şık") != normalize_question("sık")


def test_nfkc_folds_full_width_characters() -> None:
    assert normalize_question("ｔｃｐ ｎｅｄｉｒ") == "tcp nedir"


def test_decomposed_capital_dotted_i_becomes_plain_i() -> None:
    # NFD: "I" + U+0307 (birleşik nokta). NFKC bunu "İ" yapar, o da "i" olur.
    decomposed = "İSTANBUL"

    assert normalize_question(decomposed) == "istanbul"
    assert "̇" not in normalize_question(decomposed)


def test_plain_lower_of_dotted_capital_would_leave_combining_dot() -> None:
    # Python'un `str.lower()`'ı "İ" için "i̇" (i + U+0307) üretir; normalizasyon bunu önler.
    assert "İ".lower() == "i̇"
    assert normalize_question("İ") == "i"


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("TCP nedir?", "tcp nedir"),
        ("«TCP» nedir?!", "tcp nedir"),
        ("Ağ katmanı, nedir…", "ağ katmanı nedir"),
        ("  çoklu   boşluk\t\nve satır  ", "çoklu boşluk ve satır"),
        ("TCP — nedir?", "tcp nedir"),
    ],
)
def test_punctuation_removed_and_whitespace_collapsed(question: str, expected: str) -> None:
    assert normalize_question(question) == expected


def test_punctuation_only_question_normalizes_to_empty() -> None:
    # Böyle sorular önbelleğe alınmaz (`documents.ask`); hepsi aynı hash'e inerdi.
    assert normalize_question("¿?!...—") == ""


def test_equivalent_wordings_share_one_norm() -> None:
    assert normalize_question("TCP EL SIKIŞMASI nasıl yapılır?") == normalize_question(
        "  tcp el sıkışması   nasıl yapılır "
    )


def test_question_hash_is_sha256_hex_of_norm() -> None:
    norm = normalize_question("TCP nedir?")

    digest = question_hash(norm)

    assert digest == hashlib.sha256(norm.encode("utf-8")).hexdigest()
    assert len(digest) == 64
    assert digest.isascii()
