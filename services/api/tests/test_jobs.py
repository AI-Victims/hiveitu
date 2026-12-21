"""#34 PR 3b: API içindeki periyodik işler (ADR-0012 §2.7). DB ve ağ yok: işler sahtedir."""

import asyncio
import inspect
import logging
import re
import threading
import time
from collections.abc import Callable
from contextlib import nullcontext

import pytest
from fastapi.testclient import TestClient

from app import jobs
from app.core.config import Settings, get_settings
from app.main import create_app


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, env="test", **values)


def _wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline, "süre doldu"
        time.sleep(0.01)


def _run_with(
    monkeypatch: pytest.MonkeyPatch, *periodic: jobs.PeriodicJob, until: Callable[[], bool]
) -> None:
    """Uygulamayı bu işlerle başlatır, koşulu bekler ve kapatır."""
    monkeypatch.setattr(jobs, "periodic_jobs", lambda _settings: list(periodic))
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        _wait_until(until)


# --- Hangi işler ---------------------------------------------------------------------------------
def test_tests_run_without_periodic_jobs() -> None:
    assert get_settings().periodic_jobs_enabled is False


@pytest.mark.parametrize("provider", ["fake", "anthropic"])
def test_no_job_when_disabled(provider: str) -> None:
    settings = _settings(periodic_jobs_enabled=False, llm_primary_provider=provider)

    assert jobs.periodic_jobs(settings) == []


def test_only_the_session_cleanup_with_the_fake_provider() -> None:
    """Sahte yanıt hep geçersizdir: yeniden deneme 5 hakkı boşuna tüketirdi."""
    settings = _settings(
        periodic_jobs_enabled=True,
        llm_primary_provider="fake",
        session_cleanup_interval_seconds=1234,
    )

    assert [(j.name, j.interval_seconds) for j in jobs.periodic_jobs(settings)] == [
        ("session_cleanup", 1234)
    ]


@pytest.mark.parametrize("provider", ["anthropic", "gemini"])
def test_both_jobs_with_a_real_provider(provider: str) -> None:
    settings = _settings(
        periodic_jobs_enabled=True,
        llm_primary_provider=provider,
        session_cleanup_interval_seconds=1234,
        moderation_retry_interval_seconds=567,
    )

    assert [(j.name, j.interval_seconds) for j in jobs.periodic_jobs(settings)] == [
        ("session_cleanup", 1234),
        ("moderation_retry", 567),
    ]


def test_moderation_job_passes_the_stop_signal(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[object] = []
    monkeypatch.setattr(jobs, "retry_checks_once", lambda *, should_stop: seen.append(should_stop))
    settings = _settings(periodic_jobs_enabled=True, llm_primary_provider="anthropic")

    def should_stop() -> bool:
        return True

    jobs.periodic_jobs(settings)[1].run(should_stop)

    assert seen == [should_stop]


def test_cleanup_job_uses_its_own_session(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    class FakeSession:
        def __enter__(self) -> "FakeSession":
            events.append("açıldı")
            return self

        def __exit__(self, *_exc: object) -> None:
            events.append("kapandı")

    monkeypatch.setattr(jobs, "get_sessionmaker", lambda: FakeSession)
    monkeypatch.setattr(jobs, "delete_finished_sessions", lambda _db: events.append("silindi"))
    settings = _settings(periodic_jobs_enabled=True, llm_primary_provider="fake")

    jobs.periodic_jobs(settings)[0].run(lambda: False)

    assert events == ["açıldı", "silindi", "kapandı"]


# --- Döngü ---------------------------------------------------------------------------------------
def test_jobs_run_repeatedly_off_the_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    first: list[bool] = []
    second: list[bool] = []

    def on_event_loop() -> bool:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return False
        return True

    _run_with(
        monkeypatch,
        jobs.PeriodicJob("bir", 0.01, lambda _stop: first.append(on_event_loop())),
        jobs.PeriodicJob("iki", 0.01, lambda _stop: second.append(on_event_loop())),
        until=lambda: len(first) >= 3 and len(second) >= 3,
    )

    assert not any(first + second)


def test_first_run_waits_for_the_interval(monkeypatch: pytest.MonkeyPatch) -> None:
    runs: list[int] = []
    started = time.monotonic()

    _run_with(
        monkeypatch,
        jobs.PeriodicJob("uzun", 3600, lambda _stop: runs.append(1)),
        until=lambda: time.monotonic() - started > 0.3,
    )

    assert runs == []


def test_failed_run_does_not_stop_the_loop(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    runs: list[int] = []

    def fail(_stop: object) -> None:
        runs.append(1)
        raise RuntimeError("params: gizli metin")

    with caplog.at_level(logging.DEBUG, logger="app"):
        _run_with(monkeypatch, jobs.PeriodicJob("hatalı", 0.01, fail), until=lambda: len(runs) >= 3)

    assert "hatalı" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "gizli metin" not in caplog.text


def test_failed_run_is_logged_with_our_own_line(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """#227: `app/` içindeki son satır; hata mesajı ve tam yol yok."""
    runs: list[int] = []

    def fail(_db: object) -> None:
        runs.append(1)
        raise RuntimeError("params: gizli metin")

    monkeypatch.setattr(jobs, "get_sessionmaker", lambda: nullcontext)
    monkeypatch.setattr(jobs, "delete_finished_sessions", fail)

    with caplog.at_level(logging.DEBUG, logger="app"):
        _run_with(
            monkeypatch,
            jobs.PeriodicJob("hatalı", 0.01, jobs._clean_sessions),
            until=lambda: len(runs) >= 2,
        )

    lines, start = inspect.getsourcelines(jobs._clean_sessions)
    [call] = [n for n, line in enumerate(lines, start) if "delete_finished_sessions(" in line]
    messages = {r.getMessage() for r in caplog.records if "başarısız" in r.getMessage()}
    assert messages == {
        f"Periyodik iş başarısız: job=hatalı error=RuntimeError at=app/jobs.py:{call}"
    }
    assert "gizli metin" not in caplog.text


def test_error_outside_the_app_is_logged_with_the_file_name_only() -> None:
    try:
        raise RuntimeError("gizli metin")
    except RuntimeError as exc:
        location = jobs._error_location(exc)

    assert re.fullmatch(r"test_jobs\.py:\d+", location)


def test_runs_of_a_job_do_not_overlap(monkeypatch: pytest.MonkeyPatch) -> None:
    running: list[int] = []
    overlaps: list[int] = []
    finished: list[int] = []

    def slow(_stop: object) -> None:
        running.append(1)
        if len(running) > 1:
            overlaps.append(1)
        time.sleep(0.05)
        running.pop()
        finished.append(1)

    _run_with(monkeypatch, jobs.PeriodicJob("yavaş", 0.001, slow), until=lambda: len(finished) >= 3)

    assert overlaps == []


def test_shutdown_stops_the_running_job_and_the_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    started = threading.Event()
    finished: list[bool] = []

    def until_stopped(should_stop: Callable[[], bool]) -> None:
        started.set()
        deadline = time.monotonic() + 10
        while not should_stop() and time.monotonic() < deadline:
            time.sleep(0.01)
        finished.append(should_stop())

    _run_with(monkeypatch, jobs.PeriodicJob("süren", 0.01, until_stopped), until=started.is_set)
    _wait_until(lambda: bool(finished))
    time.sleep(0.1)

    assert finished == [True]  # durduruldu ve yeni tur başlamadı


def test_app_starts_and_stops_without_jobs() -> None:
    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200


# --- Embedding modelini açılışta ısıtma (#376) ---------------------------------------------------
class _Embedder:
    def __init__(self, embed: Callable[[], object] = lambda: None) -> None:
        self.calls: list[list[str]] = []
        self._embed = embed

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        self._embed()
        return [[1.0] for _ in texts]


@pytest.fixture
def enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prod gibi: işler açık, `[ai]` extra'sı kurulu. Periyodik işlerin kendisi çalışmaz."""
    settings = _settings(periodic_jobs_enabled=True)
    monkeypatch.setattr(jobs, "get_settings", lambda: settings)
    monkeypatch.setattr(jobs, "periodic_jobs", lambda _settings: [])
    monkeypatch.setattr(jobs, "find_spec", lambda _name: object())


@pytest.mark.usefixtures("enabled")
def test_model_is_warmed_up_once_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    embedder = _Embedder()
    monkeypatch.setattr(jobs, "get_embedder", lambda: embedder)

    with TestClient(create_app()):
        _wait_until(lambda: bool(embedder.calls))
        time.sleep(0.05)

    assert len(embedder.calls) == 1


@pytest.mark.usefixtures("enabled")
def test_startup_does_not_wait_for_the_warmup(monkeypatch: pytest.MonkeyPatch) -> None:
    release = threading.Event()
    embedder = _Embedder(lambda: release.wait(timeout=10))
    monkeypatch.setattr(jobs, "get_embedder", lambda: embedder)

    with TestClient(create_app()) as client:
        try:
            _wait_until(lambda: bool(embedder.calls))
            assert client.get("/api/v1/health").status_code == 200
            assert not release.is_set()
        finally:
            release.set()


@pytest.mark.usefixtures("enabled")
def test_failed_warmup_is_logged_and_the_app_stays_up(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def fail() -> None:
        raise OSError("gizli metin")

    embedder = _Embedder(fail)
    monkeypatch.setattr(jobs, "get_embedder", lambda: embedder)

    with caplog.at_level(logging.DEBUG, logger="app"), TestClient(create_app()) as client:
        _wait_until(lambda: "ısıtılamadı" in caplog.text)
        assert client.get("/api/v1/health").status_code == 200

    [record] = [r for r in caplog.records if "ısıtılamadı" in r.getMessage()]
    assert record.levelno == logging.ERROR
    assert "OSError" in record.getMessage()
    assert "gizli metin" not in caplog.text


@pytest.mark.usefixtures("enabled")
@pytest.mark.parametrize("missing", ["setting", "extra"])
def test_no_warmup_when_disabled_or_without_the_ai_extra(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    embedder = _Embedder()
    monkeypatch.setattr(jobs, "get_embedder", lambda: embedder)
    if missing == "setting":
        monkeypatch.setattr(jobs, "get_settings", lambda: _settings(periodic_jobs_enabled=False))
    else:
        monkeypatch.setattr(jobs, "find_spec", lambda _name: None)

    with TestClient(create_app()) as client:
        assert client.get("/api/v1/health").status_code == 200
        time.sleep(0.1)

    assert embedder.calls == []
