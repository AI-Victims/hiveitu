"""T-05.1 (#19): grup olaylarının uygulama içi bildirimleri (FR-36 b, c; ADR-0009).

Her olay doğru kişiye tam olarak bir bildirim üretir: davet edilene davet, sahibe katılma isteği,
isteği gönderene karar (onay ve ret ayrı türler, #128), çıkarılana çıkarılma. Tekrarlanan ama
bir şey değiştirmeyen istekler (bekleyen davet, bekleyen istek, üye olmayanı çıkarma) yeni
bildirim üretmez. FR-36'da olmayan grup olayları kimseye bildirim üretmez.

Bildirimler alıcının `GET /notifications` ucundan okunur (modül sınırı: yalnızca API).
"""

import threading
import time
import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, text
from sqlalchemy.orm import Session
from study_groups_testdata import API, create_group, ok

from app.core.errors import NotFoundError
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import ensure_community_for_course
from app.modules.study_groups import service
from app.modules.study_groups.models import JoinRequest, StudyGroup
from app.modules.study_groups.schemas import GroupCreate
from app.modules.users.public import Role, User, create_user, mark_email_verified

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
        ("group_request_accepted", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]


def test_requester_is_notified_when_the_request_is_rejected(
    as_owner, as_member, owner: User, member: User, community_id
) -> None:
    group = _private_group(as_owner, community_id)
    ok(as_member.post(f"{API}/{group['id']}/join-requests"))

    ok(as_owner.post(f"{API}/{group['id']}/join-requests/{member.id}/reject"))

    assert _notifications(as_member) == [
        ("group_request_rejected", "study_group", group["id"], owner.id, "Algoritma Çalışma")
    ]


def test_concurrent_decisions_on_one_request_notify_once(db_engine: Engine) -> None:
    """Gerçek MySQL, ayrı bağlantı ve thread'lerle (#107'deki kalıp).

    İlk bağlantı ilk kararın yaptığını yapar: isteği siler, commit etmez. Bu sırada sahip aynı
    isteği reddeder. İkinci karar isteği eski görüntüden okuyup silmeye çalışır ve kilitte bekler;
    ilki commit edince silecek satır kalmaz. Beklenen: `JOIN_REQUEST_NOT_FOUND`, ikinci bir karar
    bildirimi yok.

    Test DB'ye gerçekten yazar ve sonunda grubu, bildirimleri, topluluğu ve kullanıcıları siler.
    """
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = {}
        for name in ("sahip", "isteyen"):
            user = create_user(
                setup, email=f"karar-{tag}-{name}@itu.edu.tr", full_name=name, password_hash="x"
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            users[name] = user
        setup.flush()
        ids = {name: user.id for name, user in users.items()}
        community = ensure_community_for_course(
            setup, code=f"KR{tag[:6]}", name="Karar", member_ids=list(ids.values())
        )
        setup.commit()
        community_id = community.id

    def current(name: str) -> CurrentUser:
        return CurrentUser(
            id=ids[name],
            email=f"karar-{tag}-{name}@itu.edu.tr",
            full_name=name,
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )

    def requester_notifications(db: Session) -> int:
        """İsteği gönderenin bütün bildirimleri: kaybeden karar hiçbir türde (eski
        `group_request_decision` dahil) bildirim üretmemeli (#137)."""
        return db.scalar(
            text("SELECT COUNT(*) FROM notifications_notifications WHERE user_id = :uid"),
            {"uid": ids["isteyen"]},
        )

    outcome: dict[str, object] = {}

    def owner_rejects() -> None:
        with Session(db_engine) as own:
            try:
                service.decide_join_request(
                    own, current("sahip"), group_id, ids["isteyen"], accept=False
                )
                outcome["reject"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["reject"] = exc

    try:
        with Session(db_engine) as setup:
            group_id = service.create_group(
                setup,
                current("sahip"),
                GroupCreate(community_id=community_id, name="Karar", visibility="private"),
            ).id
            service.request_to_join(setup, current("isteyen"), group_id)
        with Session(db_engine) as first:
            first.execute(
                delete(JoinRequest).where(
                    JoinRequest.group_id == group_id, JoinRequest.user_id == ids["isteyen"]
                )
            )  # commit yok: kilit bu bağlantıda
            thread = threading.Thread(target=owner_rejects)
            thread.start()
            time.sleep(1.0)  # ikinci karar kilidi beklesin
            # Hâlâ bekliyor olmalı; yoksa commit'ten önce bitmiş, yarış sınanmamıştır (#137).
            assert thread.is_alive(), outcome
            first.commit()
        thread.join(30)
        # Takılan thread KeyError ya da yanıltıcı bir karşılaştırma yerine burada görünsün.
        assert not thread.is_alive(), outcome

        assert isinstance(outcome["reject"], NotFoundError), outcome
        assert outcome["reject"].code == "JOIN_REQUEST_NOT_FOUND"
        with Session(db_engine) as check:
            assert requester_notifications(check) == 0
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(StudyGroup).where(StudyGroup.community_id == community_id))
            cleanup.execute(
                text("DELETE FROM notifications_notifications WHERE user_id IN :ids").bindparams(
                    ids=tuple(ids.values())
                )
            )
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_(list(ids.values()))))
            cleanup.commit()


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
