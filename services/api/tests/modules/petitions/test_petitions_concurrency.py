"""T-04.1 (#17): eşzamanlı imza, geri çekme ve oluşturma; gerçek MySQL, ayrı bağlantılar.

Kalıp #138 ve #152'deki yarış testleri. İlk bağlantı dilekçe satırını `FOR UPDATE` ile kilitler
ve commit etmez; diğerleri servisi kendi bağlantılarında çağırır. Her thread çağırmadan hemen
önce işaret verir; ana thread hepsini bekler, 1 sn uyur ve hepsinin hâlâ beklediğini doğrular.
Yoksa ilk bağlantı commit etmeden bitmişlerdir ve yarış sınanmamıştır. Join'den sonra takılan
thread kalmamalı.

Bu testler DB'ye gerçekten yazar; başta ve sonda kendi kodlarındaki dilekçeleri, toplulukları ve
kullanıcıları siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.communities.models import Community, CommunityMember
from app.modules.notifications.models import Notification
from app.modules.users.public import User

_NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)


def _cleanup(engine: Engine, code: str, tag: str) -> None:
    from app.modules.petitions.models import Petition

    with Session(engine) as s:
        s.execute(delete(Petition).where(Petition.course_code == code))
        s.execute(delete(Community).where(Community.code == code))
        s.execute(delete(User).where(User.email.like(f"yaris-{tag}-%")))
        s.commit()


@contextmanager
def _race_fixture(
    engine: Engine, code: str, users: int, *, petition: bool = True
) -> Iterator[tuple[int | None, list[int]]]:
    """`users` öğrenci ve (istenirse) `code` kodlu açılmayan ders dilekçesi; çıkışta silinir."""
    from app.modules.petitions.models import Petition, PetitionType

    tag = uuid.uuid4().hex[:8]
    _cleanup(engine, code, tag)
    try:
        with Session(engine) as setup:
            people = [
                User(email=f"yaris-{tag}-{i}@itu.edu.tr", full_name=f"Yarış {i}", password_hash="x")
                for i in range(users)
            ]
            setup.add_all(people)
            setup.flush()
            if not petition:
                setup.commit()
                yield None, [p.id for p in people]
                return
            row = Petition(
                type=PetitionType.UNOFFERED_COURSE,
                creator_id=people[0].id,
                course_code=code,
                course_name="Yarış Dersi",
                title="Yarış",
                body="Eşzamanlılık testi",
                created_at=_NOW,
            )
            setup.add(row)
            setup.commit()
            yield row.id, [p.id for p in people]
    finally:
        with Session(engine) as s:
            s.execute(delete(User).where(User.email.like(f"yaris-{tag}-%")))
            s.commit()
        _cleanup(engine, code, tag)


def _lock(petition_id: int) -> Callable[[Session], None]:
    """İlk bağlantı dilekçe satırını kilitler."""

    def hold(first: Session) -> None:
        from app.modules.petitions.models import Petition

        first.scalars(select(Petition).where(Petition.id == petition_id).with_for_update()).one()

    return hold


def _race(
    engine: Engine,
    calls: list[Callable[[Session], object]],
    first_holds: Callable[[Session], None],
) -> dict[int, object]:
    """İlk bağlantı `first_holds` ile kilit alır, commit etmez; `calls` kendi bağlantılarında
    bekler. Sonra ilk bağlantı commit eder. Sonuçlar ya da hatalar döner."""
    outcomes: dict[int, object] = {}
    started = [threading.Event() for _ in calls]

    def run(i: int) -> None:
        with Session(engine) as own:
            try:
                started[i].set()
                outcomes[i] = calls[i](own)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    with Session(engine) as first:
        first_holds(first)
        first.flush()
        threads = [threading.Thread(target=run, args=(i,)) for i in range(len(calls))]
        for thread in threads:
            thread.start()
        assert all(event.wait(30) for event in started), outcomes
        time.sleep(1.0)  # hepsi kilitte beklesin (kilit tablosunu okuma yetkisi yok)
        assert all(thread.is_alive() for thread in threads), outcomes
        first.commit()
    for thread in threads:
        thread.join(30)
    assert not any(thread.is_alive() for thread in threads), outcomes
    return outcomes


def _counts(engine: Engine, petition_id: int) -> tuple[int, int]:
    """(dilekçedeki sayı, imza satırı sayısı)."""
    from app.modules.petitions.models import Petition, PetitionSignature

    with Session(engine) as s:
        stored = s.scalar(select(Petition.signature_count).where(Petition.id == petition_id))
        rows = s.scalar(
            select(func.count())
            .select_from(PetitionSignature)
            .where(PetitionSignature.petition_id == petition_id)
        )
    return stored, rows


def _sign_in(first: Session, petition_id: int, user_id: int) -> None:
    """İlk bağlantıda, servis gibi: kilit, imza satırı ve sayı."""
    from app.modules.petitions.models import Petition, PetitionSignature

    _lock(petition_id)(first)
    first.add(PetitionSignature(petition_id=petition_id, user_id=user_id, signed_at=_NOW))
    first.get(Petition, petition_id).signature_count += 1


def _is_conflict(outcome: object, code: str) -> bool:
    return isinstance(outcome, ConflictError) and outcome.code == code


def test_concurrent_signers_keep_the_count_equal_to_the_rows(db_engine: Engine) -> None:
    """Sayı Python'da okunup yazılırsa bekleyenler eski değeri yazar (kayıp güncelleme)."""
    from app.modules.petitions import service

    with _race_fixture(db_engine, "YRS 901E", users=5) as (pid, users):
        calls = [lambda s, u=u: service.sign(s, u, pid) for u in users[1:]]

        outcomes = _race(db_engine, calls, lambda first: _sign_in(first, pid, users[0]))

        assert all(o.signature_count >= 2 for o in outcomes.values()), outcomes
        assert _counts(db_engine, pid) == (5, 5)


def test_concurrent_double_signature_counts_once(db_engine: Engine) -> None:
    """FR-14: çift tıklama ya da iki cihaz; bekleyenlerin hepsi 409 alır."""
    from app.modules.petitions import service

    with _race_fixture(db_engine, "YRS 902E", users=1) as (pid, (user,)):
        calls = [lambda s: service.sign(s, user, pid)] * 3

        outcomes = _race(db_engine, calls, lambda first: _sign_in(first, pid, user))

        assert all(_is_conflict(o, "PETITION_ALREADY_SIGNED") for o in outcomes.values()), outcomes
        assert _counts(db_engine, pid) == (1, 1)


def test_concurrent_withdrawals_and_signatures_keep_the_count(db_engine: Engine) -> None:
    """Aynı kişinin iki eşzamanlı geri çekmesi sayıyı bir kez düşürür (`rowcount` koruması)."""
    from app.modules.petitions import service

    with _race_fixture(db_engine, "YRS 903E", users=6) as (pid, users):
        for user in users[:4]:
            with Session(db_engine) as s:
                service.sign(s, user, pid)
        calls = [
            lambda s: service.withdraw(s, users[0], pid),
            lambda s: service.withdraw(s, users[0], pid),
            lambda s: service.withdraw(s, users[1], pid),
            lambda s: service.sign(s, users[4], pid),
            lambda s: service.sign(s, users[5], pid),
        ]

        outcomes = _race(db_engine, calls, _lock(pid))

        assert not any(isinstance(o, Exception) for o in outcomes.values()), outcomes
        assert _counts(db_engine, pid) == (4, 4)


def test_concurrent_signatures_past_the_threshold_open_one_community(
    db_engine: Engine, set_threshold
) -> None:
    """Eşik 2, bir imza var; dört kişi aynı anda imzalar. Tek topluluk, beş üye, tek bildirim
    turu: eşiğe ulaşıldığı andaki iki imzacı birer bildirim alır, sonrakiler almaz."""
    from app.modules.petitions import service
    from app.modules.petitions.models import Petition

    set_threshold(2)
    with _race_fixture(db_engine, "YRS 904E", users=5) as (pid, users):
        with Session(db_engine) as s:
            service.sign(s, users[0], pid)
        calls = [lambda s, u=u: service.sign(s, u, pid) for u in users[1:]]

        outcomes = _race(db_engine, calls, _lock(pid))

        assert not any(isinstance(o, Exception) for o in outcomes.values()), outcomes
        with Session(db_engine) as s:
            communities = s.scalars(select(Community.id).where(Community.code == "YRS 904E")).all()
            assert len(communities) == 1
            assert s.get(Petition, pid).community_id == communities[0]
            members = s.scalars(
                select(CommunityMember.user_id).where(
                    CommunityMember.community_id == communities[0]
                )
            ).all()
            assert sorted(members) == sorted(users)
            notified = s.scalars(
                select(Notification.user_id).where(
                    Notification.event_type == "petition_community_created",
                    Notification.target_id == communities[0],
                )
            ).all()
            assert len(notified) == 2 == len(set(notified))
            assert users[0] in notified


def test_concurrent_proposals_for_the_same_code_create_one_petition(db_engine: Engine) -> None:
    """#17 karar 4. Kilit, ilk bağlantının commit etmediği satırın unique anahtarı: uygulama
    içindeki "önce bak" kontrolü yetmez, `course_code` unique olmalı."""
    from app.modules.petitions import service
    from app.modules.petitions.models import Petition, PetitionType
    from app.modules.petitions.schemas import PetitionCreate

    code = "YRS 905E"
    with _race_fixture(db_engine, code, users=4, petition=False) as (_, users):
        payload = PetitionCreate(
            type="unoffered_course",
            course_code="yrs 905e",
            course_name="Yarış Dersi",
            title="Aynı kod",
            body="Eşzamanlılık testi",
        )
        calls = [lambda s, u=u: service.create_petition(s, u, payload) for u in users[1:]]

        def first_proposes(first: Session) -> None:
            first.add(
                Petition(
                    type=PetitionType.UNOFFERED_COURSE,
                    creator_id=users[0],
                    course_code=code,
                    course_name="Yarış Dersi",
                    title="İlk",
                    body="İlk",
                    created_at=_NOW,
                )
            )

        outcomes = _race(db_engine, calls, first_proposes)

        assert all(_is_conflict(o, "PETITION_DUPLICATE_COURSE") for o in outcomes.values()), (
            outcomes
        )
        with Session(db_engine) as s:
            rows = s.scalar(
                select(func.count()).select_from(Petition).where(Petition.course_code == code)
            )
        assert rows == 1


@pytest.fixture(autouse=True)
def _real_db_only(db_engine: Engine) -> None:
    """Bu dosyadaki testler `db` değil `db_engine` kullanır: veri gerçekten commit edilir."""
