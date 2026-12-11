"""T-04.1 (#17) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.modules.users.public import User

API = "/api/v1/petitions"
NOTIFICATIONS_API = "/api/v1/notifications"

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]
SetThreshold = Callable[[int | None], None]


def unoffered(code: str = "BLG 999E", name: str = "Kuantum Hesaplama", **extra: object) -> dict:
    """Açılmayan ders dilekçesinin isteği (FR-13)."""
    return {
        "type": "unoffered_course",
        "course_code": code,
        "course_name": name,
        "title": f"{code} açılsın",
        "body": "Bu ders bölümde hiç açılmadı; mezuniyet için gerekli.",
        **extra,
    }


def catalog(course_id: int, kind: str = "quota_increase", **extra: object) -> dict:
    """Katalog dersi için kontenjan artırma ya da yeni şube dilekçesinin isteği (FR-13)."""
    return {
        "type": kind,
        "course_id": course_id,
        "title": "Kontenjan artırılsın",
        "body": "Kontenjan ilk gün doldu; 40 kişi açıkta kaldı.",
        **extra,
    }


def create(client: TestClient, payload: dict) -> dict:
    response = client.post(API, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def sign(client: TestClient, petition_id: int) -> dict:
    response = client.put(f"{API}/{petition_id}/signature")
    assert response.status_code == 200, response.text
    return response.json()


def withdraw(client: TestClient, petition_id: int) -> None:
    response = client.delete(f"{API}/{petition_id}/signature")
    assert response.status_code == 204, response.text


def detail(client: TestClient, petition_id: int) -> dict:
    response = client.get(f"{API}/{petition_id}")
    assert response.status_code == 200, response.text
    return response.json()


def error_code(response) -> str:
    return response.json()["error"]["code"]


def petition_notifications(client: TestClient) -> list[tuple[str, str, int, object]]:
    """Kullanıcının dilekçe bildirimleri: (olay, hedef türü, hedef, olayı yapan)."""
    response = client.get(NOTIFICATIONS_API)
    assert response.status_code == 200, response.text
    return [
        (n["event_type"], n["target_type"], n["target_id"], n["actor"])
        for n in response.json()["items"]
        if n["event_type"].startswith("petition_")
    ]
