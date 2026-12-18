"""T-12.3 (#218, #317 incelemesi): nokta düzenleme ile kaldırma aynı anda.

Kaldırma noktayı `FOR UPDATE` ile kilitleyip `removed_at` yazar. Düzenleme kilitsiz okursa
isteğin başındaki görüntüde nokta hâlâ etkin görünür; kilit açılınca kaldırılmış satırı
günceller ve 200 döner. Düzenleme de kilitli okumalı ve 404 `LOCATION_NOT_FOUND` almalı.

ADR-0014 §4 kalıbı; gerçek MySQL, ayrı bağlantı ve thread. Test kendi satırını siler.
"""

import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, select, update
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.admin.schemas import LocationUpdate
from app.modules.locations.models import CampusLocation


@pytest.fixture
def location_id(db_engine: Engine) -> Iterator[int]:
    code = f"yaris-nokta-{uuid.uuid4().hex[:8]}"
    try:
        with Session(db_engine) as s:
            row = CampusLocation(
                code=code,
                name="Yarış Noktası",
                category="social",
                latitude=41.1,
                longitude=29.02,
                checkin_radius_m=50,
            )
            s.add(row)
            s.commit()
            yield row.id
    finally:
        with Session(db_engine) as s:
            s.execute(delete(CampusLocation).where(CampusLocation.code == code))
            s.commit()


def test_edit_while_removed_is_refused(db_engine: Engine, location_id: int) -> None:
    from app.modules.admin import service

    outcome: dict[str, object] = {}
    ready = threading.Event()

    def edit() -> None:
        with Session(db_engine, autoflush=False, expire_on_commit=False) as own:
            try:
                assert own.get(CampusLocation, location_id).removed_at is None  # istek başı
                ready.set()
                outcome["result"] = service.update_location(
                    own, location_id, LocationUpdate(name="Geç Kalan Ad")
                )
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcome["result"] = exc

    with Session(db_engine) as first:
        # Öbür yönetici noktayı kaldırıyor, henüz commit etmedi.
        first.scalars(
            select(CampusLocation.id).where(CampusLocation.id == location_id).with_for_update()
        ).all()
        first.execute(
            update(CampusLocation)
            .where(CampusLocation.id == location_id)
            .values(removed_at=datetime.now(UTC).replace(tzinfo=None))
        )
        thread = threading.Thread(target=edit)
        thread.start()
        assert ready.wait(30), outcome
        time.sleep(1.0)
        assert thread.is_alive(), outcome  # kilitte bekliyor
        first.commit()
    thread.join(30)
    assert not thread.is_alive(), outcome

    assert isinstance(outcome["result"], NotFoundError), outcome
    with Session(db_engine) as s:
        assert s.get(CampusLocation, location_id).name == "Yarış Noktası"
