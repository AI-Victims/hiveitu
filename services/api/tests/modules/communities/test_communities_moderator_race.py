"""#407: moderatör ataması artık rolü de verir; aynı anda değişen isteklerde tutarlı kalır.

ADR-0014 §4 kalıbı (`test_admin_club_races.py` ile aynı): ilk bağlantı yöneticinin ve hedefin
satırlarını kilitleyip bir değişikliği commit etmeden tutar; atama kendi bağlantısında önce kendi
görüntüsünü okur, sonra kilitte bekler. Kilit bırakılınca en güncel durumu görmeli:

- Yöneticiliği bu arada alınan kişi atama yapamaz: 403, ne atama ne rol yazılır.
- Bu arada silinen atama "zaten var" sayılmaz: yeniden eklenir.
- Bu arada verilen rol yeniden eklenmeye çalışılmaz: 500 yok.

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

from app.core.errors import ForbiddenError
from app.modules.communities import service
from app.modules.communities.models import Community, CommunityModerator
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
    community_id: int


@pytest.fixture
def world(db_engine: Engine) -> Iterator[World]:
    tag = f"yaris-mod-{uuid.uuid4().hex[:8]}"
    try:
        with Session(db_engine, expire_on_commit=False) as s:
            ids = []
            for i, roles in enumerate(({Role.STUDENT, Role.ADMIN}, {Role.STUDENT})):
                user = create_user(
                    s, email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x"
                )
                mark_email_verified(s, user, at=datetime.now(UTC).replace(tzinfo=None))
                set_user_roles(s, user.id, roles)
                ids.append(user.id)
            # Ders satırı olmayan topluluk (FR-17): katalog yüklemeye gerek kalmaz.
            community = Community(course_id=None, code="YRS 101E", name=tag)
            s.add(community)
            s.commit()
        yield World(ids[0], ids[1], community.id)
    finally:
        with Session(db_engine) as s:
            # Atamalar ve roller `ON DELETE CASCADE` ile gider.
            s.execute(delete(Community).where(Community.name == tag))
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.commit()


def _race(db_engine: Engine, w: World, first_step: Callable[[Session], None]) -> object:
    """`first_step` commit edilmeden tutulurken atama kilitte bekler. Atamanın sonucu döner."""
    outcome: dict[str, object] = {}
    ready = threading.Event()

    def run() -> None:
        with Session(db_engine, autoflush=False, expire_on_commit=False) as own:
            try:
                # İstek başı görüntüsü: kimlik doğrulama rolleri, sonra atamalar okunmuş gibi.
                assert Role.ADMIN in get_user(own, w.admin_id).role_set
                own.scalars(select(CommunityModerator)).all()
                ready.set()
                service.assign_moderator(own, w.admin_id, w.community_id, w.person_id)
                outcome["result"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["result"] = exc
                ready.set()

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
        waiting = thread.is_alive()
        first.commit()
    thread.join(30)
    assert not thread.is_alive(), outcome
    assert waiting, outcome  # kilitte bekledi; şans eseri sonra çalışmadı
    return outcome["result"]


def _state(db_engine: Engine, w: World) -> tuple[int, bool]:
    """(atama satırı sayısı, moderatör rolü var mı), yeni bir bağlantıdan."""
    with Session(db_engine) as s:
        rows = s.scalars(
            select(CommunityModerator.id).where(
                CommunityModerator.community_id == w.community_id,
                CommunityModerator.user_id == w.person_id,
            )
        ).all()
        return len(rows), Role.COMMUNITY_MODERATOR in get_user(s, w.person_id).role_set


def test_admin_demoted_while_assigning_is_refused(db_engine: Engine, world: World) -> None:
    def demote(first: Session) -> None:
        first.execute(
            delete(UserRole).where(
                UserRole.user_id == world.admin_id, UserRole.role == Role.ADMIN.value
            )
        )

    result = _race(db_engine, world, demote)

    assert isinstance(result, ForbiddenError), result
    assert _state(db_engine, world) == (0, False)


def test_assignment_removed_meanwhile_is_added_again(db_engine: Engine, world: World) -> None:
    with Session(db_engine) as s:
        s.add(CommunityModerator(community_id=world.community_id, user_id=world.person_id))
        s.add(UserRole(user_id=world.person_id, role=Role.COMMUNITY_MODERATOR.value))
        s.commit()

    def remove(first: Session) -> None:
        first.execute(
            delete(CommunityModerator).where(
                CommunityModerator.community_id == world.community_id,
                CommunityModerator.user_id == world.person_id,
            )
        )

    assert _race(db_engine, world, remove) == "ok"
    assert _state(db_engine, world) == (1, True)


def test_role_granted_meanwhile_is_not_added_twice(db_engine: Engine, world: World) -> None:
    def grant(first: Session) -> None:
        first.add(UserRole(user_id=world.person_id, role=Role.COMMUNITY_MODERATOR.value))
        first.flush()

    assert _race(db_engine, world, grant) == "ok"
    assert _state(db_engine, world) == (1, True)
