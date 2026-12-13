"""#134: aynı davete eşzamanlı iki yanıttan yalnızca biri uygulanır.

Gerçek MySQL, ayrı bağlantı ve thread'lerle (#107'deki kalıp). İlk bağlantı ilk yanıtın yaptığını
yapar ve commit etmez: ret daveti siler; kabul üye ekler ve daveti siler. Bu sırada ikinci yanıt
aynı daveti eski görüntüden okur ve kilitte bekler; ilki commit edince silecek davet kalmaz.
Beklenen: ikinci yanıt 404 `INVITATION_NOT_FOUND` alır ve üyelik ilk yanıtın sonucuyla aynı kalır
(ör. reddedilen özel gruba eşzamanlı kabulle girilemez).

Testler DB'ye gerçekten yazar ve sonunda grubu, topluluğu ve kullanıcıları siler.
"""

import threading
import time
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, func, select, text
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.auth.public import CurrentUser
from app.modules.communities.public import ensure_community_for_course
from app.modules.study_groups import service
from app.modules.study_groups.models import GroupInvitation, GroupMember, StudyGroup
from app.modules.study_groups.schemas import GroupCreate
from app.modules.users.public import Role, User, create_user, mark_email_verified


@pytest.mark.parametrize("second_accepts", [True, False], ids=["then-accept", "then-decline"])
@pytest.mark.parametrize("first_accepts", [True, False], ids=["accept", "decline"])
def test_concurrent_answers_to_one_invitation_apply_once(
    db_engine: Engine, first_accepts: bool, second_accepts: bool
) -> None:
    tag = uuid.uuid4().hex[:8]
    with Session(db_engine) as setup:
        users = {}
        for name in ("sahip", "davetli"):
            user = create_user(
                setup, email=f"davet-{tag}-{name}@itu.edu.tr", full_name=name, password_hash="x"
            )
            mark_email_verified(setup, user, at=datetime.now(UTC))
            users[name] = user
        setup.flush()
        ids = {name: user.id for name, user in users.items()}
        community = ensure_community_for_course(
            setup, code=f"DV{tag[:6]}", name="Davet", member_ids=list(ids.values())
        )
        setup.commit()
        community_id = community.id

    def current(name: str) -> CurrentUser:
        return CurrentUser(
            id=ids[name],
            email=f"davet-{tag}-{name}@itu.edu.tr",
            full_name=name,
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )

    outcome: dict[str, object] = {}
    thread = threading.Thread()  # başlamadıysa temizlikte beklenmez

    def second_answer() -> None:
        with Session(db_engine) as own:
            try:
                service.answer_invitation(own, current("davetli"), group_id, accept=second_accepts)
                outcome["second"] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["second"] = exc

    try:
        with Session(db_engine) as setup:
            group_id = service.create_group(
                setup,
                current("sahip"),
                GroupCreate(community_id=community_id, name="Davet", visibility="private"),
            ).id
            service.invite(setup, current("sahip"), group_id, ids["davetli"])
        invited = (GroupInvitation.group_id == group_id, GroupInvitation.user_id == ids["davetli"])
        with Session(db_engine) as first:
            if first_accepts:
                first.add(
                    GroupMember(
                        group_id=group_id, user_id=ids["davetli"], joined_at=datetime.now(UTC)
                    )
                )
            first.execute(delete(GroupInvitation).where(*invited))  # commit yok: kilit burada
            first.flush()
            thread = threading.Thread(target=second_answer)
            thread.start()
            time.sleep(1.0)  # ikinci yanıt kilidi beklesin
            # Hâlâ bekliyor olmalı; yoksa ikinci yanıt commit'ten önce bitmiş, yarış sınanmamıştır.
            assert thread.is_alive(), outcome
            first.commit()
        thread.join(30)
        # Takılan thread KeyError yerine burada, toplanan sonuçla görünsün (ADR-0014 §4.2).
        assert not thread.is_alive(), outcome

        assert isinstance(outcome["second"], NotFoundError), outcome
        assert outcome["second"].code == "INVITATION_NOT_FOUND"
        with Session(db_engine) as check:
            members = check.scalar(
                select(func.count())
                .select_from(GroupMember)
                .where(GroupMember.group_id == group_id, GroupMember.user_id == ids["davetli"])
            )
            assert members == (1 if first_accepts else 0)
    finally:
        if thread.ident is not None:
            thread.join(30)  # temizlik, ikinci yanıt DB'yi kullanırken çalışmasın
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(StudyGroup).where(StudyGroup.community_id == community_id))
            cleanup.execute(
                text("DELETE FROM notifications_notifications WHERE user_id IN :ids").bindparams(
                    ids=tuple(ids.values())
                )
            )
            cleanup.execute(
                text("DELETE FROM communities_communities WHERE id = :id"), {"id": community_id}
            )
            cleanup.execute(delete(User).where(User.id.in_(list(ids.values()))))
            cleanup.commit()
