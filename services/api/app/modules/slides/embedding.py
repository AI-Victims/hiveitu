"""Metin vektörleştirme (ADR-0005).

`SentenceTransformerEmbedder` gerçek modeli (`settings.embedding_model`) ilk kullanımda yükler;
`sentence_transformers` (`[ai]` extra'sı, torch) yalnızca o anda import edilir.
`FakeEmbedder` testler için ağsız ve deterministiktir.

Torch varsayılan olarak sunucunun çekirdek sayısı kadar iş parçacığı açar, konteynerin CPU sınırına
bakmaz. Prod'da (3 vCPU, 48 çekirdekli sunucu) bu yüzden tek bir embedding 18 sn sürüyordu (#376).
"""

import hashlib
import math
import os
import re
import threading
from pathlib import Path
from typing import Any, Protocol

from app.core.config import get_settings

_FAKE_DIMENSIONS = 1024  # az çakışma: farklı kelimeler nadiren aynı boyuta düşer
_WORD = re.compile(r"\w+")
_CPU_MAX_PATH = Path("/sys/fs/cgroup/cpu.max")  # cgroup v2: "<kota | max> <periyot>"


def cpu_limit() -> int:
    """Konteynerin CPU sınırı (aşağı yuvarlanır, en az 1); sınır okunamıyorsa çekirdek sayısı."""
    cores = os.cpu_count() or 1
    try:
        quota, period = _CPU_MAX_PATH.read_text(encoding="utf-8").split()
        return min(cores, max(1, int(quota) // int(period)))
    except (OSError, ValueError, ZeroDivisionError):  # dosya yok, "max" ya da beklenmeyen içerik
        return cores


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Her metin için birim uzunlukta bir vektör döner (kosinüs = iç çarpım)."""
        ...


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or get_settings().embedding_model
        self._model: Any = None
        # Açılıştaki ısıtma sürerken gelen soru modeli ikinci kez yüklemesin, bitmesini beklesin.
        self._load_lock = threading.Lock()

    def _load(self) -> Any:
        with self._load_lock:
            if self._model is None:
                # OpenMP bunu kütüphane yüklenirken okur: torch import edilmeden önce ayarlanmalı.
                # Elle verilmiş değer (Railway değişkeni) korunur.
                if not os.environ.get("OMP_NUM_THREADS"):
                    os.environ["OMP_NUM_THREADS"] = str(cpu_limit())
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
