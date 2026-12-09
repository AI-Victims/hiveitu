"""#108: grubun sahipliğini devretmek.

Sahip, grubun bir üyesine sahipliği devreder; eski sahip üye olarak kalır ve artık gruptan
ayrılabilir. Yeni sahip hem grubun hem topluluğun üyesi olmalı. Sahip devretmeden topluluktan
ayrılırsa grup donar; topluluğa dönünce devredebilir (bilinen kısıt, #108).
"""

import threading
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import Engine, delete, func, select, text
from sqlalchemy.orm import Session
from study_groups_testdata import API, COMMUNITIES_API, create_group, ok

from app.core.errors import ConflictError
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import ensure_community_for_course
from app.modules.study_groups import service
from app.modules.study_groups.models import GroupMember, StudyGroup
from app.modules.study_groups.schemas import GroupCreate
from app.modules.users.public import Role, User, create_user, mark_email_verified


def _owner_url(group_id: int) -> str:
    return f"{API}/{group_id}/owner"


def _group_with_member(as_owner, as_member, community_id: int, *, visibility: str = "public"):
    group = create_group(as_owner, community_id, visibility=visibility)
    if visibility == "public":
        ok(as_member.put(f"{API}/{group['id']}/membership"), 200)
    else:
        ok(as_member.post(f"{API}/{group['id']}/join-requests"))  # istek var, üye değil
    return group


# --- Başarılı yol --------------------------------------------------------------------------------
def test_owner_transfers_ownership_to_a_member(as_owner, as_member, member, community_id) -> None:
    group = _group_with_member(as_owner, as_member, community_id)

    response = as_owner.put(_owner_url(group["id"]), json={"user_id": member.id})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["owner"] == {"id": member.id, "full_name": "Mert Üye"}
    assert body["my_status"] == "member"
    assert body["member_count"] == 2
    assert as_member.get(f"{API}/{group['id']}").json()["my_status"] == "owner"


def test_new_owner_manages_the_group_and_the_old_owner_does_not(
    as_owner, as_member, as_classmate, member, classmate, community_id
) -> None:
    group = _group_with_member(as_owner, as_member, community_id)
    ok(as_owner.put(_owner_url(group["id"]), json={"user_id": member.id}), 200)

    ok(as_member.post(f"{API}/{group['id']}/invitations", json={"user_id": classmate.id}))
    response = as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": classmate.id})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"
    ok(as_classmate.post(f"{API}/{group['id']}/invitation/accept"))
    assert as_classmate.get(f"{API}/{group['id']}").json()["my_status"] == "member"


def test_old_owner_can_leave_after_the_transfer(
    as_owner, as_member, member, owner, community_id
) -> None:
    group = _group_with_member(as_owner, as_member, community_id)
    ok(as_owner.put(_owner_url(group["id"]), json={"user_id": member.id}), 200)

    ok(as_owner.delete(f"{API}/{group['id']}/membership"))

    members = as_member.get(f"{API}/{group['id']}/members").json()["items"]
    assert [m["user"]["id"] for m in members] == [member.id]


def test_new_owner_cannot_leave(as_owner, as_member, member, community_id) -> None:
    group = _group_with_member(as_owner, as_member, community_id)
    ok(as_owner.put(_owner_url(group["id"]), json={"user_id": member.id}), 200)

    response = as_member.delete(f"{API}/{group['id']}/membership")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OWNER_CANNOT_LEAVE"


def test_transferring_to_myself_changes_nothing(as_owner, owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_owner.put(_owner_url(group["id"]), json={"user_id": owner.id})

    assert response.status_code == 200, response.text
    assert response.json()["owner"]["id"] == owner.id
    assert response.json()["my_status"] == "owner"


def test_owner_who_left_the_community_transfers_after_rejoining(
    as_owner, as_member, member, community_id
) -> None:
    """Bilinen kısıt (#108): sahip topluluktan ayrılınca grup donar, dönünce devredebilir."""
    group = _group_with_member(as_owner, as_member, community_id)
    ok(as_owner.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    frozen = as_owner.put(_owner_url(group["id"]), json={"user_id": member.id})

    assert frozen.status_code == 403
    assert frozen.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"
    ok(as_owner.put(f"{COMMUNITIES_API}/{community_id}/membership"), 200)
    ok(as_owner.put(_owner_url(group["id"]), json={"user_id": member.id}), 200)


# --- Yasak ---------------------------------------------------------------------------------------
def test_only_the_owner_transfers(as_owner, as_member, owner, member, community_id, db) -> None:
    group = _group_with_member(as_owner, as_member, community_id)

    response = as_member.put(_owner_url(group["id"]), json={"user_id": member.id})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "NOT_GROUP_OWNER"
    assert db.get(StudyGroup, group["id"]).owner_id == owner.id


def test_outsider_cannot_transfer(as_owner, as_outsider, outsider, community_id) -> None:
    group = create_group(as_owner, community_id)

    response = as_outsider.put(_owner_url(group["id"]), json={"user_id": outsider.id})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_transferring_an_unknown_group_is_404(as_owner, member) -> None:
    response = as_owner.put(_owner_url(999999), json={"user_id": member.id})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "STUDY_GROUP_NOT_FOUND"


# --- Validasyon ----------------------------------------------------------------------------------
def test_transfer_needs_a_user(as_owner, community_id) -> None:
    group = create_group(as_owner, community_id)

    assert as_owner.put(_owner_url(group["id"]), json={}).status_code == 422


def test_new_owner_must_be_a_group_member(
    as_owner, as_member, member, owner, community_id, db
) -> None:
    group = _group_with_member(as_owner, as_member, community_id, visibility="private")

    response = as_owner.put(_owner_url(group["id"]), json={"user_id": member.id})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "NOT_GROUP_MEMBER"
    assert db.get(StudyGroup, group["id"]).owner_id == owner.id


def test_new_owner_must_be_a_community_member(
    as_owner, as_member, member, owner, community_id, db
) -> None:
    group = _group_with_member(as_owner, as_member, community_id)
    ok(as_member.delete(f"{COMMUNITIES_API}/{community_id}/membership"))

    response = as_owner.put(_owner_url(group["id"]), json={"user_id": member.id})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "NOT_COMMUNITY_MEMBER"
    assert db.get(StudyGroup, group["id"]).owner_id == owner.id


# --- Eşzamanlılık --------------------------------------------------------------------------------
def test_new_owner_leaving_during_the_transfer_cannot_leave_the_group_ownerless(
    db_engine: Engine,
) -> None:
    """Gerçek MySQL, ayrı bağlantı ve thread'lerle (#107'deki kalıp).

    İlk bağlantı devrin yaptığını yapar: grup satırını `FOR UPDATE` ile kilitler ve sahibi
    değiştirir, commit etmez. Bu sırada hedef gruptan ayrılmaya çalışır. `leave` sahip
    kontrolünü kilitsiz okursa eski sahibi görür, üyeliği siler ve devir commit edilince grubun
    sahibi üye olmayan biri olur. Beklenen: `leave` kilidi bekler, yeni sahibi görür ve
    `OWNER_CANNOT_LEAVE` döner; yeni sahip üye kalır.

    Test DB'ye gerçekten yazar ve sonunda grubu, topluluğu ve kullanıcıları siler.
    """
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = []
        for role in ("sahip", "hedef"):
            user = create_user(
                setup, email=f"devir-{tag}-{role}@itu.edu.tr", full_name=role, password_hash="x"
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            users.append(user)
        setup.flush()
        owner_id, target_id = (u.id for u in users)
        community = ensure_community_for_course(
            setup, code=f"DV{tag[:6]}", name="Devir", member_ids=[owner_id, target_id]
        )
        setup.commit()
        community_id = community.id

    def current(user_id: int, name: str) -> CurrentUser:
        return CurrentUser(
            id=user_id,
            email=f"devir-{tag}-{name}@itu.edu.tr",
            full_name=name,
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )

    outcome: dict[str, object] = {}

    def target_leaves() -> None:
        with Session(db_engine) as own:
            try:
                service.leave(own, current(target_id, "hedef"), group_id)
                outcome["leave"] = "left"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["leave"] = exc

    try:
        with Session(db_engine) as setup:
            group_id = service.create_group(
                setup,
                current(owner_id, "sahip"),
                GroupCreate(community_id=community_id, name="Devir", visibility="public"),
            ).id
            service.join(setup, current(target_id, "hedef"), group_id)
        with Session(db_engine) as first:
            group = first.scalars(
                select(StudyGroup).where(StudyGroup.id == group_id).with_for_update()
            ).one()
            group.owner_id = target_id
            first.flush()  # commit yok: kilit bu bağlantıda
            thread = threading.Thread(target=target_leaves)
            thread.start()
            time.sleep(1.0)  # `leave` kilidi beklesin
            first.commit()
        thread.join(30)

        assert isinstance(outcome["leave"], ConflictError), outcome
        assert outcome["leave"].code == "OWNER_CANNOT_LEAVE"
        with Session(db_engine) as check:
            count = check.scalar(
                select(func.count())
                .select_from(GroupMember)
                .where(GroupMember.group_id == group_id, GroupMember.user_id == target_id)
            )
            assert count == 1
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(StudyGroup).where(StudyGroup.community_id == community_id))
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_([owner_id, target_id])))
            cleanup.commit()
