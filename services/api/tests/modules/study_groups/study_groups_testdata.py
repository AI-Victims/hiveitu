"""T-05.1 (#19) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

from collections.abc import Callable
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app.modules.users.public import User

API = "/api/v1/study-groups"
COMMUNITIES_API = "/api/v1/communities"
T0 = datetime(2026, 12, 7, 10, 0, 0)

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]


class Clock:
    """Servisin `_now`'ı; testler saati elle ilerletir."""

    def __init__(self) -> None:
        self.now = T0

    def at(self, seconds: int) -> None:
        self.now = T0 + timedelta(seconds=seconds)


def create_group(
    client: TestClient, community_id: int, *, visibility: str = "public", name: str = "Grup"
) -> dict:
    response = client.post(
        API, json={"community_id": community_id, "name": name, "visibility": visibility}
    )
    assert response.status_code == 201, response.text
    return response.json()


def ok(response, status: int = 204) -> None:
    assert response.status_code == status, response.text
