"""'Almak istiyorum' listesi, talep ve eğitmen tercihi sayıları (#91; FR-07, FR-08, UC-03 A1).

- Öğrenci güncel dönemin aktif dersini listesine ekler/çıkarır; istek tekrarlanırsa sonuç
  değişmez. İsteğe bağlı olarak bir şube (eğitmen) seçer; sayım eğitmen adına göredir.
- Pasifleşen ders veya şubenin talebi silinmez (ADR-0011 §3.2, #70'te taslak).
- Yazma uçları ve kendi listem `student` rolü ister; diğer roller 403 alır.
"""

import threading
import time
import uuid

import pytest
from courses_testdata import API, CATALOG_ROWS
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.modules.courses.models import Course, CourseDemand, Section, Term
from app.modules.users.public import Role, User

COURSES = f"{API}/courses"
MY_LIST = f"{COURSES}/demands/me"
OTHER_TERM = "2026-2027-guz"


@pytest.fixture
def student(make_user):
    return make_user()


@pytest.fixture
def as_student(client_for, student):
    return client_for(student)


def _ids(client) -> dict[str, int]:
    return {i["code"]: i["id"] for i in client.get(COURSES).json()["items"]}


def _demand(course_id: int) -> str:
    return f"{COURSES}/{course_id}/demand"


def _summary(client, code: str) -> dict:
    return next(i for i in client.get(COURSES).json()["items"] if i["code"] == code)


def _detail(client, course_id: int) -> dict:
    response = client.get(f"{COURSES}/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()


def _rows(db) -> int:
    return db.scalar(select(func.count()).select_from(CourseDemand))


# --- Ekleme ve çıkarma (FR-07) --------------------------------------------------------
def test_student_adds_a_course_without_an_instructor(as_student, load_term) -> None:
    load_term()
    blg = _ids(as_student)["BLG 101E"]

    response = as_student.put(_demand(blg), json={"crn": None})

    assert response.status_code == 200, response.text
    assert response.json() == {
        "course_id": blg,
        "code": "BLG 101E",
        "name": "Bilgisayar Mühendisliğine Giriş",
        "is_active": True,
        "crn": None,
        "instructor": None,
        "demand_count": 1,
    }


def test_empty_body_means_no_instructor(as_student, load_term) -> None:
    load_term()

    response = as_student.put(_demand(_ids(as_student)["MAT 103E"]), json={})

    assert response.status_code == 200
    assert response.json()["crn"] is None


def test_adding_twice_keeps_a_single_demand(as_student, load_term, db) -> None:
    load_term()
    blg = _ids(as_student)["BLG 101E"]

    first = as_student.put(_demand(blg), json={"crn": None})
    second = as_student.put(_demand(blg), json={"crn": None})

    assert first.json() == second.json()
    assert second.json()["demand_count"] == 1
    assert _rows(db) == 1


def test_student_removes_a_course_and_removing_again_is_harmless(as_student, load_term, db) -> None:
    load_term()
    blg = _ids(as_student)["BLG 101E"]
    as_student.put(_demand(blg), json={"crn": "21345"})

    first = as_student.delete(_demand(blg))
    second = as_student.delete(_demand(blg))

    assert (first.status_code, second.status_code) == (204, 204)
    assert first.content == b""
    assert _rows(db) == 0
    assert _summary(as_student, "BLG 101E")["demand_count"] == 0
    assert _detail(as_student, blg)["my_demand"] is None


def test_removing_a_course_never_added_returns_204(as_student, load_term) -> None:
    load_term()

    assert as_student.delete(_demand(_ids(as_student)["FIZ 101E"])).status_code == 204


# --- Eğitmen seçimi (UC-03 A1) ---------------------------------------------------------
def test_student_picks_changes_and_clears_the_instructor(as_student, load_term) -> None:
    load_term()
    blg = _ids(as_student)["BLG 101E"]

    picked = as_student.put(_demand(blg), json={"crn": "21345"})
    assert (picked.json()["crn"], picked.json()["instructor"]) == ("21345", "Ayşe Yılmaz")
    assert _detail(as_student, blg)["my_demand"] == {"crn": "21345", "instructor": "Ayşe Yılmaz"}

    changed = as_student.put(_demand(blg), json={"crn": "21346"})
    assert changed.json()["instructor"] == "Mehmet Öztürk"
    assert changed.json()["demand_count"] == 1

    cleared = as_student.put(_demand(blg), json={"crn": None})
    assert (cleared.json()["crn"], cleared.json()["instructor"]) == (None, None)
    assert _detail(as_student, blg)["my_demand"] == {"crn": None, "instructor": None}


def test_crn_of_another_course_is_rejected(as_student, load_term, db) -> None:
    load_term()

    response = as_student.put(_demand(_ids(as_student)["BLG 101E"]), json={"crn": "22001"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SECTION_INVALID"
    assert _rows(db) == 0


def test_unknown_crn_is_rejected(as_student, load_term) -> None:
    load_term()

    response = as_student.put(_demand(_ids(as_student)["BLG 101E"]), json={"crn": "99999"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SECTION_INVALID"


def test_deactivated_section_cannot_be_picked(as_student, load_term) -> None:
    load_term()
    blg = _ids(as_student)["BLG 101E"]
    load_term([row for row in CATALOG_ROWS if row[2] != "21346"])  # 21346 pasifleşir

    response = as_student.put(_demand(blg), json={"crn": "21346"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SECTION_INVALID"


# --- Sayılar (FR-08) ---------------------------------------------------------------------
def test_catalog_and_detail_show_the_demand_count(make_user, client_for, load_term) -> None:
    load_term()
    first, second = client_for(make_user()), client_for(make_user())
    ids = _ids(first)
    first.put(_demand(ids["BLG 101E"]), json={"crn": None})
    second.put(_demand(ids["BLG 101E"]), json={"crn": "21346"})
    second.put(_demand(ids["MAT 103E"]), json={"crn": None})

    counts = {i["code"]: i["demand_count"] for i in first.get(COURSES).json()["items"]}

    assert counts == {"BLG 101E": 2, "FIZ 101E": 0, "MAT 103E": 1}
    assert _detail(first, ids["BLG 101E"])["demand_count"] == 2


def test_detail_counts_preferences_per_instructor(make_user, client_for, load_term) -> None:
    # Aynı eğitmenin iki şubesi tek satırda toplanır; tercih edilmeyen eğitmen 0 ile görünür.
    load_term(
        [*CATALOG_ROWS, ("BLG 101E", "Bilgisayar Mühendisliğine Giriş", "21347", "Ayşe Yılmaz")]
    )
    clients = [client_for(make_user()) for _ in range(4)]
    blg = _ids(clients[0])["BLG 101E"]
    clients[0].put(_demand(blg), json={"crn": "21345"})
    clients[1].put(_demand(blg), json={"crn": "21347"})
    clients[2].put(_demand(blg), json={"crn": "21346"})
    clients[3].put(_demand(blg), json={"crn": None})

    detail = _detail(clients[0], blg)

    assert detail["demand_count"] == 4
    assert detail["instructor_preferences"] == [
        {"instructor": "Ayşe Yılmaz", "count": 2},
        {"instructor": "Mehmet Öztürk", "count": 1},
    ]


def test_counts_follow_a_changed_choice_on_the_next_view(make_user, client_for, load_term) -> None:
    load_term()
    ali, ayse = client_for(make_user()), client_for(make_user())
    blg = _ids(ali)["BLG 101E"]
    ali.put(_demand(blg), json={"crn": "21345"})
    ayse.put(_demand(blg), json={"crn": "21345"})

    ali.put(_demand(blg), json={"crn": "21346"})
    after_change = _detail(ayse, blg)["instructor_preferences"]
    ayse.delete(_demand(blg))
    after_remove = _detail(ali, blg)

    assert after_change == [
        {"instructor": "Ayşe Yılmaz", "count": 1},
        {"instructor": "Mehmet Öztürk", "count": 1},
    ]
    assert after_remove["demand_count"] == 1
    assert after_remove["instructor_preferences"] == [
        {"instructor": "Ayşe Yılmaz", "count": 0},
        {"instructor": "Mehmet Öztürk", "count": 1},
    ]


def test_detail_without_a_demand_has_zero_counts(as_student, load_term) -> None:
    load_term()

    detail = _detail(as_student, _ids(as_student)["MAT 103E"])

    assert detail["demand_count"] == 0
    assert detail["instructor_preferences"] == [{"instructor": "Zeynep Kaya", "count": 0}]
    assert detail["my_demand"] is None


# --- Kendi listem ------------------------------------------------------------------------
def test_my_list_shows_my_courses_sorted_by_code(make_user, client_for, load_term) -> None:
    load_term()
    me, other = client_for(make_user()), client_for(make_user())
    ids = _ids(me)
    me.put(_demand(ids["MAT 103E"]), json={"crn": "22001"})
    me.put(_demand(ids["BLG 101E"]), json={"crn": None})
    other.put(_demand(ids["BLG 101E"]), json={"crn": None})
    other.put(_demand(ids["FIZ 101E"]), json={"crn": None})

    body = me.get(MY_LIST).json()

    assert body["next_cursor"] is None
    assert [(i["code"], i["instructor"], i["demand_count"]) for i in body["items"]] == [
        ("BLG 101E", None, 2),
        ("MAT 103E", "Zeynep Kaya", 1),
    ]


def test_my_list_is_paginated(as_student, load_term) -> None:
    load_term()
    for course_id in _ids(as_student).values():
        as_student.put(_demand(course_id), json={"crn": None})

    first = as_student.get(MY_LIST, params={"limit": 2}).json()
    second = as_student.get(MY_LIST, params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert [i["code"] for i in first["items"]] == ["BLG 101E", "FIZ 101E"]
    assert [i["code"] for i in second["items"]] == ["MAT 103E"]
    assert second["next_cursor"] is None


def test_my_list_is_empty_without_demands(as_student, load_term) -> None:
    load_term()

    assert as_student.get(MY_LIST).json() == {"items": [], "next_cursor": None}


def test_my_list_shows_only_the_current_term(as_student, load_term) -> None:
    load_term()
    as_student.put(_demand(_ids(as_student)["FIZ 101E"]), json={"crn": None})
    load_term([CATALOG_ROWS[2]], term_code=OTHER_TERM, term_name="2026–2027 Güz")

    assert as_student.get(MY_LIST).json()["items"] == []


# --- Pasifleşme (ADR-0011 §3.2): talep silinmez --------------------------------------------
def test_deactivated_course_keeps_its_demand_and_stays_in_my_list(
    as_student, load_term, db
) -> None:
    load_term()
    fiz = _ids(as_student)["FIZ 101E"]
    as_student.put(_demand(fiz), json={"crn": "23010"})

    load_term([row for row in CATALOG_ROWS if row[0] != "FIZ 101E"])  # FIZ 101E pasifleşir

    assert _rows(db) == 1
    items = as_student.get(MY_LIST).json()["items"]
    assert [(i["code"], i["is_active"], i["instructor"]) for i in items] == [
        ("FIZ 101E", False, "Ali Demir")
    ]


def test_deactivated_course_can_still_be_removed_but_not_added(as_student, load_term) -> None:
    load_term()
    fiz = _ids(as_student)["FIZ 101E"]
    as_student.put(_demand(fiz), json={"crn": None})
    load_term([row for row in CATALOG_ROWS if row[0] != "FIZ 101E"])

    assert as_student.put(_demand(fiz), json={"crn": None}).status_code == 404
    assert as_student.delete(_demand(fiz)).status_code == 204
    assert as_student.get(MY_LIST).json()["items"] == []


def test_course_coming_back_keeps_the_old_demand(as_student, load_term) -> None:
    load_term()
    fiz = _ids(as_student)["FIZ 101E"]
    as_student.put(_demand(fiz), json={"crn": "23010"})
    load_term([row for row in CATALOG_ROWS if row[0] != "FIZ 101E"])

    load_term()  # sonraki yüklemede ders geri gelir

    assert _summary(as_student, "FIZ 101E")["demand_count"] == 1
    assert _detail(as_student, fiz)["my_demand"] == {"crn": "23010", "instructor": "Ali Demir"}


def test_deactivated_section_keeps_the_demand_but_leaves_instructor_counts(
    make_user, client_for, load_term, db
) -> None:
    load_term()
    me = client_for(make_user())
    blg = _ids(me)["BLG 101E"]
    me.put(_demand(blg), json={"crn": "21346"})

    load_term([row for row in CATALOG_ROWS if row[2] != "21346"])

    detail = _detail(me, blg)
    assert detail["demand_count"] == 1
    assert detail["instructor_preferences"] == [{"instructor": "Ayşe Yılmaz", "count": 0}]
    assert detail["my_demand"] == {"crn": "21346", "instructor": "Mehmet Öztürk"}
    assert _rows(db) == 1


# --- Bulunamayan ders (404) ---------------------------------------------------------------
def test_course_of_another_term_cannot_be_added(as_student, load_term, db) -> None:
    load_term()
    load_term([CATALOG_ROWS[3]], term_code=OTHER_TERM, term_name="2026–2027 Güz", current=False)
    other_term_course = db.scalar(
        select(Course.id).join(Term).where(Term.code == OTHER_TERM, Course.code == "FIZ 101E")
    )

    response = as_student.put(_demand(other_term_course), json={"crn": None})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_NOT_FOUND"
    assert _rows(db) == 0


def test_unknown_course_returns_404(as_student, load_term) -> None:
    load_term()

    response = as_student.put(_demand(999999), json={"crn": None})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_NOT_FOUND"


def test_without_a_course_list_the_term_is_not_available(as_student) -> None:
    # UC-03 E1: güncel dönemin listesi yoksa kendi listem de anlaşılır hata verir.
    response = as_student.get(MY_LIST)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "COURSE_LIST_NOT_AVAILABLE"


# --- Geçersiz girdi (422) ------------------------------------------------------------------
@pytest.mark.parametrize(
    "body",
    [
        {"crn": None, "rating": 5},  # puan alanı yok
        {"crn": None, "comment": "iyi hoca"},  # yorum alanı yok
        {"crn": 21345},  # CRN metin olmalı
        {"crn": "1" * 11},  # CRN en fazla 10 karakter
        {"crn": ""},
    ],
    ids=["rating", "comment", "crn-int", "crn-too-long", "crn-empty"],
)
def test_invalid_body_is_rejected(as_student, load_term, db, body: dict) -> None:
    load_term()

    response = as_student.put(_demand(_ids(as_student)["BLG 101E"]), json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert _rows(db) == 0


@pytest.mark.parametrize("method", ["put", "delete"])
def test_non_numeric_course_id_is_rejected(as_student, load_term, method: str) -> None:
    load_term()
    kwargs = {"json": {"crn": None}} if method == "put" else {}

    response = getattr(as_student, method)(f"{COURSES}/abc/demand", **kwargs)

    assert response.status_code == 422


def test_invalid_cursor_in_my_list_is_rejected(as_student, load_term) -> None:
    load_term()

    response = as_student.get(MY_LIST, params={"cursor": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


# --- Yetki: yalnızca öğrenci yazar (403), giriş şart (401) -----------------------------------
@pytest.fixture
def admin_only(make_user, client_for):
    return client_for(make_user(roles=(Role.ADMIN,)))


@pytest.mark.parametrize(
    ("method", "path_kind"),
    [("put", "demand"), ("delete", "demand"), ("get", "my-list")],
)
def test_user_without_student_role_gets_403(
    admin_only, load_term, db, method: str, path_kind: str
) -> None:
    load_term()
    blg = _ids(admin_only)["BLG 101E"]  # katalog okumak serbest
    path = _demand(blg) if path_kind == "demand" else MY_LIST
    kwargs = {"json": {"crn": None}} if method == "put" else {}

    response = getattr(admin_only, method)(path, **kwargs)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert _rows(db) == 0


def test_moderator_who_is_also_a_student_can_add(make_user, client_for, load_term) -> None:
    client = client_for(make_user(roles=(Role.STUDENT, Role.COMMUNITY_MODERATOR)))
    load_term()

    response = client.put(_demand(_ids(client)["BLG 101E"]), json={"crn": None})

    assert response.status_code == 200


@pytest.mark.parametrize(
    ("method", "path"),
    [("put", f"{COURSES}/1/demand"), ("delete", f"{COURSES}/1/demand"), ("get", MY_LIST)],
)
def test_demand_endpoints_require_login(client, db, method: str, path: str) -> None:
    kwargs = {"json": {"crn": None}} if method == "put" else {}

    response = getattr(client, method)(path, **kwargs)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


# --- Yarış: öğrenci başına ders başına tek kayıt ---------------------------------------------
def test_adding_a_course_already_in_the_list_updates_its_single_row(
    as_student, student, load_term, db
) -> None:
    # Satır zaten varken (ör. başka bir isteğin eklediği) tekrar ekleme yeni satır açmaz;
    # upsert mevcut satırın şubesini günceller. Eşzamanlı hâli aşağıdaki ayrı bağlantılı testte.
    load_term()
    blg = _ids(as_student)["BLG 101E"]
    db.add(CourseDemand(user_id=student.id, course_id=blg, section_id=None))
    db.commit()

    response = as_student.put(_demand(blg), json={"crn": "21346"})

    assert response.status_code == 200, response.text
    assert response.json()["instructor"] == "Mehmet Öztürk"
    assert response.json()["demand_count"] == 1
    assert _rows(db) == 1


def test_updated_at_changes_only_when_the_section_changes(
    as_student, student, load_term, db
) -> None:
    """Upsert, ORM'deki `onupdate` gibi davranır: aynı seçimin tekrarı `updated_at`'i
    değiştirmez, şube değişince günceller (#98 incelemesi; ODKU'da sıralı `IF`)."""

    def updated_at():
        db.expire_all()
        return db.scalar(
            select(CourseDemand.updated_at).where(
                CourseDemand.user_id == student.id, CourseDemand.course_id == blg
            )
        )

    load_term()
    blg = _ids(as_student)["BLG 101E"]
    assert as_student.put(_demand(blg), json={}).status_code == 200
    first = updated_at()
    time.sleep(1.1)  # DATETIME saniye hassasiyetinde

    assert as_student.put(_demand(blg), json={}).status_code == 200
    assert updated_at() == first

    time.sleep(1.1)
    assert as_student.put(_demand(blg), json={"crn": "21346"}).status_code == 200
    assert updated_at() > first


@pytest.mark.parametrize("first_choice", ["same_section", "no_section"])
def test_many_concurrent_adds_on_separate_connections_leave_one_row(
    db_engine: Engine, first_choice: str
) -> None:
    """Gerçek MySQL, ayrı bağlantı ve thread'lerle: aynı öğrenci aynı dersi 5 kez ekler (#98
    incelemesi, M-01; kalıp #101'deki topluluk testinden).

    İlk bağlantı talebi ekler, commit etmez. Diğer dördü aynı dersi 99001 CRN'li şubeyle ekler
    ve onun kilidinde bekler. İlki commit edince dördünün de sonucu 200 ve tek satır olmalı.
    - `same_section`: ilki de aynı şubeyi seçmiş (çift tıklama): bekleyenler satırı değiştirmez.
    - `no_section`: ilki şube seçmemiş (ör. başka cihaz): bekleyenler satırı günceller.

    Unique hatasından sonra var olanı okumak iki yerde düşüyordu: düz `SELECT` (REPEATABLE READ
    anlık görüntüsü) satırı göremez (`NoResultFound`); kilitli okuma ise unique hatasının
    bıraktığı paylaşımlı kilidi yükseltmek zorunda kalır (`FOR UPDATE`'te her zaman,
    `FOR SHARE`'de satır güncellenirken) ve bekleyenler birbirini kilitler (`1213 Deadlock`).

    Test DB'ye gerçekten yazar ve sonunda dönemi (dersler, şubeler, talepler CASCADE) ve
    kullanıcıyı siler.
    """
    from app.modules.courses import service

    waiting = 4
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        term = Term(code=f"eszamanli-{tag}", name="Eşzamanlılık testi", is_current=True)
        setup.add(term)
        setup.flush()
        course = Course(term_id=term.id, code="YRS 101E", name="Yarış Dersi")
        setup.add(course)
        setup.flush()
        setup.add(
            Section(term_id=term.id, course_id=course.id, crn="99001", instructor="Ayşe Hoca")
        )
        user = User(email=f"yaris-{tag}@itu.edu.tr", full_name="Yarış Öğrenci", password_hash="x")
        setup.add(user)
        setup.commit()
        course_id, term_id, user_id = course.id, term.id, user.id

    def add(db: Session) -> int:
        return service.set_demand(db, user_id, course_id, "99001").course_id

    outcomes: dict[int, object] = {}
    # Her thread servisi çağırmadan hemen önce işaret verir; ana thread hepsini bekledikten
    # sonra uyur. Böylece aşağıdaki `is_alive` "henüz başlamadı" değil "en az 1 sn'dir
    # bekliyor" der (#151).
    started = [threading.Event() for _ in range(waiting)]

    def in_own_connection(i: int) -> None:
        with Session(db_engine) as own:
            try:
                started[i].set()
                outcomes[i] = add(own)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    try:
        with Session(db_engine) as first:
            section_id = first.scalar(select(Section.id).where(Section.course_id == course_id))
            first_section = section_id if first_choice == "same_section" else None
            first.add(CourseDemand(user_id=user_id, course_id=course_id, section_id=first_section))
            first.flush()  # commit yok: unique anahtarın kilidi bu bağlantıda
            threads = [
                threading.Thread(target=in_own_connection, args=(i,)) for i in range(waiting)
            ]
            for thread in threads:
                thread.start()
            assert all(event.wait(30) for event in started), outcomes
            time.sleep(1.0)  # hepsi ilkinin kilidinde beklesin (kilit tablosunu okuma yetkisi yok)
            # Hâlâ bekliyor olmalılar; yoksa commit'ten önce bitmişler, yarış sınanmamıştır (#151).
            assert all(thread.is_alive() for thread in threads), outcomes
            first.commit()
        for thread in threads:
            thread.join(30)
        # Takılan thread KeyError yerine burada görünsün.
        assert not any(thread.is_alive() for thread in threads), outcomes

        assert outcomes == dict.fromkeys(range(waiting), course_id)
        with Session(db_engine) as check:
            count = check.scalar(
                select(func.count())
                .select_from(CourseDemand)
                .where(CourseDemand.user_id == user_id, CourseDemand.course_id == course_id)
            )
            assert count == 1
            assert (
                check.scalar(
                    select(CourseDemand.section_id).where(
                        CourseDemand.user_id == user_id, CourseDemand.course_id == course_id
                    )
                )
                == section_id
            )
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(Term).where(Term.id == term_id))
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


# --- Sözleşme: eğitmen tercihi yalnızca sayaç ----------------------------------------------
def test_contract_has_no_rating_or_comment_fields(api) -> None:
    schemas = api.get("/openapi.json").json()["components"]["schemas"]

    assert set(schemas["DemandIn"]["properties"]) == {"crn"}
    assert set(schemas["InstructorPreferenceOut"]["properties"]) == {"instructor", "count"}
    assert schemas["DemandIn"].get("additionalProperties") is False
