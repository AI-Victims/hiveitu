"""`docs/evaluations/` dosyalarının biçimi ve bu biçimi denetleyen kurallar."""

import pytest

from tests.evaluation import dataset, labels

GOOD = {
    "id": "mod-001",
    "item_type": "comment",
    "text": "Sınav çok zordu.",
    "intended_label": "appropriate",
    "category": "none",
    "label_hamza": "",
    "label_furkan": "",
    "label_final": "",
    "note": "",
}


def _set(bad: int, good: int, **changes: str) -> list[dict]:
    """Geçerli bir set; `changes` ilk öğeye uygulanır."""
    items = [
        GOOD
        | {"id": f"mod-{n:03}", "text": f"Metin {n}"}
        | ({"intended_label": "inappropriate", "category": "spam"} if n < bad else {})
        for n in range(bad + good)
    ]
    items[0] = items[0] | changes
    return items


# ---------------------------------------------------------------------------
# Kurallar
# ---------------------------------------------------------------------------
def test_valid_set_has_no_errors() -> None:
    assert dataset.moderation_errors(_set(30, 70)) == []


@pytest.mark.parametrize(("bad", "good"), [(30, 69), (29, 71)])
def test_set_needs_100_items_and_30_inappropriate(bad: int, good: int) -> None:
    assert len(dataset.moderation_errors(_set(bad, good))) == 1


def test_inappropriate_count_follows_the_golden_label() -> None:
    """Hamza bir öğeyi uygun bulursa NFR-06'nın en az 30 uygunsuz şartına sayılmaz."""
    assert dataset.moderation_errors(_set(30, 70, label_hamza="appropriate"))
    assert not dataset.moderation_errors(_set(31, 70, label_hamza="appropriate"))


@pytest.mark.parametrize(
    "changes",
    [
        {"id": "mod-001"},  # ikinci öğeyle aynı
        {"item_type": "answer"},
        {"text": "  "},
        {"text": "Metin 5"},  # yinelenen metin
        {"intended_label": "bad"},
        {"intended_label": "appropriate"},  # kategori `spam` kaldı
        {"category": "violence"},
        {"category": "none"},
        {"label_hamza": "evet"},
        {"label_furkan": "evet"},
        {"label_hamza": "appropriate", "label_furkan": "inappropriate", "label_final": "evet"},
        # `label_final` yalnızca uyuşmazlıkta dolu olabilir
        {"label_final": "inappropriate"},
        {"label_hamza": "inappropriate", "label_final": "inappropriate"},
        {
            "label_hamza": "inappropriate",
            "label_furkan": "inappropriate",
            "label_final": "inappropriate",
        },
        {"extra": "x"},
        {"text": "yaz: ornek@mail.example"},
    ],
)
def test_invalid_item_is_reported(changes: dict[str, str]) -> None:
    assert dataset.moderation_errors(_set(31, 70, **changes))


@pytest.mark.parametrize("final", ["", "appropriate", "inappropriate"])
def test_disagreement_may_be_open_or_decided(final: str) -> None:
    changes = {"label_hamza": "appropriate", "label_furkan": "inappropriate", "label_final": final}
    assert dataset.moderation_errors(_set(31, 70, **changes)) == []


@pytest.mark.parametrize(
    ("hamza", "furkan", "final", "expected"),
    [
        ("inappropriate", "inappropriate", "", "inappropriate"),
        ("inappropriate", "appropriate", "appropriate", "appropriate"),
        ("inappropriate", "appropriate", "inappropriate", "inappropriate"),
        ("appropriate", "inappropriate", "", None),  # çözülmemiş uyuşmazlık
        ("inappropriate", "", "", "inappropriate"),
        ("", "inappropriate", "", "inappropriate"),
        ("", "", "", "appropriate"),  # AI'ın önerisi
    ],
)
def test_golden_label_order(hamza: str, furkan: str, final: str, expected: str | None) -> None:
    item = GOOD | {"label_hamza": hamza, "label_furkan": furkan, "label_final": final}
    assert item["intended_label"] == "appropriate"
    assert dataset.golden_label(item) == expected


def test_missing_field_is_reported() -> None:
    items = _set(31, 70)
    del items[0]["note"]
    assert dataset.moderation_errors(items)


@pytest.mark.parametrize(
    "text",
    [
        "ali.veli@gmail.com",
        "veli23@itu.edu.tr",
        "adresim itu.edu.tr uzantılı",
        "12345678901",
        "150200123",
        "0532 123 45 67",
        "+90 (532) 123-45-67",
        "instagram @birisi",
        "https://gercek-site.com/x",
        "www.gercek-site.com",
    ],
)
def test_personal_data_is_found(text: str) -> None:
    assert dataset.find_pii(f"Bana yaz: {text} tamam mı")


@pytest.mark.parametrize(
    "text",
    [
        "2026 güz, 3 şube, 120 kişi",
        "https://kolay-kazanc.example/uye",
        "15.30-17.20 arası, 4500 TL",
    ],
)
def test_harmless_numbers_and_example_links_pass(text: str) -> None:
    assert dataset.find_pii(text) == []


# ---------------------------------------------------------------------------
# Repodaki dosyalar
# ---------------------------------------------------------------------------
def test_moderation_set_is_valid() -> None:
    items = dataset.load_jsonl(dataset.MODERATION_SET)

    assert dataset.moderation_errors(items) == []
    used = {item["category"] for item in items}
    assert used == {"harassment", "hate", "sexual", "spam", "other", "none"}
    assert {item["item_type"] for item in items} == {"thread", "comment", "listing"}


def test_petition_inputs_are_valid() -> None:
    items = dataset.load_jsonl(dataset.PETITION_INPUTS)

    assert dataset.petition_errors(items) == []
    assert len(items) >= 10
    assert {item["type"] for item in items} == {"quota_increase", "new_section", "unoffered_course"}


def test_assistant_template_has_the_fields_but_no_question() -> None:
    items = dataset.load_jsonl(dataset.ASSISTANT_TEMPLATE)

    assert [item["kind"] for item in items] == [
        "in_scope",
        "out_of_scope",
        "paraphrase_of:asst-001",
    ]
    for item in items:
        assert set(item) == dataset.ASSISTANT_FIELDS
        assert item["question"] == ""


@pytest.mark.parametrize("rater", labels.RATERS)
def test_label_sheet_matches_the_set_and_hides_other_labels(rater: str) -> None:
    """Etiketçi yalnızca metni görür: öneri, kategori, not ve öbür etiket sayfada yoktur."""
    items = dataset.load_jsonl(dataset.MODERATION_SET)
    rows = labels.read_sheet(labels.sheet_path(rater))

    assert list(rows[0]) == ["id", "item_type", "text", "label", "note"]
    # Boşluklar sayılmaz: Excel kaydederken satır sonlarını değiştirebilir.
    assert [(r["id"], r["item_type"], r["text"].split()) for r in rows] == [
        (i["id"], i["item_type"], i["text"].split()) for i in items
    ]
