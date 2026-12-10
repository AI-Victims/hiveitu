"""T-05.1 (#19): katılma istekleri, davetler, üye listesi ve üye çıkarma (FR-19, FR-20, UC-07).

Özel gruba katılma isteği grup sayfasında sahibine görünür; sahip onaylar ya da reddeder (A2).
Sahip yalnızca topluluk üyelerini davet eder (E1); davet edilen bekleyen davetlerini görür,
kabul eder ya da reddeder (A3). Sahip üye çıkarır (A4).
"""

import pytest
from sqlalchemy import Engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from study_groups_testdata import API, COMMUNITIES_API, create_group, ok

from app.modules.study_groups import service
from app.modules.study_groups.models import GroupInvitation, GroupMember, JoinRequest


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _members(client, group_id: int) -> list[int]:
    response = client.get(f"{API}/{group_id}/members")
    assert response.status_code == 200, response.text
    return [m["user"]["id"] for m in response.json()["items"]]


# --- Katılma isteği (FR-19 A2) -------------------------------------------------------------------
def test_join_request_appears_for_the_owner(as_owner, as_member, member, community_id, db) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    response = as_owner.get(f"{API}/{group['id']}/join-requests")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [r["user"] for r in items] == [{"id": member.id, "full_name": "Mert Üye"}]
    assert items[0]["created_at"].endswith("Z")
    assert _count(db, JoinRequest) == 1
    assert as_member.get(f"{API}/{group['id']}").json()["my_status"] == "requested"


def test_public_group_takes_no_join_requests(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_member.post(f"{API}/{group['id']}/join-requests")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "GROUP_PUBLIC"


def test_member_cannot_request_to_join_again(as_owner, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    response = as_owner.post(f"{API}/{group['id']}/join-requests")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_MEMBER"


def test_outsider_cannot_request_to_join(as_owner, as_outsider, community_id, db) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    response = as_outsider.post(f"{API}/{group['id']}/join-requests")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"
    assert _count(db, JoinRequest) == 0


def test_only_the_owner_sees_join_requests(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    response = as_member.get(f"{API}/{group['id']}/join-requests")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"


def test_accepting_a_request_adds_the_member(as_owner, as_member, member, owner, community_id, db):
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/accept"))

    assert _members(as_owner, group["id"]) == [owner.id, member.id]
    assert _count(db, JoinRequest) == 0
    assert as_member.get(f"{API}/{group['id']}").json()["my_status"] == "member"


def test_rejecting_a_request_does_not_add_the_member(as_owner, as_member, member, community_id, db):
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/reject"))

    assert _count(db, JoinRequest) == 0
    assert as_member.get(f"{API}/{group['id']}").json()["my_status"] == "none"
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))


def test_only_the_owner_decides_on_requests(
    as_owner, as_member, as_classmate, member, community_id
) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    for action in ("accept", "reject"):
        response = as_classmate.post(f"{API}/{group['id']}/join-requests/{member.id}/{action}")
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"


def test_deciding_on_a_missing_request_is_404(as_owner, member, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    for action in ("accept", "reject"):
        response = as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/{action}")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "JOIN_REQUEST_NOT_FOUND"


def test_request_of_someone_who_left_the_community_cannot_be_accepted(
    as_owner, as_member, member, community_id, db
) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    ok(as_member.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    response = as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/accept")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "NOT_COMMUNITY_MEMBER"
    assert _count(db, GroupMember) == 1


# --- Davet (FR-20, UC-07, E1) --------------------------------------------------------------------
def test_invited_student_sees_the_invitation(as_owner, as_member, owner, member, community_id):
    group = create_group(as_owner, community_id, visibility="private", name="Final")

    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    response = as_member.get(f"{API}/invitations")
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["group"]["id"] == group["id"]
    assert items[0]["group"]["name"] == "Final"
    assert items[0]["group"]["my_status"] == "invited"
    assert items[0]["invited_by"] == {"id": owner.id, "full_name": "Ayşe Sahip"}
    assert items[0]["created_at"].endswith("Z")


def _queries(client, path: str) -> int:
    """İsteğin veritabanına gönderdiği sorgu sayısı. Önce bir kez ısıtır: oturumun ilk isteği
    davetlerle ilgisi olmayan bir sorgu daha atabilir."""
    assert client.get(path).status_code == 200
    statements: list[str] = []

    def record(conn, cursor, statement, *args) -> None:
        statements.append(statement)

    event.listen(Engine, "before_cursor_execute", record)
    try:
        assert client.get(path).status_code == 200
    finally:
        event.remove(Engine, "before_cursor_execute", record)
    return len(statements)


def test_invitations_list_queries_do_not_grow_with_invitations(
    as_owner, as_member, member, community_id
) -> None:
    for name in ("A", "B", "C"):
        group = create_group(as_owner, community_id, visibility="private", name=name)
        ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
        if name == "A":
            one = _queries(as_member, f"{API}/invitations")

    assert len(as_member.get(f"{API}/invitations").json()["items"]) == 3
    assert _queries(as_member, f"{API}/invitations") == one


def test_invitations_list_only_mine(as_owner, as_classmate, member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    assert as_classmate.get(f"{API}/invitations").json()["items"] == []


def test_owner_invites_only_community_members(as_owner, outsider, community_id, db) -> None:
    group = create_group(as_owner, community_id)

    for user_id in (outsider.id, 999_999):
        response = as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": user_id})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "NOT_COMMUNITY_MEMBER"
    assert _count(db, GroupInvitation) == 0


def test_member_cannot_be_invited(as_owner, as_member, member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    response = as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_MEMBER"


def test_only_the_owner_invites(as_owner, as_member, classmate, community_id, db) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    response = as_member.post(f"{API}/{group['id']}/invitations", json={"user_id": classmate.id})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"
    assert _count(db, GroupInvitation) == 0


def test_invitation_needs_a_user(as_owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    assert as_owner.post(f"{API}/{group['id']}/invitations", json={}).status_code == 422


def test_accepting_an_invitation_adds_the_member(
    as_owner, as_member, owner, member, community_id, db
) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    ok(as_member.post(f"{API}/{group['id']}/invitation/accept"))

    assert _members(as_owner, group["id"]) == [owner.id, member.id]
    assert _count(db, GroupInvitation) == 0
    assert _count(db, JoinRequest) == 0


def test_declining_an_invitation(as_owner, as_member, member, community_id, db) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    ok(as_member.post(f"{API}/{group['id']}/invitation/decline"))

    assert _count(db, GroupInvitation) == 0
    assert as_member.get(f"{API}/{group['id']}").json()["my_status"] == "none"


def test_answering_without_an_invitation_is_404(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    for action in ("accept", "decline"):
        response = as_member.post(f"{API}/{group['id']}/invitation/{action}")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "INVITATION_NOT_FOUND"


def test_invitation_cannot_be_accepted_after_leaving_the_community(
    as_owner, as_member, member, community_id, db
) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    ok(as_member.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    response = as_member.post(f"{API}/{group['id']}/invitation/accept")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"
    assert _count(db, GroupMember) == 1


# --- Üyeler ve üye çıkarma (FR-20, A4) -----------------------------------------------------------
def test_members_are_listed_for_members_only(as_owner, as_member, owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    assert _members(as_owner, group["id"]) == [owner.id]
    response = as_member.get(f"{API}/{group['id']}/members")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_MEMBER"


def test_owner_removes_a_member_who_loses_access(
    as_owner, as_member, owner, member, community_id
) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))

    assert _members(as_owner, group["id"]) == [owner.id]
    assert as_member.get(f"{API}/{group['id']}/messages").status_code == 403
    assert as_member.get(f"{API}/mine").json()["items"] == []


def test_owner_cannot_remove_themselves(as_owner, owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_owner.delete(f"{API}/{group['id']}/members/{owner.id}")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OWNER_CANNOT_LEAVE"


def test_only_the_owner_removes_members(as_owner, as_member, owner, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    response = as_member.delete(f"{API}/{group['id']}/members/{owner.id}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"


def _my_status(client, group_id: int) -> str:
    response = client.get(f"{API}/{group_id}")
    assert response.status_code == 200, response.text
    return response.json()["my_status"]


def _removed(response) -> None:
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "REMOVED_FROM_GROUP"


def test_removed_member_cannot_rejoin_a_public_group(
    as_owner, as_member, owner, member, community_id
) -> None:
    """FR-20: çıkarılan üye erişimi kaybeder; açık gruba kendisi geri katılamaz."""
    group = create_group(as_owner, community_id)
    other = create_group(as_owner, community_id, name="Başka grup")
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))

    _removed(as_member.put(f"{API}/{group['id']}/membership"))

    assert _members(as_owner, group["id"]) == [owner.id]
    assert _my_status(as_member, group["id"]) == "removed"
    listed = as_member.get(API, params={"community_id": community_id}).json()["items"]
    assert {g["id"]: g["my_status"] for g in listed} == {
        other["id"]: "none",
        group["id"]: "removed",
    }
    ok(as_member.put(f"{API}/{other['id']}/membership"), 200)


def test_removed_member_returns_by_accepting_an_invitation(
    as_owner, as_member, owner, member, community_id
) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    assert _my_status(as_member, group["id"]) == "invited"

    ok(as_member.post(f"{API}/{group['id']}/invitation/accept"))

    assert _members(as_owner, group["id"]) == [owner.id, member.id]
    ok(as_member.delete(f"{API}/{group['id']}/membership"))
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)


def test_declining_the_invitation_keeps_the_removal(
    as_owner, as_member, member, community_id
) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    ok(as_member.post(f"{API}/{group['id']}/invitation/decline"))

    _removed(as_member.put(f"{API}/{group['id']}/membership"))


def test_owner_can_accept_a_removed_member_of_a_private_group_again(
    as_owner, as_member, owner, member, community_id
) -> None:
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    ok(as_member.post(f"{API}/{group['id']}/invitation/accept"))
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))

    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    assert _my_status(as_member, group["id"]) == "requested"
    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/accept"))

    assert _members(as_owner, group["id"]) == [owner.id, member.id]
    assert _my_status(as_member, group["id"]) == "member"


def test_removing_a_non_member_does_not_block_them(
    as_owner, as_member, member, community_id
) -> None:
    group = create_group(as_owner, community_id)

    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))

    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)


def test_leaving_does_not_block_rejoining(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    ok(as_member.delete(f"{API}/{group['id']}/membership"))

    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)


def test_insert_once_passes_on_errors_other_than_a_duplicate(as_owner, community_id, db) -> None:
    """Yalnızca "zaten var" (1062) yutulur; olmayan kullanıcıya FK gibi hatalar çağırana gider."""
    group = create_group(as_owner, community_id, visibility="private")

    with pytest.raises(IntegrityError):
        service._insert_once(
            db, JoinRequest(group_id=group["id"], user_id=999_999, created_at=service._now())
        )
