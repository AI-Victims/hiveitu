"""#31 PR B: profil ucu (FR-38) ve lokasyon rozetlerini gizleme (FR-48, ADR-0010 §5).

MT-US14-03 ve MT-US14-04'ün API karşılığı. Gizleme sunucuda uygulanır (NFR-01): gizli lokasyon
rozetleri başka kullanıcıların yanıtında hiç yer almaz.
"""

import pytest
from fastapi.testclient import TestClient
from profile_testdata import (
    PROFILES_API,
    SETTINGS_API,
    ClientFor,
    Clock,
    MakeUser,
    check_in,
    error_code,
    hide_location_badges,
    listing_summary,
    ok,
    open_listing,
    profile_of,
)
from sqlalchemy.orm import Session

from app.modules.communities.public import ensure_community_for_course
from app.modules.listings.public import remove_listing
from app.modules.locations.public import LocationOut
from app.modules.users.public import Role, User, UserStatus, create_user, set_user_status

pytestmark = pytest.mark.db


def _join_community(db: Session, user: User, code: str, name: str) -> dict:
    community = ensure_community_for_course(db, code=code, name=name, member_ids=[user.id])
    db.commit()
    return {"id": community.id, "code": community.code, "name": community.name}


def _kinds(profile: dict) -> list[str]:
    return [badge["kind"] for badge in profile["badges"]]


# ---------------------------------------------------------------------------
# Profil içeriği (FR-38)
# ---------------------------------------------------------------------------


def test_profile_shows_badges_communities_and_active_listings(
    db: Session,
    owner: User,
    as_owner: TestClient,
    as_visitor: TestClient,
    place: LocationOut,
) -> None:
    check_in(as_owner, place)
    blg = _join_community(db, owner, "BLG 101E", "Bilgisayar Bilimine Giriş")
    mat = _join_community(db, owner, "MAT 103", "Matematik I")
    listing = open_listing(as_owner)
    own_badges = ok(as_owner.get("/api/v1/badges"))

    profile = profile_of(as_visitor, owner)

    earned = [
        b for b in own_badges["location_badges"] + own_badges["activity_badges"] if b["earned_at"]
    ]
    assert profile == {
        "id": owner.id,
        "full_name": "Ayşe Sahip",
        "hide_location_badges": False,
        "badges": earned,
        "communities": [blg, mat],
        "active_listings": [listing_summary(listing)],
    }
    assert _kinds(profile) == ["location", "activity"]
    assert profile["badges"][0]["location_id"] == place.id
    assert profile["badges"][1]["threshold"] == 1


def test_owner_sees_the_same_profile_as_others_when_nothing_is_hidden(
    owner: User, as_owner: TestClient, as_visitor: TestClient, place: LocationOut
) -> None:
    check_in(as_owner, place)
    open_listing(as_owner)

    assert profile_of(as_owner, owner) == profile_of(as_visitor, owner)


def test_new_user_has_an_empty_profile(owner: User, as_visitor: TestClient) -> None:
    assert profile_of(as_visitor, owner) == {
        "id": owner.id,
        "full_name": "Ayşe Sahip",
        "hide_location_badges": False,
        "badges": [],
        "communities": [],
        "active_listings": [],
    }


def test_users_without_the_student_role_can_view_profiles(
    make_user: MakeUser, client_for: ClientFor, owner: User
) -> None:
    club = make_user(Role.CLUB_REPRESENTATIVE, name="Kulüp Temsilcisi")

    assert profile_of(client_for(club), owner)["id"] == owner.id


# ---------------------------------------------------------------------------
# Aktif ilanlar (MT-US14-03)
# ---------------------------------------------------------------------------


def test_active_listings_leave_out_cancelled_removed_and_started_ones(
    db: Session, owner: User, as_owner: TestClient, as_visitor: TestClient, clock: Clock
) -> None:
    soon = open_listing(as_owner, hours=2, title="Kahve")
    later = open_listing(as_owner, hours=48, title="Maç")
    cancelled = open_listing(as_owner, hours=24, title="İptal")
    removed = open_listing(as_owner, hours=30, title="Kaldırılan")
    ok(as_owner.post(f"/api/v1/listings/{cancelled['id']}/cancel"))
    remove_listing(db, removed["id"])
    db.commit()

    assert profile_of(as_visitor, owner)["active_listings"] == [
        listing_summary(soon),
        listing_summary(later),
    ]

    clock.at(3)  # "Kahve" başladı
    assert [item["id"] for item in profile_of(as_visitor, owner)["active_listings"]] == [
        later["id"]
    ]


def test_active_listings_are_only_the_ones_the_user_opened(
    owner: User, as_owner: TestClient, as_visitor: TestClient
) -> None:
    others = open_listing(as_visitor, title="Ziyaretçinin ilanı")
    ok(as_owner.post(f"/api/v1/listings/{others['id']}/join"))

    assert profile_of(as_visitor, owner)["active_listings"] == []


def test_listing_shows_the_current_participant_count(
    make_user: MakeUser,
    client_for: ClientFor,
    owner: User,
    as_owner: TestClient,
    as_visitor: TestClient,
) -> None:
    listing = open_listing(as_owner)
    ok(as_visitor.post(f"/api/v1/listings/{listing['id']}/join"))

    [item] = profile_of(client_for(make_user()), owner)["active_listings"]
    assert item["participant_count"] == 1


# ---------------------------------------------------------------------------
# Lokasyon rozetlerini gizleme (FR-48, MT-US14-04)
# ---------------------------------------------------------------------------


def test_hidden_location_badges_are_not_sent_to_others(
    owner: User, as_owner: TestClient, as_visitor: TestClient, place: LocationOut
) -> None:
    check_in(as_owner, place)

    hide_location_badges(as_owner)

    profile = profile_of(as_visitor, owner)
    assert profile["hide_location_badges"] is True
    assert _kinds(profile) == ["activity"]
    assert place.name not in str(profile)


def test_owner_still_sees_own_hidden_location_badges(
    owner: User, as_owner: TestClient, place: LocationOut
) -> None:
    check_in(as_owner, place)

    hide_location_badges(as_owner)

    profile = profile_of(as_owner, owner)
    assert profile["hide_location_badges"] is True
    assert _kinds(profile) == ["location", "activity"]


@pytest.mark.parametrize("role", [Role.COMMUNITY_MODERATOR, Role.ADMIN])
def test_moderators_and_admins_do_not_see_hidden_location_badges(
    make_user: MakeUser,
    client_for: ClientFor,
    owner: User,
    as_owner: TestClient,
    place: LocationOut,
    role: Role,
) -> None:
    check_in(as_owner, place)
    hide_location_badges(as_owner)

    staff = client_for(make_user(Role.STUDENT, role))

    assert _kinds(profile_of(staff, owner)) == ["activity"]


def test_showing_location_badges_again_sends_them_to_others(
    owner: User, as_owner: TestClient, as_visitor: TestClient, place: LocationOut
) -> None:
    check_in(as_owner, place)
    hide_location_badges(as_owner)

    hide_location_badges(as_owner, hide=False)

    profile = profile_of(as_visitor, owner)
    assert profile["hide_location_badges"] is False
    assert _kinds(profile) == ["location", "activity"]


def test_hiding_affects_only_the_user_who_hid(
    make_user: MakeUser,
    client_for: ClientFor,
    owner: User,
    as_owner: TestClient,
    as_visitor: TestClient,
    place: LocationOut,
) -> None:
    second = make_user(name="İkinci")
    as_second = client_for(second)
    check_in(as_owner, place)
    check_in(as_second, place)

    hide_location_badges(as_owner)

    assert _kinds(profile_of(as_visitor, second)) == ["location", "activity"]


# ---------------------------------------------------------------------------
# Ayarlar ucu
# ---------------------------------------------------------------------------


def test_settings_default_to_showing_location_badges(as_owner: TestClient) -> None:
    assert ok(as_owner.get(SETTINGS_API)) == {"hide_location_badges": False}


def test_settings_are_saved_and_read_back(as_owner: TestClient) -> None:
    assert hide_location_badges(as_owner) == {"hide_location_badges": True}
    assert ok(as_owner.get(SETTINGS_API)) == {"hide_location_badges": True}

    assert hide_location_badges(as_owner) == {"hide_location_badges": True}  # tekrar: aynı
    assert hide_location_badges(as_owner, hide=False) == {"hide_location_badges": False}
    assert ok(as_owner.get(SETTINGS_API)) == {"hide_location_badges": False}


def test_settings_belong_to_the_caller(as_owner: TestClient, as_visitor: TestClient) -> None:
    hide_location_badges(as_owner)

    assert ok(as_visitor.get(SETTINGS_API)) == {"hide_location_badges": False}


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"hide_location_badges": None},
        {"hide_location_badges": "evet"},
        {"hide_location_badges": 2},
    ],
)
def test_settings_reject_invalid_body(as_owner: TestClient, body: dict) -> None:
    assert error_code(as_owner.put(SETTINGS_API, json=body), 422) == "VALIDATION_ERROR"
    assert ok(as_owner.get(SETTINGS_API)) == {"hide_location_badges": False}


# ---------------------------------------------------------------------------
# Yetkisiz ve olmayan kullanıcı
# ---------------------------------------------------------------------------


def test_profile_of_unknown_user_is_404(as_visitor: TestClient) -> None:
    assert error_code(as_visitor.get(f"{PROFILES_API}/999999"), 404) == "USER_NOT_FOUND"


def test_profile_of_suspended_user_is_404(db: Session, owner: User, as_visitor: TestClient) -> None:
    set_user_status(db, owner.id, UserStatus.SUSPENDED)
    db.commit()

    assert error_code(as_visitor.get(f"{PROFILES_API}/{owner.id}"), 404) == "USER_NOT_FOUND"


def test_profile_of_unverified_user_is_404(db: Session, as_visitor: TestClient) -> None:
    """Kayıt olup e-postasını doğrulamayan hesabın adı id tahminiyle görülemez."""
    pending = create_user(
        db, email="dogrulanmamis-profil@itu.edu.tr", full_name="Doğrulanmamış", password_hash="x"
    )
    db.commit()

    assert error_code(as_visitor.get(f"{PROFILES_API}/{pending.id}"), 404) == "USER_NOT_FOUND"


@pytest.mark.parametrize(
    ("method", "path"),
    [("get", f"{PROFILES_API}/1"), ("get", SETTINGS_API), ("put", SETTINGS_API)],
)
def test_requires_login(db: Session, client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path, json={"hide_location_badges": True})
    assert error_code(response, 401) == "UNAUTHORIZED"
