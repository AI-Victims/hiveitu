"""T-12.1 (#34): iki yönetici aynı anda birbirini çıkarırsa sistem adminsiz kalmaz (ADR-0007).

Kalıp petitions yarış testleri: ilk bağlantı iki kullanıcı satırını kilitler, iki istek kendi
bağlantısında bekler. Her istek önce kendi rollerini okur (`get_current_user` gibi), yani
transaction'ın görüntüsü eskidir. Gerçekten yazar; kendi kullanıcılarını sonda siler.
"""

import threading
import time
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError
from app.modules.users.public import (
    Role,
    User,
    UserStatus,
    create_user,
    get_user,
    mark_email_verified,
    set_user_roles,
)


@pytest.fixture
def two_admins(db_engine: Engine) -> Iterator[tuple[int, int]]:
    tag = f"yaris-admin-{uuid.uuid4().hex[:8]}"
    try:
        with Session(db_engine, expire_on_commit=False) as s:
            ids = []
            for i in range(2):
                user = create_user(
                    s, email=f"{tag}-{i}@itu.edu.tr", full_name="Yarış", password_hash="x"
                )
                mark_email_verified(s, user, at=datetime.now(UTC).replace(tzinfo=None))
                set_user_roles(s, user.id, {Role.STUDENT, Role.ADMIN})
                ids.append(user.id)
        yield ids[0], ids[1]
    finally:
        with Session(db_engine) as s:
            s.execute(delete(User).where(User.email.like(f"{tag}-%")))
            s.commit()


def _demote(s: Session, actor: int, target: int) -> object:
    from app.modules.admin import service

    return service.set_user_roles(s, actor, target, [Role.STUDENT])


def _suspend(s: Session, actor: int, target: int) -> object:
    from app.modules.admin import service

    return service.set_user_status(s, actor, target, UserStatus.SUSPENDED)


@pytest.mark.parametrize("remove", [_demote, _suspend])
def test_two_admins_removing_each_other_leave_one(
    db_engine: Engine, two_admins: tuple[int, int], remove: Callable[[Session, int, int], object]
) -> None:
    pairs = [two_admins, two_admins[::-1]]
    outcomes: dict[int, object] = {}
    ready = [threading.Event() for _ in pairs]

    def run(i: int) -> None:
        actor, target = pairs[i]
        with Session(db_engine, autoflush=False, expire_on_commit=False) as own:
            try:
                assert Role.ADMIN in get_user(own, actor).role_set
                ready[i].set()
                outcomes[i] = remove(own, actor, target)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    with Session(db_engine) as first:
        first.scalars(select(User.id).where(User.id.in_(two_admins)).with_for_update()).all()
        threads = [threading.Thread(target=run, args=(i,)) for i in range(2)]
        for thread in threads:
            thread.start()
        assert all(event.wait(30) for event in ready), outcomes
        time.sleep(1.0)  # ikisi de kilitte beklesin
        assert all(thread.is_alive() for thread in threads), outcomes
        first.commit()
    for thread in threads:
        thread.join(30)
    assert not any(thread.is_alive() for thread in threads), outcomes

    errors = [o for o in outcomes.values() if isinstance(o, Exception)]
    assert [type(e) for e in errors] == [ForbiddenError], outcomes
    with Session(db_engine) as s:
        users = [get_user(s, user_id) for user_id in two_admins]
        assert sum(Role.ADMIN in u.role_set and not u.is_suspended for u in users) == 1
