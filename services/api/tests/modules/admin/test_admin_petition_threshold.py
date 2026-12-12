"""T-12.1 (#34): dilekçe imza eşiği (FR-46, FR-17, FR-36 d; UC-06)."""

import uuid
from datetime import UTC, datetime

import pytest
from admin_testdata import ADMIN_API, API, ROWS, TERM_CODE, TERM_NAME, error, make_csv
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.modules.communities.models import Community
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv
from app.modules.users.public import User

THRESHOLD = f"{ADMIN_API}/petition-threshold"


def _get(api, admin) -> dict:
    response = api.get(THRESHOLD, headers=admin.headers)
    assert response.status_code == 200, response.text
    return response.json()


def _set(api, admin, value: object):
    return api.put(THRESHOLD, json={"threshold": value}, headers=admin.headers)


def _opened(api, admin, value: int) -> int:
    response = _set(api, admin, value)
    assert response.status_code == 200, response.text
    return response.json()["opened_communities"]


def _petition(api, person, **payload) -> int:
    body = {"title": "Ders açılsın", "body": "Mezuniyet için gerekli."} | payload
    response = api.post(f"{API}/petitions", json=body, headers=person.headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _unoffered(api, person, code: str = "BLG 999E") -> int:
    return _petition(
        api, person, type="unoffered_course", course_code=code, course_name="Kuantum Hesaplama"
    )


def _sign(api, petition_id: int, *people) -> None:
    for person in people:
        response = api.put(f"{API}/petitions/{petition_id}/signature", headers=person.headers)
        assert response.status_code == 200, response.text


def _community(api, admin, petition_id: int) -> int | None:
    response = api.get(f"{API}/petitions/{petition_id}", headers=admin.headers)
    return response.json()["community_id"]


def _opened_notifications(api, person) -> list[int]:
    response = api.get(f"{API}/notifications", headers=person.headers)
    return [
        n["target_id"]
        for n in response.json()["items"]
        if n["event_type"] == "petition_community_created"
    ]


@pytest.fixture
def signers(sign_in) -> list:
    return [sign_in(name=f"İmzacı {i}") for i in range(3)]


# --- Okuma ve kaydetme ------------------------------------------------------------------------
def test_source_is_unset_then_config_then_admin(api, admin, set_config_threshold) -> None:
    assert _get(api, admin) == {"threshold": None, "source": "unset"}

    set_config_threshold(25)
    assert _get(api, admin) == {"threshold": 25, "source": "config"}

    saved = _set(api, admin, 40)
    assert saved.status_code == 200
    assert saved.json() == {"threshold": 40, "source": "admin", "opened_communities": 0}
    assert _get(api, admin) == {"threshold": 40, "source": "admin"}


@pytest.mark.parametrize("value", [0, -1, None, "çok", 1.5, 10**12])
def test_invalid_threshold_is_rejected(api, admin, value) -> None:
    assert error(_set(api, admin, value)) == (422, "VALIDATION_ERROR")
    assert _get(api, admin)["source"] == "unset"


# --- Topluluk açma ----------------------------------------------------------------------------
def test_first_threshold_opens_petitions_already_past_it(api, admin, signers) -> None:
    petition_id = _unoffered(api, admin)
    _sign(api, petition_id, *signers)
    assert _community(api, admin, petition_id) is None

    assert _opened(api, admin, 3) == 1

    assert _community(api, admin, petition_id) is not None


def test_lowering_opens_the_community_and_notifies_each_signer_once(api, admin, signers) -> None:
    _set(api, admin, 10)
    reached, below = _unoffered(api, admin), _unoffered(api, admin, code="BLG 998E")
    _sign(api, reached, *signers)
    _sign(api, below, signers[0])
    assert _opened(api, admin, 4) == 0

    assert _opened(api, admin, 3) == 1
    assert _opened(api, admin, 2) == 0  # zaten açık

    community_id = _community(api, admin, reached)
    assert community_id is not None
    assert _community(api, admin, below) is None
    assert [_opened_notifications(api, p) for p in signers] == [[community_id]] * 3
    assert _opened_notifications(api, admin) == []  # oluşturan imzalamadı


def test_going_below_the_config_value_counts_as_lowering(
    api, admin, signers, set_config_threshold
) -> None:
    set_config_threshold(10)
    petition_id = _unoffered(api, admin)
    _sign(api, petition_id, *signers)

    assert _opened(api, admin, 3) == 1


def test_catalog_petitions_never_open_a_community(api, admin, signers, db: Session) -> None:
    import_course_csv(db, term_code=TERM_CODE, term_name=TERM_NAME, data=make_csv(*ROWS))
    course_id = db.scalars(select(Course.id).where(Course.code == "BLG 101E")).one()
    petition_id = _petition(api, admin, type="quota_increase", course_id=course_id)
    _sign(api, petition_id, *signers)

    assert _opened(api, admin, 1) == 0

    assert _community(api, admin, petition_id) is None
    assert _opened_notifications(api, signers[0]) == []


def test_raising_keeps_open_communities_and_applies_to_new_petitions(api, admin, signers) -> None:
    _set(api, admin, 2)
    opened = _unoffered(api, admin)
    _sign(api, opened, *signers[:2])
    community_id = _community(api, admin, opened)
    assert community_id is not None

    assert _opened(api, admin, 50) == 0

    assert _community(api, admin, opened) == community_id
    assert api.get(f"{API}/communities/{community_id}", headers=admin.headers).status_code == 200
    later = _unoffered(api, admin, code="BLG 998E")
    _sign(api, later, *signers)
    assert _community(api, admin, later) is None


def test_a_save_based_on_an_old_threshold_still_opens_petitions(db_engine: Engine) -> None:
    """İki yönetici: eşik 5 iken biri 10 yapar; isteği daha önce başlamış öbürü 8 kaydeder.

    İkincinin görüntüsünde eşik hâlâ 5'tir, yani 8 ona yükselme gibi görünür. Gerçekte eşik
    10'dan 8'e düşer ve 8 imzalı dilekçenin topluluğu açılmalıdır. Gerçekten yazar ve temizler.
    """
    from app.modules.admin import service
    from app.modules.petitions.models import Petition, PetitionSettings, PetitionType
    from app.modules.petitions.service import sign

    code, tag = "YRS 920E", f"yaris-esik-{uuid.uuid4().hex[:8]}"

    def cleanup() -> None:
        with Session(db_engine) as s:
            s.execute(delete(Petition).where(Petition.course_code == code))
            s.execute(delete(Community).where(Community.code == code))
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.execute(delete(PetitionSettings))
            s.commit()

    cleanup()
    try:
        with Session(db_engine, expire_on_commit=False) as first, Session(db_engine) as second:
            people = [
                User(email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x")
                for i in range(8)
            ]
            first.add_all(people)
            first.flush()
            petition = Petition(
                type=PetitionType.UNOFFERED_COURSE,
                creator_id=people[0].id,
                course_code=code,
                course_name="Yarış Dersi",
                title="Yarış",
                body="Eşzamanlılık testi",
                created_at=datetime.now(UTC),
            )
            first.add(petition)
            first.commit()
            service.set_petition_threshold(first, 5)

            assert service.get_petition_threshold(second).threshold == 5  # görüntü burada alınır
            service.set_petition_threshold(first, 10)
            for person in people:
                assert sign(first, person.id, petition.id).community_id is None

            assert service.set_petition_threshold(second, 8).opened_communities == 1
        with Session(db_engine) as check:
            assert check.get(Petition, petition.id).community_id is not None
    finally:
        cleanup()
