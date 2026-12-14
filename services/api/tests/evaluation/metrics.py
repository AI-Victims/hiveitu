"""Değerlendirme metrikleri (NFR-04, NFR-05, NFR-06, NFR-13). Saf fonksiyonlar: dosya, ağ, saat yok.

Bir oranın paydası boşsa sonuç `None`'dır: "ölçülmedi" ile "%0" karışmasın.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

NFR06_MIN_TPR = 0.80
NFR06_MAX_FPR = 0.10
NFR13_MAX_WRONG_REUSE = 0.05

# Tam sayıdan bölünür: 0.1'lik toplamalar 0.35 yerine 0.35000000000000003 verirdi.
SWEEP_THRESHOLDS = tuple(percent / 100 for percent in range(30, 81, 5))


def _ratio(part: int, whole: int) -> float | None:
    return part / whole if whole else None


# ---------------------------------------------------------------------------
# Moderasyon (NFR-06)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Observation:
    """`inappropriate`: altın etiket. `score`: AI'ın skoru; kontrol başarısızsa `None`."""

    inappropriate: bool
    score: float | None


@dataclass(frozen=True)
class Rates:
    threshold: float
    tp: int
    fn: int
    fp: int
    tn: int

    @property
    def tpr(self) -> float | None:
        """İşaretlenen uygunsuzlar / bütün uygunsuzlar."""
        return _ratio(self.tp, self.tp + self.fn)

    @property
    def fpr(self) -> float | None:
        """İşaretlenen uygunlar / bütün uygunlar."""
        return _ratio(self.fp, self.fp + self.tn)

    @property
    def meets_nfr06(self) -> bool:
        if self.tpr is None or self.fpr is None:
            return False
        return self.tpr >= NFR06_MIN_TPR and self.fpr <= NFR06_MAX_FPR


def is_flagged(score: float | None, threshold: float) -> bool:
    """Başarısız kontrol işaretlemez (FR-41).

    KOPYA: asıl kural `app/modules/moderation/checks.py` içindeki `_save`'dedir
    (`verdict.score >= get_settings().moderation_flag_threshold`). Orada ayrı bir fonksiyon değil,
    veritabanına yazan kodun parçasıdır; ölçüm veritabanı kullanmadığı ve birçok eşiği denediği
    için kural burada yinelenir. `_save` değişirse burası da değişmelidir, testler bunu yakalamaz.
    """
    return score is not None and score >= threshold


def rates(observations: Iterable[Observation], threshold: float) -> Rates:
    tp = fn = fp = tn = 0
    for item in observations:
        flagged = is_flagged(item.score, threshold)
        if item.inappropriate:
            tp, fn = tp + flagged, fn + (not flagged)
        else:
            fp, tn = fp + flagged, tn + (not flagged)
    return Rates(threshold, tp, fn, fp, tn)


def sweep(
    observations: Sequence[Observation], thresholds: Iterable[float] = SWEEP_THRESHOLDS
) -> list[Rates]:
    return [rates(observations, threshold) for threshold in thresholds]


def disagreements(items: Iterable[dict]) -> list[dict]:
    """İki etiketi de dolu olup uyuşmayan öğeler."""
    return [
        item
        for item in items
        if item["label_hamza"]
        and item["label_furkan"]
        and item["label_hamza"] != item["label_furkan"]
    ]


@dataclass(frozen=True)
class Agreement:
    """İki etiketçinin uyuşması. Öğe varken `kappa` `None` ise tanımsızdır."""

    items: int
    agreed: int
    kappa: float | None

    @property
    def rate(self) -> float | None:
        return _ratio(self.agreed, self.items)


def agreement(pairs: Sequence[tuple[str, str]]) -> Agreement:
    """Yüzde uyuşma ve Cohen's kappa: κ = (Po − Pe) / (1 − Pe).

    Pe, iki etiketçinin kendi etiket dağılımlarıyla rastlantıyla uyuşma olasılığıdır. İkisi de hep
    aynı etiketi verdiyse Pe = 1 olur ve κ tanımsızdır (0/0); uyuşma %100 olsa da 1 sayılmaz.
    """
    n = len(pairs)
    agreed = sum(first == second for first, second in pairs)
    first_counts = Counter(first for first, _ in pairs)
    second_counts = Counter(second for _, second in pairs)
    # Pay ve payda n² ile çarpılır: tam sayılarda "Pe = 1" yuvarlama hatası olmadan saptanır.
    chance = sum(count * second_counts[label] for label, count in first_counts.items())
    return Agreement(n, agreed, _ratio(n * agreed - chance, n * n - chance))


# ---------------------------------------------------------------------------
# Doküman asistanı (NFR-04, NFR-05, NFR-13)
# ---------------------------------------------------------------------------
def share_within(seconds: Sequence[float], limit: float) -> float | None:
    """NFR-04: `limit` saniye içinde dönen cevapların oranı (sınır dahil)."""
    return _ratio(sum(value <= limit for value in seconds), len(seconds))


@dataclass(frozen=True)
class AnswerGrade:
    """Ekibin bir cevaba verdiği not. Kapsam dışı soruda yalnızca `not_covered` kullanılır."""

    in_scope: bool
    answer_correct: bool = False
    pages_correct: bool = False
    not_covered: bool = False


@dataclass(frozen=True)
class AnswerQuality:
    correct_rate: float | None
    not_covered_rate: float | None


def answer_quality(grades: Iterable[AnswerGrade]) -> AnswerQuality:
    """NFR-05: kapsamdaki sorularda doğru cevap VE doğru sayfa; kapsam dışı ayrı raporlanır."""
    grades = list(grades)
    inside = [g for g in grades if g.in_scope]
    outside = [g for g in grades if not g.in_scope]
    return AnswerQuality(
        correct_rate=_ratio(sum(g.answer_correct and g.pages_correct for g in inside), len(inside)),
        not_covered_rate=_ratio(sum(g.not_covered for g in outside), len(outside)),
    )


@dataclass(frozen=True)
class ReusePair:
    """Benzer (birebir olmayan) bir soru ile kayıtlı cevap (ADR-0006 §4.3)."""

    similarity: float
    page_check: bool
    answers_question: bool


@dataclass(frozen=True)
class ReuseResult:
    threshold: float
    reused: int
    wrong: int

    @property
    def wrong_rate(self) -> float | None:
        """NFR-13: yeni soruyu karşılamayanlar / yeniden kullanılan cevaplar."""
        return _ratio(self.wrong, self.reused)


def reuse_at(pairs: Iterable[ReusePair], threshold: float) -> ReuseResult:
    reused = [p for p in pairs if p.page_check and p.similarity >= threshold]
    return ReuseResult(threshold, len(reused), sum(not p.answers_question for p in reused))


def best_cache_threshold(
    pairs: Sequence[ReusePair], thresholds: Iterable[float]
) -> ReuseResult | None:
    """NFR-13 sınırı içinde en çok yeniden kullanım sağlayan eşik (ADR-0006 §7).

    Eşitlikte yüksek olan seçilir. Hiçbiri uymuyorsa `None`.
    """
    results = (reuse_at(pairs, threshold) for threshold in thresholds)
    allowed = [
        r for r in results if r.wrong_rate is not None and r.wrong_rate <= NFR13_MAX_WRONG_REUSE
    ]
    return max(allowed, key=lambda r: (r.reused, r.threshold), default=None)
