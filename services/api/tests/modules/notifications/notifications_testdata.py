"""Bildirim testlerinin ortak tipleri ve saati (`conftest.py` ve test dosyaları kullanır).

`conftest` adı her test klasöründe aynı olduğu için doğrudan import edilmez; ortak şeyler
burada durur (`courses_testdata.py` ile aynı düzen).
"""

from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.users.public import User

API = "/api/v1/notifications"
T0 = datetime(2026, 12, 7, 10, 0, 0)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]


class Clock:
    """`service._now` yerine geçer; `advance` ile ilerler (naive UTC, saniye hassasiyeti)."""

    def __init__(self, start: datetime) -> None:
        self.now = start

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: int = 1) -> datetime:
        self.now += timedelta(seconds=seconds)
        return self.now
