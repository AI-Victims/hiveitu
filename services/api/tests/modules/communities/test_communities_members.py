"""#297: topluluk üyelerini listeleme ve arama (çalışma grubu davetleri için, FR-20).

Kararlar (#297): listeyi topluluğun üyeleri görür (başlıklarla aynı erişim: atanmış moderatör
ve admin de); grubun durumu dönmez. Öğe `{id, full_name, is_moderator}` (#407): `is_moderator`
bu topluluğa atanmış VE moderatör rolü olan üyede doğrudur.
"""

from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.modules.communities.models import CommunityMember
from app.modules.users.public import (
    Role,
    User,
    UserStatus,
    create_user,
    set_user_roles,
    set_user_status,
)

API = "/api/v1/communities"


def _community_id(client: TestClient, course_id: int) -> int:
    response = client.get(f"{API}/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


def _join(client: TestClient, community_id: int) -> None:
    response = client.put(f"{API}/{community_id}/membership")
    assert response.status_code == 200, response.text


def _names(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["full_name"] for item in response.json()["items"]]


@pytest.fixture
def community_id(as_student, courses) -> int:
    return _community_id(as_student, courses["BLG 101E"])


@pytest.fixture
def members(make_user, client_for, as_student, community_id) -> dict[str, User]:
    """Topluluğa katılmış dört kişi + `student` (Mert Öğrenci)."""
    _join(as_student, community_id)
    people = {}
    for name in ("Zeynep Kaya", "ayşe yılmaz", "Ali %Demir", "Can!Ece"):
        user = make_user(name=name)
        _join(client_for(user), community_id)
        people[name] = user
    return people


# --- Başarılı yol -----------------------------------------------------------------------------
def test_member_lists_the_members_by_name(as_student, community_id, members, student) -> None:
    response = as_student.get(f"{API}/{community_id}/members")

    assert _names(response) == [
        "Ali %Demir",
        "ayşe yılmaz",
        "Can!Ece",
        "Mert Öğrenci",
        "Zeynep Kaya",
    ]
    assert response.json()["next_cursor"] is None
    first = response.json()["items"][0]
    assert first == {
        "id": members["Ali %Demir"].id,
        "full_name": "Ali %Demir",
        "is_moderator": False,
    }


def test_items_carry_only_id_name_and_moderator_flag(as_student, community_id, members) -> None:
    items = as_student.get(f"{API}/{community_id}/members").json()["items"]

    assert all(set(item) == {"id", "full_name", "is_moderator"} for item in items)


def test_search_matches_part_of_the_name_case_insensitively(
    as_student, community_id, members
) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params={"q": "  AYŞE  "})

    assert _names(response) == ["ayşe yılmaz"]


# MySQL harmanlaması `ı`'yı `i` saymaz (#301): iki taraf da `ı` → `i` çevrilerek karşılaştırılır.
@pytest.mark.parametrize("q", ["yilmaz", "yılmaz", "YILMAZ", "Yılmaz"])
def test_search_treats_dotless_i_as_i(as_student, community_id, members, q: str) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params={"q": q})

    assert _names(response) == ["ayşe yılmaz"]


def test_search_collapses_inner_whitespace(as_student, community_id, members) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params={"q": "zeynep    kaya"})

    assert _names(response) == ["Zeynep Kaya"]


def test_search_treats_like_wildcards_as_text(as_student, community_id, members) -> None:
    assert _names(as_student.get(f"{API}/{community_id}/members", params={"q": "%"})) == [
        "Ali %Demir"
    ]
    assert _names(as_student.get(f"{API}/{community_id}/members", params={"q": "_"})) == []
    # Kaçış karakterinin kendisi de düz metin (`!` önce kaçırılmazsa `!E` "E" gibi aranır).
    assert _names(as_student.get(f"{API}/{community_id}/members", params={"q": "!e"})) == [
        "Can!Ece"
    ]


def test_empty_search_lists_everyone(as_student, community_id, members) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params={"q": "   "})

    assert len(_names(response)) == 5


def test_members_are_paginated_in_name_order(as_student, community_id, members) -> None:
    url = f"{API}/{community_id}/members"
    seen: list[str] = []
    cursor = None
    for _ in range(5):
        params = {"limit": 1} | ({"cursor": cursor} if cursor else {})
        page = as_student.get(url, params=params).json()
        seen += [item["full_name"] for item in page["items"]]
        cursor = page["next_cursor"]
    assert seen == ["Ali %Demir", "ayşe yılmaz", "Can!Ece", "Mert Öğrenci", "Zeynep Kaya"]
    assert cursor is None


def test_search_results_are_paginated(as_student, community_id, members) -> None:
    """`q` ile `cursor` birlikte: sonraki sayfa da yalnızca eşleşenlerden gelir."""
    url = f"{API}/{community_id}/members"
    first = as_student.get(url, params={"q": "a", "limit": 2}).json()
    second = as_student.get(
        url, params={"q": "a", "limit": 2, "cursor": first["next_cursor"]}
    ).json()

    names = [item["full_name"] for item in first["items"] + second["items"]]
    assert names == ["Ali %Demir", "ayşe yılmaz", "Can!Ece", "Zeynep Kaya"]
    assert second["next_cursor"] is None


def _statements(db_engine: Engine, call: Callable[[], object]) -> list[str]:
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args) -> None:
        statements.append(statement)

    event.listen(db_engine, "before_cursor_execute", record)
    try:
        call()
    finally:
        event.remove(db_engine, "before_cursor_execute", record)
    return statements


def test_listing_reads_no_private_columns_and_checks_moderators_once(
    as_student, community_id, members, db: Session, db_engine: Engine
) -> None:
    """Üyelerin rolleri ve diğer sütunları yüklenmez; roller yalnızca tek moderatör sorgusunda
    koşul olarak geçer (#407)."""
    db.expunge_all()  # İstekteki gibi taze nesneler; testte oluşturulanlar zaten yüklü.
    url = f"{API}/{community_id}/members"

    statements = _statements(db_engine, lambda: as_student.get(url))

    assert len(_names(as_student.get(url))) == 5
    reading_roles = [s for s in statements if "user_roles" in s]
    assert len(reading_roles) == 1, statements
    assert "communities_moderators" in reading_roles[0]
    assert not [s for s in statements if "password_hash" in s], statements


def test_query_count_does_not_grow_with_the_page(
    as_student, community_id, members, db: Session, db_engine: Engine
) -> None:
    url = f"{API}/{community_id}/members"
    counts = []
    for limit in (1, 5):
        db.expunge_all()
        counts.append(
            len(_statements(db_engine, lambda n=limit: as_student.get(url, params={"limit": n})))
        )

    assert counts[0] == counts[1] > 0


# --- `is_moderator` (#407) --------------------------------------------------------------------
def _moderators(client: TestClient, community_id: int) -> set[str]:
    items = client.get(f"{API}/{community_id}/members").json()["items"]
    return {item["full_name"] for item in items if item["is_moderator"]}


def _assign(admin: TestClient, community_id: int, user: User) -> None:
    response = admin.put(f"{API}/{community_id}/moderators/{user.id}")
    assert response.status_code == 204, response.text


def test_only_members_assigned_to_this_community_are_moderators(
    make_user, client_for, as_admin, as_student, courses, community_id, members
) -> None:
    other = _community_id(as_student, courses["MAT 103E"])
    only_role = make_user(Role.STUDENT, Role.COMMUNITY_MODERATOR, name="Yalnızca Rol")
    _join(client_for(only_role), community_id)
    _assign(as_admin, community_id, members["Zeynep Kaya"])
    _assign(as_admin, other, members["Can!Ece"])

    assert _moderators(as_student, community_id) == {"Zeynep Kaya"}

    response = as_admin.delete(f"{API}/{community_id}/moderators/{members['Zeynep Kaya'].id}")
    assert response.status_code == 204
    assert _moderators(as_student, community_id) == set()


def test_member_who_lost_the_role_is_not_a_moderator_until_reassigned(
    as_admin, as_student, community_id, members, db: Session
) -> None:
    zeynep = members["Zeynep Kaya"]
    _assign(as_admin, community_id, zeynep)
    set_user_roles(db, zeynep.id, [Role.STUDENT])
    assert _moderators(as_student, community_id) == set()

    _assign(as_admin, community_id, zeynep)

    assert _moderators(as_student, community_id) == {"Zeynep Kaya"}


def test_reassigning_after_losing_the_role_revives_other_assignments(
    client_for, as_admin, as_student, courses, community_id, members, db: Session
) -> None:
    """Rol kaldırılınca atamalar silinmez: rolü geri getiren yeni bir atama, kişinin başka
    topluluklardaki eski atamasını da yeniden etkin yapar. Onay diyaloğu bunu söyler (#407)."""
    zeynep = members["Zeynep Kaya"]
    other = _community_id(as_student, courses["MAT 103E"])
    for client in (as_student, client_for(zeynep)):
        _join(client, other)
    _assign(as_admin, community_id, zeynep)
    _assign(as_admin, other, zeynep)
    set_user_roles(db, zeynep.id, [Role.STUDENT])
    assert _moderators(as_student, community_id) == _moderators(as_student, other) == set()

    _assign(as_admin, community_id, zeynep)

    assert _moderators(as_student, community_id) == {"Zeynep Kaya"}
    assert _moderators(as_student, other) == {"Zeynep Kaya"}


def test_same_names_are_ordered_by_id(make_user, client_for, as_student, community_id) -> None:
    _join(as_student, community_id)
    first, second = make_user(name="Can Aydın"), make_user(name="Can Aydın")
    for user in (second, first):
        _join(client_for(user), community_id)

    page = as_student.get(f"{API}/{community_id}/members", params={"q": "Can"}).json()

    assert [item["id"] for item in page["items"]] == sorted([first.id, second.id])


def test_other_communities_members_are_not_listed(
    make_user, client_for, as_student, courses, community_id, members
) -> None:
    other = _community_id(as_student, courses["MAT 103E"])
    outsider = make_user(name="Başka Topluluk")
    _join(client_for(outsider), other)

    names = _names(as_student.get(f"{API}/{community_id}/members"))

    assert "Başka Topluluk" not in names


def test_suspended_member_is_not_listed(as_student, community_id, members, db: Session) -> None:
    set_user_status(db, members["Zeynep Kaya"].id, UserStatus.SUSPENDED)
    db.commit()

    names = _names(as_student.get(f"{API}/{community_id}/members"))

    assert "Zeynep Kaya" not in names


def test_unverified_member_is_not_listed(as_student, community_id, members, db: Session) -> None:
    unverified = create_user(
        db, email="dogrulanmamis@itu.edu.tr", full_name="Doğrulanmamış", password_hash="x"
    )
    db.add(
        CommunityMember(
            community_id=community_id, user_id=unverified.id, joined_at=datetime.now(UTC)
        )
    )
    db.commit()

    names = _names(as_student.get(f"{API}/{community_id}/members"))

    assert "Doğrulanmamış" not in names


def test_assigned_moderator_and_admin_can_list(
    make_user, client_for, as_admin, community_id, members
) -> None:
    moderator = make_user(Role.COMMUNITY_MODERATOR, name="Moderatör")
    assert as_admin.put(f"{API}/{community_id}/moderators/{moderator.id}").status_code == 204

    for client in (client_for(moderator), as_admin):
        response = client.get(f"{API}/{community_id}/members")
        assert response.status_code == 200, response.text
        assert len(response.json()["items"]) == 5


# --- Yetki ve hata durumları ------------------------------------------------------------------
def test_non_member_gets_403(make_user, client_for, community_id, members) -> None:
    outsider = make_user(name="Üye Değil")

    response = client_for(outsider).get(f"{API}/{community_id}/members")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COMMUNITY_MEMBERS_ONLY"


def test_unassigned_moderator_gets_403(make_user, client_for, community_id, members) -> None:
    moderator = make_user(Role.COMMUNITY_MODERATOR, name="Atanmamış Moderatör")

    response = client_for(moderator).get(f"{API}/{community_id}/members")

    assert response.status_code == 403


def test_unknown_community_returns_404(as_student, courses) -> None:
    response = as_student.get(f"{API}/999999/members")

    assert response.status_code == 404


def test_listing_members_requires_login(client, db) -> None:
    response = client.get(f"{API}/1/members")

    assert response.status_code == 401


def test_broken_cursor_returns_400(as_student, community_id, members) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params={"cursor": "bozuk"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 1000}, {"q": "a" * 101}],
    ids=["limit-0", "limit-1000", "q-101"],
)
def test_invalid_query_returns_422(as_student, community_id, members, params) -> None:
    response = as_student.get(f"{API}/{community_id}/members", params=params)

    assert response.status_code == 422


def test_non_numeric_community_id_returns_422(as_student, courses) -> None:
    response = as_student.get(f"{API}/abc/members")

    assert response.status_code == 422
