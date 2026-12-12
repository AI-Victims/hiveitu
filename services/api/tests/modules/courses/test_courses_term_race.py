"""Güncel dönem değişikliği: eşzamanlı iki yönetici isteği (#178, ADR-0014 §4).

Gerçek MySQL, ayrı bağlantı ve thread'lerle. Her isteğin bağlantısı, ilk `FOR UPDATE`
sorgusundan hemen sonra durdurulabilir (`after_cursor_execute`). Böylece testler, kilidin nasıl
alındığına değil sonuca bakar: deadlock olmamalı, ikinci istek ilkini beklemeli, sonunda tek
bir güncel dönem kalmalı.

Testler DB'ye gerçekten yazar ve sonunda kendi dönemlerini siler.
"""

import contextlib
import threading
import time
import uuid
from collections.abc import Callable

from sqlalchemy import Engine, delete, event, select
from sqlalchemy.orm import Session

from app.modules.courses import service
from app.modules.courses.models import Term


def _make_terms(db_engine: Engine, count: int = 2) -> list[str]:
    tag = uuid.uuid4().hex[:8]
    codes = [f"yaris-{tag}-{i}" for i in range(count)]
    with Session(db_engine) as setup:
        setup.add_all(Term(code=code, name=f"Yarış dönemi {i}") for i, code in enumerate(codes))
        setup.commit()
    return codes


def _current(db_engine: Engine, codes: list[str]) -> list[str]:
    with Session(db_engine) as check:
        return list(
            check.scalars(select(Term.code).where(Term.code.in_(codes), Term.is_current.is_(True)))
        )


def _drop_terms(db_engine: Engine, codes: list[str]) -> None:
    with Session(db_engine) as cleanup:
        cleanup.execute(delete(Term).where(Term.code.in_(codes)))
        cleanup.commit()


def _join_started(*threads: threading.Thread) -> None:
    """Başlamış thread'leri bekler; başlamamış thread join edilemez ve temizlik atlanmasın."""
    for thread in threads:
        if thread.ident is not None:
            thread.join(30)


def _after_first_lock(session: Session, callback: Callable[[], None]) -> None:
    """Bu oturumun bağlantısında ilk `FOR UPDATE` sorgusu bitince `callback` çalışır."""
    fired = False

    def after(conn, cursor, statement, parameters, context, executemany) -> None:  # noqa: ANN001
        nonlocal fired
        if not fired and "FOR UPDATE" in statement:
            fired = True
            callback()

    event.listen(session.connection(), "after_cursor_execute", after)


def test_switching_two_terms_at_the_same_time_does_not_deadlock(db_engine: Engine) -> None:
    """İki yönetici aynı anda farklı iki dönemi güncel yapar (ADR-0014 incelemesi, M-05).

    İki istek de ilk kilidini aldıktan sonra bir `Barrier`'da buluşup birlikte devam eder.
    Hedef dönemi kilitleyip ardından diğer dönemleri güncelleyen kodda iki istek birbirinin
    satırını bekler ve biri `1213 Deadlock` alır (500). Dönemlerin hepsi aynı sırayla
    kilitlenince ikinci istek ilk kilitte bekler; buluşma olmaz, `Barrier` zaman aşımıyla
    bozulur ve istekler sırayla biter.
    """
    codes = _make_terms(db_engine)
    meet = threading.Barrier(2)
    outcomes: dict[int, object] = {}

    def wait_for_the_other() -> None:
        # Öbür istek kilitte bekliyorsa buluşma olmaz; zaman aşımından sonra devam edilir.
        with contextlib.suppress(threading.BrokenBarrierError):
            meet.wait(timeout=2)

    def switch(i: int) -> None:
        with Session(db_engine) as own:
            _after_first_lock(own, wait_for_the_other)
            try:
                service.set_current_term(own, codes[i])
                outcomes[i] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    threads = [threading.Thread(target=switch, args=(i,)) for i in range(2)]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        assert not any(thread.is_alive() for thread in threads), outcomes

        assert outcomes == {0: "ok", 1: "ok"}
        assert len(_current(db_engine, codes)) == 1
    finally:
        _drop_terms(db_engine, codes)


def test_second_switch_waits_for_the_first_and_the_last_one_wins(db_engine: Engine) -> None:
    """Bekleme kanıtı (ADR-0014 §4.2 a): ilk istek kilidini tutarken ikinci istek kilit alamaz.

    İlk istek ilk `FOR UPDATE`'ten sonra durdurulur. İkinci istek 1 sn sonra hâlâ çalışıyor
    olmalı ve kendi kilidini almamış olmalı; yoksa iki istek aynı anda ilerlemiş demektir.
    İlki commit edince ikincisi de biter ve güncel dönem ikincinin dönemi olur.
    """
    codes = _make_terms(db_engine)
    locked = [threading.Event(), threading.Event()]
    started = threading.Event()
    release = threading.Event()
    outcomes: dict[int, object] = {}

    def switch(i: int) -> None:
        with Session(db_engine) as own:

            def on_lock() -> None:
                locked[i].set()
                if i == 0:
                    release.wait(10)

            _after_first_lock(own, on_lock)
            if i == 1:
                started.set()
            try:
                service.set_current_term(own, codes[i])
                outcomes[i] = "ok"
            except Exception as exc:  # noqa: BLE001 — sonucu karşılaştırmak için saklanır
                own.rollback()
                outcomes[i] = exc

    first = threading.Thread(target=switch, args=(0,))
    second = threading.Thread(target=switch, args=(1,))
    try:
        first.start()
        assert locked[0].wait(10), outcomes
        second.start()
        assert started.wait(10), outcomes
        time.sleep(1.0)
        # İkinci istek ilkinin kilidinde beklemeli; kendi kilidini aldıysa ikisi aynı anda ilerler.
        assert second.is_alive(), outcomes
        assert not locked[1].is_set(), "İkinci istek, ilki commit etmeden kilit aldı."
        release.set()
        first.join(30)
        second.join(30)
        # Takılan thread KeyError yerine burada görünsün.
        assert not first.is_alive() and not second.is_alive(), outcomes

        assert outcomes == {0: "ok", 1: "ok"}
        assert _current(db_engine, codes) == [codes[1]]
    finally:
        release.set()  # bir kontrol düşerse ilk istek beklemede kalmasın
        _join_started(first, second)
        _drop_terms(db_engine, codes)
