"""T-03.1 (#15): ders topluluğu, katılma ve ayrılma (FR-09)."""

import threading
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.modules.communities import service
from app.modules.communities.models import Community, CommunityMember
from app.modules.courses.models import Course, Term
from app.modules.users.public import Role, set_user_roles

API = "/api/v1/communities"


def _community(client: TestClient, course_id: int) -> dict:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()


def _count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


# --- Dersin topluluğu ------------------------------------------------------------------------
def test_each_active_course_has_a_community(as_student, courses, db) -> None:
    body = _community(as_student, courses["BLG 101E"])

    assert body == {
        "id": body["id"],
        "course_id": courses["BLG 101E"],
        "code": "BLG 101E",
        "name": "Bilgisayar Mühendisliğine Giriş",
        "member_count": 0,
        "is_member": False,
        "can_moderate": False,
    }
    assert _count(db, Community) == 1


def test_the_community_is_created_once(as_student, courses, db) -> None:
    first = _community(as_student, courses["BLG 101E"])
    second = _community(as_student, courses["BLG 101E"])

    assert first["id"] == second["id"]
    assert _count(db, Community) == 1


def test_community_can_be_read_by_id(as_student, courses) -> None:
    created = _community(as_student, courses["MAT 103E"])

    response = as_student.get(f"{API}/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_inactive_or_unknown_course_has_no_community(as_student, courses) -> None:
    for course_id in (courses["FIZ 101E"], 999_999):
        response = as_student.get(f"{API}/courses/{course_id}")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "COURSE_NOT_FOUND"


def test_existing_community_stays_readable_after_the_course_is_deactivated(
    as_student, courses, db
) -> None:
    from app.modules.courses.models import Course

    created = _community(as_student, courses["BLG 101E"])
    db.get(Course, courses["BLG 101E"]).is_active = False
    db.commit()

    assert _community(as_student, courses["BLG 101E"])["id"] == created["id"]


def test_unknown_community_returns_404(as_student, courses) -> None:
    response = as_student.get(f"{API}/999999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


# --- Katılma ve ayrılma ------------------------------------------------------------------------
def test_student_joins_and_leaves(as_student, courses, db) -> None:
    community = _community(as_student, courses["BLG 101E"])

    joined = as_student.put(f"{API}/{community['id']}/membership")
    assert joined.status_code == 200, joined.text
    assert joined.json()["is_member"] is True
    assert joined.json()["member_count"] == 1

    left = as_student.delete(f"{API}/{community['id']}/membership")
    assert left.status_code == 204
    after = _community(as_student, courses["BLG 101E"])
    assert after["is_member"] is False
    assert after["member_count"] == 0
    assert _count(db, CommunityMember) == 0


def test_joining_twice_keeps_one_membership(as_student, courses, db) -> None:
    community = _community(as_student, courses["BLG 101E"])

    as_student.put(f"{API}/{community['id']}/membership")
    again = as_student.put(f"{API}/{community['id']}/membership")

    assert again.status_code == 200
    assert again.json()["member_count"] == 1
    assert _count(db, CommunityMember) == 1


def test_leaving_without_being_a_member_returns_204(as_student, courses) -> None:
    community = _community(as_student, courses["BLG 101E"])

    response = as_student.delete(f"{API}/{community['id']}/membership")

    assert response.status_code == 204


def test_member_count_counts_every_member(make_user, client_for, courses) -> None:
    clients = [client_for(make_user()) for _ in range(3)]
    community = _community(clients[0], courses["BLG 101E"])
    for c in clients:
        c.put(f"{API}/{community['id']}/membership")

    assert _community(clients[0], courses["BLG 101E"])["member_count"] == 3


def test_leaving_removes_only_the_callers_membership(
    as_student, student, make_user, client_for, courses, db
) -> None:
    community = _community(as_student, courses["BLG 101E"])
    other = make_user()
    as_student.put(f"{API}/{community['id']}/membership")
    client_for(other).put(f"{API}/{community['id']}/membership")

    as_student.delete(f"{API}/{community['id']}/membership")

    members = db.scalars(select(CommunityMember.user_id)).all()
    assert members == [other.id]
    assert _community(client_for(other), courses["BLG 101E"])["member_count"] == 1


def test_leaving_does_not_need_the_student_role(make_user, client_for, courses, db) -> None:
    """Öğrenci rolü sonradan alınan kullanıcı topluluktan yine de ayrılabilir."""
    user = make_user()
    community = _community(client_for(user), courses["BLG 101E"])
    client_for(user).put(f"{API}/{community['id']}/membership")
    set_user_roles(db, user.id, [Role.CLUB_REPRESENTATIVE])
    db.refresh(user)

    response = client_for(user).delete(f"{API}/{community['id']}/membership")

    assert response.status_code == 204
    assert _count(db, CommunityMember) == 0


def test_joining_an_unknown_community_returns_404(as_student, courses) -> None:
    for method in ("put", "delete"):
        response = getattr(as_student, method)(f"{API}/999999/membership")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "COMMUNITY_NOT_FOUND"


def test_joining_needs_the_student_role(make_user, client_for, courses) -> None:
    admin_only = client_for(make_user(Role.ADMIN))
    community = _community(admin_only, courses["BLG 101E"])

    response = admin_only.put(f"{API}/{community['id']}/membership")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


# --- Topluluklarım -----------------------------------------------------------------------------
def test_my_communities_lists_only_joined_ones_by_name(as_student, courses) -> None:
    blg = _community(as_student, courses["BLG 101E"])
    mat = _community(as_student, courses["MAT 103E"])
    as_student.put(f"{API}/{mat['id']}/membership")
    as_student.put(f"{API}/{blg['id']}/membership")

    response = as_student.get(f"{API}/mine")

    assert response.status_code == 200, response.text
    names = [c["name"] for c in response.json()["items"]]
    assert names == ["Bilgisayar Mühendisliğine Giriş", "Matematik I"]
    assert all(c["is_member"] for c in response.json()["items"])
    assert response.json()["next_cursor"] is None


def test_my_communities_is_paginated(as_student, courses) -> None:
    for code in ("BLG 101E", "MAT 103E"):
        community = _community(as_student, courses[code])
        as_student.put(f"{API}/{community['id']}/membership")

    first = as_student.get(f"{API}/mine", params={"limit": 1}).json()
    second = as_student.get(
        f"{API}/mine", params={"limit": 1, "cursor": first["next_cursor"]}
    ).json()

    assert [c["code"] for c in first["items"] + second["items"]] == ["BLG 101E", "MAT 103E"]
    assert second["next_cursor"] is None


def test_my_communities_is_empty_without_memberships(as_student, courses) -> None:
    response = as_student.get(f"{API}/mine")

    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}


# --- Kimlik ve girdi ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", f"{API}/courses/1"),
        ("get", f"{API}/1"),
        ("get", f"{API}/mine"),
        ("put", f"{API}/1/membership"),
        ("delete", f"{API}/1/membership"),
    ],
)
def test_community_endpoints_require_login(client, db, method: str, path: str) -> None:
    response = getattr(client, method)(path)

    assert response.status_code == 401


@pytest.mark.parametrize("path", [f"{API}/abc", f"{API}/courses/abc", f"{API}/abc/membership"])
def test_non_numeric_ids_are_rejected(as_student, courses, path: str) -> None:
    method = "put" if path.endswith("membership") else "get"

    response = getattr(as_student, method)(path)

    assert response.status_code == 422


# --- Eşzamanlı ilk erişim ----------------------------------------------------------------------
def test_concurrent_first_access_reuses_the_other_requests_community(
    as_student, courses, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    """İlk okuma topluluğu görmedi ama başka bir istek onu oluşturdu: unique'e takılan ekleme
    geri alınır ve var olan topluluk döner (gerçek bağlantılı sürümü aşağıda)."""
    existing = _community(as_student, courses["BLG 101E"])
    monkeypatch.setattr(service, "_community_of_course", lambda _db, _course_id: None)

    again = _community(as_student, courses["BLG 101E"])

    assert again["id"] == existing["id"]
    assert _count(db, Community) == 1


def test_many_concurrent_first_accesses_on_separate_connections_get_one_community(
    db_engine: Engine,
) -> None:
    """Gerçek MySQL, ayrı bağlantı ve thread'lerle (#101 incelemesi, M-05).

    İlk bağlantı topluluğu ekler, commit etmez. Diğer üçü aynı dersi ekler ve onun kilidinde
    bekler. İlki commit edince üçü de unique'e takılır ve var olanı okur. `FOR UPDATE` ile
    okusalardı, unique hatasında aldıkları paylaşımlı kilidi yükseltmeye çalışıp birbirini
    beklerlerdi: MySQL birini `1213 Deadlock` ile geri alırdı (kullanıcıya 500).

    Test DB'ye gerçekten yazar ve sonunda dönemi (dersler CASCADE) ve topluluğu siler.
    """
    waiting = 3
    term_code = f"eszamanli-{uuid.uuid4().hex[:8]}"
    with Session(db_engine) as setup:
        term = Term(code=term_code, name="Eşzamanlılık testi")
        setup.add(term)
        setup.flush()
        course = Course(term_id=term.id, code="YRS 101E", name="Yarış Dersi")
        setup.add(course)
        setup.commit()
        course_id, term_id = course.id, term.id

    def create(db: Session) -> Community:
        return service._create_for_course(
            db, course_id=course_id, code="YRS 101E", name="Yarış Dersi"
        )

    outcomes: dict[int, object] = {}

    def in_own_connection(i: int) -> None:
        with Session(db_engine) as own:
            try:
                # Gerçek istekteki gibi önce bir okuma: REPEATABLE READ anlık görüntüsü sabitlenir.
                own.scalars(select(Community).where(Community.course_id == course_id)).first()
                community = create(own)
                own.commit()
                outcomes[i] = community.id
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    try:
        with Session(db_engine) as first:
            created = create(first)  # commit yok: satır kilidi bu bağlantıda
            threads = [
                threading.Thread(target=in_own_connection, args=(i,)) for i in range(waiting)
            ]
            for thread in threads:
                thread.start()
            time.sleep(1.0)  # hepsi ilkinin kilidinde beklesin (kilit tablosunu okuma yetkisi yok)
            # Hâlâ bekliyor olmalılar; yoksa commit'ten önce bitmişler, yarış sınanmamıştır (#137).
            assert all(thread.is_alive() for thread in threads), outcomes
            first.commit()
            first_id = created.id
        for thread in threads:
            thread.join(30)
        # Takılan thread KeyError ya da yanıltıcı bir karşılaştırma yerine burada görünsün.
        assert not any(thread.is_alive() for thread in threads), outcomes

        assert outcomes == dict.fromkeys(range(waiting), first_id)
        with Session(db_engine) as check:
            count = check.scalar(
                select(func.count()).select_from(Community).where(Community.course_id == course_id)
            )
            assert count == 1
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(Community).where(Community.course_id == course_id))
            cleanup.execute(delete(Term).where(Term.id == term_id))
            cleanup.commit()
