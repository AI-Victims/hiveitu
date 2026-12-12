"""#34 (FR-46): yöneticinin belirlediği eşik `petitions_settings` tablosunda saklanır.

Tabloda değer varsa o, yoksa `PETITION_SIGNATURE_THRESHOLD` (#153) geçerlidir. Uç testleri
`tests/modules/admin/`'dedir.
"""

import uuid
from datetime import UTC, datetime

import pytest
from petitions_testdata import create, sign, unoffered
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.modules.communities.models import Community
from app.modules.users.public import User


def test_the_admin_value_wins_over_the_setting(db: Session, set_threshold) -> None:
    from app.modules.petitions.public import get_signature_threshold, set_signature_threshold

    set_threshold(25)
    assert get_signature_threshold(db) == 25

    set_signature_threshold(db, 40)
    assert get_signature_threshold(db) == 40
    set_signature_threshold(db, 5)  # aynı satır güncellenir
    assert get_signature_threshold(db) == 5


@pytest.mark.parametrize("value", [0, -3])
def test_a_threshold_below_one_is_rejected(db: Session, value) -> None:
    from app.modules.petitions.public import get_signature_threshold, set_signature_threshold

    with pytest.raises(ValueError, match="en az 1"):
        set_signature_threshold(db, value)
    assert get_signature_threshold(db) is None


def test_signing_uses_the_admin_value(db: Session, as_creator, signers, set_threshold) -> None:
    from app.modules.petitions.public import set_signature_threshold

    set_threshold(50)
    set_signature_threshold(db, 2)
    petition = create(as_creator, unoffered())

    assert sign(signers[0][1], petition["id"])["community_id"] is None
    assert sign(signers[1][1], petition["id"])["community_id"] is not None


def test_a_signature_started_before_the_threshold_dropped_sees_the_new_value(
    db_engine: Engine,
) -> None:
    """İmza isteğinin transaction'ı (giriş kontrolü) eşik düşmeden başlarsa eski eşiği okumamalı.

    Eski değeri okusaydı: yöneticinin taraması bu imzayı henüz görmez, imza da eşiğe ulaştığını
    fark etmez; topluluk bir sonraki imzaya kadar açılmazdı. Gerçekten yazar ve temizler.
    """
    from app.modules.petitions import service
    from app.modules.petitions.models import Petition, PetitionSettings, PetitionType

    code, tag = "YRS 910E", f"yaris-{uuid.uuid4().hex[:8]}"

    def cleanup() -> None:
        with Session(db_engine) as s:
            s.execute(delete(Petition).where(Petition.course_code == code))
            s.execute(delete(Community).where(Community.code == code))
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.execute(delete(PetitionSettings))
            s.commit()

    cleanup()
    try:
        with Session(db_engine, expire_on_commit=False) as setup:
            people = [
                User(email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x")
                for i in range(2)
            ]
            setup.add_all(people)
            setup.flush()
            petition = Petition(
                type=PetitionType.UNOFFERED_COURSE,
                creator_id=people[0].id,
                course_code=code,
                course_name="Yarış Dersi",
                title="Yarış",
                body="Eşzamanlılık testi",
                created_at=datetime.now(UTC),
            )
            setup.add(petition)
            setup.commit()
            service.set_signature_threshold(setup, 5)
            service.sign(setup, people[0].id, petition.id)

        with Session(db_engine) as signer, Session(db_engine) as admin:
            signer.scalar(select(User.id).where(User.id == people[1].id))  # görüntü burada alınır
            assert service.get_signature_threshold(signer) == 5
            service.set_signature_threshold(admin, 2)
            assert service.open_communities_reaching_threshold(admin) == 0

            assert service.sign(signer, people[1].id, petition.id).community_id is not None
    finally:
        cleanup()
