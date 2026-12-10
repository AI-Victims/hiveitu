"""Modüller arası akışlar (Q-06, #46), gerçek giriş ve gerçek token'la.

Her modülün kendi testleri var; burada modüllerin birlikte çalıştığı kullanıcı yolları denenir:
auth → users → courses → communities, admin ve moderatör rolleriyle, çıkışla biten oturum.
"""

from fastapi.testclient import TestClient
from integration_support import API, Accounts
from sqlalchemy.orm import Session

from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.users.public import Role, set_user_roles

TERM = "2026-2027-bahar"
CSV = (
    "course_code,course_name,crn,instructor\r\n"
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz\r\n"
    "MAT 103E,Matematik I,22001,Zeynep Kaya\r\n"
).encode()


def _load_courses(db: Session) -> None:
    import_course_csv(db, term_code=TERM, term_name="2026–2027 Bahar", data=CSV)
    set_current_term(db, TERM)
    db.commit()


def test_student_demand_community_and_announcement(
    api: TestClient, accounts: Accounts, db: Session
) -> None:
    _load_courses(db)
    student = accounts.sign_up(full_name="Mert Öğrenci")
    admin = accounts.sign_up(Role.ADMIN, full_name="Deniz Yönetici")
    moderator = accounts.sign_up(Role.STUDENT, Role.COMMUNITY_MODERATOR, full_name="Zeynep Mod")

    me = api.get(f"{API}/users/me", headers=student.headers)
    assert me.status_code == 200
    assert me.json()["roles"] == ["student"]

    # courses: katalog → "almak istiyorum" → benim listem
    catalog = api.get(f"{API}/courses", params={"q": "BLG101E"}, headers=student.headers)
    assert catalog.status_code == 200, catalog.text
    [course] = catalog.json()["items"]
    demand = api.put(
        f"{API}/courses/{course['id']}/demand", json={"crn": "21345"}, headers=student.headers
    )
    assert demand.status_code == 200, demand.text
    mine = api.get(f"{API}/courses/demands/me", headers=student.headers).json()
    assert [(d["code"], d["instructor"]) for d in mine["items"]] == [("BLG 101E", "Ayşe Yılmaz")]

    # communities: dersin topluluğu → katılma → benim topluluklarım
    community = api.get(f"{API}/communities/courses/{course['id']}", headers=student.headers)
    assert community.status_code == 200, community.text
    community_id = community.json()["id"]
    joined = api.put(f"{API}/communities/{community_id}/membership", headers=student.headers)
    assert joined.status_code == 200, joined.text
    my_communities = api.get(f"{API}/communities/mine", headers=student.headers).json()
    assert [c["id"] for c in my_communities["items"]] == [community_id]

    # admin moderatör atar → moderatör (üye olmadan) duyuru yazar → öğrenci okur
    assigned = api.put(
        f"{API}/communities/{community_id}/moderators/{moderator.id}", headers=admin.headers
    )
    assert assigned.status_code == 204, assigned.text
    published = api.post(
        f"{API}/communities/{community_id}/announcements",
        json={"title": "Ara sınav tarihi", "body": "20 Aralık 10.00."},
        headers=moderator.headers,
    )
    assert published.status_code == 201, published.text
    announcements = api.get(
        f"{API}/communities/{community_id}/announcements", headers=student.headers
    )
    assert announcements.status_code == 200, announcements.text
    assert [a["title"] for a in announcements.json()["items"]] == ["Ara sınav tarihi"]


def test_student_cannot_do_what_the_admin_and_moderator_do(
    api: TestClient, accounts: Accounts, db: Session
) -> None:
    _load_courses(db)
    student = accounts.sign_up()
    other = accounts.sign_up(Role.STUDENT, Role.COMMUNITY_MODERATOR)
    course_id = api.get(f"{API}/courses", headers=student.headers).json()["items"][0]["id"]
    community_id = api.get(
        f"{API}/communities/courses/{course_id}", headers=student.headers
    ).json()["id"]
    api.put(f"{API}/communities/{community_id}/membership", headers=student.headers)

    assign = api.put(
        f"{API}/communities/{community_id}/moderators/{other.id}", headers=student.headers
    )
    publish = api.post(
        f"{API}/communities/{community_id}/announcements",
        json={"title": "Sahte duyuru", "body": "..."},
        headers=student.headers,
    )

    assert assign.status_code == 403
    assert publish.status_code == 403
    listed = api.get(f"{API}/communities/{community_id}/announcements", headers=student.headers)
    assert listed.json()["items"] == []


def test_role_change_applies_to_the_open_session(
    api: TestClient, accounts: Accounts, db: Session
) -> None:
    """Rol, token'da değil her istekte DB'den okunur: admin rolü alınan kullanıcı aynı token'la
    yetkisini kaybeder (FR-04)."""
    _load_courses(db)
    admin = accounts.sign_up(Role.ADMIN)
    moderator = accounts.sign_up(Role.STUDENT, Role.COMMUNITY_MODERATOR)
    course_id = api.get(f"{API}/courses", headers=admin.headers).json()["items"][0]["id"]
    community_id = api.get(f"{API}/communities/courses/{course_id}", headers=admin.headers).json()[
        "id"
    ]
    url = f"{API}/communities/{community_id}/moderators/{moderator.id}"
    assert api.put(url, headers=admin.headers).status_code == 204

    set_user_roles(db, admin.id, {Role.STUDENT})
    db.commit()

    assert api.delete(url, headers=admin.headers).status_code == 403


def test_logout_ends_the_token_everywhere(api: TestClient, accounts: Accounts) -> None:
    student = accounts.sign_up()
    assert api.get(f"{API}/notifications/unread-count", headers=student.headers).status_code == 200

    assert api.post(f"{API}/auth/logout", headers=student.headers).status_code == 204

    for path in ("/users/me", "/courses", "/communities/mine", "/notifications"):
        assert api.get(f"{API}{path}", headers=student.headers).status_code == 401, path
