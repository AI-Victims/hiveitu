"""Erişim sözleşmesi (Q-06, #46; NFR-01, FR-04): her uç gerçek token'la, doğrudan istekle denenir.

Uçlar uygulamanın OpenAPI şemasından bulunur; yeni modüllerin uçları bu dosya değişmeden
kapsanır:

- `PUBLIC` dışındaki her uç token'sız 401 `UNAUTHORIZED`, bozuk token'la 401 `INVALID_TOKEN`
  döner (F-02 zarfı). Yeni bir açık uç eklemek bu listeye bilinçli bir satır gerektirir.
- Rol isteyen her uçta izinli olmayan her rol 403 `FORBIDDEN` alır, izinli roller rol
  kontrolünden geçer. Beklenen roller `ROLES`'tan, orada olmayan uçlar için `require_roles`'tan
  okunur. `ROLES` sözleşmedir: listedeki bir uçtan rol kontrolü kalkarsa ya da değişirse test
  kırmızı olur. Listede olmayan yeni uçlar başarısız sayılmaz (başkalarının işini kilitlemez).

Kimlik ve rol kontrolü bağımlılıklarda yapılır ve gövde ile yol parametrelerinden önce çalışır;
bu yüzden yol parametrelerine `1` yazılır ve gövde gönderilmez. Kontrolü geçen istek 404 ya da
422 alabilir; burada yalnızca 401/403 almadığı kontrol edilir.
"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from httpx import Response
from integration_support import bearer

from app.main import create_app
from app.modules.auth.public import get_current_user
from app.modules.users.public import Role

A = "/api/v1"

# Token'sız çağrılabilen uçlar. Yeni bir açık uç bilinçli olarak buraya eklenir.
PUBLIC = {
    ("POST", f"{A}/auth/register"),
    ("POST", f"{A}/auth/verify-email"),
    ("POST", f"{A}/auth/resend-verification"),
    ("POST", f"{A}/auth/login"),
    ("POST", f"{A}/auth/refresh"),
    ("POST", f"{A}/auth/handoff/exchange"),
    ("GET", f"{A}/health"),
    # Tarayıcı sekmesi giriş başlığı gönderemez; yetki adresteki 5 dakikalık anahtardadır (#499).
    # Bozuk, süresi dolmuş ve başka türden anahtarın reddi `test_petitions_pdf.py`'de.
    ("GET", f"{A}/petitions/pdf/{{token}}"),
}

# Rol isteyen uçların sözleşmesi (FR-04). Burada olmayan korumalı uçlar her girişli kullanıcıya
# açıktır (modül içindeki kontroller, ör. topluluk üyeliği, modül testlerinde).
STUDENT = frozenset({Role.STUDENT})
ADMIN = frozenset({Role.ADMIN})
ROLES = {
    ("PUT", f"{A}/communities/{{community_id}}/membership"): STUDENT,
    ("PUT", f"{A}/communities/{{community_id}}/moderators/{{user_id}}"): ADMIN,
    ("DELETE", f"{A}/communities/{{community_id}}/moderators/{{user_id}}"): ADMIN,
    ("GET", f"{A}/courses/demands/me"): STUDENT,
    ("PUT", f"{A}/courses/{{course_id}}/demand"): STUDENT,
    ("DELETE", f"{A}/courses/{{course_id}}/demand"): STUDENT,
}

# Çağrısı token'ı geçersiz kılar; izinli rol kontrolünde atlanır (akış testinde denenir).
# Rol token'ları tüm uçlarda paylaşılır: oturumu ya da token'ı bitiren her yeni uç (tüm
# cihazlardan çıkış, şifre değiştirme, hesap silme…) buraya eklenir, yoksa sonraki uçlar
# yanıltıcı 401 alır.
ENDS_SESSION = {("POST", f"{A}/auth/logout")}


@dataclass(frozen=True)
class Operation:
    method: str
    path: str
    roles: frozenset[Role]  # boş: rol istemiyor

    @property
    def url(self) -> str:
        return re.sub(r"\{[^}]+\}", "1", self.path)

    def __str__(self) -> str:
        return f"{self.method} {self.path}"


def _api_routes(routes: Iterable[object]) -> Iterator[APIRoute]:
    """Uygulamadaki tüm `APIRoute`'lar; FastAPI'nin tembel eklenen router'ları dahil."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        nested = getattr(route, "original_router", None) or getattr(route, "router", None)
        if nested is not None and nested is not route:
            yield from _api_routes(getattr(nested, "routes", ()))


def _routes_by_operation_id(app: FastAPI) -> dict[str, APIRoute]:
    """OpenAPI'deki `operationId` → rota; kimlik uygulamanın kendi üreticisiyle hesaplanır."""
    make_id = app.router.generate_unique_id_function
    return {make_id(route): route for route in _api_routes(app.routes)}


def _required_roles(dependant: Dependant) -> tuple[bool, frozenset[Role]]:
    """(giriş istiyor mu, `require_roles` ile istenen roller)."""
    needs_login, roles = False, frozenset[Role]()
    for sub in dependant.dependencies:
        if sub.call is get_current_user:
            needs_login = True
        for cell in getattr(sub.call, "__closure__", None) or ():
            value = cell.cell_contents
            if isinstance(value, frozenset) and value and all(isinstance(r, Role) for r in value):
                roles |= value
        sub_login, sub_roles = _required_roles(sub)
        needs_login, roles = needs_login or sub_login, roles | sub_roles
    return needs_login, roles


def _operations(app: FastAPI) -> list[Operation]:
    routes = _routes_by_operation_id(app)
    operations = []
    for path, methods in app.openapi()["paths"].items():
        for method, spec in methods.items():
            _, roles = _required_roles(routes[spec["operationId"]].dependant)
            operations.append(Operation(method.upper(), path, roles))
    return operations


APP = create_app()
OPERATIONS = _operations(APP)
PROTECTED = [op for op in OPERATIONS if (op.method, op.path) not in PUBLIC]


def _call(api: TestClient, op: Operation, headers: dict[str, str] | None = None) -> Response:
    return api.request(op.method, op.url, headers=headers)


def _is_error(response: Response, status: int, code: str) -> bool:
    if response.status_code != status:
        return False
    error = response.json().get("error", {})
    return error.get("code") == code and bool(error.get("message"))


def _expected_roles(op: Operation) -> frozenset[Role]:
    return ROLES.get((op.method, op.path), op.roles)


# --- Keşfin kendisi: boş bir liste testleri anlamsız yeşil yapmasın ---------------------------
def test_discovery_sees_every_operation_and_the_role_checks() -> None:
    assert len(OPERATIONS) >= len(PUBLIC) + len(ROLES)
    assert {(op.method, op.path) for op in OPERATIONS} >= PUBLIC
    assert any(op.roles for op in OPERATIONS), "require_roles hiçbir uçta bulunamadı"


def test_every_operation_is_public_or_needs_login() -> None:
    routes = _routes_by_operation_id(APP)
    wrong = []
    for path, methods in APP.openapi()["paths"].items():
        for method, spec in methods.items():
            needs_login, _ = _required_roles(routes[spec["operationId"]].dependant)
            if needs_login == ((method.upper(), path) in PUBLIC):
                wrong.append(f"{method.upper()} {path}")
    assert wrong == [], "PUBLIC listesi ile uçların giriş kontrolü uyuşmuyor"


# --- 401: token yok ya da geçersiz -------------------------------------------------------------
def test_protected_operations_reject_a_missing_token(api: TestClient) -> None:
    wrong = [
        f"{op} → {r.status_code}"
        for op in PROTECTED
        if not _is_error(r := _call(api, op), 401, "UNAUTHORIZED")
    ]
    assert wrong == []


def test_protected_operations_reject_an_invalid_token(api: TestClient) -> None:
    headers = bearer("bozuk.token.degeri")
    wrong = [
        f"{op} → {r.status_code}"
        for op in PROTECTED
        if not _is_error(r := _call(api, op, headers), 401, "INVALID_TOKEN")
    ]
    assert wrong == []


def test_public_operations_do_not_ask_for_a_token(api: TestClient) -> None:
    public = [op for op in OPERATIONS if (op.method, op.path) in PUBLIC]
    assert [f"{op} → 401" for op in public if _call(api, op).status_code == 401] == []


# --- 403: rol ---------------------------------------------------------------------------------
def test_role_contract_matches_the_code() -> None:
    """`ROLES`'taki her uç kodda var ve aynı rolleri istiyor (kontrol kalkmamış, değişmemiş)."""
    found = {(op.method, op.path): op.roles for op in OPERATIONS}
    # Yolu değişen ya da kaldırılan bir uç sessizce atlanmasın: sözleşme kaybolmuş olur.
    missing = set(ROLES) - found.keys()
    assert not missing, missing
    assert {key: found[key] for key in ROLES} == ROLES


def test_roles_without_permission_are_forbidden(api: TestClient, tokens: dict[Role, str]) -> None:
    wrong = []
    for op in PROTECTED:
        allowed = _expected_roles(op)
        for role in Role:
            if allowed and role not in allowed:
                response = _call(api, op, bearer(tokens[role]))
                if not _is_error(response, 403, "FORBIDDEN"):
                    wrong.append(f"{op} as {role} → {response.status_code}")
    assert wrong == []


def test_permitted_roles_pass_the_login_and_role_checks(
    api: TestClient, tokens: dict[Role, str]
) -> None:
    wrong = []
    for op in PROTECTED:
        if (op.method, op.path) in ENDS_SESSION:
            continue
        allowed = _expected_roles(op) or frozenset(Role)
        for role in allowed:
            response = _call(api, op, bearer(tokens[role]))
            if response.status_code == 401 or _is_error(response, 403, "FORBIDDEN"):
                wrong.append(f"{op} as {role} → {response.status_code}")
    assert wrong == []
