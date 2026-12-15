"""Uygulama logger'larının INFO satırları yazılır (#252).

uvicorn yalnızca kendi logger'larını (`uvicorn`, `uvicorn.error`, `uvicorn.access`) kurar. Uygulama
kendi yapılandırmasını yapmazsa `app.*` logger'ları kökün WARNING seviyesini devralır ve
`qcache hit`, `LLM çağrısı: … input_tokens=…` gibi INFO satırları hiç yazılmaz.
"""

import io
import logging
from collections.abc import Iterator

import pytest

from app.core.logging import configure_logging
from app.main import create_app


@pytest.fixture
def app_logger() -> Iterator[logging.Logger]:
    """`app` logger'ını yapılandırılmamış hale getirir, testten sonra eski durumunu geri koyar."""
    logger = logging.getLogger("app")
    saved = (logger.handlers[:], logger.level, logger.propagate)
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)
    yield logger
    logger.handlers[:], level, logger.propagate = saved
    logger.setLevel(level)


def test_info_from_an_app_module_is_written(app_logger: logging.Logger) -> None:
    stream = io.StringIO()

    configure_logging(stream=stream)
    logging.getLogger("app.modules.slides.documents").info("qcache hit kind=exact qa_id=%s", 7)

    assert "INFO app.modules.slides.documents: qcache hit kind=exact qa_id=7" in stream.getvalue()


def test_configuring_twice_writes_each_line_once(app_logger: logging.Logger) -> None:
    stream = io.StringIO()

    configure_logging(stream=stream)
    configure_logging(stream=stream)
    logging.getLogger("app.jobs").info("tek satır")

    assert len(app_logger.handlers) == 1
    assert stream.getvalue().count("tek satır") == 1


def test_root_and_third_party_loggers_are_left_alone(app_logger: logging.Logger) -> None:
    root = logging.getLogger()
    httpx = logging.getLogger("httpx")
    before = (root.level, root.handlers[:], httpx.getEffectiveLevel())

    configure_logging(stream=io.StringIO())

    assert (root.level, root.handlers[:], httpx.getEffectiveLevel()) == before
    # pytest'in caplog'u kök logger'dan okur; kayıtlar oraya da ulaşmalı.
    assert app_logger.propagate is True


def test_an_explicit_level_is_not_overridden(app_logger: logging.Logger) -> None:
    app_logger.setLevel(logging.DEBUG)

    configure_logging(stream=io.StringIO())

    assert app_logger.level == logging.DEBUG


def test_create_app_configures_app_logging(app_logger: logging.Logger) -> None:
    create_app()

    assert app_logger.isEnabledFor(logging.INFO)
    assert len(app_logger.handlers) == 1


def test_default_handler_writes_to_the_current_stdout(
    app_logger: logging.Logger, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Railway ve docker compose logları stdout'tan okur. Handler kurulduktan sonra stdout
    # değişirse (pytest'in yakalaması gibi) eski, belki kapanmış akışa değil yenisine yazmalı.
    create_app()
    later_stdout = io.StringIO()
    monkeypatch.setattr("sys.stdout", later_stdout)

    logging.getLogger("app.core.llm").info("LLM çağrısı: provider=%s", "fake")

    assert "INFO app.core.llm: LLM çağrısı: provider=fake" in later_stdout.getvalue()
