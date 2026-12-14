"""#34 PR 3b: kontrol edilemeyen içeriğin yeniden denenmesi (ADR-0013 §3.3–3.5).

Saat `clock`'tur (T0 = 10:00:00). `pending` varsayılan olarak 300 saniye sonra takılı sayılır.
"""

import logging
from contextlib import ExitStack

import pytest
from moderation_testdata import (
    API,
    Target,
    dismissed,
    queue,
    removed,
    reported,
    row_of,
    verdict,
)
from sqlalchemy import update

from app.core.config import get_settings
from app.modules.moderation import checks, service
from app.modules.moderation.models import ModerationCheck
from app.modules.moderation.public import retry_checks_once


@pytest.fixture
def threads(no_task, clock, as_author, community_id, make_thread) -> list[Target]:
    """Dört başlık; kontrolleri `pending`."""
    return [make_thread(as_author, community_id, f"Başlık {n}") for n in range(4)]


@pytest.fixture
def put(db, clock):
    """Kontrol satırını istenen duruma getirir; `started` T0'a göre saniyedir. Saat 11:00 olur."""

    def _put(
        target: Target, status: str, started: int = 0, invalid_answers: int = 0, **values: int
    ) -> None:
        clock.at(started)
        db.execute(
            update(ModerationCheck)
            .filter_by(item_type=target.item_type, item_id=target.item_id)
            .values(
                check_status=status,
                check_started_at=clock.now,
                invalid_answers=invalid_answers,
                **values,
            )
        )
        db.commit()
        clock.at(3600)

    return _put


def asked(check_llm) -> list[str]:
    """AI'a sorulan başlıkların numaraları, sırayla."""
    return [prompt.split("Başlık ")[1][0] for prompt, _ in check_llm.prompts]


def test_unchecked_content_is_checked_again(
    threads, put, check_llm, check_of, as_moderator, clock
) -> None:
    put(threads[0], "unchecked")
    for other in threads[1:]:
        put(other, "checked")
    check_llm.reply = verdict(0.9, "hate", "Nefret")

    assert retry_checks_once() == 1

    check = check_of(threads[0])
    assert (check.check_status, check.score, check.invalid_answers) == ("checked", 0.9, 0)
    assert check.check_started_at == clock.now
    assert row_of(as_moderator, threads[0])["ai_category"] == "hate"


def test_only_stuck_pending_checks_are_retried(threads, put, check_llm) -> None:
    put(threads[0], "pending", started=3600 - 301)
    put(threads[1], "pending", started=3600 - 300)  # sınırda: henüz takılı değil
    put(threads[2], "checked")
    put(threads[3], "skipped")

    assert retry_checks_once() == 1

    assert asked(check_llm) == ["0"]


def test_now_can_be_given(threads, clock) -> None:
    assert retry_checks_once() == 0

    assert retry_checks_once(now=clock.now.replace(hour=11)) == 4


def test_oldest_attempt_comes_first_up_to_the_batch_size(
    threads, put, check_llm, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "moderation_retry_batch_size", 3)
    for target, started in zip(threads, (40, 10, 30, 20), strict=True):
        put(target, "unchecked", started=started)

    assert retry_checks_once() == 3
    assert asked(check_llm) == ["1", "3", "2"]

    # Denenenler sıranın sonuna geçer: sürekli başarısız öğeler diğerlerini bekletmez.
    retry_checks_once()
    assert asked(check_llm)[3] == "0"


def test_item_is_given_up_after_five_invalid_answers(threads, put, check_llm, check_of) -> None:
    put(threads[0], "unchecked", invalid_answers=3)
    for other in threads[1:]:
        put(other, "checked")

    assert [retry_checks_once() for _ in range(3)] == [1, 1, 0]

    assert len(check_llm.prompts) == 2
    check = check_of(threads[0])
    assert (check.check_status, check.invalid_answers) == ("unchecked", 5)


def test_outage_ends_the_run_and_leaves_the_rest_untouched(
    threads, put, check_llm, check_of
) -> None:
    """AI kapalıyken her öğe ~60 sn bekletirdi; kalanlar sahiplenilmez ve sonraki turda alınır."""
    for n, target in enumerate(threads):
        put(target, "unchecked", started=n, invalid_answers=4)
    before = [check_of(target).check_started_at for target in threads]
    check_llm.fails = True

    assert retry_checks_once() == 1

    assert asked(check_llm) == ["0"]
    rows = [check_of(target) for target in threads]
    # Kesinti geçersiz yanıt sayılmaz.
    assert [(r.check_status, r.invalid_answers) for r in rows] == [("unchecked", 4)] * 4
    assert [r.check_started_at for r in rows[1:]] == before[1:]

    check_llm.fails = False
    check_llm.reply = verdict(0.1, "none", "Sorun yok")
    assert retry_checks_once() == 4
    assert asked(check_llm)[1:] == ["1", "2", "3", "0"]


def test_unexpected_error_does_not_stop_the_run(
    threads, put, check_llm, check_of, monkeypatch, caplog
) -> None:
    for n, target in enumerate(threads):
        put(target, "unchecked", started=n)
    check_llm.reply = verdict(0.1, "none", "Sorun yok")
    save = checks._save

    def fail_first(db, item_type, item_id, **kwargs) -> None:
        if item_id == threads[0].item_id:
            raise RuntimeError("params: Başlık 0")
        save(db, item_type, item_id, **kwargs)

    monkeypatch.setattr(checks, "_save", fail_first)

    with caplog.at_level(logging.DEBUG, logger="app"):
        assert retry_checks_once() == 4

    states = [check_of(target).check_status for target in threads]
    assert states == ["pending", "checked", "checked", "checked"]
    assert "RuntimeError" in caplog.text
    assert "Başlık" not in caplog.text


def test_item_claimed_by_another_process_is_not_sent(threads, put, check_llm, monkeypatch) -> None:
    for n, target in enumerate(threads):
        put(target, "unchecked" if n < 2 else "checked", started=n)
    claim = checks._claim

    def claimed_elsewhere_first(session, check_id, **kwargs) -> bool:
        if session.get(ModerationCheck, check_id).item_id == threads[0].item_id:
            assert claim(session, check_id, **kwargs)
        return claim(session, check_id, **kwargs)

    monkeypatch.setattr(checks, "_claim", claimed_elsewhere_first)

    assert retry_checks_once() == 1

    assert asked(check_llm) == ["1"]


def test_removed_content_is_skipped_once(
    threads, as_reporter, as_moderator, put, check_llm, check_of
) -> None:
    reported(as_reporter, threads[0])
    removed(as_moderator, threads[0])
    put(threads[0], "unchecked")
    for other in threads[1:]:
        put(other, "checked")

    assert [retry_checks_once(), retry_checks_once()] == [1, 0]

    assert check_of(threads[0]).check_status == "skipped"
    assert check_llm.prompts == []


def test_retry_does_not_reopen_a_dismissed_item(
    threads, as_reporter, as_moderator, put, check_llm
) -> None:
    reported(as_reporter, threads[0])
    dismissed(as_moderator, threads[0])
    put(threads[0], "unchecked")
    check_llm.reply = verdict(0.9)

    retry_checks_once()

    row = row_of(as_moderator, threads[0])
    assert (row["state"], row["ai_score"]) == ("dismissed", 0.9)


# --- Bütçe, eşzamanlılık sınırı ve kapanış --------------------------------------------------------
def test_nothing_is_claimed_when_the_budget_is_used_up(
    threads, put, check_llm, check_of, monkeypatch
) -> None:
    put(threads[0], "unchecked", started=5)
    before = check_of(threads[0]).check_started_at
    monkeypatch.setattr(checks, "budget_exhausted", lambda _db: True)

    assert retry_checks_once() == 0

    assert check_llm.prompts == []
    assert check_of(threads[0]).check_started_at == before


def test_run_stops_when_the_budget_is_used_up_during_it(
    threads, put, check_llm, check_of, monkeypatch
) -> None:
    for n, target in enumerate(threads):
        put(target, "unchecked", started=n)
    before = check_of(threads[2]).check_started_at
    monkeypatch.setattr(checks, "budget_exhausted", lambda _db: len(check_llm.prompts) >= 2)

    assert retry_checks_once() == 2

    assert asked(check_llm) == ["0", "1"]
    assert check_of(threads[2]).check_started_at == before


def test_nothing_is_claimed_when_every_slot_is_taken(
    threads, put, check_llm, check_of, full_slots
) -> None:
    put(threads[0], "unchecked")

    assert retry_checks_once() == 0
    assert (check_of(threads[0]).check_status, check_llm.prompts) == ("unchecked", [])

    full_slots()
    assert retry_checks_once() == 4


def test_slots_are_returned_after_every_kind_of_run(
    threads, put, check_llm, monkeypatch, full_slots
) -> None:
    """Başarılı, hatalı ve bütçesi dolu turlar yer sızdırmaz."""
    full_slots()

    def fail() -> None:
        raise RuntimeError("beklenmeyen")

    put(threads[0], "unchecked")
    assert retry_checks_once() == 4
    check_llm.before_reply = fail
    assert retry_checks_once() == 4
    monkeypatch.setattr(checks, "budget_exhausted", lambda _db: True)
    for _ in range(checks.MAX_CONCURRENT_CHECKS):
        put(threads[0], "unchecked")
        assert retry_checks_once() == 0

    with ExitStack() as held:
        taken = [held.enter_context(checks._check_slots.try_slot()) for _ in range(4)]
    assert all(taken)


def test_slot_is_held_while_the_ai_is_asked(threads, put, check_llm) -> None:
    """Yer `_check` bitmeden bırakılsaydı yeniden deneme turu sınırın dışında kalırdı."""
    put(threads[0], "unchecked")
    in_use: list[int] = []
    check_llm.before_reply = lambda: in_use.append(checks._check_slots.in_use)

    assert retry_checks_once() == 4

    assert in_use == [1] * 4
    assert checks._check_slots.in_use == 0


def test_run_without_a_free_slot_logs_one_warning(threads, put, full_slots, caplog) -> None:
    for target in threads:
        put(target, "unchecked")

    with caplog.at_level(logging.DEBUG, logger="app"):
        assert retry_checks_once() == 0

    assert [(r.levelno, r.getMessage()) for r in caplog.records] == [
        (logging.WARNING, "AI eşzamanlılık sınırı dolu: limit=moderation.check size=4")
    ]


def test_run_stops_between_items_on_shutdown(threads, put, check_llm, check_of) -> None:
    for n, target in enumerate(threads):
        put(target, "unchecked", started=n)

    assert retry_checks_once(should_stop=lambda: len(check_llm.prompts) >= 1) == 1

    assert asked(check_llm) == ["0"]
    assert check_of(threads[1]).check_status == "unchecked"


def test_nothing_to_retry(as_moderator, check_llm) -> None:
    assert retry_checks_once() == 0
    assert queue(as_moderator)["items"] == []


# --- Ücreti ödenen ama sonucu yazılamayan denemeler (#227) ----------------------------------------
@pytest.fixture
def only_first(threads, put) -> Target:
    """İlk başlık denenmeyi bekler; diğerlerinin kontrolü bitmiştir."""
    put(threads[0], "unchecked")
    for other in threads[1:]:
        put(other, "checked")
    return threads[0]


@pytest.fixture
def saving_fails(monkeypatch):
    """Kontrol satırı güncellendikten sonra hata olur; dönen fonksiyon hatayı giderir."""

    def fail(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("kalıcı hata")

    lock_item = service._lock_or_create_item
    monkeypatch.setattr(service, "_lock_or_create_item", fail)
    return lambda: monkeypatch.setattr(service, "_lock_or_create_item", lock_item)


def test_item_is_given_up_after_five_answers_that_cannot_be_saved(
    only_first, saving_fails, check_llm, check_of, as_moderator, clock
) -> None:
    check_llm.reply = verdict(0.9)

    retried = []
    for hour in range(1, 8):
        clock.at(3600 * hour)
        retried.append(retry_checks_once())

    assert retried == [1, 1, 1, 1, 1, 0, 0]
    assert len(check_llm.prompts) == 5
    check = check_of(only_first)
    # AI'ın yanıtları geçerliydi: geçersiz yanıt sayısı artmaz.
    assert (check.check_status, check.invalid_answers, check.paid_answers) == ("unchecked", 0, 5)
    listed = as_moderator.get(f"{API}/moderation/unchecked").json()["items"]
    assert [(i["item_id"], i["invalid_answers"]) for i in listed] == [(only_first.item_id, 0)]


def test_temporary_error_does_not_give_the_item_up(
    only_first, saving_fails, check_llm, check_of, as_moderator, clock
) -> None:
    check_llm.reply = verdict(0.9, "hate", "Nefret")
    assert retry_checks_once() == 1
    assert check_of(only_first).check_status == "pending"

    saving_fails()
    clock.at(7200)
    assert retry_checks_once() == 1

    check = check_of(only_first)
    assert (check.check_status, check.score, check.invalid_answers) == ("checked", 0.9, 0)
    assert row_of(as_moderator, only_first)["ai_category"] == "hate"


def test_last_attempt_can_still_succeed(only_first, put, check_llm, check_of) -> None:
    put(only_first, "unchecked", paid_answers=4)
    check_llm.reply = verdict(0.9)

    assert retry_checks_once() == 1

    assert check_of(only_first).check_status == "checked"


@pytest.mark.parametrize("status", ["unchecked", "pending"])
def test_item_at_the_limit_is_not_sent_again(only_first, put, check_llm, check_of, status) -> None:
    """Sınır, geçersiz yanıtlarla sonucu yazılamayanları birlikte sayar."""
    put(only_first, status, invalid_answers=2, paid_answers=5)

    assert retry_checks_once() == 0

    check = check_of(only_first)
    assert (check.check_status, check.invalid_answers) == ("unchecked", 2)
    assert check_llm.prompts == []


def test_running_last_check_is_not_given_up(only_first, put, check_of) -> None:
    """Beşinci yanıt sayılmış, sonucu henüz yazılmamış olabilir: takılı sayılana kadar beklenir."""
    put(only_first, "pending", started=3600 - 300, paid_answers=5)
    retry_checks_once()
    assert check_of(only_first).check_status == "pending"

    put(only_first, "pending", started=3600 - 301, paid_answers=5)
    retry_checks_once()
    assert check_of(only_first).check_status == "unchecked"


def test_item_is_given_up_even_when_the_budget_is_used_up(
    only_first, put, check_of, monkeypatch
) -> None:
    put(only_first, "pending", paid_answers=5)
    monkeypatch.setattr(checks, "budget_exhausted", lambda _db: True)

    assert retry_checks_once() == 0

    assert check_of(only_first).check_status == "unchecked"


def test_outage_is_not_a_paid_answer(only_first, put, check_llm, check_of) -> None:
    put(only_first, "unchecked", paid_answers=4)
    check_llm.fails = True

    assert [retry_checks_once() for _ in range(3)] == [1, 1, 1]

    check = check_of(only_first)
    assert (check.check_status, check.paid_answers) == ("unchecked", 4)
