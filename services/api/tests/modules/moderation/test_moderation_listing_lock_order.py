"""#23 PR 2: ilan düzenlemesinin kilit sırası (ADR-0014 §3.1).

Üç yol aynı satırları kilitler:
- AI sonucunun kaydı (`checks._save`): kontrol satırı → kuyruk satırı,
- kaldırma (`service.remove_item`): kuyruk satırı → ilan,
- ilan düzenlemesi: metin değişirse kontrol satırı da güncellenir.
Düzenleme önce ilanı, sonra kontrol satırını kilitlerse üçü bir döngü kurar (deadlock). Bu yüzden
düzenleme kontrol satırını ilandan ÖNCE kilitler: kontrol satırını beklerken ilanı tutmaz.

Test: ilk bağlantı kontrol satırını tutar (bir AI sonucu yazılıyor). Düzenleme onu beklerken ikinci
bağlantı ilanı kaldırabilmelidir; eski sırada ilan düzenlemede kilitli kalır ve kaldırma 3 sn'lik
kilit beklemesinde 1205 alır. Sonunda düzenleme kaldırılmış ilanı görür: 409 `ITEM_REMOVED`.

Gerçek MySQL, ayrı bağlantı ve thread'lerle. Test kendi satırlarını siler.
"""

import threading
import time
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, delete, select, text
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth.public import CurrentUser
from app.modules.listings import service as listings_service
from app.modules.listings.models import Listing
from app.modules.listings.public import remove_listing
from app.modules.listings.schemas import ListingCreate, ListingUpdate
from app.modules.moderation.models import ModerationCheck
from app.modules.users.public import Role, User, create_user, mark_email_verified


def test_edit_does_not_hold_the_listing_while_it_waits_for_the_check_row(
    db_engine: Engine,
) -> None:
    tag = uuid.uuid4().hex[:8]
    email = f"kilit-{tag}@itu.edu.tr"
    with Session(db_engine) as setup:
        user = create_user(setup, email=email, full_name="Kilit", password_hash="x")
        mark_email_verified(setup, user, at=datetime.now(UTC))
        setup.commit()
        user_id = user.id
    author = CurrentUser(
        id=user_id, email=email, full_name="Kilit", roles=frozenset({Role.STUDENT}), session_id=1
    )
    outcome: dict[str, object] = {}
    thread = threading.Thread()  # başlamadıysa temizlikte beklenmez
    listing_id = None

    def edit() -> None:
        with Session(db_engine) as own:
            try:
                outcome["edit"] = listings_service.update_listing(
                    own, author, listing_id, ListingUpdate(title="Yeni başlık")
                )
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["edit"] = exc

    try:
        with Session(db_engine) as setup:
            listing_id = listings_service.create_listing(
                setup,
                author,
                ListingCreate(
                    category="sport",
                    title="Kilit",
                    place="Halı saha",
                    starts_at=datetime.now(UTC) + timedelta(days=1),
                    capacity=2,
                ),
            ).id
        check_row = select(ModerationCheck.id).where(
            ModerationCheck.item_type == "listing", ModerationCheck.item_id == listing_id
        )
        with Session(db_engine) as saving, Session(db_engine) as removing:
            saving.execute(check_row.with_for_update()).one()  # bir AI sonucu yazılıyor
            thread = threading.Thread(target=edit)
            thread.start()
            time.sleep(1.0)  # düzenleme kontrol satırını beklesin
            assert thread.is_alive(), outcome

            removing.execute(text("SET SESSION innodb_lock_wait_timeout = 3"))
            remove_listing(removing, listing_id)  # eski sırada burada 1205
            removing.commit()
            saving.commit()
        thread.join(30)
        assert not thread.is_alive(), outcome

        result = outcome["edit"]
        assert isinstance(result, AppError), result
        assert result.code == "ITEM_REMOVED"
        with Session(db_engine) as check:
            assert check.get(Listing, listing_id).title == "Kilit"
    finally:
        if thread.ident is not None:
            thread.join(30)
        with Session(db_engine) as cleanup:
            if listing_id is not None:
                cleanup.execute(
                    delete(ModerationCheck).where(
                        ModerationCheck.item_type == "listing",
                        ModerationCheck.item_id == listing_id,
                    )
                )
            cleanup.execute(delete(Listing).where(Listing.author_id == user_id))
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()
