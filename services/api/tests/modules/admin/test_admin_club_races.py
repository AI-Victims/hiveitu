"""T-12.3 (#218): temsilci rolü kulüp üyeliğiyle aynı anda değişen isteklerde de tutarlı kalır.

ADR-0014 §4 kalıbı: ilk bağlantı hedef kullanıcının satırını kilitleyip bir değişikliği commit
etmeden tutar; asıl istek kendi bağlantısında önce kendi görüntüsünü okur (istek başı gibi),
sonra kilitte bekler. Kilit bırakılınca istek en güncel durumu görmeli. Görmezse:

- İki kulüpten aynı anda çıkarma: ikisi de öbür kulübü "hâlâ var" görür, rol hiç kalkmaz.
- Son kulüpten çıkarma + yeni kulübe atama: atama rolü "zaten var" görür, kişi rolsüz kalır.
- Aynı kulüpten çıkarma + yeniden atama: atama silinen satırı "zaten var" görüp eklemez, kişi
  kulüpsüz ama rollü kalır (#317 incelemesi).
- Roller ucu + atama/geri alma: roller ucu eski rol listesinden fark hesaplar, var olan rolü
  ekleyip 500 alır (#317 incelemesi; ADR-0014 §3: yarışı kaybeden asla 500 almaz).

Gerçek MySQL; testler kendi satırlarını sonda siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.modules.events.models import Club, ClubRepresentative
from app.modules.users.models import UserRole
from app.modules.users.public import (
    Role,
    User,
    create_user,
    get_user,
    mark_email_verified,
    set_user_roles,
)


@dataclass
class World:
    admin_id: int
    person_id: int
    first_club: int
    second_club: int


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    tag = f"yaris-kulup-{uuid.uuid4().hex[:8]}"
    try:
        with Session(db_engine, expire_on_commit=False) as s:
            users = []
            for i, roles in enumerate(({Role.STUDENT, Role.ADMIN}, {Role.STUDENT})):
                user = create_user(
                    s, email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x"
                )
                mark_email_verified(s, user, at=datetime.now(UTC).replace(tzinfo=None))
                set_user_roles(s, user.id, roles)
                users.append(user.id)
            clubs = [Club(name=f"{tag} {i}", created_at=datetime.now(UTC)) for i in range(2)]
            s.add_all(clubs)
            s.commit()
            yield World(users[0], users[1], clubs[0].id, clubs[1].id)
    finally:
        with Session(db_engine) as s:
            s.execute(delete(ClubRepresentative).where(ClubRepresentative.user_id.in_(users)))
            s.execute(delete(Club).where(Club.name.like(f"{tag} %")))
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.commit()


def _seed(db_engine: Engine, w: World, *club_ids: int) -> None:
    with Session(db_engine) as s:
        s.add_all(ClubRepresentative(club_id=c, user_id=w.person_id) for c in club_ids)
        s.add(UserRole(user_id=w.person_id, role=Role.CLUB_REPRESENTATIVE.value))
        s.commit()


def _assign(s: Session, w: World, club_id: int) -> None:
    from app.modules.admin import service

    service.add_club_representative(s, w.admin_id, club_id, w.person_id)


def _unassign(s: Session, w: World, club_id: int) -> None:
    from app.modules.admin import service

    service.remove_club_representative(s, w.admin_id, club_id, w.person_id)


def _drop_membership(w: World, club_id: int, *, last: bool) -> Callable[[Session], None]:
    """Öbür yöneticinin henüz commit etmediği geri alma: temsilcilik satırı, son kulüpse rol."""

    def step(first: Session) -> None:
        first.execute(
            delete(ClubRepresentative).where(
                ClubRepresentative.club_id == club_id, ClubRepresentative.user_id == w.person_id
            )
        )
        if last:
            first.execute(
                delete(UserRole).where(
                    UserRole.user_id == w.person_id,
                    UserRole.role == Role.CLUB_REPRESENTATIVE.value,
                )
            )

    return step


def _add_membership(w: World, club_id: int) -> Callable[[Session], None]:
    """Öbür yöneticinin henüz commit etmediği atama: temsilcilik satırı ve rol."""

    def step(first: Session) -> None:
        first.add(ClubRepresentative(club_id=club_id, user_id=w.person_id))
        first.add(UserRole(user_id=w.person_id, role=Role.CLUB_REPRESENTATIVE.value))
        first.flush()

    return step


def _set_roles(w: World, *roles: Role) -> Callable[[Session], None]:
    def request(s: Session) -> None:
        from app.modules.admin import service

        service.set_user_roles(s, w.admin_id, w.person_id, list(roles))

    return request


def _race(
    db_engine: Engine,
    w: World,
    first_step: Callable[[Session], None],
    request: Callable[[Session], None],
) -> dict[str, object]:
    """İlk bağlantı kişinin satırını kilitler ve `first_step`'i commit etmeden tutar; `request`
    kendi bağlantısında eski görüntüyü okuyup kilitte bekler."""
    outcome: dict[str, object] = {}
    ready = threading.Event()

    def run() -> None:
        with Session(db_engine, autoflush=False, expire_on_commit=False) as own:
            try:
                assert get_user(own, w.person_id) is not None  # istek başı görüntüsü
                own.scalars(select(ClubRepresentative)).all()
                ready.set()
                request(own)
                outcome["result"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["result"] = exc

    with Session(db_engine) as first:
        first.scalars(
            select(User.id)
            .where(User.id.in_({w.admin_id, w.person_id}))
            .order_by(User.id)
            .with_for_update()
        ).all()
        first_step(first)
        thread = threading.Thread(target=run)
        thread.start()
        assert ready.wait(30), outcome
        time.sleep(1.0)
        assert thread.is_alive(), outcome  # kilitte bekliyor
        first.commit()
    thread.join(30)
    assert not thread.is_alive(), outcome
    assert outcome["result"] == "ok", outcome
    return outcome


def _roles(db_engine: Engine, user_id: int) -> set[Role]:
    with Session(db_engine) as s:
        return get_user(s, user_id).role_set


def test_removed_from_both_clubs_at_once_loses_the_role(db_engine: Engine, world: World) -> None:
    _seed(db_engine, world, world.first_club, world.second_club)

    _race(
        db_engine,
        world,
        _drop_membership(world, world.first_club, last=False),
        lambda own: _unassign(own, world, world.second_club),
    )

    assert Role.CLUB_REPRESENTATIVE not in _roles(db_engine, world.person_id)


def test_assigned_while_removed_from_the_last_club_keeps_the_role(
    db_engine: Engine, world: World
) -> None:
    _seed(db_engine, world, world.first_club)

    _race(
        db_engine,
        world,
        _drop_membership(world, world.first_club, last=True),
        lambda own: _assign(own, world, world.second_club),
    )

    with Session(db_engine) as s:
        clubs = set(
            s.scalars(
                select(ClubRepresentative.club_id).where(
                    ClubRepresentative.user_id == world.person_id
                )
            )
        )
    assert clubs == {world.second_club}
    assert Role.CLUB_REPRESENTATIVE in _roles(db_engine, world.person_id)


def _clubs(db_engine: Engine, user_id: int) -> set[int]:
    with Session(db_engine) as s:
        return set(
            s.scalars(
                select(ClubRepresentative.club_id).where(ClubRepresentative.user_id == user_id)
            )
        )


def test_reassigned_to_the_same_club_while_removed_keeps_both(
    db_engine: Engine, world: World
) -> None:
    _seed(db_engine, world, world.first_club)

    _race(
        db_engine,
        world,
        _drop_membership(world, world.first_club, last=True),
        lambda own: _assign(own, world, world.first_club),
    )

    assert _clubs(db_engine, world.person_id) == {world.first_club}
    assert Role.CLUB_REPRESENTATIVE in _roles(db_engine, world.person_id)


def test_roles_set_while_assigned_keeps_the_new_role(db_engine: Engine, world: World) -> None:
    """İstek başında rolü yoktu; atama commit edilince istenen küme onu içeriyor: 500 değil."""
    _race(
        db_engine,
        world,
        _add_membership(world, world.first_club),
        _set_roles(world, Role.STUDENT, Role.CLUB_REPRESENTATIVE, Role.COMMUNITY_MODERATOR),
    )

    assert _roles(db_engine, world.person_id) == {
        Role.STUDENT,
        Role.CLUB_REPRESENTATIVE,
        Role.COMMUNITY_MODERATOR,
    }


# Eski görüntüden silinmeye çalışılan rol satırı SQLAlchemy'de yalnızca uyarı verir; sonuç doğru
# görünse de karar eski veriyle verilmiştir. Uyarı hata sayılır.
@pytest.mark.filterwarnings("error::sqlalchemy.exc.SAWarning")
def test_roles_set_while_removed_drops_the_role(db_engine: Engine, world: World) -> None:
    """İstek başında rolü vardı; geri alma commit edilince istenen küme onu içermiyor."""
    _seed(db_engine, world, world.first_club)

    _race(
        db_engine,
        world,
        _drop_membership(world, world.first_club, last=True),
        _set_roles(world, Role.STUDENT, Role.COMMUNITY_MODERATOR),
    )

    assert _roles(db_engine, world.person_id) == {Role.STUDENT, Role.COMMUNITY_MODERATOR}


def test_roles_already_matching_after_assignment_are_returned_fresh(
    db_engine: Engine, world: World
) -> None:
    """Atama commit edilince istenen küme zaten mevcut: yazılacak bir şey yok, ama yanıt istek
    başındaki rol listesini değil güncelini göstermeli (#317 yeniden incelemesi)."""
    returned: dict[str, object] = {}

    def request(s: Session) -> None:
        from app.modules.admin import service

        returned["out"] = service.set_user_roles(
            s, world.admin_id, world.person_id, [Role.STUDENT, Role.CLUB_REPRESENTATIVE]
        )

    _race(db_engine, world, _add_membership(world, world.first_club), request)

    assert returned["out"].roles == ["club_representative", "student"]
