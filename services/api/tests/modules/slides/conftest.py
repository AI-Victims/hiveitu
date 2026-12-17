"""`slides` test fixture'ları: çekirdek (sahte okuyucu, embedder, depo) ve uçlar (#21).

Uç testlerinde AI bağımlılıkları sahtedir ve test boyunca paylaşılır: `FakeEmbedder`,
`InMemoryStore`, sahte PDF okuyucu (`make_pdf`) ve çağrıları sayan `FakeLLM`.
Ders, kullanıcı, üyelik ve moderatör ataması gerçek uçlarla kurulur.
"""

import io
import itertools
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import LLMResult, LLMUnavailableError, StopReason
from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.slides import router as slides_router
from app.modules.slides import service as slides_service
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore
from app.modules.users.public import (
    Role,
    User,
    create_user,
    mark_email_verified,
    set_user_roles,
)


class FakeReader:
    """pypdf.PdfReader yerine: `pages[i].extract_text()`."""

    def __init__(self, texts: list[str]) -> None:
        self.pages = [type("P", (), {"extract_text": lambda self, t=t: t})() for t in texts]


def _reader_for(*texts: str):
    return lambda _stream: FakeReader(list(texts))


@pytest.fixture
def reader_for():
    """`reader_for("sayfa 1", "sayfa 2")` → `pages(..., reader_factory=...)` için sahte okuyucu."""
    return _reader_for


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


# ---------------------------------------------------------------------------
# Endpoint testleri (#21): ders, kullanıcılar, üyelik ve sahte AI bağımlılıkları
# ---------------------------------------------------------------------------
TERM_CODE = "2026-2027-bahar"
_COURSE_ROWS = (
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz",
    "MAT 103E,Matematik I,22001,Zeynep Kaya",
)
_emails = itertools.count(1)

# Sahte PDF biçimi: "%PDF-1.7\n" + sayfalar "\n---\n" ile ayrılmış. "BOZUK" içeren dosya okunamaz.
PDF_HEADER = b"%PDF-1.7\n"
PAGE_BREAK = "\n---\n"


def _make_pdf(*page_texts: str) -> bytes:
    return PDF_HEADER + PAGE_BREAK.join(page_texts).encode()


@pytest.fixture
def make_pdf() -> Callable[..., bytes]:
    """`make_pdf("sayfa 1", "sayfa 2")` → sahte okuyucunun açtığı PDF baytları."""
    return _make_pdf


def fake_pdf_reader(stream: io.BytesIO) -> FakeReader:
    data = stream.read()
    if b"BOZUK" in data:
        raise ValueError("EOF marker not found")
    return FakeReader(data[len(PDF_HEADER) :].decode().split(PAGE_BREAK))


class FakeLLM:
    """`get_llm` yerine: çağrıları sayar, istenirse çöker (NFR-09)."""

    def __init__(self) -> None:
        self.calls = 0
        self.reply = "TCP üç yollu el sıkışma kullanır [Slayt #1]."
        self.fail = False
        self.stop_reason = StopReason.END
        self.max_tokens: list[int | None] = []

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int | None = None
    ) -> LLMResult:
        self.calls += 1
        self.max_tokens.append(max_tokens)
        if self.fail:
            raise LLMUnavailableError()
        return LLMResult(
            text=self.reply,
            provider="fake",
            model="fake-1",
            input_tokens=12,
            output_tokens=7,
            stop_reason=self.stop_reason,
        )


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def courses(db: Session) -> dict[str, int]:
    rows = ["course_code,course_name,crn,instructor", *_COURSE_ROWS]
    data = ("\r\n".join(rows) + "\r\n").encode()
    import_course_csv(db, term_code=TERM_CODE, term_name="2026–2027 Bahar", data=data)
    set_current_term(db, TERM_CODE)
    return {c.code: c.id for c in db.scalars(select(Course))}


@pytest.fixture
def course_id(courses: dict[str, int]) -> int:
    return courses["BLG 101E"]


@pytest.fixture
def make_user(db: Session) -> Callable[..., User]:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"slayt{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
        if roles:
            set_user_roles(db, user.id, roles)
        db.commit()
        db.refresh(user)
        return user

    return _make


@pytest.fixture
def client_for(
    test_app: FastAPI,
    make_actor_client: Callable[[CurrentUser | None], TestClient],
    db: Session,
    store: InMemoryStore,
    embedder: FakeEmbedder,
    fake_llm: FakeLLM,
):
    """O kullanıcı olarak istek atan istemci; AI bağımlılıkları sahte ve testte paylaşılır."""
    test_app.dependency_overrides[get_db] = lambda: db
    test_app.dependency_overrides[slides_service.get_embedder] = lambda: embedder
    test_app.dependency_overrides[slides_service.get_vector_store] = lambda: store
    test_app.dependency_overrides[slides_router.get_reader_factory] = lambda: fake_pdf_reader
    test_app.dependency_overrides[slides_router.get_llm] = lambda: fake_llm

    def _client(user: User | None) -> TestClient:
        if user is None:
            return make_actor_client(None)
        current = CurrentUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=user.role_set,
            session_id=1,
        )
        return make_actor_client(current)

    return _client


@pytest.fixture
def anonymous(client_for) -> TestClient:
    return client_for(None)


@pytest.fixture
def admin(make_user) -> User:
    return make_user(Role.ADMIN, name="Deniz Yönetici")


@pytest.fixture
def as_admin(client_for, admin) -> TestClient:
    return client_for(admin)


@pytest.fixture
def community_id(as_admin, course_id) -> int:
    response = as_admin.get(f"/api/v1/communities/courses/{course_id}")
    assert response.status_code == 200, response.text
    return response.json()["id"]


@pytest.fixture
def member(make_user, client_for, community_id) -> User:
    user = make_user(Role.STUDENT, name="Mert Üye")
    response = client_for(user).put(f"/api/v1/communities/{community_id}/membership")
    assert response.status_code in (200, 204), response.text
    return user


@pytest.fixture
def as_member(client_for, member) -> TestClient:
    return client_for(member)


@pytest.fixture
def outsider(make_user) -> User:
    return make_user(Role.STUDENT, name="Ece Dışarıdan")


@pytest.fixture
def as_outsider(client_for, outsider) -> TestClient:
    return client_for(outsider)


@pytest.fixture
def moderator(make_user, as_admin, community_id) -> User:
    """BLG 101E topluluğuna atanmış moderatör."""
    user = make_user(Role.STUDENT, Role.COMMUNITY_MODERATOR, name="Zeynep Moderatör")
    response = as_admin.put(f"/api/v1/communities/{community_id}/moderators/{user.id}")
    assert response.status_code in (200, 204), response.text
    return user


@pytest.fixture
def as_moderator(client_for, moderator) -> TestClient:
    return client_for(moderator)


@pytest.fixture
def upload():
    """`upload(client, course_id, pdf, title=..., consent=..., filename=...)` → yanıt."""

    def _upload(
        client: TestClient,
        course_id: int,
        pdf: bytes,
        *,
        title: str = "Hafta 3: Taşıma Katmanı",
        consent: str = "true",
        filename: str = "hafta3.pdf",
    ):
        return client.post(
            f"/api/v1/slides/courses/{course_id}/documents",
            data={"title": title, "share_consent": consent},
            files={"file": (filename, pdf, "application/pdf")},
        )

    return _upload
