"""API sürecindeki periyodik işler (ADR-0012 §2.7, ADR-0013 §3.6) ve model ısıtması (#376).

Her iş, FastAPI `lifespan`'inde başlayıp biten bir `asyncio` döngüsüdür: önce aralığı bekler, sonra
işi ayrı bir iş parçacığında çalıştırır. Deploy sırasında eski ve yeni sürüm kısa süre birlikte
çalışabilir; bu yüzden her iş iki kopyayla da doğru sonuç vermelidir.

`app/core` özellik modüllerini import edemez; bu dosya o yüzden burada.
"""

import asyncio
import logging
import threading
import time
import traceback
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path

from fastapi import FastAPI

from app.core.config import Settings, get_settings
from app.db.session import get_sessionmaker
from app.modules.auth.public import delete_finished_sessions
from app.modules.moderation.public import retry_checks_once
from app.modules.slides.public import get_embedder

logger = logging.getLogger(__name__)

_APP_DIR = Path(__file__).resolve().parent

# Uygulama kapanıyorsa `True` döner; uzun süren iş buna bakıp erken biter.
ShouldStop = Callable[[], bool]


@dataclass(frozen=True)
class PeriodicJob:
    name: str
    interval_seconds: float
    run: Callable[[ShouldStop], object]


def _clean_sessions(_should_stop: ShouldStop) -> None:
    with get_sessionmaker()() as db:
        delete_finished_sessions(db)


def _retry_checks(should_stop: ShouldStop) -> None:
    retry_checks_once(should_stop=should_stop)


def periodic_jobs(settings: Settings) -> list[PeriodicJob]:
    """Bu ayarlarla çalışacak işler."""
    if not settings.periodic_jobs_enabled:
        return []
    jobs = [
        PeriodicJob("session_cleanup", settings.session_cleanup_interval_seconds, _clean_sessions)
    ]
    # Sahte sağlayıcının yanıtı hep geçersizdir: içerikler deneme haklarını boşuna tüketirdi.
    if settings.llm_primary_provider != "fake":
        jobs.append(
            PeriodicJob(
                "moderation_retry", settings.moderation_retry_interval_seconds, _retry_checks
            )
        )
    return jobs


def _error_location(exc: BaseException) -> str:
    """Hatanın geçtiği son `app/` satırı (`app/…/x.py:12`); DB hatasında en son satır sürücünündür.

    `app/` satırı yoksa en son satır, yalnızca dosya adıyla. Aynısı `moderation/checks.py`'de var.
    """
    frames = traceback.extract_tb(exc.__traceback__)
    for frame in reversed(frames):
        path = Path(frame.filename)
        if path.is_relative_to(_APP_DIR):
            return f"{path.relative_to(_APP_DIR.parent).as_posix()}:{frame.lineno}"
    return f"{Path(frames[-1].filename).name}:{frames[-1].lineno}"


async def _loop(job: PeriodicJob, should_stop: ShouldStop) -> None:
    while True:
        await asyncio.sleep(job.interval_seconds)
        try:
            await asyncio.to_thread(job.run, should_stop)
        except Exception as exc:
            # Yalnızca hata türü ve yeri: DB hatasının mesajı parametreleri taşır.
            logger.error(
                "Periyodik iş başarısız: job=%s error=%s at=%s",
                job.name,
                type(exc).__name__,
                _error_location(exc),
            )


def _warmup_enabled(settings: Settings) -> bool:
    """Arka plan işleri kapalıysa (test, yerel) ya da `[ai]` extra'sı yoksa (CI) ısıtma yapılmaz."""
    return settings.periodic_jobs_enabled and find_spec("sentence_transformers") is not None


async def _warm_up_embedder() -> None:
    """Embedding modelini bir kez yükler; deploy sonrası ilk soru yüklemeyi beklemesin (NFR-04).

    Hata ölümcül değildir: model yüklenmemiş kalır, ilk soru yüklemeyi yeniden dener.
    """
    started = time.monotonic()
    try:
        await asyncio.to_thread(get_embedder().embed, ["ısınma"])
    except Exception as exc:
        logger.error(
            "Embedding modeli ısıtılamadı: error=%s at=%s",
            type(exc).__name__,
            _error_location(exc),
        )
    else:
        logger.info("Embedding modeli hazır: seconds=%.1f", time.monotonic() - started)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    stopping = threading.Event()
    settings = get_settings()
    tasks = [
        asyncio.create_task(_loop(job, stopping.is_set), name=job.name)
        for job in periodic_jobs(settings)
    ]
    if _warmup_enabled(settings):
        # Beklenmez: healthcheck model yüklenirken de yanıt verir.
        tasks.append(asyncio.create_task(_warm_up_embedder(), name="embedding_warmup"))
    try:
        yield
    finally:
        # İptal döngüyü bitirir ama süren iş parçacığını durduramaz; ona `stopping` haber verir.
        stopping.set()
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
