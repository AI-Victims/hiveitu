"""Aynı e-postayla eşzamanlı iki kayıt (çift tıklama; #178, ADR-0014 §2.3 ve §4).

Gerçek MySQL, ayrı bağlantı ve thread'lerle. Kayıt, e-postanın unique anahtarına dayanır: ikinci
istek ilkinin eklediği satırın kilidinde bekler, ilki commit edince `1062` alır ve yarışı
kaybeden istek gibi `409 EMAIL_ALREADY_REGISTERED` döner (500 değil).

Test DB'ye gerçekten yazar ve sonunda kullanıcıyı siler (token'lar CASCADE ile gider).
"""

import threading
import time
import uuid

import pytest
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.auth import schemas, service
from app.modules.users.public import User


def test_two_registrations_with_the_same_new_email_leave_one_user(
    db_engine: Engine, email_sender, monkeypatch: pytest.MonkeyPatch
) -> None:
    email = f"yaris-{uuid.uuid4().hex[:8]}@itu.edu.tr"
    payload = schemas.RegisterIn(email=email, password="Guclu-Sifre-123", full_name="Yarış Öğrenci")
    sender = email_sender

    # İlk istek kullanıcıyı ekledikten sonra, commit'ten önce durur (token adımında).
    inserted = threading.Event()
    release = threading.Event()
    started = threading.Event()
    original = service._issue_verification_token

    def gated_token(*args, **kwargs):
        if threading.current_thread().name == "first":
            inserted.set()
            release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(service, "_issue_verification_token", gated_token)
    outcomes: dict[str, object] = {}

    def register(name: str) -> None:
        with Session(db_engine) as own:
            if name == "second":
                started.set()
            try:
                outcomes[name] = service.register(own, sender, payload).user.email
            except AppError as exc:
                own.rollback()
                outcomes[name] = (exc.status_code, exc.code)
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[name] = exc

    first = threading.Thread(target=register, args=("first",), name="first")
    second = threading.Thread(target=register, args=("second",), name="second")
    try:
        first.start()
        assert inserted.wait(10), outcomes
        second.start()
        assert started.wait(10), outcomes
        time.sleep(1.0)
        # İkinci istek, ilkinin eklediği satırın unique anahtar kilidinde beklemeli.
        assert second.is_alive(), outcomes
        release.set()
        first.join(30)
        second.join(30)
        # Takılan thread KeyError yerine burada görünsün.
        assert not first.is_alive() and not second.is_alive(), outcomes

        assert outcomes == {"first": email, "second": (409, "EMAIL_ALREADY_REGISTERED")}
        with Session(db_engine) as check:
            count = check.scalar(select(func.count()).select_from(User).where(User.email == email))
        assert count == 1
        assert len(sender.sent_to(email)) == 1
    finally:
        release.set()  # bir kontrol düşerse ilk istek beklemede kalmasın
        for thread in (first, second):
            if thread.ident is not None:  # başlamamış thread join edilemez; temizlik atlanmasın
                thread.join(30)
        with Session(db_engine) as cleanup:
            cleanup.execute(delete(User).where(User.email == email))
            cleanup.commit()
