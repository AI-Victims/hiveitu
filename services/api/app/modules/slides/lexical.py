"""Kelime tabanlı sıralama: BM25 ve Reciprocal Rank Fusion (#231).

Vektör araması anlamı yakalar ama sorudaki özel terimi ("IP", "6331", "garantör") içeren parçayı
ilk sıralara getirmeyebilir. `service.retrieve` vektör sırasını bu modülün kelime sırasıyla RRF
üzerinden birleştirir. Saf fonksiyonlar: DB, vektör deposu ve ayar yok.

Kelime: Türkçe küçük harf, `ı`→`i`, `\\w+`, ilk 5 harf. `ı`→`i`, slayttaki "IP" ile öğrencinin
yazdığı "ip"yi eşler; ilk 5 harf, ekli biçimleri ("işverenin", "işveren") eşler.
"""

import math
import re
from collections import Counter
from collections.abc import Sequence

from .normalize import turkish_lower

K1 = 1.5
B = 0.75
RRF_K = 60
PREFIX_LENGTH = 5

_WORD = re.compile(r"\w+")


def tokenize(text: str) -> list[str]:
    return [word[:PREFIX_LENGTH] for word in _WORD.findall(turkish_lower(text).replace("ı", "i"))]


def bm25_scores(
    query: str, documents: Sequence[str], *, k1: float = K1, b: float = B
) -> list[float]:
    """Her dokümanın (parçanın) BM25 puanı. IDF, verilen bütün dokümanlardan hesaplanır.

    Sorudaki her kelime bir kez sayılır. IDF = ln(1 + (N − df + 0,5) / (df + 0,5)), hep pozitif:
    ortak kelimesi olmayan doküman 0 alır, en az bir kelimesi geçen doküman 0'dan büyük alır.
    """
    tokens = [tokenize(d) for d in documents]
    if not tokens:
        return []
    count = len(tokens)
    avg_length = sum(len(t) for t in tokens) / count or 1.0
    document_frequency: Counter[str] = Counter()
    for t in tokens:
        document_frequency.update(set(t))
    idf = {
        word: math.log(1 + (count - df + 0.5) / (df + 0.5))
        for word in set(tokenize(query))
        if (df := document_frequency[word])
    }
    scores = []
    for t in tokens:
        frequencies = Counter(t)
        norm = k1 * (1 - b + b * len(t) / avg_length)
        scores.append(
            sum(
                weight * frequencies[word] * (k1 + 1) / (frequencies[word] + norm)
                for word, weight in idf.items()
                if frequencies[word]
            )
        )
    return scores


def rank_by_keywords(
    query: str, documents: Sequence[str], *, candidates: Sequence[int]
) -> list[int]:
    """`candidates` (doküman indeksleri) içinden puanı 0'dan büyük olanlar, BM25'e göre.

    IDF bütün `documents`'tan hesaplanır. Eşit puanda `candidates` sırası korunur.
    """
    scores = bm25_scores(query, documents)
    return sorted((i for i in candidates if scores[i] > 0), key=lambda i: -scores[i])


def reciprocal_rank_fusion(rankings: Sequence[Sequence[int]], *, k: int = RRF_K) -> list[int]:
    """Sıralamaları birleştirir: puan = Σ 1 / (k + sıra), sıra 1'den başlar.

    Eşit puanda önce görülen önde: önce ilk sıralamanın sırası, sonra sonrakiler.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1 / (k + rank)
    # `scores` ilk görülme sırasında; `sorted` kararlı olduğu için eşitlikte bu sıra korunur.
    return sorted(scores, key=lambda item: -scores[item])
