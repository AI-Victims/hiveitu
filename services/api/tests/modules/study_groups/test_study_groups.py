"""T-05.1 (#19): çalışma grupları, katılma ve ayrılma (FR-18, FR-19 A1, FR-09).

Topluluk üyesi grup açar, topluluğun gruplarını görür ve açık gruba doğrudan katılır.
Topluluk üyesi olmayan grupları göremez; topluluktan ayrılan, gruplarına erişimi kaybeder.
"""

import threading
import time
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select, text
from sqlalchemy.orm import Session
from study_groups_testdata import API, COMMUNITIES_API, create_group, ok

from app.modules.auth.public import CurrentUser
from app.modules.communities.public import ensure_community_for_course
from app.modules.study_groups import service
from app.modules.study_groups.models import GroupMember, StudyGroup
from app.modules.study_groups.schemas import GroupCreate
from app.modules.users.public import (
    Role,
    User,
    create_user,
    mark_email_verified,
    set_user_roles,
)


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _without_student_role(client_for, user, db: Session) -> TestClient:
    """Rolü değiştirip istemciyi sonra kurar: istemci rolleri kurulduğu anda okur."""
    set_user_roles(db, user.id, [Role.ADMIN])
    db.commit()
    db.refresh(user)
    return client_for(user)


# --- Kimliksiz istekler --------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", f"{API}?community_id=1"),
        ("post", API),
        ("get", f"{API}/mine"),
        ("get", f"{API}/invitations"),
        ("get", f"{API}/1"),
        ("put", f"{API}/1/membership"),
        ("delete", f"{API}/1/membership"),
        ("get", f"{API}/1/members"),
        ("delete", f"{API}/1/members/2"),
        ("post", f"{API}/1/join-requests"),
        ("get", f"{API}/1/join-requests"),
        ("post", f"{API}/1/join-requests/2/accept"),
        ("post", f"{API}/1/join-requests/2/reject"),
        ("post", f"{API}/1/invitations"),
        ("post", f"{API}/1/invitation/accept"),
        ("post", f"{API}/1/invitation/decline"),
        ("get", f"{API}/1/messages"),
        ("post", f"{API}/1/messages"),
        ("put", f"{API}/1/owner"),
    ],
)
def test_every_endpoint_needs_a_login(client: TestClient, db: Session, method, path) -> None:
    response = client.request(method, path, json={})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    ("who", "method", "path", "body"),
    [
        ("owner", "post", "", {"name": "Grup", "visibility": "public"}),
        ("member", "put", "/{group}/membership", None),
        ("owner", "delete", "/{group}/members/{member}", None),
        ("member", "post", "/{group}/join-requests", None),
        ("owner", "post", "/{group}/join-requests/{member}/accept", None),
        ("owner", "post", "/{group}/join-requests/{member}/reject", None),
        ("owner", "post", "/{group}/invitations", {"user_id": "member"}),
        ("member", "post", "/{group}/invitation/accept", None),
        ("owner", "post", "/{group}/messages", {"body": "Merhaba"}),
        ("owner", "put", "/{group}/owner", {"user_id": "member"}),
    ],
)
def test_every_write_needs_the_student_role(
    as_owner, as_member, client_for, owner, member, community_id, db, who, method, path, body
) -> None:
    """Rol kontrolü servisten önce gelir: kaldırılırsa her uç başka bir yanıt verir."""
    group = create_group(as_owner, community_id, visibility="private")
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    if body is not None:
        body = {"community_id": community_id, **body} if path == "" else body
        body = {"user_id": member.id} if body.get("user_id") == "member" else body
    client = _without_student_role(client_for, owner if who == "owner" else member, db)

    url = API + path.format(group=group["id"], member=member.id)
    response = client.request(method, url, json=body)

    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "FORBIDDEN"


# --- Grup açma (FR-18) ---------------------------------------------------------------------------
def test_community_member_creates_a_group_and_owns_it(as_owner, owner, community_id) -> None:
    response = as_owner.post(
        API,
        json={
            "community_id": community_id,
            "name": "  Final Çalışması  ",
            "description": " Haftada iki gün ",
            "visibility": "private",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["community_id"] == community_id
    assert body["name"] == "Final Çalışması"
    assert body["description"] == "Haftada iki gün"
    assert body["visibility"] == "private"
    assert body["owner"] == {"id": owner.id, "full_name": "Ayşe Sahip"}
    assert body["member_count"] == 1
    assert body["my_status"] == "owner"
    assert body["created_at"].endswith("Z")


def test_description_is_optional(as_owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    assert group["description"] == ""
    assert group["visibility"] == "public"


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "   ", "visibility": "public"},
        {"name": "x" * 101, "visibility": "public"},
        {"name": "Grup", "visibility": "secret"},
        {"name": "Grup", "visibility": "public", "description": "x" * 1001},
        {"visibility": "public"},
    ],
)
def test_invalid_group_is_rejected(as_owner, community_id, db, payload) -> None:
    response = as_owner.post(API, json={"community_id": community_id, **payload})

    assert response.status_code == 422
    assert _count(db, StudyGroup) == 0


def test_only_community_members_create_groups(as_outsider, community_id, db) -> None:
    response = as_outsider.post(
        API, json={"community_id": community_id, "name": "Grup", "visibility": "public"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"
    assert _count(db, StudyGroup) == 0


def test_creating_in_an_unknown_community_is_404(as_owner) -> None:
    response = as_owner.post(
        API, json={"community_id": 999_999, "name": "Grup", "visibility": "public"}
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


def test_creating_needs_the_student_role(client_for, owner, community_id, db) -> None:
    response = _without_student_role(client_for, owner, db).post(
        API, json={"community_id": community_id, "name": "Grup", "visibility": "public"}
    )

    assert response.status_code == 403
    assert _count(db, StudyGroup) == 0


# --- Topluluğun grupları -------------------------------------------------------------------------
def test_community_lists_public_and_private_groups_newest_first(
    as_owner, as_member, community_id, other_community_id
) -> None:
    first = create_group(as_owner, community_id, name="Açık")
    second = create_group(as_owner, community_id, visibility="private", name="Özel")
    create_group(as_owner, other_community_id, name="Başka topluluk")

    response = as_member.get(API, params={"community_id": community_id})

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert [g["id"] for g in items] == [second["id"], first["id"]]
    assert [g["my_status"] for g in items] == ["none", "none"]
    assert [g["visibility"] for g in items] == ["private", "public"]


def test_group_list_shows_my_status(as_owner, as_member, member, community_id) -> None:
    joined = create_group(as_owner, community_id, name="Katıldığım")
    invited = create_group(as_owner, community_id, visibility="private", name="Davetli")
    requested = create_group(as_owner, community_id, visibility="private", name="İstek")
    ok(as_member.put(f"{API}/{joined['id']}/membership"), 200)
    ok(as_owner.post(f"{API}/{invited['id']}/invitations", json={"user_id": member.id}))
    ok(as_member.post(f"{API}/{requested['id']}/join-requests"))

    items = as_member.get(API, params={"community_id": community_id}).json()["items"]

    assert {g["name"]: g["my_status"] for g in items} == {
        "Katıldığım": "member",
        "Davetli": "invited",
        "İstek": "requested",
    }
    assert {g["name"]: g["member_count"] for g in items}["Katıldığım"] == 2


def test_group_list_pages_with_a_cursor(as_owner, community_id) -> None:
    ids = [create_group(as_owner, community_id, name=f"G{i}")["id"] for i in range(3)]

    first = as_owner.get(API, params={"community_id": community_id, "limit": 2}).json()
    second = as_owner.get(
        API, params={"community_id": community_id, "limit": 2, "cursor": first["next_cursor"]}
    ).json()

    assert [g["id"] for g in first["items"] + second["items"]] == ids[::-1]
    assert second["next_cursor"] is None


def test_group_list_is_for_community_members_only(as_owner, as_outsider, community_id) -> None:
    create_group(as_owner, community_id)

    response = as_outsider.get(API, params={"community_id": community_id})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_group_list_of_an_unknown_community_is_404(as_owner) -> None:
    response = as_owner.get(API, params={"community_id": 999_999})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


def test_group_list_needs_a_community(as_owner) -> None:
    assert as_owner.get(API).status_code == 422


# --- Grup ayrıntısı ------------------------------------------------------------------------------
def test_community_member_sees_a_private_group(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    response = as_member.get(f"{API}/{group['id']}")

    assert response.status_code == 200, response.text
    assert response.json()["id"] == group["id"]
    assert response.json()["my_status"] == "none"


def test_outsider_cannot_see_a_group(as_owner, as_outsider, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_outsider.get(f"{API}/{group['id']}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_unknown_group_is_404(as_owner) -> None:
    response = as_owner.get(f"{API}/999999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "STUDY_GROUP_NOT_FOUND"


# --- Açık gruba katılma ve ayrılma (FR-19 A1) ----------------------------------------------------
def test_joining_a_public_group_is_immediate_and_idempotent(
    as_owner, as_member, community_id, db
) -> None:
    group = create_group(as_owner, community_id)

    first = as_member.put(f"{API}/{group['id']}/membership")
    again = as_member.put(f"{API}/{group['id']}/membership")

    assert first.status_code == 200, first.text
    assert first.json()["my_status"] == "member"
    assert again.json()["member_count"] == 2
    assert _count(db, GroupMember) == 2


def test_private_group_cannot_be_joined_directly(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id, visibility="private")

    response = as_member.put(f"{API}/{group['id']}/membership")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "GROUP_PRIVATE"


def test_outsider_cannot_join(as_owner, as_outsider, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_outsider.put(f"{API}/{group['id']}/membership")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_joining_needs_the_student_role(as_owner, client_for, member, community_id, db) -> None:
    group = create_group(as_owner, community_id)

    client = _without_student_role(client_for, member, db)

    assert client.put(f"{API}/{group['id']}/membership").status_code == 403


def test_joining_a_public_group_clears_my_pending_invitation(
    as_owner, as_member, member, community_id
) -> None:
    group = create_group(as_owner, community_id)
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    assert as_member.get(f"{API}/invitations").json()["items"] == []


def test_leaving_is_idempotent(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    ok(as_member.delete(f"{API}/{group['id']}/membership"))
    ok(as_member.delete(f"{API}/{group['id']}/membership"))

    assert as_owner.get(f"{API}/{group['id']}").json()["member_count"] == 1


def test_owner_cannot_leave(as_owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_owner.delete(f"{API}/{group['id']}/membership")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OWNER_CANNOT_LEAVE"


def test_leaving_an_unknown_group_is_404(as_member) -> None:
    assert as_member.delete(f"{API}/999999/membership").status_code == 404


def test_concurrent_joins_on_separate_connections_add_one_member(db_engine: Engine) -> None:
    """Gerçek MySQL, ayrı bağlantı ve thread'lerle (#101'deki kalıp).

    İlk bağlantı üyeliği ekler, commit etmez. Diğer üçü aynı kullanıcıyla aynı gruba katılır ve
    unique kilidinde bekler. İlki commit edince üçü de unique'e takılır, eklemeyi atlar ve
    başarıyla döner: deadlock (`1213`) ya da çift satır yok.

    Test DB'ye gerçekten yazar ve sonunda grubu, topluluğu ve kullanıcıları siler.
    """
    waiting = 3
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = []
        for role in ("sahip", "katilan"):
            user = create_user(
                setup, email=f"yaris-{tag}-{role}@itu.edu.tr", full_name=role, password_hash="x"
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            users.append(user)
        setup.flush()
        owner_id, joiner_id = (u.id for u in users)
        community = ensure_community_for_course(
            setup, code=f"YR{tag[:6]}", name="Yarış", member_ids=[owner_id, joiner_id]
        )
        setup.commit()
        community_id = community.id
        joiner = CurrentUser(
            id=joiner_id,
            email=users[1].email,
            full_name="katilan",
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )
        owner_user = CurrentUser(
            id=owner_id,
            email=users[0].email,
            full_name="sahip",
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )

    outcomes: dict[int, object] = {}

    def in_own_connection(i: int) -> None:
        with Session(db_engine) as own:
            try:
                outcomes[i] = service.join(own, joiner, group_id).my_status
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    try:
        with Session(db_engine) as setup:
            group_id = service.create_group(
                setup,
                owner_user,
                GroupCreate(community_id=community_id, name="Yarış", visibility="public"),
            ).id
        with Session(db_engine) as first:
            service._add_member(first, group_id, joiner_id)  # commit yok: kilit bu bağlantıda
            threads = [
                threading.Thread(target=in_own_connection, args=(i,)) for i in range(waiting)
            ]
            for thread in threads:
                thread.start()
            time.sleep(1.0)  # hepsi ilkinin kilidinde beklesin
            # Hâlâ bekliyor olmalılar; yoksa commit'ten önce bitmişler, yarış sınanmamıştır (#137).
            assert all(thread.is_alive() for thread in threads), outcomes
            first.commit()
        for thread in threads:
            thread.join(30)
        # Takılan thread KeyError ya da yanıltıcı bir karşılaştırma yerine burada görünsün.
        assert not any(thread.is_alive() for thread in threads), outcomes

        assert outcomes == dict.fromkeys(range(waiting), "member")
        with Session(db_engine) as check:
            count = check.scalar(
                select(func.count())
                .select_from(GroupMember)
                .where(GroupMember.group_id == group_id, GroupMember.user_id == joiner_id)
            )
            assert count == 1
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(StudyGroup).where(StudyGroup.community_id == community_id))
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_([owner_id, joiner_id])))
            cleanup.commit()


# --- Gruplarım ve topluluktan ayrılma (FR-09) ----------------------------------------------------
def test_mine_lists_the_groups_i_belong_to(
    as_owner, as_member, community_id, other_community_id
) -> None:
    joined = create_group(as_owner, community_id, name="Benim")
    create_group(as_owner, community_id, name="Değil")
    other = create_group(as_owner, other_community_id, name="Diğer topluluk")
    ok(as_member.put(f"{API}/{joined['id']}/membership"), 200)
    ok(as_member.put(f"{API}/{other['id']}/membership"), 200)

    items = as_member.get(f"{API}/mine").json()["items"]

    assert [g["id"] for g in items] == [other["id"], joined["id"]]
    assert {g["my_status"] for g in items} == {"member"}


def test_leaving_the_community_hides_its_groups(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    ok(as_member.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    assert as_member.get(f"{API}/mine").json()["items"] == []
    assert as_member.get(f"{API}/{group['id']}").status_code == 403
    assert as_member.get(f"{API}/{group['id']}/messages").status_code == 403


def test_rejoining_the_community_restores_group_access(as_owner, as_member, community_id) -> None:
    group = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    ok(as_member.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    ok(as_member.put(f"{COMMUNITIES_API}/{community_id}/membership"), 200)

    assert [g["id"] for g in as_member.get(f"{API}/mine").json()["items"]] == [group["id"]]
    assert as_member.get(f"{API}/{group['id']}/messages").status_code == 200
