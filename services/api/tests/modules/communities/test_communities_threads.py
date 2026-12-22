"""T-03.1 (#15) PR B: başlıklar (FR-11), yorumlar ve `since` ile polling (FR-12, ADR-0009).

Saat `clock` fixture'ıyla elle ilerletilir. `next_since` yalnızca `SETTLE_SECONDS`'tan eski
satırları geçer; daha yeni satırlar bir sonraki çağrıda tekrar gelir (istemci yorumları
`id` ile günceller). Böylece geç commit edilen bir yorum kaçmaz.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.communities import service
from app.modules.communities.models import CommunityThread, ThreadComment
from app.modules.communities.public import remove_comment, remove_thread

API = "/api/v1/communities"
THREAD = {"title": "Ödev 2 sorusu", "body": "İkinci soruda n kaç olmalı?"}
T0 = datetime(2026, 12, 7, 10, 0, 0)


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def at(self, seconds: int) -> None:
        self.now = T0 + timedelta(seconds=seconds)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(service, "_now", lambda: clock.now)
    return clock


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def _community_id(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _joined(client: TestClient, course_id: int) -> int:
    community_id = _community_id(client, course_id)
    assert client.put(f"{API}/{community_id}/membership").status_code == 200
    return community_id


def _thread(client: TestClient, community_id: int, **overrides) -> dict:
    response = client.post(f"{API}/{community_id}/threads", json={**THREAD, **overrides})
    assert response.status_code == 201, response.text
    return response.json()


def _comment(client: TestClient, thread_id: int, body: str) -> dict:
    response = client.post(f"{API}/threads/{thread_id}/comments", json={"body": body})
    assert response.status_code == 201, response.text
    return response.json()


def _comments(client: TestClient, thread_id: int, **params) -> dict:
    response = client.get(f"{API}/threads/{thread_id}/comments", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _bodies(page: dict) -> list[str | None]:
    return [c["body"] for c in page["items"]]


# --- Başlık açma ve okuma ----------------------------------------------------------------------
def test_member_opens_a_thread(as_student, student, courses, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])

    body = _thread(as_student, community_id)

    assert body == {
        "id": body["id"],
        "community_id": community_id,
        "title": THREAD["title"],
        "body": THREAD["body"],
        "author": {"id": student.id, "full_name": "Mert Öğrenci"},
        "created_at": "2026-12-07T10:00:00Z",
        "last_activity_at": "2026-12-07T10:00:00Z",
        "comment_count": 0,
        "is_removed": False,
        "is_pinned": False,
    }
    assert as_student.get(f"{API}/threads/{body['id']}").json() == body


def test_threads_are_listed_by_latest_activity(as_student, courses, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    first = _thread(as_student, community_id, title="İlk")
    clock.at(10)
    _thread(as_student, community_id, title="İkinci")
    clock.at(20)
    _comment(as_student, first["id"], "Bir yorum")

    items = as_student.get(f"{API}/{community_id}/threads").json()["items"]

    assert [t["title"] for t in items] == ["İlk", "İkinci"]
    assert items[0]["comment_count"] == 1
    assert items[0]["last_activity_at"] == "2026-12-07T10:00:20Z"


def test_thread_list_is_paginated_and_per_community(as_student, courses, clock) -> None:
    blg = _joined(as_student, courses["BLG 101E"])
    mat = _joined(as_student, courses["MAT 103E"])
    for i in range(3):
        clock.at(i)
        _thread(as_student, blg, title=f"BLG {i}")
    _thread(as_student, mat, title="MAT")

    first = as_student.get(f"{API}/{blg}/threads", params={"limit": 2}).json()
    second = as_student.get(
        f"{API}/{blg}/threads", params={"limit": 2, "cursor": first["next_cursor"]}
    ).json()

    assert [t["title"] for t in first["items"] + second["items"]] == ["BLG 2", "BLG 1", "BLG 0"]
    assert second["next_cursor"] is None


def test_community_without_threads_returns_an_empty_list(as_student, courses, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])

    response = as_student.get(f"{API}/{community_id}/threads")

    assert response.json() == {"items": [], "next_cursor": None}


def test_clock_is_naive_utc() -> None:
    now = datetime.now(UTC).replace(tzinfo=None)

    value = service._now()

    assert value.tzinfo is None
    assert abs(value - now) < timedelta(seconds=5)


@pytest.mark.parametrize(
    "body",
    [
        {"title": "", "body": "Metin"},
        {"title": "Başlık", "body": "  "},
        {"title": "B" * 201, "body": "Metin"},
        {"title": "Başlık", "body": "M" * 5001},
        {"title": "Başlık"},
    ],
)
def test_invalid_thread_is_rejected(as_student, courses, db, clock, body: dict) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])

    response = as_student.post(f"{API}/{community_id}/threads", json=body)

    assert response.status_code == 422
    assert _count(db, CommunityThread) == 0


# --- Kim görür, kim yazar ----------------------------------------------------------------------
def test_non_members_cannot_see_or_write(as_student, make_user, client_for, courses, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    outsider = client_for(make_user())

    responses = [
        outsider.get(f"{API}/{community_id}/threads"),
        outsider.post(f"{API}/{community_id}/threads", json=THREAD),
        outsider.get(f"{API}/threads/{thread['id']}"),
        outsider.get(f"{API}/threads/{thread['id']}/comments"),
        outsider.post(f"{API}/threads/{thread['id']}/comments", json={"body": "Merhaba"}),
    ]

    for response in responses:
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_a_member_who_leaves_loses_access(as_student, courses, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)

    as_student.delete(f"{API}/{community_id}/membership")

    assert as_student.get(f"{API}/threads/{thread['id']}").status_code == 403


def test_assigned_moderator_and_admin_take_part_without_joining(
    as_student, as_admin, as_moderator, moderator, courses, clock
) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    as_admin.put(f"{API}/{community_id}/moderators/{moderator.id}")

    for client in (as_moderator, as_admin):
        assert client.get(f"{API}/{community_id}/threads").status_code == 200
        assert client.get(f"{API}/threads/{thread['id']}/comments").status_code == 200
        _comment(client, thread["id"], "Moderasyon notu")
        _thread(client, community_id)


def test_moderator_of_another_community_has_no_access(
    as_student, as_admin, as_moderator, moderator, courses, clock
) -> None:
    blg = _joined(as_student, courses["BLG 101E"])
    mat = _community_id(as_admin, courses["MAT 103E"])
    as_admin.put(f"{API}/{mat}/moderators/{moderator.id}")

    assert as_moderator.get(f"{API}/{blg}/threads").status_code == 403


def test_unknown_community_or_thread_returns_404(as_student, courses, clock) -> None:
    checks = [
        (as_student.get(f"{API}/999999/threads"), "COMMUNITY_NOT_FOUND"),
        (as_student.post(f"{API}/999999/threads", json=THREAD), "COMMUNITY_NOT_FOUND"),
        (as_student.get(f"{API}/threads/999999"), "THREAD_NOT_FOUND"),
        (as_student.get(f"{API}/threads/999999/comments"), "THREAD_NOT_FOUND"),
        (
            as_student.post(f"{API}/threads/999999/comments", json={"body": "Merhaba"}),
            "THREAD_NOT_FOUND",
        ),
    ]

    for response, code in checks:
        assert response.status_code == 404
        assert response.json()["error"]["code"] == code


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", f"{API}/1/threads"),
        ("post", f"{API}/1/threads"),
        ("get", f"{API}/threads/1"),
        ("get", f"{API}/threads/1/comments"),
        ("post", f"{API}/threads/1/comments"),
    ],
)
def test_thread_endpoints_require_login(client, db, method: str, path: str) -> None:
    kwargs = {"json": {**THREAD, "body": "Metin"}} if method == "post" else {}

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401


# --- Yorum yazma -------------------------------------------------------------------------------
def test_member_comments_on_a_thread(as_student, student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    clock.at(5)

    body = _comment(as_student, thread["id"], "  Bence n = 10.  ")

    assert body == {
        "id": body["id"],
        "thread_id": thread["id"],
        "body": "Bence n = 10.",
        "author": {"id": student.id, "full_name": "Mert Öğrenci"},
        "created_at": "2026-12-07T10:00:05Z",
        "updated_at": "2026-12-07T10:00:05Z",
        "is_removed": False,
    }


def test_last_activity_never_goes_back(as_student, courses, db, clock) -> None:
    """Daha yeni bir yorumun zamanı, daha eski saatle gelen yorumla ezilmez (iki bağlantılı
    yarış PR açıklamasında; burada tek UPDATE'in GREATEST davranışı sabitlenir)."""
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    db.get(CommunityThread, thread["id"]).last_activity_at = T0 + timedelta(seconds=20)
    db.commit()
    clock.at(19)

    _comment(as_student, thread["id"], "Biraz eski saatli yorum")

    db.expire_all()
    assert db.get(CommunityThread, thread["id"]).last_activity_at == T0 + timedelta(seconds=20)


@pytest.mark.parametrize("text", ["", "   \n", "Y" * 5001])
def test_empty_or_too_long_comment_is_rejected(as_student, courses, db, clock, text: str) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))

    response = as_student.post(f"{API}/threads/{thread['id']}/comments", json={"body": text})

    assert response.status_code == 422
    assert _count(db, ThreadComment) == 0


def test_removed_thread_takes_no_comments(as_student, courses, db, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    remove_thread(db, thread["id"])
    db.commit()

    response = as_student.post(f"{API}/threads/{thread['id']}/comments", json={"body": "Merhaba"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "THREAD_REMOVED"


# --- Yorumları okuma: son sayfa ve eski sayfalar -----------------------------------------------
def test_first_call_returns_the_latest_comments_oldest_first(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    for i in range(5):
        clock.at(i)
        _comment(as_student, thread["id"], f"Yorum {i}")

    latest = _comments(as_student, thread["id"], limit=2)
    older = _comments(as_student, thread["id"], limit=2, cursor=latest["next_cursor"])
    oldest = _comments(as_student, thread["id"], limit=2, cursor=older["next_cursor"])

    assert _bodies(latest) == ["Yorum 3", "Yorum 4"]
    assert latest["next_since"]
    assert _bodies(older) == ["Yorum 1", "Yorum 2"]
    assert older["next_since"] is None
    assert _bodies(oldest) == ["Yorum 0"]
    assert oldest["next_cursor"] is None


def test_thread_without_comments_still_gives_a_since(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))

    first = _comments(as_student, thread["id"])
    clock.at(30)
    _comment(as_student, thread["id"], "İlk yorum")
    clock.at(40)

    assert first == {"items": [], "next_cursor": None, "next_since": first["next_since"]}
    assert _bodies(_comments(as_student, thread["id"], since=first["next_since"])) == ["İlk yorum"]


# --- Polling (ADR-0009) ------------------------------------------------------------------------
def test_polling_returns_only_comments_after_since(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    _comment(as_student, thread["id"], "Eski")
    clock.at(10)
    since = _comments(as_student, thread["id"])["next_since"]

    clock.at(20)
    _comment(as_student, thread["id"], "Yeni 1")
    _comment(as_student, thread["id"], "Yeni 2")  # aynı saniye
    clock.at(30)
    page = _comments(as_student, thread["id"], since=since)

    assert _bodies(page) == ["Yeni 1", "Yeni 2"]
    assert page["next_cursor"] is None
    assert _comments(as_student, thread["id"], since=page["next_since"])["items"] == []


def test_recent_comments_are_sent_again_until_they_settle(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    clock.at(10)
    since = _comments(as_student, thread["id"])["next_since"]

    clock.at(20)
    _comment(as_student, thread["id"], "Yeni")
    fresh = _comments(as_student, thread["id"], since=since)  # aynı saniye: henüz oturmadı
    clock.at(20 + service.SETTLE_SECONDS)
    settled = _comments(as_student, thread["id"], since=fresh["next_since"])

    assert _bodies(fresh) == ["Yeni"]
    assert fresh["next_since"] == since
    assert _bodies(settled) == ["Yeni"]
    assert settled["next_since"] != since
    assert _comments(as_student, thread["id"], since=settled["next_since"])["items"] == []


def test_a_full_page_of_unsettled_comments_does_not_move_since(as_student, courses, clock) -> None:
    """#133: `limit` kadar yorumun hiçbiri henüz oturmamışsa `next_since` ilerlemez ve aynı
    sayfa tekrar gelir; arkadaki yorum o sırada gelmez. Oturunca (`SETTLE_SECONDS`) ilerler ve
    arkadaki yorum da gelir. İstemci yorumları `id` ile güncellediği için tekrar zararsızdır."""
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    clock.at(10)
    since = _comments(as_student, thread["id"])["next_since"]
    clock.at(20)
    for name in ("A", "B", "C"):
        _comment(as_student, thread["id"], name)

    fresh = _comments(as_student, thread["id"], since=since, limit=2)
    again = _comments(as_student, thread["id"], since=fresh["next_since"], limit=2)
    clock.at(20 + service.SETTLE_SECONDS)
    settled = _comments(as_student, thread["id"], since=again["next_since"], limit=2)
    rest = _comments(as_student, thread["id"], since=settled["next_since"], limit=2)

    assert (_bodies(fresh), fresh["next_since"]) == (["A", "B"], since)
    assert (_bodies(again), again["next_since"]) == (["A", "B"], since)
    assert _bodies(settled) == ["A", "B"]
    assert settled["next_since"] != since
    assert _bodies(rest) == ["C"]
    assert _comments(as_student, thread["id"], since=rest["next_since"])["items"] == []


def test_late_commit_with_an_earlier_time_is_not_lost(
    as_student, student, courses, db, clock
) -> None:
    """Zaman damgası ve id insert anında atanır; transaction'ı geç biten yorum, daha sonra
    eklenip önce commit edilen bir yorumun arkasında kalabilir. Polling onu yine de getirir."""
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    clock.at(10)
    since = _comments(as_student, thread["id"])["next_since"]

    clock.at(20)
    _comment(as_student, thread["id"], "Önce commit edilen")
    page = _comments(as_student, thread["id"], since=since)
    db.add(
        ThreadComment(
            thread_id=thread["id"],
            author_id=student.id,
            body="Geç commit edilen",
            created_at=T0 + timedelta(seconds=19),
            updated_at=T0 + timedelta(seconds=19),
        )
    )
    db.commit()
    clock.at(25)

    later = _comments(as_student, thread["id"], since=page["next_since"])

    assert "Geç commit edilen" in _bodies(later)


def test_removed_comment_comes_back_through_polling(as_student, courses, db, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    comment = _comment(as_student, thread["id"], "Uygunsuz içerik")
    clock.at(10)
    since = _comments(as_student, thread["id"])["next_since"]

    clock.at(20)
    remove_comment(db, comment["id"])
    db.commit()
    clock.at(30)
    page = _comments(as_student, thread["id"], since=since)

    assert [(c["id"], c["body"], c["is_removed"]) for c in page["items"]] == [
        (comment["id"], None, True)
    ]
    assert page["items"][0]["updated_at"] == "2026-12-07T10:00:20Z"


def test_polling_is_limited_per_call(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    since = _comments(as_student, thread["id"])["next_since"]
    for i in range(3):
        clock.at(10 + i)
        _comment(as_student, thread["id"], f"Yorum {i}")
    clock.at(30)

    first = _comments(as_student, thread["id"], since=since, limit=2)
    rest = _comments(as_student, thread["id"], since=first["next_since"], limit=2)

    assert _bodies(first) == ["Yorum 0", "Yorum 1"]
    assert _bodies(rest) == ["Yorum 2"]


@pytest.mark.parametrize(
    "since",
    [
        "bozuk",  # base64/JSON değil
        "W10",  # base64("[]"): iki değer yok
        "WyJ4IiwgMV0",  # base64('["x", 1]'): ilk değer tarih değil
    ],
)
def test_invalid_since_is_rejected(as_student, courses, clock, since: str) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))

    response = as_student.get(f"{API}/threads/{thread['id']}/comments", params={"since": since})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SINCE"


def test_since_and_cursor_cannot_be_combined(as_student, courses, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    page = _comments(as_student, thread["id"])

    response = as_student.get(
        f"{API}/threads/{thread['id']}/comments",
        params={"since": page["next_since"], "cursor": "x"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "SINCE_WITH_CURSOR"


# --- Moderasyon için kaldırma (public, #34) ----------------------------------------------------
def test_removed_thread_hides_its_content(as_student, courses, db, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    clock.at(15)

    remove_thread(db, thread["id"])
    remove_thread(db, thread["id"])  # ikinci kez: değişiklik yok
    db.commit()
    body = as_student.get(f"{API}/threads/{thread['id']}").json()

    assert (body["title"], body["body"], body["is_removed"]) == (None, None, True)
    assert db.get(CommunityThread, thread["id"]).updated_at == T0 + timedelta(seconds=15)


def test_removed_comments_are_not_counted(as_student, courses, db, clock) -> None:
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    comments = [_comment(as_student, thread["id"], f"Yorum {i}") for i in range(2)]

    clock.at(5)
    remove_comment(db, comments[0]["id"])
    clock.at(9)
    remove_comment(db, comments[0]["id"])  # ikinci kez: updated_at değişmez
    db.commit()

    assert as_student.get(f"{API}/threads/{thread['id']}").json()["comment_count"] == 1
    assert db.get(ThreadComment, comments[0]["id"]).updated_at == T0 + timedelta(seconds=5)


def test_removed_thread_stays_in_the_list_without_content(as_student, courses, db, clock) -> None:
    community_id = _joined(as_student, courses["BLG 101E"])
    thread = _thread(as_student, community_id)
    remove_thread(db, thread["id"])
    db.commit()

    items = as_student.get(f"{API}/{community_id}/threads").json()["items"]

    assert [(t["id"], t["title"], t["body"], t["is_removed"]) for t in items] == [
        (thread["id"], None, None, True)
    ]


def test_comments_of_a_removed_thread_come_without_bodies(as_student, courses, db, clock) -> None:
    """#34 kararı (#102 sorusu): başlık kaldırılınca yorumların gövdeleri de boş döner. Yorumun
    kendisi kaldırılmış sayılmaz; satır, yazarı ve sırası kalır."""
    thread = _thread(as_student, _joined(as_student, courses["BLG 101E"]))
    since = _comments(as_student, thread["id"])["next_since"]
    comment = _comment(as_student, thread["id"], "Kaldırılmadan önce")
    remove_thread(db, thread["id"])
    db.commit()

    latest = _comments(as_student, thread["id"])["items"]
    polled = _comments(as_student, thread["id"], since=since)["items"]

    assert latest == polled == [{**comment, "body": None}]
    assert latest[0]["is_removed"] is False


def test_removing_unknown_content_raises(db: Session) -> None:
    with pytest.raises(NotFoundError):
        remove_thread(db, 999_999)
    with pytest.raises(NotFoundError):
        remove_comment(db, 999_999)
