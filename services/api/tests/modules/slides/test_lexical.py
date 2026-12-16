"""Kelime tabanlı sıralama: kelime ayırma, BM25 ve RRF (#231)."""

import pytest

from app.modules.slides import lexical
from app.modules.slides.lexical import (
    bm25_scores,
    rank_by_keywords,
    reciprocal_rank_fusion,
    tokenize,
)


# --- kelime ayırma -------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("İŞ", ["iş"]),
        ("IŞIK ışık", ["işik", "işik"]),
        ("IP ISP", ["ip", "isp"]),
        ("ip isp", ["ip", "isp"]),
        ("TCP Handshake", ["tcp", "hands"]),
    ],
)
def test_tokenize_lowercases_turkish_and_english(text: str, expected: list[str]) -> None:
    assert tokenize(text) == expected


def test_tokenize_matches_suffixed_words_by_first_five_letters() -> None:
    assert tokenize("işverenin sıkışması") == tokenize("İşveren sıkışma")


def test_tokenize_splits_on_punctuation() -> None:
    assert tokenize("TCP/IP, el-sıkışma.") == ["tcp", "ip", "el", "sikiş"]


@pytest.mark.parametrize("text", ["", "   ", "?!.,;:-()"])
def test_tokenize_empty_or_punctuation_only(text: str) -> None:
    assert tokenize(text) == []


# --- BM25 ----------------------------------------------------------------------------------------
def test_bm25_parameters_match_decision() -> None:
    assert (lexical.K1, lexical.B, lexical.RRF_K) == (1.5, 0.75, 60)


def test_bm25_scores_zero_without_shared_words() -> None:
    scores = bm25_scores("TCP el sıkışması", ["UDP bağlantısız", "TCP el sıkışması"])

    assert scores[0] == 0
    assert scores[1] > 0


def test_bm25_rarer_word_scores_higher() -> None:
    docs = ["ağ katmanı", "ağ protokolü", "ağ yönlendirici", "IP adresi"]

    scores = bm25_scores("ağ IP", docs)

    assert scores[3] > scores[0]  # "ip" tek parçada, "ağ" üçünde


def test_bm25_shorter_document_scores_higher_for_same_match() -> None:
    scores = bm25_scores("TCP", ["TCP", "TCP " + " ".join(f"kelime{i}" for i in range(30))])

    assert scores[0] > scores[1]


@pytest.mark.parametrize("query", ["", "?!."])
def test_bm25_empty_query_scores_zero(query: str) -> None:
    assert bm25_scores(query, ["TCP el sıkışması", "UDP"]) == [0.0, 0.0]


def test_bm25_no_documents() -> None:
    assert bm25_scores("TCP", []) == []


# --- kelime sıralaması ---------------------------------------------------------------------------
def test_rank_by_keywords_leaves_out_zero_scores() -> None:
    docs = ["UDP bağlantısız", "TCP el sıkışması", "veritabanı"]

    assert rank_by_keywords("TCP el sıkışması nedir", docs, candidates=[0, 1, 2]) == [1]


def test_rank_by_keywords_only_ranks_candidates() -> None:
    docs = ["TCP el sıkışması", "TCP", "UDP"]

    assert rank_by_keywords("TCP", docs, candidates=[1, 2]) == [1]


def test_rank_by_keywords_uses_every_document_for_idf() -> None:
    # "ip" aday olmayan parçalarda da geçtiği için "tcp"den daha az değerli.
    docs = ["TCP", "IP", "IP", "IP", "IP"]

    assert rank_by_keywords("TCP IP", docs, candidates=[1, 0]) == [0, 1]


def test_rank_by_keywords_breaks_ties_by_candidate_order() -> None:
    docs = ["TCP el", "TCP el", "TCP el"]

    assert rank_by_keywords("TCP", docs, candidates=[2, 0, 1]) == [2, 0, 1]


@pytest.mark.parametrize("query", ["", "?!."])
def test_rank_by_keywords_empty_query(query: str) -> None:
    assert rank_by_keywords(query, ["TCP"], candidates=[0]) == []


# --- RRF -----------------------------------------------------------------------------------------
def test_rrf_item_in_both_rankings_wins() -> None:
    assert reciprocal_rank_fusion([[0, 1, 2, 3], [3]]) == [3, 0, 1, 2]


def test_rrf_k_changes_the_order() -> None:
    # 1, ilk sıralamada 10., ikincide 2. sırada; 0 yalnızca ilkinde 1.
    # k=60: 1/70 + 1/62 > 1/61 → 1 önde. k=0: 1/10 + 1/2 < 1/1 → 0 önde.
    rankings = [[0, 3, 4, 5, 6, 7, 8, 9, 10, 1], [3, 1]]

    fused = reciprocal_rank_fusion(rankings)
    plain = reciprocal_rank_fusion(rankings, k=0)

    assert fused.index(1) < fused.index(0)
    assert plain.index(0) < plain.index(1)


def test_rrf_ties_follow_first_ranking() -> None:
    assert reciprocal_rank_fusion([[0, 1], [1, 0]]) == [0, 1]
    assert reciprocal_rank_fusion([[1, 0], [0, 1]]) == [1, 0]


def test_rrf_with_empty_second_ranking_keeps_first() -> None:
    assert reciprocal_rank_fusion([[2, 0, 1], []]) == [2, 0, 1]


def test_rrf_no_rankings() -> None:
    assert reciprocal_rank_fusion([]) == []
