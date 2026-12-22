"""#34 (FR-46): yöneticinin belirlediği eşik `petitions_settings` tablosunda saklanır.

Tabloda değer varsa o, yoksa `PETITION_SIGNATURE_THRESHOLD` (#153) geçerlidir. Uç testleri
`tests/modules/admin/`'dedir. Yarış testi gerçek MySQL'de, ayrı bağlantılarla çalışır (ADR-0014 §4).
"""

import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from petitions_testdata import create, sign, unoffered
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.modules.communities.models import Community
from app.modules.notifications.models import Notification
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


_RACE_CODE = "YRS 910E"


@pytest.fixture
def race_petition(db_engine: Engine) -> Iterator[tuple[int, list[int]]]:
    """Açılmayan ders dilekçesi ve iki öğrenci. Gerçekten yazar; başta ve sonda temizler."""
    from app.modules.petitions.models import Petition, PetitionSettings, PetitionType

    tag = f"yaris-{uuid.uuid4().hex[:8]}"

    def cleanup() -> None:
        with Session(db_engine) as s:
            s.execute(delete(Petition).where(Petition.course_code == _RACE_CODE))
            s.execute(delete(Community).where(Community.code == _RACE_CODE))
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.execute(delete(PetitionSettings))
            s.commit()

    cleanup()
    try:
        with Session(db_engine) as setup:
            people = [
                User(email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x")
                for i in range(2)
            ]
            setup.add_all(people)
            setup.flush()
            petition = Petition(
                type=PetitionType.UNOFFERED_COURSE,
                creator_id=people[0].id,
                course_code=_RACE_CODE,
                course_name="Yarış Dersi",
                title="Yarış",
                body="Eşzamanlılık testi",
                created_at=datetime.now(UTC),
            )
            setup.add(petition)
            setup.commit()
            ids = petition.id, [p.id for p in people]
        yield ids
    finally:
        cleanup()


@pytest.mark.parametrize("old_threshold", [5, None], ids=["row-exists", "first-threshold"])
def test_the_admin_waits_for_a_signature_that_has_read_the_threshold(
    db_engine: Engine,
    race_petition: tuple[int, list[int]],
    monkeypatch: pytest.MonkeyPatch,
    old_threshold: int | None,
) -> None:
    """ADR-0014 §4.2(a): imza eski eşiği okudu ve commit etmedi; yöneticinin kaydı beklemeli.

    Beklemeseydi yöneticinin taraması bu imzayı görmez, imza da eşiğe ulaştığını fark etmezdi;
    topluluk bir sonraki imzaya kadar açılmazdı. Ayar satırı yokken (ilk eşik) bekleten,
    `FOR SHARE`'in aldığı gap lock'tur; bu yalnızca REPEATABLE READ'de geçerlidir.
    """
    from app.modules.petitions import service
    from app.modules.petitions.models import Petition, PetitionSettings

    petition_id, users = race_petition
    with Session(db_engine) as setup:
        if old_threshold is not None:
            service.set_signature_threshold(setup, old_threshold)
        service.sign(setup, users[0], petition_id)
        assert setup.scalar(select(func.count()).select_from(PetitionSettings)) == (
            0 if old_threshold is None else 1
        )

    outcomes: dict[str, object] = {}
    threshold_read, release = threading.Event(), threading.Event()
    admin_started, admin_saved = threading.Event(), threading.Event()
    real_describe = service.describe_signature_threshold

    def describe_then_pause(db: Session, **kwargs: bool) -> service.SignatureThreshold:
        result = real_describe(db, **kwargs)
        # Yalnızca kilitli okuma: imza, commit'ten sonra yanıt için eşiği bir kez daha okur (#341).
        if threading.current_thread() is signer and kwargs.get("lock"):
            outcomes["read"] = result.value
            threshold_read.set()
            release.wait(30)
        return result

    def run_signer() -> None:
        with Session(db_engine) as own:
            try:
                outcomes["sign"] = service.sign(own, users[1], petition_id).community_id
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes["sign"] = exc

    def run_admin() -> None:
        with Session(db_engine) as own:
            try:
                admin_started.set()
                service.set_signature_threshold(own, 2)
                admin_saved.set()
                outcomes["admin"] = service.open_communities_reaching_threshold(own)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes["admin"] = exc

    signer = threading.Thread(target=run_signer)
    admin = threading.Thread(target=run_admin)
    monkeypatch.setattr(service, "describe_signature_threshold", describe_then_pause)
    try:
        signer.start()
        assert threshold_read.wait(30), outcomes
        admin.start()
        assert admin_started.wait(30), outcomes
        time.sleep(1.0)  # yönetici kilitte beklesin
        assert signer.is_alive(), outcomes
        assert admin.is_alive() and not admin_saved.is_set(), outcomes
    finally:
        release.set()
        for thread in (signer, admin):
            if thread.ident is not None:
                thread.join(30)
    assert not signer.is_alive() and not admin.is_alive(), outcomes

    # İmza eski eşiği gördü ve topluluk açmadı; bekleyen yönetici imzayı görüp açtı.
    assert outcomes == {"read": old_threshold, "sign": None, "admin": 1}
    with Session(db_engine) as s:
        communities = s.scalars(select(Community.id).where(Community.code == _RACE_CODE)).all()
        assert len(communities) == 1
        assert s.get(Petition, petition_id).community_id == communities[0]
        notified = s.scalars(
            select(Notification.user_id).where(
                Notification.event_type == "petition_community_created",
                Notification.target_id == communities[0],
            )
        ).all()
        assert sorted(notified) == sorted(users)
