"""Embedder'lar: deterministik FakeEmbedder ve lazy import eden SentenceTransformerEmbedder."""

import math
import sys
import types

import pytest

from app.modules.slides.embedding import FakeEmbedder, SentenceTransformerEmbedder


def _cos(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_fake_embedder_is_deterministic_and_normalized() -> None:
    first = FakeEmbedder().embed(["TCP el sıkışması", "UDP"])
    second = FakeEmbedder().embed(["TCP el sıkışması", "UDP"])

    assert first == second
    assert all(math.isclose(_cos(v, v), 1.0) for v in first)


def test_fake_embedder_scores_shared_words_higher() -> None:
    query, related, unrelated = FakeEmbedder().embed(
        ["tcp el sıkışması nedir", "TCP el sıkışması üç adımdır", "veritabanı normal formlar"]
    )

    assert _cos(query, related) > 0.35
    assert _cos(query, related) > _cos(query, unrelated)


def test_fake_embedder_handles_text_without_words() -> None:
    (vector,) = FakeEmbedder().embed(["..."])

    assert all(x == 0.0 for x in vector)


class _FakeModel:
    instances: list["_FakeModel"] = []

    def __init__(self, name: str) -> None:
        self.name = name
        self.calls: list[tuple[list[str], dict]] = []
        _FakeModel.instances.append(self)

    def encode(self, texts: list[str], **kwargs):
        self.calls.append((texts, kwargs))
        return [[1.0, 0.0] for _ in texts]


@pytest.fixture
def fake_sentence_transformers(monkeypatch: pytest.MonkeyPatch) -> type[_FakeModel]:
    _FakeModel.instances = []
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = _FakeModel
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    return _FakeModel


def test_sentence_transformer_loads_model_lazily_once(fake_sentence_transformers) -> None:
    embedder = SentenceTransformerEmbedder("some/model")
    assert fake_sentence_transformers.instances == []

    assert embedder.embed(["a", "b"]) == [[1.0, 0.0], [1.0, 0.0]]
    embedder.embed(["c"])

    (model,) = fake_sentence_transformers.instances
    assert model.name == "some/model"
    assert model.calls[0][1]["normalize_embeddings"] is True


def test_sentence_transformer_defaults_to_configured_model(fake_sentence_transformers) -> None:
    SentenceTransformerEmbedder().embed(["a"])

    (model,) = fake_sentence_transformers.instances
    assert model.name == "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def test_sentence_transformer_accepts_numpy_like_output(
    fake_sentence_transformers, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Array(list):
        def tolist(self) -> list:
            return [list(row) for row in self]

    monkeypatch.setattr(
        fake_sentence_transformers, "encode", lambda self, texts, **kw: _Array([[0.5, 0.5]])
    )

    assert SentenceTransformerEmbedder("m").embed(["a"]) == [[0.5, 0.5]]
