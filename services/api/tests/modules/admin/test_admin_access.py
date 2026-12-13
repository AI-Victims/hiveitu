"""T-12.1 (#34): tüm `/api/v1/admin/*` uçları yalnızca `admin` rolüne açıktır (FR-43, NFR-01)."""

import pytest
from admin_testdata import ADMIN_API, ROWS, TERM_CODE, TERM_NAME, error, make_csv

from app.main import create_app
from app.modules.users.public import Role

# Her uç geçerli bir istekle denenir: 401/403 gövde doğrulamasından gelmesin.
REQUESTS: dict[tuple[str, str], dict] = {
    ("GET", "/users"): {},
    ("GET", "/users/{user_id}"): {},
    ("PUT", "/users/{user_id}/roles"): {"json": {"roles": ["student", "admin"]}},
    ("PUT", "/users/{user_id}/status"): {"json": {"status": "active"}},
    ("PUT", "/users/{user_id}/demo"): {"json": {"is_demo": True}},
    ("POST", "/courses/import"): {
        "data": {"term_code": TERM_CODE, "term_name": TERM_NAME},
        "files": {"file": ("dersler.csv", make_csv(*ROWS), "text/csv")},
    },
    ("PUT", "/terms/current"): {"json": {"term_code": TERM_CODE}},
    ("GET", "/petition-threshold"): {},
    ("PUT", "/petition-threshold"): {"json": {"threshold": 5}},
}


def _call(api, operation: tuple[str, str], user_id: int = 1, **kwargs):
    method, path = operation
    url = ADMIN_API + path.format(user_id=user_id)
    return api.request(method, url, **REQUESTS[operation], **kwargs)


def test_every_admin_operation_is_covered_here() -> None:
    """Yeni bir admin ucu bu listeye girmeden (yani 401/403 denenmeden) eklenemesin."""
    paths = create_app().openapi()["paths"]
    found = {
        (method.upper(), path.removeprefix(ADMIN_API))
        for path, methods in paths.items()
        if path.startswith(f"{ADMIN_API}/")
        for method in methods
    }
    assert found == set(REQUESTS)


@pytest.mark.parametrize("operation", REQUESTS, ids=" ".join)
def test_login_is_required(api, operation) -> None:
    assert error(_call(api, operation)) == (401, "UNAUTHORIZED")


@pytest.mark.parametrize("operation", REQUESTS, ids=" ".join)
def test_other_roles_are_forbidden(api, sign_in, operation) -> None:
    for role in (Role.STUDENT, Role.COMMUNITY_MODERATOR, Role.CLUB_REPRESENTATIVE):
        person = sign_in(role)
        # Kendi hesabı üzerinde: ör. öğrenci kendine admin rolü veremez.
        response = _call(api, operation, user_id=person.id, headers=person.headers)
        assert error(response) == (403, "FORBIDDEN"), role
