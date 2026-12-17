"""T-02 (courses) test fixture'ları.

- `load_term(rows, ...)`: dönemi CSV ile yükler ve (varsayılan) güncel dönem yapar.
- `make_user(roles=...)` ve `client_for(user)`: veritabanında gerçek kullanıcı ve onun adına
  istek atan istemci (talepler `users.id`'ye bağlıdır, #91).
- `api`: test DB oturumuna (`db`) bağlı, giriş yapmış bir öğrenci olarak istek atan istemci.
  Kimliksiz istekler için kök `client` fixture'ı kullanılır.
Ortak veri ve `make_csv`: `courses_testdata.py`.
"""

import itertools
from collections.abc import Callable, Sequence

import pytest
from courses_testdata import CATALOG_ROWS, TERM_CODE, TERM_NAME, make_csv
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.courses.public import CourseImportReport, import_course_csv, set_current_term
from app.modules.users.public import Role, User, create_user, set_user_roles

LoadTerm = Callable[..., CourseImportReport]


@pytest.fixture
def load_term(db: Session) -> LoadTerm:
    def _load(
        rows: Sequence[Sequence[str]] = CATALOG_ROWS,
        *,
        term_code: str = TERM_CODE,
        term_name: str = TERM_NAME,
        current: bool = True,
    ) -> CourseImportReport:
        report = import_course_csv(
            db, term_code=term_code, term_name=term_name, data=make_csv(rows)
        )
        if current:
            set_current_term(db, term_code)
        return report

    return _load


@pytest.fixture
def make_user(db: Session) -> Callable[..., User]:
    """Veritabanında gerçek bir kullanıcı açar (talepler `users.id`'ye bağlı, #91)."""
    counter = itertools.count(1)

    def _make(*, roles: Sequence[Role] = (Role.STUDENT,)) -> User:
        n = next(counter)
        user = create_user(
            db, email=f"talep{n}@itu.edu.tr", full_name=f"Öğrenci {n}", password_hash="x"
        )
        if set(roles) != {Role.STUDENT}:
            user = set_user_roles(db, user.id, roles)
        db.commit()
        return user

    return _make


@pytest.fixture
def client_for(
    test_app: FastAPI,
    make_actor_client: Callable[[CurrentUser | None], TestClient],
    db: Session,
) -> Callable[[User], TestClient]:
    """Verilen kullanıcı olarak istek atan istemci (rolleri kullanıcının rolleri)."""
    test_app.dependency_overrides[get_db] = lambda: db

    def _client(user: User) -> TestClient:
        return make_actor_client(
            CurrentUser(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                roles=user.role_set,
                session_id=1,
            )
        )

    return _client


@pytest.fixture
def api(
    test_app: FastAPI,
    make_actor_client: Callable[[CurrentUser | None], TestClient],
    db: Session,
) -> TestClient:
    test_app.dependency_overrides[get_db] = lambda: db
    return make_actor_client(
        CurrentUser(
            id=1,
            email="ogrenci@itu.edu.tr",
            full_name="Öğrenci",
            roles=frozenset({Role.STUDENT}),
            session_id=1,
        )
    )
