"""#34 moderasyon testlerinin ortak yardımcıları (`conftest` adıyla import edilemez)."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from fastapi.testclient import TestClient
from httpx import Response

from app.core.llm import LLMResult, LLMUnavailableError

API = "/api/v1"
QUEUE = f"{API}/moderation/queue"
QUESTION = "TCP el sıkışması nasıl yapılır?"
REASON = "Hakaret içeriyor"


@dataclass(frozen=True)
class Target:
    """Bildirilecek öğe; `answer_version` yalnızca cevapta doludur."""

    item_type: str
    item_id: int
    answer_version: int | None = None

    @property
    def key(self) -> tuple[str, int, int | None]:
        return (self.item_type, self.item_id, self.answer_version)


def report(client: TestClient, target: Target, reason: str = REASON) -> Response:
    payload = {"item_type": target.item_type, "item_id": target.item_id, "reason": reason}
    if target.answer_version is not None:
        payload["answer_version"] = target.answer_version
    return client.post(f"{API}/reports", json=payload)


def reported(client: TestClient, target: Target, reason: str = REASON) -> dict:
    response = report(client, target, reason)
    assert response.status_code == 201, response.text
    return response.json()


def queue(client: TestClient, **params: object) -> dict:
    response = client.get(QUEUE, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def keys(page: dict) -> list[tuple[str, int, int | None]]:
    return [(i["item_type"], i["item_id"], i["answer_version"]) for i in page["items"]]


def row_of(client: TestClient, target: Target) -> dict:
    (row,) = [i for i, k in zip(*_rows(client), strict=True) if k == target.key]
    return row


def _rows(client: TestClient) -> tuple[list[dict], list[tuple[str, int, int | None]]]:
    page = queue(client)
    return page["items"], keys(page)


def act(client: TestClient, item_id: int, action: str) -> Response:
    return client.post(f"{API}/moderation/items/{item_id}/{action}")


def removed(client: TestClient, target: Target) -> dict:
    response = act(client, row_of(client, target)["id"], "remove")
    assert response.status_code == 200, response.text
    return response.json()


def dismissed(client: TestClient, target: Target) -> dict:
    response = act(client, row_of(client, target)["id"], "dismiss")
    assert response.status_code == 200, response.text
    return response.json()


def code(response: Response) -> str:
    return response.json()["error"]["code"]


def verdict(
    score: object = 0.9, category: object = "harassment", reason: object = "Hakaret"
) -> str:
    """AI'ın geçerli yanıtı."""
    return json.dumps({"score": score, "category": category, "reason": reason})


class CheckLLM:
    """İçerik kontrolünün sahte LLM servisi (ağ yok)."""

    def __init__(self, reply: str = "JSON değil") -> None:
        self.reply = reply
        self.fails = False
        self.prompts: list[tuple[str, str | None]] = []
        self.before_reply: Callable[[], None] = lambda: None

    def complete(self, prompt: str, *, system: str | None = None) -> LLMResult:
        self.prompts.append((prompt, system))
        self.before_reply()
        if self.fails:
            raise LLMUnavailableError()
        return LLMResult(
            text=self.reply, provider="fake", model="fake-1", input_tokens=3, output_tokens=2
        )
