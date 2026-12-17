"""#34 PR 2 (bildirme ve kuyruk) test fixture'ları.

İki topluluk vardır: BLG 101E (`community_id`) ve MAT 103E (`other_community_id`). İçerik ve
üyelik gerçek uçlarla kurulur; asistan cevabı için PDF okuyucu, embedder, vektör deposu ve LLM
sahtedir.

- `author`: BLG'deki başlık ve yorumun yazarı. `reporter`, `second`: BLG'nin diğer üyeleri.
- `moderator`: yalnızca BLG'ye, `other_moderator`: yalnızca MAT'a atanmış moderatör.
- `outsider`: hiçbir topluluğun üyesi değil.
- `clock.at(n)`: moderasyonun saatini T0 + n saniyeye alır.
- `check_llm`: içerik kontrolünün (FR-41) sahte AI'ı. Varsayılan yanıtı geçersizdir: kontrolü
  konu almayan testlerde içerik `unchecked` olur.
"""

import itertools
from collections.abc import Callable
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from moderation_testdata import API, QUESTION, CheckLLM, Target
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import LLMResult
from app.db.session import get_db
from app.modules.auth.public import CurrentUser
from app.modules.communities import router as communities_router
from app.modules.courses.models import Course
from app.modules.courses.public import import_course_csv, set_current_term
from app.modules.moderation import checks, service
from app.modules.moderation.models import ModerationCheck
from app.modules.slides import router as slides_router
from app.modules.slides import service as slides_service
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore
from app.modules.users.public import Role, User, create_user, mark_email_verified, set_user_roles

T0 = datetime(2026, 12, 13, 10, 0, 0)
_CSV = (
    "course_code,course_name,crn,instructor\r\n"
    "BLG 101E,Bilgisayar Mühendisliğine Giriş,21345,Ayşe Yılmaz\r\n"
    "MAT 103E,Matematik I,22001,Zeynep Kaya\r\n"
)
_emails = itertools.count(1)


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def at(self, seconds: int) -> None:
        self.now = T0 + timedelta(seconds=seconds)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(service, "_now", lambda: clock.now)
    monkeypatch.setattr(checks, "_now", lambda: clock.now)
    return clock


class CheckSessions:
    """Kontrolün kendi oturumları; test transaction'ına bağlıdır ve sonunda geri alınır."""

    def __init__(self, db: Session) -> None:
        self.connection = db.connection()
        db.commit()  # `connection()` transaction açtı
        self.opened: list[Session] = []

    def __call__(self) -> Session:
        own = Session(
            bind=self.connection,
            join_transaction_mode="create_savepoint",
            autoflush=False,
            expire_on_commit=False,
        )
        self.opened.append(own)
        return own


@pytest.fixture
def check_sessions(db: Session, monkeypatch: pytest.MonkeyPatch) -> CheckSessions:
    sessions = CheckSessions(db)
    monkeypatch.setattr(checks, "get_sessionmaker", lambda: sessions)
    return sessions


@pytest.fixture
def check_llm(monkeypatch: pytest.MonkeyPatch) -> CheckLLM:
    llm = CheckLLM()
    monkeypatch.setattr(checks, "get_llm_service", lambda: llm)
    return llm


@pytest.fixture
def no_task(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """Kontrol başlatılır ama çalışmaz; istekten hemen sonraki durum görülür."""
    started: list[tuple[str, int]] = []
    monkeypatch.setattr(
        communities_router,
        "check_and_flag_content",
        lambda item_type, item_id: started.append((item_type, item_id)),
    )
    return started


@pytest.fixture
def check_of(db):
    """Öğenin kontrol satırı, veritabanındaki son hâliyle (yoksa `None`)."""

    def _check(target: Target) -> ModerationCheck | None:
        return db.scalars(
            select(ModerationCheck)
            .filter_by(item_type=target.item_type, item_id=target.item_id)
            .execution_options(populate_existing=True)
        ).one_or_none()

    return _check


@pytest.fixture
def full_slots():
    """Bütün kontrol yerleri dolu; dönen fonksiyon onları geri verir."""
    with ExitStack() as held:
        taken = [
            held.enter_context(checks._check_slots.try_slot())
            for _ in range(checks.MAX_CONCURRENT_CHECKS)
        ]
        assert all(taken)
        yield held.close


class FakeLLM:
    def __init__(self) -> None:
        self.calls = 0
        self.reply = "İlk cevap [Slayt #2]."

    def complete(
        self, prompt: str, *, system: str | None = None, max_tokens: int | None = None
    ) -> LLMResult:
        self.calls += 1
        return LLMResult(
            text=self.reply, provider="fake", model="fake-1", input_tokens=1, output_tokens=1
        )


@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()


def _fake_pdf_reader(_stream: object) -> object:
    page = type("Page", (), {"extract_text": lambda self: "TCP üç yollu el sıkışması kullanır"})
    return type("Reader", (), {"pages": [page(), page()]})()


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> InMemoryStore:
    store = InMemoryStore()
    # `delete_answer_vector` varsayılan depoyu kullanır; test Chroma'ya gitmesin.
    monkeypatch.setattr(slides_service, "get_vector_store", lambda: store)
    return store


@pytest.fixture
def client_for(
    test_app: FastAPI,
    make_actor_client: Callable[[CurrentUser | None], TestClient],
    db: Session,
    store: InMemoryStore,
    fake_llm: FakeLLM,
    check_sessions,
    check_llm,
):
    embedder = FakeEmbedder()
    test_app.dependency_overrides[get_db] = lambda: db
    # `Depends` modül yüklenirken özgün fonksiyonu yakaladı: anahtar router'daki nesnedir.
    test_app.dependency_overrides[slides_service.get_embedder] = lambda: embedder
    test_app.dependency_overrides[slides_router.get_vector_store] = lambda: store
    test_app.dependency_overrides[slides_router.get_reader_factory] = lambda: _fake_pdf_reader
    test_app.dependency_overrides[slides_router.get_llm] = lambda: fake_llm

    def _client(user: User) -> TestClient:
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
def make_user(db: Session) -> Callable[..., User]:
    def _make(*roles: Role, name: str = "Öğrenci") -> User:
        user = create_user(
            db, email=f"moderasyon{next(_emails)}@itu.edu.tr", full_name=name, password_hash="x"
        )
        mark_email_verified(db, user, at=datetime.now(UTC))
        set_user_roles(db, user.id, roles or (Role.STUDENT,))
        db.commit()
        db.refresh(user)
        return user

    return _make


# --- Topluluklar ---------------------------------------------------------------------------------
@pytest.fixture
def admin(make_user) -> User:
    return make_user(Role.ADMIN, name="Deniz Yönetici")


@pytest.fixture
def as_admin(client_for, admin) -> TestClient:
    return client_for(admin)


@pytest.fixture
def courses(db: Session) -> dict[str, int]:
    code = "2026-2027-bahar"
    import_course_csv(db, term_code=code, term_name="2026–2027 Bahar", data=_CSV.encode())
    set_current_term(db, code)
    return {c.code: c.id for c in db.scalars(select(Course))}


@pytest.fixture
def community_id(as_admin, courses) -> int:
    return as_admin.get(f"{API}/communities/courses/{courses['BLG 101E']}").json()["id"]


@pytest.fixture
def other_community_id(as_admin, courses) -> int:
    return as_admin.get(f"{API}/communities/courses/{courses['MAT 103E']}").json()["id"]


@pytest.fixture
def join(client_for):
    def _join(user: User, community_id: int) -> TestClient:
        client = client_for(user)
        response = client.put(f"{API}/communities/{community_id}/membership")
        assert response.status_code == 200, response.text
        return client

    return _join


@pytest.fixture
def make_moderator(make_user, client_for, as_admin):
    def _make(community_id: int, name: str) -> User:
        user = make_user(Role.STUDENT, Role.COMMUNITY_MODERATOR, name=name)
        path = f"{API}/communities/{community_id}/moderators/{user.id}"
        assert as_admin.put(path).status_code == 204
        return user

    return _make


# --- Kişiler -------------------------------------------------------------------------------------
@pytest.fixture
def author(make_user) -> User:
    return make_user(name="Yazar Öğrenci")


@pytest.fixture
def as_author(join, author, community_id) -> TestClient:
    return join(author, community_id)


@pytest.fixture
def reporter(make_user) -> User:
    return make_user(name="Raportör Bir")


@pytest.fixture
def as_reporter(join, reporter, community_id) -> TestClient:
    return join(reporter, community_id)


@pytest.fixture
def second(make_user) -> User:
    return make_user(name="Raportör İki")


@pytest.fixture
def as_second(join, second, community_id) -> TestClient:
    return join(second, community_id)


@pytest.fixture
def as_outsider(client_for, make_user) -> TestClient:
    return client_for(make_user(name="Dışarıdan Öğrenci"))


@pytest.fixture
def moderator(make_moderator, community_id) -> User:
    return make_moderator(community_id, "BLG Moderatörü")


@pytest.fixture
def as_moderator(client_for, moderator) -> TestClient:
    return client_for(moderator)


@pytest.fixture
def as_other_moderator(client_for, make_moderator, other_community_id) -> TestClient:
    return client_for(make_moderator(other_community_id, "MAT Moderatörü"))


# --- İçerik --------------------------------------------------------------------------------------
@pytest.fixture
def make_thread():
    def _make(client: TestClient, community_id: int, title: str = "Kötü başlık") -> Target:
        response = client.post(
            f"{API}/communities/{community_id}/threads", json={"title": title, "body": "Gövde"}
        )
        assert response.status_code == 201, response.text
        return Target("thread", response.json()["id"])

    return _make


@pytest.fixture
def thread(make_thread, as_author, community_id) -> Target:
    return make_thread(as_author, community_id)


@pytest.fixture
def comment(as_author, thread) -> Target:
    response = as_author.post(
        f"{API}/communities/threads/{thread.item_id}/comments", json={"body": "Kötü yorum"}
    )
    assert response.status_code == 201, response.text
    return Target("comment", response.json()["id"])


@pytest.fixture
def other_thread(join, make_user, make_thread, other_community_id) -> Target:
    """MAT topluluğunda başka bir yazarın başlığı."""
    client = join(make_user(name="MAT Yazarı"), other_community_id)
    return make_thread(client, other_community_id, "MAT başlığı")


def _upload(client: TestClient, course_id: int) -> int:
    response = client.post(
        f"{API}/slides/courses/{course_id}/documents",
        data={"title": "Hafta 3", "share_consent": "true"},
        files={"file": ("h3.pdf", b"%PDF-1.7\n", "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _ask_document(client: TestClient, document_id: int) -> dict:
    response = client.post(
        f"{API}/slides/documents/{document_id}/questions", json={"question": QUESTION}
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def document_id(as_admin, courses, community_id) -> int:
    return _upload(as_admin, courses["BLG 101E"])


@pytest.fixture
def ask(document_id):
    return lambda client: _ask_document(client, document_id)


@pytest.fixture
def answer(ask, as_author) -> Target:
    """İstemcinin yaptığı gibi soru yanıtındaki kimlikle."""
    body = ask(as_author)
    return Target("answer", body["qa_id"], body["answer_version"])


@pytest.fixture
def answer_without_community(as_admin, courses) -> Target:
    """Admin, topluluğu henüz oluşturulmamış MAT dersine doküman yükler ve soru sorar."""
    body = _ask_document(as_admin, _upload(as_admin, courses["MAT 103E"]))
    return Target("answer", body["qa_id"], body["answer_version"])
