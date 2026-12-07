"""Metin vektörleştirme (ADR-0005).

`SentenceTransformerEmbedder` gerçek modeli (`settings.embedding_model`) ilk kullanımda yükler;
`sentence_transformers` (`[ai]` extra'sı, torch) yalnızca o anda import edilir.
`FakeEmbedder` testler için ağsız ve deterministiktir.
"""

import hashlib
import math
import re
from typing import Any, Protocol

from app.core.config import get_settings

_FAKE_DIMENSIONS = 1024  # az çakışma: farklı kelimeler nadiren aynı boyuta düşer
_WORD = re.compile(r"\w+")


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Her metin için birim uzunlukta bir vektör döner (kosinüs = iç çarpım)."""
        ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._load().encode(texts, normalize_embeddings=True)
        if hasattr(vectors, "tolist"):
            vectors = vectors.tolist()
        return [list(map(float, v)) for v in vectors]


class FakeEmbedder:
    """Kelime torbası + sabit hash: ortak kelimesi çok olan metinler daha benzer çıkar."""

    def __init__(self, dimensions: int = _FAKE_DIMENSIONS) -> None:
        self.dimensions = dimensions

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for word in _WORD.findall(text.lower()):
            digest = hashlib.sha256(word.encode()).digest()
            vector[int.from_bytes(digest[:4], "big") % self.dimensions] += 1.0
        norm = math.sqrt(sum(x * x for x in vector))
        return [x / norm for x in vector] if norm else vector

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]
