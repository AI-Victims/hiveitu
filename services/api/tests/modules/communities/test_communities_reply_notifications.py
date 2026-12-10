"""FR-36 (a) (#130): başlığa yazılan yorum, başlık sahibine bir `thread_reply` bildirimi üretir.

Yalnızca başlık sahibi alır (yorumlar düz liste; önceki yorumculara bildirim yok). Kendi başlığına
yazana bildirim gitmez. Başlık kaldırılınca (FR-42) bildirimlerdeki başlık adı silinir.

Bildirimler alıcının `GET /notifications` ucundan okunur (modül sınırı: yalnızca API).
"""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.communities.public import remove_thread
from app.modules.users.public import User

API = "/api/v1/communities"
NOTIFICATIONS = "/api/v1/notifications"
TITLE = "Ödev 2 sorusu"


def _joined(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    community_id = response.json()["id"]
    assert client.put(f"{API}/{community_id}/membership").status_code == 200
    return community_id


def _thread(client: TestClient, community_id: int) -> dict:
    response = client.post(
        f"{API}/{community_id}/threads", json={"title": TITLE, "body": "n kaç olmalı?"}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _comment(client: TestClient, thread_id: int, body: str = "Bence 5.") -> None:
    response = client.post(f"{API}/threads/{thread_id}/comments", json={"body": body})
    assert response.status_code == 201, response.text


def _notifications(client: TestClient) -> list[tuple]:
    response = client.get(NOTIFICATIONS)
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


def test_comment_notifies_the_thread_author_once(
    as_student, student: User, make_user, client_for, courses
) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    other = make_user(name="Ece Yorumcu")
    as_other = client_for(other)
    _joined(as_other, courses["BLG 101E"])

    _comment(as_other, thread["id"])

    assert _notifications(as_student) == [("thread_reply", "thread", thread["id"], other.id, TITLE)]
    assert _notifications(as_other) == []


def test_each_comment_notifies_again(as_student, make_user, client_for, courses) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    as_other = client_for(make_user(name="Ece Yorumcu"))
    _joined(as_other, courses["BLG 101E"])

    _comment(as_other, thread["id"], "Bence 5.")
    _comment(as_other, thread["id"], "Yok, 6.")

    assert [n[0] for n in _notifications(as_student)] == ["thread_reply", "thread_reply"]


def test_comment_on_own_thread_notifies_no_one(as_student, courses) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))

    _comment(as_student, thread["id"])

    assert _notifications(as_student) == []


def test_earlier_commenters_are_not_notified(
    as_student, student: User, make_user, client_for, courses
) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    first, second = make_user(name="Ece Yorumcu"), make_user(name="Can Yorumcu")
    as_first, as_second = client_for(first), client_for(second)
    _joined(as_first, courses["BLG 101E"])
    _joined(as_second, courses["BLG 101E"])
    _comment(as_first, thread["id"])

    _comment(as_second, thread["id"])

    assert _notifications(as_first) == []
    assert [n[3] for n in _notifications(as_student)] == [second.id, first.id]


def test_rejected_comment_on_a_removed_thread_notifies_no_one(
    as_student, make_user, client_for, courses, db: Session
) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    as_other = client_for(make_user(name="Ece Yorumcu"))
    _joined(as_other, courses["BLG 101E"])
    remove_thread(db, thread["id"])
    db.commit()

    response = as_other.post(f"{API}/threads/{thread['id']}/comments", json={"body": "Merhaba"})

    assert response.status_code == 409
    assert _notifications(as_student) == []


def test_removing_the_thread_clears_its_title_from_notifications(
    as_student, make_user, client_for, courses, db: Session
) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    other = make_user(name="Ece Yorumcu")
    as_other = client_for(other)
    _joined(as_other, courses["BLG 101E"])
    _comment(as_other, thread["id"])

    remove_thread(db, thread["id"])
    db.commit()

    assert _notifications(as_student) == [("thread_reply", "thread", thread["id"], other.id, None)]
