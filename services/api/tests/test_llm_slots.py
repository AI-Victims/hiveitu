"""`app.core.llm.LLMSlots` testleri: aynı anda çalışan AI çağrılarının sınırı (#210, NFR-09).

`llm` modül olarak import edilir: sınıf yokken de dosya toplanır ve her test kendi başına düşer.
"""

import logging
import sys
import threading
from collections.abc import Callable, Iterator
from contextlib import ExitStack

import pytest

from app.core import llm
from app.core.llm import LLMUnavailableError

# Bekleyen bir uygulama testi kilitlemesin; sağlıklı kod bu sürenin çok altında biter.
JOIN_SECONDS = 5.0


@pytest.fixture
def slots() -> "llm.LLMSlots":
    return llm.LLMSlots("test", 2)


@pytest.fixture
def full(slots: "llm.LLMSlots") -> Iterator["llm.LLMSlots"]:
    """Bütün yerleri dolu sınır."""
    with ExitStack() as held:
        for _ in range(slots.size):
            held.enter_context(slots.slot())
        yield slots


def _finishes(work: Callable[[], object]) -> object:
    """`work`'ü ayrı iş parçacığında çalıştırır; beklerse test düşer, kilitlenmez."""
    results: list[object] = []
    thread = threading.Thread(target=lambda: results.append(work()), daemon=True)
    thread.start()
    thread.join(JOIN_SECONDS)
    assert not thread.is_alive(), "yer yokken bekledi"
    assert results, "iş parçacığı hata ile bitti"
    return results[0]


def _slot_is_refused(slots: "llm.LLMSlots") -> bool:
    try:
        with slots.slot():
            return False
    except LLMUnavailableError:
        return True


def _try_slot_result(slots: "llm.LLMSlots") -> bool:
    with slots.try_slot() as free:
        return free


# --- Yer varken ----------------------------------------------------------------------------------
def test_new_limit_is_empty(slots: "llm.LLMSlots") -> None:
    assert (slots.name, slots.size, slots.in_use) == ("test", 2, 0)


def test_slot_is_held_until_the_block_ends(slots: "llm.LLMSlots") -> None:
    with slots.slot():
        assert slots.in_use == 1
        with slots.slot():
            assert slots.in_use == 2
        assert slots.in_use == 1
    assert slots.in_use == 0


def test_try_slot_is_held_until_the_block_ends(slots: "llm.LLMSlots") -> None:
    with slots.try_slot() as free:
        assert free is True
        assert slots.in_use == 1
    assert slots.in_use == 0


@pytest.mark.parametrize("size", [0, -1])
def test_size_must_be_positive(size: int) -> None:
    with pytest.raises(ValueError, match="size"):
        llm.LLMSlots("test", size)


# --- Yer yokken ----------------------------------------------------------------------------------
def test_slot_raises_503_without_running_the_block(full: "llm.LLMSlots") -> None:
    ran = False

    with pytest.raises(LLMUnavailableError) as caught, full.slot():
        ran = True

    assert not ran
    assert (caught.value.status_code, caught.value.code) == (503, "LLM_UNAVAILABLE")


def test_try_slot_yields_false(full: "llm.LLMSlots") -> None:
    with full.try_slot() as free:
        assert free is False


def test_neither_form_waits(full: "llm.LLMSlots") -> None:
    assert _finishes(lambda: _slot_is_refused(full)) is True
    assert _finishes(lambda: _try_slot_result(full)) is False


def test_a_refused_slot_is_not_given_back(full: "llm.LLMSlots") -> None:
    """Alınamayan yer geri verilseydi sınır her retten sonra bir büyürdü."""
    for _ in range(3):
        assert _slot_is_refused(full)
        assert full.in_use == full.size
        assert _try_slot_result(full) is False
        assert full.in_use == full.size


def test_an_error_in_a_refused_block_gives_nothing_back(full: "llm.LLMSlots") -> None:
    with pytest.raises(RuntimeError), full.try_slot():
        raise RuntimeError("beklenmeyen")

    assert full.in_use == full.size


def test_slot_can_be_taken_again_once_free(slots: "llm.LLMSlots") -> None:
    with slots.slot(), slots.slot():
        assert _slot_is_refused(slots)

    assert not _slot_is_refused(slots)
    assert _try_slot_result(slots) is True


# --- Yerin geri verilmesi ------------------------------------------------------------------------
@pytest.mark.parametrize("form", ["slot", "try_slot"])
def test_slot_is_returned_after_an_error(slots: "llm.LLMSlots", form: str) -> None:
    """Hata olduğu gibi yükselir; `size`'dan çok tekrar, sızan yeri gösterir."""
    for _ in range(slots.size + 1):
        with pytest.raises(RuntimeError, match="beklenmeyen"), getattr(slots, form)():
            raise RuntimeError("beklenmeyen")
        assert slots.in_use == 0


def test_slot_is_returned_after_return_break_and_continue(slots: "llm.LLMSlots") -> None:
    """Moderasyonun yeniden deneme turu bloktan bu yollarla çıkar."""
    assert _try_slot_result(slots) is True
    assert slots.in_use == 0

    taken = []
    for step in range(4):
        with slots.try_slot() as free:
            taken.append((free, slots.in_use))
            if step == 3:
                break
            continue

    assert taken == [(True, 1)] * 4
    assert slots.in_use == 0


# --- Ayrı sınırlar ve log ------------------------------------------------------------------------
def test_limits_are_independent(full: "llm.LLMSlots") -> None:
    other = llm.LLMSlots("diger", 1)

    assert _try_slot_result(other) is True
    assert (full.in_use, other.in_use) == (full.size, 0)


@pytest.mark.parametrize("attempt", [_slot_is_refused, _try_slot_result])
def test_refusal_logs_one_warning_with_name_and_size(
    full: "llm.LLMSlots",
    caplog: pytest.LogCaptureFixture,
    attempt: Callable[["llm.LLMSlots"], bool],
) -> None:
    with caplog.at_level(logging.DEBUG, logger="app.core.llm"):
        attempt(full)

    assert [(r.levelno, r.getMessage()) for r in caplog.records] == [
        (logging.WARNING, "AI eşzamanlılık sınırı dolu: limit=test size=2")
    ]


def test_taking_a_free_slot_logs_nothing(
    slots: "llm.LLMSlots", caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG, logger="app.core.llm"), slots.slot(), slots.try_slot():
        pass

    assert caplog.records == []


# --- Kilit ---------------------------------------------------------------------------------------
def _waits_for_lock(slots: "llm.LLMSlots", action: Callable[[], object]) -> bool:
    """Kilit testte tutulurken `action` ayrı iş parçacığında bitemiyorsa True."""
    with slots._lock:
        thread = threading.Thread(target=action, daemon=True)
        thread.start()
        thread.join(0.2)
        waited = thread.is_alive()
    thread.join(JOIN_SECONDS)
    assert not thread.is_alive()
    return waited


def test_taking_a_slot_waits_for_the_lock() -> None:
    slots = llm.LLMSlots("test", 1)
    assert _waits_for_lock(slots, slots._take)
    assert slots.in_use == 1


def test_giving_back_a_slot_waits_for_the_lock() -> None:
    slots = llm.LLMSlots("test", 1)
    held = slots.try_slot()
    assert held.__enter__() is True
    assert _waits_for_lock(slots, lambda: held.__exit__(None, None, None))
    assert slots.in_use == 0


# --- Gerçek iş parçacıkları ----------------------------------------------------------------------
def test_only_size_threads_get_in_at_once() -> None:
    """Yer alanlar içerideyken ötekiler beklemeden döner; sonra bütün yerler boşalır."""
    slots = llm.LLMSlots("test", 3)
    workers = 12
    start = threading.Barrier(workers)
    leave = threading.Event()
    refused = threading.Semaphore(0)
    outcomes: list[bool] = []

    def work() -> None:
        start.wait(JOIN_SECONDS)
        with slots.try_slot() as free:
            outcomes.append(free)
            if free:
                leave.wait(JOIN_SECONDS * 2)
            else:
                refused.release()

    threads = [threading.Thread(target=work, daemon=True) for _ in range(workers)]
    for thread in threads:
        thread.start()
    try:
        # Ret alanların hepsi, yerler hâlâ doluyken dönmüş olmalı.
        for _ in range(workers - slots.size):
            assert refused.acquire(timeout=JOIN_SECONDS), outcomes
        assert slots.in_use == slots.size
    finally:
        leave.set()
        for thread in threads:
            thread.join(JOIN_SECONDS)

    assert not any(thread.is_alive() for thread in threads), outcomes
    assert sorted(outcomes) == [False] * (workers - 3) + [True] * 3
    assert slots.in_use == 0


def test_count_stays_exact_under_contention() -> None:
    """Yoğun kullanımda içeridekiler sınırı aşmaz, sonda hiçbir yer dolu kalmaz.

    Kilidin gerekli olduğunu kanıtlamaz: kilit kaldırılınca CPython 3.12'de çoğunlukla yine geçer.
    Kilidi yukarıdaki iki `…_waits_for_the_lock` testi korur.
    """
    slots = llm.LLMSlots("test", 2)
    inside: list[None] = []  # `append`/`pop`/`len` CPython'da atomiktir
    too_many: list[int] = []
    errors: list[str] = []

    def work() -> None:
        try:
            for _ in range(2000):
                with slots.try_slot() as free:
                    if not free:
                        continue
                    inside.append(None)
                    if (count := len(inside)) > slots.size:
                        too_many.append(count)
                    inside.pop()
        except Exception as exc:
            errors.append(type(exc).__name__)

    interval = sys.getswitchinterval()
    logging.disable(logging.WARNING)  # binlerce ret uyarısı testi yavaşlatmasın
    sys.setswitchinterval(1e-6)
    try:
        threads = [threading.Thread(target=work, daemon=True) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
    finally:
        sys.setswitchinterval(interval)
        logging.disable(logging.NOTSET)

    assert not any(thread.is_alive() for thread in threads)
    assert (errors, too_many, slots.in_use) == ([], [], 0)
