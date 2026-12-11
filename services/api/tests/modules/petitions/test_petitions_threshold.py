"""T-04.1 (#17): imza eşiği ve otomatik topluluk (FR-17, FR-46, FR-36 d; UC-06).

Eşik `petitions.public.get_signature_threshold()` ile `PETITION_SIGNATURE_THRESHOLD`'tan (#153)
okunur; #34 bunu yönetici ayarına bağlar. Açılmayan ders dilekçesi eşiğe ulaşınca topluluk açılır,
imzalayanlar üye olur ve her biri (eşiği aşan dahil, #17 karar 5) bir kez bildirim alır. Eşikten
sonra imzalayan üye olur, yeni bildirim üretilmez (#17 karar 3). Eşik yoksa topluluk açılmaz
(UC-06 E1). Katalog dilekçeleri topluluk açmaz (FR-17 yalnızca açılmayan ders için).
"""

import pytest
from petitions_testdata import (
    catalog,
    create,
    detail,
    petition_notifications,
    sign,
    unoffered,
    withdraw,
)
from sqlalchemy.orm import Session

from app.modules.communities.public import (
    ensure_community_for_course,
    get_community_ref,
    is_community_member,
)


def _created(community_id: int) -> tuple[str, str, int, None]:
    return ("petition_community_created", "community", community_id, None)


@pytest.fixture
def petition(as_creator) -> dict:
    return create(as_creator, unoffered())


def test_no_threshold_means_no_community(petition, signers) -> None:
    """UC-06 E1: eşik belirlenmemiş (varsayılan)."""
    for _, client in signers:
        signed = sign(client, petition["id"])

    assert signed["signature_count"] == 4
    assert signed["community_id"] is None


def test_below_the_threshold_there_is_no_community(petition, signers, set_threshold) -> None:
    """UC-06 A2."""
    set_threshold(3)
    sign(signers[0][1], petition["id"])

    assert sign(signers[1][1], petition["id"])["community_id"] is None


def test_reaching_the_threshold_opens_the_community_with_the_signers(
    db: Session, petition, signers, creator, set_threshold
) -> None:
    """FR-17, UC-06 ana akış. Oluşturan imzalamadıysa üye olmaz (#17 karar 1)."""
    set_threshold(3)
    for _, client in signers[:2]:
        sign(client, petition["id"])

    reached = sign(signers[2][1], petition["id"])

    community_id = reached["community_id"]
    assert community_id is not None
    ref = get_community_ref(db, community_id)
    assert (ref.course_id, ref.code, ref.name) == (None, "BLG 999E", "Kuantum Hesaplama")
    assert all(is_community_member(db, user.id, community_id) for user, _ in signers[:3])
    assert not is_community_member(db, signers[3][0].id, community_id)
    assert not is_community_member(db, creator.id, community_id)
    assert detail(signers[3][1], petition["id"])["community_id"] == community_id


def test_every_signer_is_notified_once_including_the_one_who_reached_it(
    petition, signers, as_creator, set_threshold
) -> None:
    """FR-36 d; `notify_many` olayı yapanı atlar, bu yüzden `actor_id=None` (#17 karar 5)."""
    set_threshold(3)
    for _, client in signers[:3]:
        reached = sign(client, petition["id"])

    expected = [_created(reached["community_id"])]
    assert [petition_notifications(client) for _, client in signers[:3]] == [expected] * 3
    assert petition_notifications(signers[3][1]) == []
    assert petition_notifications(as_creator) == []


def test_later_signers_join_without_new_notifications(
    db: Session, petition, signers, set_threshold
) -> None:
    """#17 karar 3."""
    set_threshold(2)
    sign(signers[0][1], petition["id"])
    community_id = sign(signers[1][1], petition["id"])["community_id"]

    later = sign(signers[2][1], petition["id"])

    assert later["community_id"] == community_id
    assert is_community_member(db, signers[2][0].id, community_id)
    assert petition_notifications(signers[2][1]) == []
    assert [petition_notifications(c) for _, c in signers[:2]] == [[_created(community_id)]] * 2


def test_withdrawing_before_the_threshold_keeps_it_unreached(
    petition, signers, set_threshold
) -> None:
    """UC-06 A1."""
    set_threshold(3)
    sign(signers[0][1], petition["id"])
    sign(signers[1][1], petition["id"])
    withdraw(signers[0][1], petition["id"])

    after = sign(signers[2][1], petition["id"])

    assert after["signature_count"] == 2
    assert after["community_id"] is None


def test_withdrawing_after_the_threshold_keeps_the_community(
    db: Session, petition, signers, set_threshold
) -> None:
    set_threshold(2)
    sign(signers[0][1], petition["id"])
    community_id = sign(signers[1][1], petition["id"])["community_id"]

    withdraw(signers[0][1], petition["id"])

    after = detail(signers[0][1], petition["id"])
    assert (after["signature_count"], after["community_id"]) == (1, community_id)
    assert is_community_member(db, signers[0][0].id, community_id)


def test_re_reaching_the_threshold_does_not_notify_again(petition, signers, set_threshold) -> None:
    set_threshold(2)
    sign(signers[0][1], petition["id"])
    community_id = sign(signers[1][1], petition["id"])["community_id"]
    withdraw(signers[1][1], petition["id"])

    sign(signers[1][1], petition["id"])

    assert petition_notifications(signers[1][1]) == [_created(community_id)]


def test_an_existing_course_less_community_with_the_code_is_reused(
    db: Session, petition, signers, set_threshold
) -> None:
    existing = ensure_community_for_course(db, code="BLG 999E", name="Kuantum Hesaplama")
    db.commit()
    set_threshold(1)

    assert sign(signers[0][1], petition["id"])["community_id"] == existing.id


def test_catalog_petitions_never_open_a_community(
    as_creator, courses, signers, set_threshold
) -> None:
    set_threshold(1)
    petition = create(as_creator, catalog(courses["BLG 101E"]))

    signed = sign(signers[0][1], petition["id"])

    assert signed["community_id"] is None
    assert petition_notifications(signers[0][1]) == []


def test_signing_and_withdrawing_send_no_notifications(petition, signers, as_creator) -> None:
    sign(signers[0][1], petition["id"])
    withdraw(signers[0][1], petition["id"])

    assert petition_notifications(signers[0][1]) == []
    assert petition_notifications(as_creator) == []


# --- petitions.public (#34 için) ---------------------------------------------------------------
@pytest.mark.parametrize("value", [None, 1, 25])
def test_get_signature_threshold_reads_the_setting(db: Session, set_threshold, value) -> None:
    from app.modules.petitions.public import get_signature_threshold

    set_threshold(value)

    assert get_signature_threshold(db) == value


def test_lowering_the_threshold_opens_communities_already_past_it(
    db: Session, as_creator, petition, signers, set_threshold
) -> None:
    """FR-46: #34 eşiği düşürdüğünde bunu çağırır. Kendi commit eder, sonra bildirir."""
    from app.modules.petitions.public import open_communities_reaching_threshold

    small = create(as_creator, unoffered(code="BLG 998E", name="Küçük Ders"))
    for _, client in signers[:3]:
        sign(client, petition["id"])
    sign(signers[0][1], small["id"])
    set_threshold(3)

    assert open_communities_reaching_threshold(db) == 1
    assert open_communities_reaching_threshold(db) == 0

    community_id = detail(as_creator, petition["id"])["community_id"]
    assert community_id is not None
    assert detail(as_creator, small["id"])["community_id"] is None
    assert all(is_community_member(db, user.id, community_id) for user, _ in signers[:3])
    assert [petition_notifications(c) for _, c in signers[:3]] == [[_created(community_id)]] * 3


def test_opening_past_the_threshold_does_nothing_without_a_threshold(
    db: Session, petition, signers
) -> None:
    from app.modules.petitions.public import open_communities_reaching_threshold

    sign(signers[0][1], petition["id"])

    assert open_communities_reaching_threshold(db) == 0
