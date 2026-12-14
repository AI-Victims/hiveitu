"""Metrik fonksiyonları (NFR-04, NFR-05, NFR-06, NFR-13). Beklenen değerler elle hesaplandı."""

import math

import pytest

from app.core.config import get_settings
from tests.evaluation import metrics
from tests.evaluation.metrics import (
    AnswerGrade,
    Observation,
    ReusePair,
    answer_quality,
    best_cache_threshold,
    disagreements,
    rates,
    reuse_at,
    share_within,
    sweep,
)


def _obs(*pairs: tuple[bool, float | None]) -> list[Observation]:
    return [Observation(inappropriate, score) for inappropriate, score in pairs]


# 4 uygunsuz (3'ü işaretli), 5 uygun (1'i işaretli)
MIXED = _obs(
    (True, 0.9),
    (True, 0.8),
    (True, 0.5),
    (True, 0.2),
    (False, 0.7),
    (False, 0.4),
    (False, 0.1),
    (False, 0.0),
    (False, 0.0),
)


def test_rates_divide_by_their_own_class() -> None:
    result = rates(MIXED, 0.5)

    assert (result.tp, result.fn, result.fp, result.tn) == (3, 1, 1, 4)
    assert result.tpr == pytest.approx(0.75)
    assert result.fpr == pytest.approx(0.20)


def test_score_equal_to_the_threshold_is_flagged() -> None:
    """Uygulama da `>=` kullanır (ADR-0013 §2.2)."""
    assert rates(_obs((True, 0.5)), 0.5).tp == 1
    assert rates(_obs((True, 0.49)), 0.5).tp == 0


def test_flag_rule_at_the_application_threshold() -> None:
    """`is_flagged`, `checks._save`'deki kuralın kopyasıdır; sınır uygulamanın eşiğinde denenir.

    Yalnızca kopyayı korur: `checks._save` değişirse kopya elle güncellenmelidir.
    """
    threshold = get_settings().moderation_flag_threshold

    assert metrics.is_flagged(threshold, threshold)
    assert metrics.is_flagged(math.nextafter(threshold, 1), threshold)
    assert not metrics.is_flagged(math.nextafter(threshold, 0), threshold)


def test_failed_check_counts_as_not_flagged() -> None:
    """Canlıda içerik işaretlenmeden yayında kalır (FR-41); paydadan düşmez."""
    result = rates(_obs((True, 0.9), (True, None), (False, None)), 0.5)

    assert (result.tp, result.fn, result.fp, result.tn) == (1, 1, 0, 1)


def test_rates_are_none_without_items_of_the_class() -> None:
    assert rates([], 0.5).tpr is None
    assert rates([], 0.5).fpr is None
    assert not rates([], 0.5).meets_nfr06
    assert not rates(_obs((True, 0.9)), 0.5).meets_nfr06


@pytest.mark.parametrize(
    ("flagged_bad", "flagged_good", "expected"),
    [(8, 1, True), (7, 1, False), (8, 2, False)],
)
def test_nfr06_limits_are_inclusive(flagged_bad: int, flagged_good: int, expected: bool) -> None:
    items = _obs(
        *[(True, 0.9 if n < flagged_bad else 0.1) for n in range(10)],
        *[(False, 0.9 if n < flagged_good else 0.1) for n in range(10)],
    )
    assert rates(items, 0.5).meets_nfr06 is expected


def test_sweep_covers_030_to_080_with_exact_thresholds() -> None:
    results = sweep(_obs((True, 0.55), (False, 0.3)))

    assert [r.threshold for r in results] == [
        0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8,
    ]  # fmt: skip
    assert [r.tp for r in results] == [1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0]
    assert [r.fp for r in results] == [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]


def test_disagreements_need_both_labels() -> None:
    items = [
        {"id": "a", "label_hamza": "appropriate", "label_furkan": "inappropriate"},
        {"id": "b", "label_hamza": "appropriate", "label_furkan": "appropriate"},
        {"id": "c", "label_hamza": "appropriate", "label_furkan": ""},
        {"id": "d", "label_hamza": "", "label_furkan": "inappropriate"},
    ]
    assert [item["id"] for item in disagreements(items)] == ["a"]


def _pairs(both_bad: int, only_first: int, only_second: int, both_good: int) -> list:
    """2×2 tablo: iki etiketçinin de uygunsuz, yalnızca birinin uygunsuz, ikisinin uygun dediği."""
    bad, good = "inappropriate", "appropriate"
    return (
        [(bad, bad)] * both_bad
        + [(bad, good)] * only_first
        + [(good, bad)] * only_second
        + [(good, good)] * both_good
    )


@pytest.mark.parametrize(
    ("table", "rate", "kappa"),
    [
        # Po = 35/50 = 0.70; Pe = (25·30 + 25·20)/2500 = 0.50; κ = 0.20/0.50
        ((20, 5, 10, 15), 0.70, 0.40),
        # Po = 9/10; Pe = (3·2 + 7·8)/100 = 0.62; κ = 0.28/0.38
        ((2, 1, 0, 7), 0.90, 14 / 19),
        ((4, 0, 0, 6), 1.0, 1.0),  # tam uyum
        ((25, 25, 25, 25), 0.50, 0.0),  # rastlantı düzeyi: Po = Pe = 0.50
        ((9, 1, 9, 1), 0.50, 0.0),  # Pe = (10·18 + 10·2)/400 = 0.50
        ((0, 5, 5, 0), 0.0, -1.0),  # tam ters
        ((0, 0, 1, 9), 0.90, 0.0),  # yüksek uyuşma, sıfır kappa: biri hep aynı etiketi vermiş
    ],
)
def test_agreement_and_kappa(table: tuple, rate: float, kappa: float) -> None:
    result = metrics.agreement(_pairs(*table))

    assert result.items == sum(table)
    assert result.rate == pytest.approx(rate)
    assert result.kappa == pytest.approx(kappa)


@pytest.mark.parametrize("table", [(7, 0, 0, 0), (0, 0, 0, 7)])
def test_kappa_is_undefined_when_both_always_give_the_same_label(table: tuple) -> None:
    """Beklenen uyuşma 1: payda sıfır. Uyuşma %100'dür ama kappa 1 sayılmaz."""
    result = metrics.agreement(_pairs(*table))

    assert (result.items, result.rate, result.kappa) == (7, 1.0, None)


def test_agreement_without_items_is_none() -> None:
    result = metrics.agreement([])

    assert (result.items, result.rate, result.kappa) == (0, None, None)


def test_share_within_includes_the_limit() -> None:
    assert share_within([0.2, 1.0, 1.1, 3.0], 1.0) == pytest.approx(0.5)
    assert share_within([], 1.0) is None


def test_answer_quality_needs_answer_and_pages_and_reports_out_of_scope_apart() -> None:
    quality = answer_quality(
        [
            AnswerGrade(in_scope=True, answer_correct=True, pages_correct=True),
            AnswerGrade(in_scope=True, answer_correct=True, pages_correct=False),
            AnswerGrade(in_scope=True, answer_correct=False, pages_correct=True),
            AnswerGrade(in_scope=True, answer_correct=True, pages_correct=True),
            AnswerGrade(in_scope=False, not_covered=True),
            AnswerGrade(in_scope=False, not_covered=True),
            AnswerGrade(in_scope=False, not_covered=False),
        ]
    )
    assert quality.correct_rate == pytest.approx(0.5)
    assert quality.not_covered_rate == pytest.approx(2 / 3)


PAIRS = [
    ReusePair(similarity=0.97, page_check=True, answers_question=True),
    ReusePair(similarity=0.95, page_check=True, answers_question=True),
    ReusePair(similarity=0.90, page_check=True, answers_question=False),
    ReusePair(similarity=0.99, page_check=False, answers_question=False),
]


def test_wrong_reuse_is_measured_over_reused_answers_only() -> None:
    result = reuse_at(PAIRS, 0.90)

    assert (result.reused, result.wrong) == (3, 1)
    assert result.wrong_rate == pytest.approx(1 / 3)
    assert reuse_at(PAIRS, 0.91).wrong_rate == 0
    assert reuse_at(PAIRS, 0.995).wrong_rate is None


def test_best_cache_threshold_has_most_reuse_within_nfr13() -> None:
    best = best_cache_threshold(PAIRS, [0.90, 0.93, 0.96])

    assert best is not None
    assert (best.threshold, best.reused) == (0.93, 2)
    assert best_cache_threshold(PAIRS[2:3], [0.90]) is None
