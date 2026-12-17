"""#23 PR 2: ilanların bildirilmesi, AI kontrolü ve admin kuyruğu (FR-40–FR-42; ADR-0013).

İlanların topluluğu yoktur: kuyrukta ve kontrol edilemeyenler listesinde yalnızca adminler görür
(§6.3). Her öğrenci bildirebilir. Düzenlenen ilan yeniden kontrol edilir (§2.6–2.7); sonuç
yalnızca kontrol edilen sürüme yazılır.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from moderation_testdata import (
    API,
    Target,
    code,
    dismissed,
    queue,
    removed,
    report,
    reported,
    row_of,
    verdict,
)
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.listings import router as listings_router
from app.modules.listings.models import Listing
from app.modules.moderation import checks, service
from app.modules.moderation.models import ModerationCheck
from app.modules.notifications.models import Notification
from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify
from app.modules.users.public import User

LISTINGS = f"{API}/listings"
TITLE = "Akşam halı saha"
PLACE = "Stadyum yanı"
DESCRIPTION = "İki kişi eksiğiz."


def _future(hours: int = 24) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


def open_listing(client: TestClient, **overrides: object) -> Target:
    body = {
        "category": "sport",
        "title": TITLE,
        "description": DESCRIPTION,
        "place": PLACE,
        "starts_at": _future(),
        "capacity": 4,
        **overrides,
    }
    response = client.post(LISTINGS, json=body)
    assert response.status_code == 201, response.text
    return Target("listing", response.json()["id"])


def edit(client: TestClient, listing: Target, **fields: object) -> dict:
    response = client.patch(f"{LISTINGS}/{listing.item_id}", json=fields)
    assert response.status_code == 200, response.text
    return response.json()


def run(target: Target) -> None:
    checks.check_and_flag_content(target.item_type, target.item_id)


@pytest.fixture
def lister(make_user) -> User:
    return make_user(name="İlan Sahibi")


@pytest.fixture
def as_lister(client_for, lister: User) -> TestClient:
    return client_for(lister)


@pytest.fixture
def no_listing_task(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """Kontrol başlatılır ama çalışmaz; istekten hemen sonraki durum görülür."""
    started: list[tuple[str, int]] = []
    monkeypatch.setattr(
        listings_router,
        "check_and_flag_content",
        lambda item_type, item_id: started.append((item_type, item_id)),
    )
    return started


@pytest.fixture
def listing(as_lister: TestClient) -> Target:
    return open_listing(as_lister)


# --- Kayıt ve kontrol (FR-41) --------------------------------------------------------------------
def test_new_listing_is_registered_as_pending_without_a_community(
    no_listing_task, check_llm, check_of, listing
) -> None:
    check = check_of(listing)

    assert (check.check_status, check.content_version) == ("pending", 1)
    assert check.community_id is None
    assert no_listing_task == [("listing", listing.item_id)]
    assert check_llm.prompts == []


def test_ai_gets_the_title_place_and_description_but_no_name(
    check_llm, check_of, listing, lister
) -> None:
    (prompt, _system) = check_llm.prompts[-1]

    for part in (TITLE, PLACE, DESCRIPTION):
        assert part in prompt
    assert lister.full_name not in prompt
    assert check_of(listing).check_status == "unchecked"  # varsayılan yanıt geçersiz


def test_flagged_listing_reaches_admins_but_not_moderators(
    check_llm, as_lister, as_admin, as_moderator
) -> None:
    check_llm.reply = verdict(0.9)

    listing = open_listing(as_lister)

    row = row_of(as_admin, listing)
    assert (row["state"], row["report_count"], row["community_id"]) == ("open", 0, None)
    assert row["ai_score"] == 0.9
    assert queue(as_moderator)["items"] == []


def test_unchecked_listing_is_listed_for_admins_only(
    check_llm, listing, as_admin, as_moderator
) -> None:
    admin_view = as_admin.get(f"{API}/moderation/unchecked").json()["items"]
    moderator_view = as_moderator.get(f"{API}/moderation/unchecked").json()["items"]

    assert [(i["item_type"], i["item_id"]) for i in admin_view] == [("listing", listing.item_id)]
    assert moderator_view == []


def test_admin_queues_an_unchecked_listing_and_a_moderator_cannot(
    check_llm, listing, as_admin, as_moderator
) -> None:
    (unchecked,) = as_admin.get(f"{API}/moderation/unchecked").json()["items"]
    path = f"{API}/moderation/unchecked/{unchecked['id']}/queue"

    assert as_moderator.post(path).status_code == 403
    response = as_admin.post(path)

    assert response.status_code == 200, response.text
    row = row_of(as_admin, listing)
    assert (row["state"], row["report_count"]) == ("open", 0)


# --- Düzenleme ve yeniden kontrol (§2.6–2.7) -----------------------------------------------------
@pytest.mark.parametrize(
    "fields",
    [{"title": "Sabah halı saha"}, {"place": "Kafe"}, {"description": "Bir kişi eksiğiz."}],
    ids=["title", "place", "description"],
)
def test_editing_the_text_checks_the_new_version(check_llm, check_of, as_lister, fields) -> None:
    check_llm.reply = verdict(0.1, "none", "Sorun yok")
    listing = open_listing(as_lister)

    edit(as_lister, listing, **fields)

    check = check_of(listing)
    assert (check.check_status, check.content_version, check.score) == ("checked", 2, 0.1)
    assert next(iter(fields.values())) in check.checked_text
    assert len(check_llm.prompts) == 2


@pytest.mark.parametrize(
    "fields",
    [{"capacity": 9}, {"category": "game"}, {"starts_at": _future(48)}, {}],
    ids=["capacity", "category", "time", "nothing"],
)
def test_editing_other_fields_does_not_recheck(
    no_listing_task, check_llm, check_of, listing, as_lister, fields
) -> None:
    edit(as_lister, listing, **fields)

    assert check_of(listing).content_version == 1
    assert no_listing_task == [("listing", listing.item_id)]


def test_resending_the_same_text_does_not_recheck(
    no_listing_task, check_of, listing, as_lister
) -> None:
    edit(as_lister, listing, title=TITLE, place=PLACE)

    assert check_of(listing).content_version == 1
    assert len(no_listing_task) == 1


def test_edit_resets_invalid_answers_but_keeps_paid_answers(
    db, no_listing_task, check_of, listing, as_lister
) -> None:
    """Yeni metin yeni deneme hakkı alır; ödenen yanıt sınırı (#227) sıfırlanmaz."""
    db.execute(
        update(ModerationCheck)
        .where(ModerationCheck.item_type == "listing", ModerationCheck.item_id == listing.item_id)
        .values(check_status="unchecked", invalid_answers=3, paid_answers=4)
    )
    db.commit()

    edit(as_lister, listing, title="Yeni başlık")

    check = check_of(listing)
    assert (check.check_status, check.content_version) == ("pending", 2)
    assert (check.invalid_answers, check.paid_answers) == (0, 4)
    assert no_listing_task[-1] == ("listing", listing.item_id)


def test_edit_registers_a_listing_that_has_no_check_yet(
    db, no_listing_task, check_of, listing, as_lister
) -> None:
    """#269 yayındayken açılan ilanların kontrol satırı yoktur."""
    db.delete(check_of(listing))
    db.commit()

    edit(as_lister, listing, title="Yeni başlık")

    check = check_of(listing)
    assert check is not None
    assert (check.check_status, check.community_id) == ("pending", None)


def test_result_for_an_edited_version_is_not_written(
    no_listing_task, check_llm, check_of, listing, as_lister
) -> None:
    """Eski metnin kontrolü düzenlemeden sonra biterse sonucu atılır (§2.7)."""
    check_llm.reply = verdict(0.9)

    def edit_during_the_check() -> None:
        check_llm.before_reply = lambda: None
        edit(as_lister, listing, title="Yeni başlık")

    check_llm.before_reply = edit_during_the_check
    run(listing)

    check = check_of(listing)
    assert (check.check_status, check.content_version, check.score) == ("pending", 2, None)

    check_llm.reply = verdict(0.1, "none", "Sorun yok")
    run(listing)

    check = check_of(listing)
    assert (check.check_status, check.content_version, check.score) == ("checked", 2, 0.1)
    assert "Yeni başlık" in check.checked_text


def test_rejected_text_edit_leaves_the_check_untouched(
    no_listing_task, check_of, listing, as_lister
) -> None:
    """İptal edilmiş ilanın metni düzenlenemez: sürüm artmaz, kontrol başlamaz."""
    assert as_lister.post(f"{LISTINGS}/{listing.item_id}/cancel").status_code == 200

    response = as_lister.patch(f"{LISTINGS}/{listing.item_id}", json={"title": "Yeni başlık"})

    assert (response.status_code, code(response)) == (409, "LISTING_CANCELLED")
    check = check_of(listing)
    assert (check.check_status, check.content_version) == ("pending", 1)
    assert no_listing_task == [("listing", listing.item_id)]


def test_dismissed_listing_returns_when_an_edit_is_flagged(check_llm, as_lister, as_admin) -> None:
    """§6.6: reddedilen öğe, düzenlenip yeniden işaretlenirse kuyruğa döner."""
    check_llm.reply = verdict(0.9)
    listing = open_listing(as_lister)
    dismissed(as_admin, listing)

    edit(as_lister, listing, title="Yine kötü başlık")

    assert row_of(as_admin, listing)["state"] == "open"


def test_dismissed_listing_stays_dismissed_when_an_edit_is_clean(
    check_llm, as_lister, as_admin
) -> None:
    check_llm.reply = verdict(0.9)
    listing = open_listing(as_lister)
    dismissed(as_admin, listing)
    check_llm.reply = verdict(0.1, "none", "Sorun yok")

    edit(as_lister, listing, title="Temiz başlık")

    assert row_of(as_admin, listing)["state"] == "dismissed"


def _unchecked(client: TestClient) -> list[dict]:
    response = client.get(f"{API}/moderation/unchecked")
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _dismissed_then_edited_unchecked(check_llm, check_of, as_lister, as_admin) -> Target:
    """İşaretlenen ilan reddedilir; yeni metni AI kontrol edemez (Hamza'nın #272 incelemesi)."""
    check_llm.reply = verdict(0.9)
    listing = open_listing(as_lister)
    dismissed(as_admin, listing)
    check_llm.fails = True

    edit(as_lister, listing, title="Yeni başlık")

    check = check_of(listing)
    assert (check.check_status, check.content_version) == ("unchecked", 2)
    return listing


def test_dismissed_listing_whose_edit_cannot_be_checked_is_listed_as_unchecked(
    check_llm, check_of, as_lister, as_admin
) -> None:
    """Reddeden insan eski metni gördü, yenisini görmedi: yeni metin kontrol edilemeyenlerde."""
    listing = _dismissed_then_edited_unchecked(check_llm, check_of, as_lister, as_admin)

    (unchecked,) = _unchecked(as_admin)

    assert (unchecked["item_type"], unchecked["item_id"]) == ("listing", listing.item_id)
    assert unchecked["current_text"].startswith("Yeni başlık")


def test_admin_reopens_a_dismissed_listing_whose_edit_cannot_be_checked(
    check_llm, check_of, as_lister, as_admin, as_moderator
) -> None:
    listing = _dismissed_then_edited_unchecked(check_llm, check_of, as_lister, as_admin)
    (unchecked,) = _unchecked(as_admin)
    path = f"{API}/moderation/unchecked/{unchecked['id']}/queue"

    assert as_moderator.post(path).status_code == 403
    response = as_admin.post(path)

    assert response.status_code == 200, response.text
    assert response.json()["state"] == "open"
    assert row_of(as_admin, listing)["state"] == "open"
    assert _unchecked(as_admin) == []


def test_late_result_of_the_first_version_does_not_reopen(
    no_listing_task, check_llm, listing, as_admin, as_outsider
) -> None:
    """İlk sürüm düzenlenmemiştir: reddedildikten sonra gelen işareti kararı açmaz."""
    reported(as_outsider, listing)
    dismissed(as_admin, listing)
    check_llm.reply = verdict(0.9)

    run(listing)

    assert row_of(as_admin, listing)["state"] == "dismissed"


# --- Bildirme (FR-40) ----------------------------------------------------------------------------
def test_any_student_can_report_a_listing(listing, as_outsider, as_admin, as_moderator) -> None:
    reported(as_outsider, listing)

    row = row_of(as_admin, listing)
    assert (row["state"], row["report_count"]) == ("open", 1)
    assert queue(as_moderator)["items"] == []


def test_author_cannot_report_their_own_listing(listing, as_lister) -> None:
    response = report(as_lister, listing)

    assert (response.status_code, code(response)) == (409, "CANNOT_REPORT_OWN_ITEM")


def test_missing_listing_cannot_be_reported(as_outsider) -> None:
    response = report(as_outsider, Target("listing", 999999999))

    assert (response.status_code, code(response)) == (404, "ITEM_NOT_FOUND")


def test_report_keeps_the_text_and_version_of_the_moment(
    no_listing_task, listing, as_lister, as_outsider, as_admin
) -> None:
    edit(as_lister, listing, title="İkinci başlık")
    reported(as_outsider, listing)
    edit(as_lister, listing, title="Üçüncü başlık")

    row = row_of(as_admin, listing)
    (text,) = [t for t in row["reported_texts"] if t["content_version"] == 2]
    assert "İkinci başlık" in text["text"]
    assert "Üçüncü başlık" in row["current_text"]


# --- Kaldırma (FR-42) ----------------------------------------------------------------------------
def test_admin_removes_a_listing(
    db: Session, listing, lister, as_lister, as_outsider, as_admin
) -> None:
    reported(as_outsider, listing)

    row = removed(as_admin, listing)

    assert row["state"] == "removed"
    assert TITLE in row["removed_text"]
    shown = as_lister.get(f"{LISTINGS}/{listing.item_id}").json()
    assert (shown["is_removed"], shown["title"]) == (True, "")
    assert listing.item_id not in {i["id"] for i in as_lister.get(LISTINGS).json()["items"]}
    events = db.scalars(
        select(Notification.event_type).where(
            Notification.user_id == lister.id,
            Notification.target_type == "listing",
            Notification.target_id == listing.item_id,
        )
    ).all()
    assert events == ["content_removed"]


def test_removed_listing_cannot_be_reported_or_edited(
    listing, as_lister, as_outsider, as_second, as_admin
) -> None:
    reported(as_outsider, listing)
    removed(as_admin, listing)

    response = report(as_second, listing)
    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")
    response = as_lister.patch(f"{LISTINGS}/{listing.item_id}", json={"title": "Geri"})
    assert (response.status_code, code(response)) == (409, "ITEM_REMOVED")


def test_title_copy_written_during_the_listing_removal_is_cleared(
    db: Session, listing, lister, as_outsider, as_admin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#289: katılma, ayrılma, düzenleme ve iptal bildirimleri commit'ten sonra yazılır; biri
    kaldırma commit edilirken yazılırsa başlığı taşır. Commit'ten sonra başlık bir kez daha
    silinir (konulardaki #131 gibi)."""
    reported(as_outsider, listing)

    def late_join_notice(*args, **kwargs) -> None:
        notify(
            db,
            user_id=lister.id,
            event=NotificationEvent.LISTING_JOINED,
            target_type=NotificationTarget.LISTING,
            target_id=listing.item_id,
            target_title=TITLE,
        )
        notify(*args, **kwargs)

    monkeypatch.setattr(service, "notify", late_join_notice)
    removed(as_admin, listing)

    titles = db.scalars(
        select(Notification.target_title).where(
            Notification.target_type == "listing", Notification.target_id == listing.item_id
        )
    ).all()
    assert titles == [None, None]


def test_moderator_cannot_decide_on_a_listing(listing, as_outsider, as_admin, as_moderator) -> None:
    reported(as_outsider, listing)
    item_id = row_of(as_admin, listing)["id"]

    response = as_moderator.post(f"{API}/moderation/items/{item_id}/remove")

    assert response.status_code == 403


def test_removing_a_listing_keeps_the_comment_with_the_same_id(
    db: Session, comment, lister, as_author, as_outsider, as_admin, thread
) -> None:
    """`_remove_content` ilan dalı yoksa aynı id'li yorumu kaldırır."""
    db.add(
        Listing(
            id=comment.item_id,
            author_id=lister.id,
            category="sport",
            title=TITLE,
            description=DESCRIPTION,
            place=PLACE,
            starts_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1),
            capacity=2,
            participant_count=0,
            status="active",
            created_at=datetime.now(UTC).replace(tzinfo=None),
            updated_at=datetime.now(UTC).replace(tzinfo=None),
        )
    )
    db.commit()
    listing = Target("listing", comment.item_id)
    reported(as_outsider, listing)

    removed(as_admin, listing)

    comments = as_author.get(f"{API}/communities/threads/{thread.item_id}/comments").json()
    (shown,) = comments["items"]
    assert (shown["id"], shown["is_removed"], shown["body"]) == (
        comment.item_id,
        False,
        "Kötü yorum",
    )
