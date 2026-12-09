"""T-05.1 (#19): grup olaylarının uygulama içi bildirimleri (FR-36 b, c; ADR-0009).

Her olay doğru kişiye tam olarak bir bildirim üretir: davet edilene davet, sahibe katılma isteği,
isteği gönderene karar (onay ya da ret), çıkarılana çıkarılma. Tekrarlanan ama bir şey
değiştirmeyen istekler (bekleyen davet, bekleyen istek, üye olmayanı çıkarma) yeni bildirim
üretmez. FR-36'da olmayan grup olayları kimseye bildirim üretmez.

Bildirimler alıcının `GET /notifications` ucundan okunur (modül sınırı: yalnızca API).
"""

from fastapi.testclient import TestClient
from study_groups_testdata import API, create_group, ok

from app.modules.users.public import User

NOTIFICATIONS_API = "/api/v1/notifications"


def _notifications(client: TestClient) -> list[tuple[str, str, int, int | None, str | None]]:
    """(olay, hedef türü, hedef, olayı yapan, başlık); en yeni üstte."""
    response = client.get(NOTIFICATIONS_API)
    assert response.status_code == 200, response.text
    return [
        (
            n["event_type"],
            n["target_type"],
            n["target_id"],
            n["actor"]["id"] if n["actor"] else None,
            n["target_title"],
        )
        for n in response.json()["items"]
    ]


def _private_group(as_owner: TestClient, community_id: int) -> dict:
    return create_group(as_owner, community_id, visibility="private", name="Algoritma Çalışma")


# --- (b) Davet -----------------------------------------------------------------------------------
def test_invited_student_is_notified_once(
    as_owner, as_member, owner: User, member: User, community_id
) -> None:
    group = _private_group(as_owner, community_id)

    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))
    ok(as_owner.post(f"{API}/{group['id']}/invitations", json={"user_id": member.id}))

    assert _notifications(as_member) == [
        ("group_invitation", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]
    assert _notifications(as_owner) == []


# --- (b) Katılma isteği --------------------------------------------------------------------------
def test_owner_is_notified_once_of_a_join_request(
    as_owner, as_member, member: User, community_id
) -> None:
    group = _private_group(as_owner, community_id)

    ok(as_member.post(f"{API}/{group['id']}/join-requests"))
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    assert _notifications(as_owner) == [
        ("group_join_request", "study_group", group["id"], member.id, "Algoritma Çalışma")
    ]
    assert _notifications(as_member) == []


# --- (b) İsteğe karar ----------------------------------------------------------------------------
def test_requester_is_notified_when_the_request_is_accepted(
    as_owner, as_member, owner: User, member: User, community_id
) -> None:
    group = _private_group(as_owner, community_id)
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/accept"))

    assert _notifications(as_member) == [
        ("group_request_decision", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]


def test_requester_is_notified_when_the_request_is_rejected(
    as_owner, as_member, owner: User, member: User, community_id
) -> None:
    group = _private_group(as_owner, community_id)
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/reject"))

    assert _notifications(as_member) == [
        ("group_request_decision", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]


# --- (c) Çıkarılma -------------------------------------------------------------------------------
def test_removed_member_is_notified_once(
    as_owner, as_member, owner: User, member: User, community_id
) -> None:
    group = create_group(as_owner, community_id, name="Algoritma Çalışma")
    ok(as_member.put(f"{API}/{group['id']}/membership"), 200)

    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))
    ok(as_owner.delete(f"{API}/{group['id']}/members/{member.id}"))

    assert _notifications(as_member) == [
        ("group_removed", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]


# --- FR-36'da olmayan olaylar --------------------------------------------------------------------
def test_other_group_events_notify_no_one(
    as_owner, as_member, as_classmate, member: User, community_id
) -> None:
    public = create_group(as_owner, community_id)
    ok(as_member.put(f"{API}/{public['id']}/membership"), 200)
    ok(as_member.delete(f"{API}/{public['id']}/membership"))
    private = _private_group(as_owner, community_id)
    ok(as_owner.post(f"{API}/{private['id']}/invitations", json={"user_id": member.id}))
    before = _notifications(as_member)

    ok(as_member.post(f"{API}/{private['id']}/invitation/accept"))
    ok(as_member.post(f"{API}/{private['id']}/messages", json={"body": "Merhaba"}), 201)

    assert _notifications(as_owner) == []
    assert _notifications(as_member) == before
    assert _notifications(as_classmate) == []
