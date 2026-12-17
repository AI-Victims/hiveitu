"""#31: ilk ayar kaydında yarış.

Kullanıcının `profile_settings` satırı yokken iki istek aynı anda gelirse (ör. çift tıklama)
ikisi de satır eklemeye çalışır. Gerçek MySQL, ayrı bağlantı ve thread'lerle (kalıp:
`listings/test_listings_race.py`): ilk bağlantı satırı ekler ve commit etmez; ikinci istek servis
üzerinden ayarı yazar ve beklemelidir. İlki commit edince ikincisi hata almadan kendi değerini
yazmalıdır (sıralı iki isteğin sonucu).

İnceleyen için mutasyon: servisteki tek sorguluk yazmayı "oku, yoksa ekle" ile değiştir; ikinci
istek çakışan anahtar hatası alır.

Test DB'ye gerçekten yazar ve sonunda ayar satırını ve kullanıcıyı siler.
"""

import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from app.modules.auth.public import CurrentUser
from app.modules.profile import service
from app.modules.profile.models import ProfileSettings
from app.modules.profile.schemas import ProfileSettingsIn, ProfileSettingsOut
from app.modules.users.public import Role, User, create_user, mark_email_verified

pytestmark = pytest.mark.db


@pytest.fixture
def user(db_engine: Engine) -> Iterator[CurrentUser]:
    email = f"profil-yaris-{uuid.uuid4().hex[:8]}@itu.edu.tr"
    with Session(db_engine) as setup:
        created = create_user(setup, email=email, full_name="Yarış", password_hash="x")
        mark_email_verified(setup, created, at=datetime.now(UTC))
        setup.commit()
        user_id = created.id
    try:
        yield CurrentUser(
            id=user_id,
            email=email,
            full_name="Yarış",
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )
    finally:
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(ProfileSettings).where(ProfileSettings.user_id == user_id))
            cleanup.execute(delete(User).where(User.id == user_id))
            cleanup.commit()


def test_two_first_saves_at_once_do_not_fail(db_engine: Engine, user: CurrentUser) -> None:
    outcome: dict[str, object] = {}

    def second() -> None:
        with Session(db_engine) as own:
            try:
                outcome["second"] = service.update_settings(
                    own, user, ProfileSettingsIn(hide_location_badges=True)
                )
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["second"] = exc

    thread = threading.Thread(target=second)
    try:
        with Session(db_engine) as first:
            first.add(
                ProfileSettings(
                    user_id=user.id, hide_location_badges=False, updated_at=datetime.now(UTC)
                )
            )
            first.flush()
            thread.start()
            time.sleep(1.0)  # ikinci istek satır kilidini beklesin
            # Hâlâ bekliyor olmalı; yoksa ikinci istek kilidi almadan bitmiş, yarış sınanmamıştır.
            assert thread.is_alive(), outcome
            first.commit()
        thread.join(30)
        assert not thread.is_alive(), outcome
    finally:
        if thread.ident is not None:
            # Test burada düşse de `user` fixture'ının temizliği, ikinci istek DB'yi
            # kullanırken çalışmasın.
            thread.join(30)

    assert outcome["second"] == ProfileSettingsOut(hide_location_badges=True)
    with Session(db_engine) as check:
        stored = check.scalar(
            select(ProfileSettings.hide_location_badges).where(ProfileSettings.user_id == user.id)
        )
    assert stored is True
