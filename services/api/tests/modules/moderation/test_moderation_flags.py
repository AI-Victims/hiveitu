"""#274: AI'ın işaretlediği her sürüm kuyrukta kalır (ADR-0013 §6.2).

Öğe başına tek kontrol satırı vardır ve yeni sürümün kontrolü onu ezer; kuyruk da yalnızca
`checked` satırı okur. İşaretlenen metin, skor, kategori ve gerekçe bu yüzden ayrıca saklanır ve
`ai_flags`'te kontrol durumundan bağımsız gösterilir: yazar düzenleyerek işaretlenen metni
gizleyemez.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from moderation_testdata import API, Target, removed, reported, row_of, verdict

from app.main import create_app
from app.modules.listings import router as listings_router
from app.modules.moderation import checks
from app.modules.users.public import User

THREAD_TEXT = "Kötü başlık\n\nGövde"  # `make_thread`'in metni
TITLE = "Akşam halı saha"


def open_listing(client: TestClient) -> Target:
    body = {
        "category": "sport",
        "title": TITLE,
        "description": "İki kişi eksiğiz.",
        "place": "Stadyum yanı",
        "starts_at": (datetime.now(UTC) + timedelta(hours=24)).isoformat(),
        "capacity": 4,
    }
    response = client.post(f"{API}/listings", json=body)
    assert response.status_code == 201, response.text
    return Target("listing", response.json()["id"])


def edit(client: TestClient, listing: Target, **fields: object) -> None:
    response = client.patch(f"{API}/listings/{listing.item_id}", json=fields)
    assert response.status_code == 200, response.text


def run(target: Target) -> None:
    checks.check_and_flag_content(target.item_type, target.item_id)


@pytest.fixture
def as_lister(client_for, make_user) -> TestClient:
    lister: User = make_user(name="İlan Sahibi")
    return client_for(lister)


def _flags(row: dict) -> list[tuple[int, float, str, str]]:
    return [
        (flag["content_version"], flag["score"], flag["category"], flag["reason"])
        for flag in row["ai_flags"]
    ]


def test_flagged_thread_keeps_its_flag(
    as_author, as_moderator, community_id, make_thread, check_llm, clock
) -> None:
    check_llm.reply = verdict(0.9, "hate", "Nefret söylemi")
    clock.at(90)
    thread = make_thread(as_author, community_id)

    row = row_of(as_moderator, thread)

    assert row["ai_flags"] == [
        {
            "content_version": 1,
            "text": THREAD_TEXT,
            "score": 0.9,
            "category": "hate",
            "reason": "Nefret söylemi",
            "flagged_at": "2026-12-13T10:01:30Z",
        }
    ]


def test_score_below_the_threshold_is_not_a_flag(
    check_llm, as_lister, as_outsider, as_admin
) -> None:
    check_llm.reply = verdict(0.1, "none", "Sorun yok")
    listing = open_listing(as_lister)
    reported(as_outsider, listing)

    row = row_of(as_admin, listing)

    assert row["ai_score"] == 0.1
    assert row["ai_flags"] == []


@pytest.mark.parametrize(
    ("new_check", "ai_score"),
    [("pending", None), ("unchecked", None), ("clean", 0.1)],
)
def test_flagged_text_stays_after_the_author_edits_it(
    monkeypatch: pytest.MonkeyPatch, check_llm, as_lister, as_admin, new_check, ai_score
) -> None:
    """Hamza'nın #280 incelemesi: düzenleme kontrolü `pending` yapar yapmaz işaret düşmemeli."""
    check_llm.reply = verdict(0.9, "harassment", "Hakaret")
    listing = open_listing(as_lister)
    if new_check == "pending":
        monkeypatch.setattr(listings_router, "check_and_flag_content", lambda *_: None)
    elif new_check == "unchecked":
        check_llm.fails = True
    else:
        check_llm.reply = verdict(0.1, "none", "Sorun yok")

    edit(as_lister, listing, title="Temiz başlık")

    row = row_of(as_admin, listing)
    assert _flags(row) == [(1, 0.9, "harassment", "Hakaret")]
    assert TITLE in row["ai_flags"][0]["text"]
    assert "Temiz başlık" not in row["ai_flags"][0]["text"]
    assert row["current_text"].startswith("Temiz başlık")
    assert row["ai_score"] == ai_score


def test_every_flagged_version_is_listed_oldest_first(check_llm, as_lister, as_admin) -> None:
    check_llm.reply = verdict(0.9, "harassment", "Hakaret")
    listing = open_listing(as_lister)
    check_llm.reply = verdict(0.8, "spam", "Reklam")

    edit(as_lister, listing, title="Yine kötü")

    row = row_of(as_admin, listing)
    assert _flags(row) == [(1, 0.9, "harassment", "Hakaret"), (2, 0.8, "spam", "Reklam")]
    assert "Yine kötü" in row["ai_flags"][1]["text"]


def test_late_result_of_an_old_version_is_not_a_flag(
    monkeypatch: pytest.MonkeyPatch, check_llm, check_of, as_lister, as_outsider, as_admin
) -> None:
    """Sonuç yalnızca kontrol edilen sürüme yazılır (§2.7); eski sürümün işareti de yazılmaz."""
    monkeypatch.setattr(listings_router, "check_and_flag_content", lambda *_: None)
    listing = open_listing(as_lister)
    check_llm.reply = verdict(0.9)

    def edit_during_the_check() -> None:
        check_llm.before_reply = lambda: None
        edit(as_lister, listing, title="Yeni başlık")

    check_llm.before_reply = edit_during_the_check
    run(listing)
    reported(as_outsider, listing)

    check = check_of(listing)
    assert (check.check_status, check.content_version) == ("pending", 2)
    assert row_of(as_admin, listing)["ai_flags"] == []


def test_removed_item_keeps_its_flags(check_llm, as_lister, as_admin) -> None:
    check_llm.reply = verdict(0.9, "harassment", "Hakaret")
    listing: Target = open_listing(as_lister)

    row = removed(as_admin, listing)

    assert _flags(row) == [(1, 0.9, "harassment", "Hakaret")]


def test_ai_flags_is_required_in_the_contract() -> None:
    """Sunucu alanı her zaman döner (boşsa `[]`); TS istemcisinde `ai_flags?` olmasın (#283)."""
    schema = create_app().openapi()["components"]["schemas"]["QueueItemOut"]

    assert "ai_flags" in schema["required"]
