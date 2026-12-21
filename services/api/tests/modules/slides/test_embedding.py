"""Embedder'lar: deterministik FakeEmbedder ve lazy import eden SentenceTransformerEmbedder."""

import math
import os
import sys
import threading
import time
import types
from pathlib import Path

import pytest

from app.modules.slides import embedding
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
    # Yükleme `OMP_NUM_THREADS`'i ayarlar; test sonunda eski hâline dönsün.
    monkeypatch.setenv("OMP_NUM_THREADS", "1")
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


# --- #376: iş parçacığı sayısı -------------------------------------------------------------------
@pytest.fixture
def cpu_max(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Sahte cgroup dosyası; sunucunun 48 çekirdeği var (prod'daki durum)."""
    path = tmp_path / "cpu.max"
    monkeypatch.setattr(embedding, "_CPU_MAX_PATH", path)
    monkeypatch.setattr(os, "cpu_count", lambda: 48)
    return path


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("300000 100000\n", 3),  # prod: 3 vCPU
        ("250000 100000\n", 2),  # sınırı aşmamak için aşağı yuvarlanır
        ("50000 100000\n", 1),  # bir çekirdekten az: en az 1
        ("9600000 100000\n", 48),  # kota çekirdek sayısından fazla
        ("max 100000\n", 48),  # sınır yok
        ("", 48),
        ("bozuk içerik", 48),
        ("300000 0\n", 48),
    ],
)
def test_cpu_limit_comes_from_the_cgroup(cpu_max: Path, content: str, expected: int) -> None:
    cpu_max.write_text(content, encoding="utf-8")

    assert embedding.cpu_limit() == expected


def test_cpu_limit_falls_back_to_the_cpu_count(
    cpu_max: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """macOS / Windows'ta cgroup dosyası yoktur."""
    assert embedding.cpu_limit() == 48

    monkeypatch.setattr(os, "cpu_count", lambda: None)
    assert embedding.cpu_limit() == 1


@pytest.mark.parametrize("configured", [None, ""])
def test_model_is_loaded_with_the_cpu_limit(
    fake_sentence_transformers,
    cpu_max: Path,
    monkeypatch: pytest.MonkeyPatch,
    configured: str | None,
) -> None:
    """OpenMP değişkeni kütüphane yüklenirken okunur: import'tan önce ayarlanmış olmalı."""
    seen: list[str | None] = []

    def on_import(name: str) -> type[_FakeModel]:
        if name != "SentenceTransformer":
            raise AttributeError(name)
        seen.append(os.environ.get("OMP_NUM_THREADS"))
        return fake_sentence_transformers

    module = types.ModuleType("sentence_transformers")
    module.__getattr__ = on_import  # `from ... import SentenceTransformer` anında çağrılır
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    monkeypatch.delenv("OMP_NUM_THREADS")
    if configured is not None:  # panelde boş bırakılmış değişken tanımsız sayılır
        monkeypatch.setenv("OMP_NUM_THREADS", configured)
    cpu_max.write_text("300000 100000\n", encoding="utf-8")

    SentenceTransformerEmbedder("m").embed(["a"])

    assert seen == ["3"]


def test_configured_thread_count_is_kept(
    fake_sentence_transformers, cpu_max: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    cpu_max.write_text("300000 100000\n", encoding="utf-8")

    SentenceTransformerEmbedder("m").embed(["a"])

    assert os.environ["OMP_NUM_THREADS"] == "2"


# --- #376: açılıştaki yüklemeyle aynı anda gelen soru --------------------------------------------
def test_concurrent_first_use_loads_the_model_once(
    fake_sentence_transformers, monkeypatch: pytest.MonkeyPatch
) -> None:
    init = fake_sentence_transformers.__init__

    def slow(self: _FakeModel, name: str) -> None:
        time.sleep(0.1)
        init(self, name)

    monkeypatch.setattr(fake_sentence_transformers, "__init__", slow)
    embedder = SentenceTransformerEmbedder("m")
    results: list[list[list[float]]] = []
    threads = [
        threading.Thread(target=lambda: results.append(embedder.embed(["a"]))) for _ in range(4)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert not any(thread.is_alive() for thread in threads)
    assert results == [[[1.0, 0.0]]] * 4
    assert len(fake_sentence_transformers.instances) == 1


def test_failed_load_is_retried_on_the_next_use(
    fake_sentence_transformers, monkeypatch: pytest.MonkeyPatch
) -> None:
    init = fake_sentence_transformers.__init__
    attempts: list[int] = []

    def fail_once(self: _FakeModel, name: str) -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise OSError("model yok")
        init(self, name)

    monkeypatch.setattr(fake_sentence_transformers, "__init__", fail_once)
    embedder = SentenceTransformerEmbedder("m")

    with pytest.raises(OSError):
        embedder.embed(["a"])
    assert embedder.embed(["a"]) == [[1.0, 0.0]]
