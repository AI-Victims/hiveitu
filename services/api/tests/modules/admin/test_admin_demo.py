"""T-09.3 (#190): admin bir hesabı demo hesabı olarak işaretler (FR-35, ADR-0010 §4).

Bayrak kullanıcı hesabında durur; deploy gerekmeden eklenip kaldırılır. 401/403 denemeleri
`test_admin_access.py`'de, bayrağın check-in'e etkisi `tests/modules/badges/test_demo_mode.py`'de.
"""

import pytest
from admin_testdata import ADMIN_API, error

USERS = f"{ADMIN_API}/users"


def _set_demo(api, admin, user_id: int, payload: object):
    return api.put(f"{USERS}/{user_id}/demo", json=payload, headers=admin.headers)


def test_admin_marks_and_unmarks_a_demo_account(api, admin, sign_in) -> None:
    person = sign_in(name="Demo Sunucu")

    marked = _set_demo(api, admin, person.id, {"is_demo": True})

    assert marked.status_code == 200, marked.text
    assert (marked.json()["id"], marked.json()["is_demo"]) == (person.id, True)
    shown = api.get(f"{USERS}/{person.id}", headers=admin.headers).json()
    assert shown["is_demo"] is True

    unmarked = _set_demo(api, admin, person.id, {"is_demo": False})

    assert unmarked.status_code == 200
    assert unmarked.json()["is_demo"] is False
    assert api.get(f"{USERS}/{person.id}", headers=admin.headers).json()["is_demo"] is False


def test_setting_the_same_value_again_is_not_an_error(api, admin, sign_in) -> None:
    person = sign_in()

    for _ in range(2):
        response = _set_demo(api, admin, person.id, {"is_demo": True})
        assert (response.status_code, response.json()["is_demo"]) == (200, True)


def test_new_accounts_are_not_demo(api, admin, sign_in) -> None:
    person = sign_in()

    listed = api.get(USERS, params={"q": person.email}, headers=admin.headers).json()

    assert [user["is_demo"] for user in listed["items"]] == [False]


def test_unknown_user_is_not_found(api, admin) -> None:
    assert error(_set_demo(api, admin, 2_000_000_000, {"is_demo": True})) == (
        404,
        "USER_NOT_FOUND",
    )


@pytest.mark.parametrize(
    "payload",
    [{}, {"is_demo": None}, {"is_demo": "evet"}, {"is_demo": 1}, {"is_demo": True, "x": 1}],
)
def test_invalid_body_is_rejected(api, admin, sign_in, payload) -> None:
    person = sign_in()

    assert error(_set_demo(api, admin, person.id, payload)) == (422, "VALIDATION_ERROR")
    assert api.get(f"{USERS}/{person.id}", headers=admin.headers).json()["is_demo"] is False
