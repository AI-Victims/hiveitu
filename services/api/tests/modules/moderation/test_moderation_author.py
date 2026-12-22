"""#422 eki: kuyrukta ve kontrol edilemeyenler listesinde içeriğin sahibi.

Aynı kişinin tekrar eden uygunsuz içeriği fark edilsin diye gösterilir. E-postayı yalnızca admin
görür.
"""

from datetime import UTC, datetime, timedelta

import pytest
from moderation_testdata import (
    API,
    QUEUE,
    Target,
    act,
    dismissed,
    queue,
    removed,
    reported,
    row_of,
)
from sqlalchemy import event, update

from app.main import create_app
from app.modules.moderation.models import ModerationItem
from app.modules.users.public import UserStatus, set_user_status

UNCHECKED = f"{API}/moderation/unchecked"


def person(user, *, email: bool) -> dict:
    return {"id": user.id, "full_name": user.full_name, "email": user.email if email else None}


def unchecked(client) -> list[dict]:
    response = client.get(UNCHECKED)
    assert response.status_code == 200, response.text
    return response.json()["items"]


@pytest.fixture
def listing(client_for, author) -> Target:
    body = {
        "category": "sport",
        "title": "Akşam halı saha",
        "description": "İki kişi eksiğiz.",
        "place": "Stadyum yanı",
        "starts_at": (datetime.now(UTC) + timedelta(hours=24)).isoformat(),
        "capacity": 4,
    }
    response = client_for(author).post(f"{API}/listings", json=body)
    assert response.status_code == 201, response.text
    return Target("listing", response.json()["id"])


# --- Doğru yazar ---------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["thread", "comment", "listing"])
def test_admin_sees_the_author_with_the_email(request, as_admin, as_reporter, author, kind) -> None:
    target = request.getfixturevalue(kind)
    (listed,) = [i for i in unchecked(as_admin) if i["item_type"] == kind]
    assert listed["author"] == person(author, email=True)

    reported(as_reporter, target)
    assert row_of(as_admin, target)["author"] == person(author, email=True)


def test_each_row_has_its_own_author(
    as_moderator, as_reporter, as_second, second, author, thread, make_thread, community_id
) -> None:
    other = make_thread(as_second, community_id)
    reported(as_reporter, thread)
    reported(as_reporter, other)

    assert row_of(as_moderator, thread)["author"] == person(author, email=False)
    assert row_of(as_moderator, other)["author"] == person(second, email=False)


def test_answer_has_no_author(as_admin, as_reporter, answer) -> None:
    reported(as_reporter, answer)
    assert row_of(as_admin, answer)["author"] is None


def test_missing_content_has_no_author(db, as_admin, as_reporter, thread) -> None:
    reported(as_reporter, thread)
    db.execute(update(ModerationItem).values(item_id=999_999))
    db.commit()

    (row,) = queue(as_admin)["items"]
    assert (row["author"], row["current_text"]) == (None, None)


@pytest.mark.parametrize("kind", ["thread", "comment", "listing"])
def test_removed_item_keeps_its_author_but_not_its_text(
    request, as_admin, as_reporter, author, kind
) -> None:
    target = request.getfixturevalue(kind)
    reported(as_reporter, target)

    for row in (removed(as_admin, target), row_of(as_admin, target)):
        assert (row["state"], row["current_text"]) == ("removed", None)
        assert row["author"] == person(author, email=True)


def test_suspended_author_is_still_shown(db, as_admin, as_reporter, author, thread) -> None:
    (listed,) = unchecked(as_admin)
    reported(as_reporter, thread)
    set_user_status(db, author.id, UserStatus.SUSPENDED)
    db.commit()

    assert row_of(as_admin, thread)["author"] == listed["author"] == person(author, email=True)


# --- E-posta yalnızca admin'e --------------------------------------------------------------------
def test_moderator_never_gets_the_email(as_moderator, as_reporter, author, thread, comment) -> None:
    """Beş uç: kontrol edilemeyenler, kuyruğa al, kuyruk, reddet, kaldır."""
    responses = [as_moderator.get(UNCHECKED)]
    check_id = next(
        i["id"] for i in responses[0].json()["items"] if i["item_type"] == comment.item_type
    )
    responses.append(as_moderator.post(f"{UNCHECKED}/{check_id}/queue"))
    reported(as_reporter, thread)
    item_id = row_of(as_moderator, thread)["id"]
    responses.append(as_moderator.get(QUEUE))
    # İkinci çağrılar değişiklik yapmadan dönen yoldur.
    for action in ("dismiss", "dismiss", "remove", "remove"):
        responses.append(act(as_moderator, item_id, action))

    for response in responses:
        assert response.status_code == 200, response.text
        body = response.json()
        for row in body.get("items", [body]):
            assert row["author"] == person(author, email=False)
        assert "@itu.edu.tr" not in response.text


def test_admin_gets_the_email_from_every_endpoint(as_admin, as_reporter, author, thread) -> None:
    (listed,) = unchecked(as_admin)
    queued = as_admin.post(f"{UNCHECKED}/{listed['id']}/queue").json()
    reported(as_reporter, thread)

    rows = [listed, queued, dismissed(as_admin, thread), removed(as_admin, thread)]
    assert [row["author"] for row in rows] == [person(author, email=True)] * 4


# --- Sorgu sayısı ve sözleşme --------------------------------------------------------------------
@pytest.mark.parametrize("path", [QUEUE, UNCHECKED])
def test_authors_are_read_with_one_query(
    db, as_admin, as_reporter, join, make_user, make_thread, community_id, path
) -> None:
    for _ in range(5):
        target = make_thread(join(make_user(), community_id), community_id)
        if path == QUEUE:
            reported(as_reporter, target)
    seen: list[str] = []

    def record(_conn, _cursor, statement, *_rest) -> None:
        if statement.startswith("SELECT"):
            seen.append(statement)

    connection = db.connection()
    event.listen(connection, "before_cursor_execute", record)
    try:
        counts = []
        for limit in (1, 5):
            seen.clear()
            db.expunge_all()
            items = as_admin.get(path, params={"limit": limit}).json()["items"]
            assert len({item["author"]["id"] for item in items}) == limit
            counts.append(len(seen))
    finally:
        event.remove(connection, "before_cursor_execute", record)
    assert counts[0] == counts[1]
    (authors,) = [s for s in seen if "\nFROM users " in s]
    assert "password_hash" not in authors


def test_author_is_required_in_the_contract() -> None:
    schemas = create_app().openapi()["components"]["schemas"]

    for name in ("QueueItemOut", "UncheckedItemOut"):
        assert "author" in schemas[name]["required"]
    assert set(schemas["ContentAuthorOut"]["required"]) == {"id", "full_name", "email"}
    assert set(schemas["PersonOut"]["properties"]) == {"id", "full_name"}
