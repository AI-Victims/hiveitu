"""T-02 (courses) test fixture'ları.

- `load_term(rows, ...)`: dönemi CSV ile yükler ve (varsayılan) güncel dönem yapar.
- `api`: test DB oturumuna (`db`) bağlı, giriş yapmış bir öğrenci olarak istek atan istemci.
  Kimliksiz istekler için kök `client` fixture'ı kullanılır.
Ortak veri ve `make_csv`: `courses_testdata.py`.
"""

from collections.abc import Callable, Sequence

import pytest
from courses_testdata import CATALOG_ROWS, TERM_CODE, TERM_NAME, make_csv
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.main import create_app
from app.modules.auth.public import CurrentUser, get_current_user
from app.modules.courses.public import CourseImportReport, import_course_csv, set_current_term
from app.modules.users.public import Role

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
def api(db: Session) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=1,
        email="ogrenci@itu.edu.tr",
        full_name="Öğrenci",
        roles=frozenset({Role.STUDENT}),
        session_id=1,
    )
    return TestClient(app)
