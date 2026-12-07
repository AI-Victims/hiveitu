"""T-05.1 (#19): grubun başlığı (FR-21) ve `since` ile polling (ADR-0009).

Açık ya da özel, her grubun başlığını yalnızca üyeleri okur ve yazar. Saat `clock` fixture'ıyla
ilerletilir; `next_since` yalnızca `SETTLE_SECONDS`'tan eski mesajları geçer.
"""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from study_groups_testdata import API, T0, create_group, ok

from app.core.errors import NotFoundError
from app.core.pagination import encode_cursor
from app.modules.study_groups.models import GroupMessage
from app.modules.study_groups.public import remove_message
from app.modules.users.public import Role, set_user_roles


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _post(client, group_id: int, body: str) -> dict:
    response = client.post(f"{API}/{group_id}/messages", json={"body": body})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def group(as_owner, as_member, community_id) -> dict:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    return group


def test_member_writes_and_reads_the_thread(as_owner, as_member, member, group, clock) -> None:
    message = _post(as_member, group["id"], "  Yarın 14.00'te kütüphane?  ")

    assert message["group_id"] == group["id"]
    assert message["body"] == "Yarın 14.00'te kütüphane?"
    assert message["author"] == {"id": member.id, "full_name": "Mert Üye"}
    assert message["is_removed"] is False
    assert message["created_at"].endswith("Z")

    clock.at(1)
    _post(as_owner, group["id"], "Olur")
    page = as_owner.get(f"{API}/{group['id']}/messages").json()
    assert [m["body"] for m in page["items"]] == ["Yarın 14.00'te kütüphane?", "Olur"]
    assert page["next_cursor"] is None
    assert page["next_since"]


@pytest.mark.parametrize("body", ["   ", "x" * 5001])
def test_invalid_message_is_rejected(as_member, group, db, body) -> None:
    response = as_member.post(f"{API}/{group['id']}/messages", json={"body": body})

    assert response.status_code == 422
    assert _count(db, GroupMessage) == 0


def test_non_member_cannot_read_or_write_even_a_public_group(
    as_classmate, group, db, clock
) -> None:
    read = as_classmate.get(f"{API}/{group['id']}/messages")
    write = as_classmate.post(f"{API}/{group['id']}/messages", json={"body": "Merhaba"})

    for response in (read, write):
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "NOT_GROUP_MEMBER"
    assert _count(db, GroupMessage) == 0


def test_outsider_cannot_read_the_thread(as_outsider, group) -> None:
    response = as_outsider.get(f"{API}/{group['id']}/messages")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_thread_of_an_unknown_group_is_404(as_owner) -> None:
    response = as_owner.get(f"{API}/999999/messages")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "STUDY_GROUP_NOT_FOUND"


def test_writing_needs_the_student_role(client_for, member, group, db) -> None:
    set_user_roles(db, member.id, [Role.ADMIN])
    db.commit()
    db.refresh(member)
    client = client_for(member)  # istemci rolleri kurulduğu anda okur

    assert client.post(f"{API}/{group['id']}/messages", json={"body": "x"}).status_code == 403


def test_older_messages_page_with_a_cursor(as_owner, group, clock) -> None:
    for i in range(3):
        clock.at(i)
        _post(as_owner, group["id"], f"m{i}")

    latest = as_owner.get(f"{API}/{group['id']}/messages", params={"limit": 2}).json()
    older = as_owner.get(
        f"{API}/{group['id']}/messages", params={"limit": 2, "cursor": latest["next_cursor"]}
    ).json()

    assert [m["body"] for m in latest["items"]] == ["m1", "m2"]
    assert [m["body"] for m in older["items"]] == ["m0"]
    assert older["next_since"] is None


def test_polling_returns_new_messages_once_they_settle(as_owner, as_member, group, clock) -> None:
    _post(as_owner, group["id"], "ilk")
    clock.at(10)
    since = as_member.get(f"{API}/{group['id']}/messages").json()["next_since"]

    _post(as_owner, group["id"], "yeni")
    clock.at(11)
    fresh = as_member.get(f"{API}/{group['id']}/messages", params={"since": since}).json()
    assert [m["body"] for m in fresh["items"]] == ["yeni"]
    assert fresh["next_since"] == since  # henüz oturmadı: bir sonraki çağrıda tekrar gelir

    clock.at(20)
    settled = as_member.get(f"{API}/{group['id']}/messages", params={"since": since}).json()
    assert [m["body"] for m in settled["items"]] == ["yeni"]
    after = as_member.get(
        f"{API}/{group['id']}/messages", params={"since": settled["next_since"]}
    ).json()
    assert after["items"] == []


def test_removed_message_shows_up_in_polling_without_its_body(as_owner, group, clock, db) -> None:
    message = _post(as_owner, group["id"], "uygunsuz")
    clock.at(10)
    since = as_owner.get(f"{API}/{group['id']}/messages").json()["next_since"]

    clock.at(11)
    remove_message(db, message["id"])
    remove_message(db, message["id"])
    db.commit()

    clock.at(20)
    items = as_owner.get(f"{API}/{group['id']}/messages", params={"since": since}).json()["items"]
    assert [(m["id"], m["body"], m["is_removed"]) for m in items] == [(message["id"], None, True)]


def test_removing_an_unknown_message_raises(db) -> None:
    with pytest.raises(NotFoundError):
        remove_message(db, 999_999)


def test_invalid_since_is_400(as_owner, group) -> None:
    response = as_owner.get(f"{API}/{group['id']}/messages", params={"since": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SINCE"


@pytest.mark.parametrize("values", [["2026-12-07", 1], [T0, "1"], [T0, True]])
def test_since_with_wrong_value_types_is_400(as_owner, group, values) -> None:
    since = encode_cursor(values)

    response = as_owner.get(f"{API}/{group['id']}/messages", params={"since": since})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SINCE"


def test_since_and_cursor_together_is_400(as_owner, group, clock) -> None:
    page = as_owner.get(f"{API}/{group['id']}/messages").json()

    response = as_owner.get(
        f"{API}/{group['id']}/messages", params={"since": page["next_since"], "cursor": "x"}
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SINCE_WITH_CURSOR"
