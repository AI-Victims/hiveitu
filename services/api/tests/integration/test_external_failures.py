"""Dış servis hataları (Q-06, #46; NFR-09): e-posta ya da AI servisi çökünce geri kalanı çalışır.

E-posta göndericisi sahte (ağ yok). Brevo istemcisinin kendi hata dönüşümleri auth modülünün
testlerinde; burada servis kapalıyken diğer modüllerin etkilenmediği denenir.

AI servisi: slayt asistanının modül testleri LLM'i doğrudan `LLMUnavailableError` fırlatan bir
sahteyle değiştirir. Burada gerçek `LLMService` kullanılır, yalnızca sağlayıcılar sahtedir:
sağlayıcı hatası → yedeğe düşme → `LLMUnavailableError` → 503 zarfı zinciri gerçek token'la
uçtan uca denenir. Gömme modeli, vektör deposu ve PDF okuyucu ağsız sahteleriyle değişir.
"""

from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from integration_support import (
    API,
    Account,
    Accounts,
    FakeEmailSender,
    bearer,
    code,
    load_courses,
)
from sqlalchemy.orm import Session

from app.core.llm import LLMProviderError, LLMResult, LLMService, ProviderErrorKind
from app.modules.slides import router as slides_router
from app.modules.slides import service as slides_service
from app.modules.slides.embedding import FakeEmbedder
from app.modules.slides.vector_store import InMemoryStore
from app.modules.users.public import Role


def test_email_outage_does_not_block_signed_up_users(
    api: TestClient, accounts: Accounts, email_sender: FakeEmailSender, db: Session
) -> None:
    load_courses(db)
    student = accounts.sign_up()
    email_sender.fail = True

    relogin = accounts.login(student.email)
    assert relogin.status_code == 200
    headers = bearer(relogin.json()["access_token"])
    for path in ("/users/me", "/courses/terms/current", "/communities/mine", "/notifications"):
        assert api.get(f"{API}{path}", headers=headers).status_code == 200, path


def test_registration_during_an_outage_can_be_completed_later(
    api: TestClient, accounts: Accounts, email_sender: FakeEmailSender
) -> None:
    email = accounts.new_email()
    email_sender.fail = True

    registered = accounts.register(email)
    assert registered.status_code == 201
    assert registered.json()["verification_email_sent"] is False
    assert code(accounts.login(email)) == "EMAIL_NOT_VERIFIED"
    resend = api.post(f"{API}/auth/resend-verification", json={"email": email})
    assert resend.status_code == 503
    assert code(resend) == "EMAIL_SERVICE_UNAVAILABLE"

    email_sender.fail = False
    assert api.post(f"{API}/auth/resend-verification", json={"email": email}).status_code == 202
    assert accounts.verify(email).status_code == 200
    login = accounts.login(email)
    assert login.status_code == 200
    token = login.json()["access_token"]
    assert api.get(f"{API}/users/me", headers=bearer(token)).status_code == 200


# --- AI servisi (slayt asistanı) ----------------------------------------------------------------
PDF_HEADER = b"%PDF-1.7\n"
PAGE_BREAK = "\n---\n"
COVERED = "TCP el sıkışması nasıl yapılır"  # 2. slaytla eşleşir: LLM'e gider
NOT_COVERED = "Fotosentez hangi organelde olur"  # eşik altı: LLM çağrılmadan cevaplanır
UNAVAILABLE = "Yapay zekâ servisi şu anda kullanılamıyor. Lütfen daha sonra tekrar deneyin."


def _pdf(*page_texts: str) -> bytes:
    return PDF_HEADER + PAGE_BREAK.join(page_texts).encode()


class _Page:
    def __init__(self, text: str) -> None:
        self._text = text

    def extract_text(self) -> str:
        return self._text


def _fake_pdf_reader(stream):
    """pypdf yerine: başlıktan sonraki metni sayfalara böler."""
    reader = type("Reader", (), {})()
    reader.pages = [_Page(t) for t in stream.read()[len(PDF_HEADER) :].decode().split(PAGE_BREAK)]
    return reader


class FlakyProvider:
    """`LLMService`'e verilen sahte sağlayıcı. `failure`: `None` cevap verir; `"transient"`
    sağlayıcı hatası (zaman aşımı), `"crash"` beklenmeyen bir istisna fırlatır."""

    def __init__(self, name: str, reply: str) -> None:
        self.name = name
        self.model = f"{name}-1"
        self.reply = reply
        self.failure: str | None = None
        self.calls = 0

    def generate(self, prompt: str, *, system: str | None, max_tokens: int) -> LLMResult:
        self.calls += 1
        if self.failure == "transient":
            raise LLMProviderError(self.name, ProviderErrorKind.TRANSIENT, "timeout")
        if self.failure == "crash":
            raise RuntimeError("bağlantı koptu")
        return LLMResult(
            text=self.reply, provider=self.name, model=self.model, input_tokens=10, output_tokens=5
        )


@dataclass
class Slides:
    primary: FlakyProvider
    fallback: FlakyProvider
    admin: Account
    student: Account
    course_id: int
    document_id: int

    @property
    def calls(self) -> int:
        return self.primary.calls + self.fallback.calls


def _upload(api: TestClient, admin: Account, course_id: int, pdf: bytes):
    return api.post(
        f"{API}/slides/courses/{course_id}/documents",
        headers=admin.headers,
        data={"title": "Hafta 3: Taşıma Katmanı", "share_consent": "true"},
        files={"file": ("hafta3.pdf", pdf, "application/pdf")},
    )


def _ask(api: TestClient, account: Account, document_id: int, question: str):
    return api.post(
        f"{API}/slides/documents/{document_id}/questions",
        headers=account.headers,
        json={"question": question},
    )


@pytest.fixture
def slides(api: TestClient, accounts: Accounts, db: Session) -> Slides:
    """Admin bir PDF yükler; öğrenci dersin topluluğuna katılır ve soru sorabilir."""
    primary = FlakyProvider("birincil", "TCP üç yollu el sıkışma kullanır [Slayt #2].")
    fallback = FlakyProvider("yedek", "Yedek: TCP el sıkışması üç adımdır [Slayt #2].")
    overrides = api.app.dependency_overrides
    overrides[slides_service.get_embedder] = FakeEmbedder
    store = InMemoryStore()
    overrides[slides_service.get_vector_store] = lambda: store
    overrides[slides_router.get_reader_factory] = lambda: _fake_pdf_reader
    overrides[slides_router.get_llm] = lambda: LLMService(primary, fallback=fallback)

    load_courses(db)
    admin = accounts.sign_up(Role.ADMIN)
    student = accounts.sign_up()
    course_id = api.get(f"{API}/courses", headers=admin.headers).json()["items"][0]["id"]
    community = api.get(f"{API}/communities/courses/{course_id}", headers=admin.headers).json()
    joined = api.put(f"{API}/communities/{community['id']}/membership", headers=student.headers)
    assert joined.status_code in (200, 204), joined.text
    pdf = _pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    uploaded = _upload(api, admin, course_id, pdf)
    assert uploaded.status_code == 201, uploaded.text
    return Slides(primary, fallback, admin, student, course_id, uploaded.json()["id"])


def test_llm_outage_returns_503_and_the_rest_keeps_working(api: TestClient, slides: Slides) -> None:
    slides.primary.failure = "transient"
    slides.fallback.failure = "crash"

    response = _ask(api, slides.student, slides.document_id, COVERED)
    assert response.status_code == 503, response.text
    assert response.json() == {
        "error": {"code": "LLM_UNAVAILABLE", "message": UNAVAILABLE, "details": {}}
    }
    assert (slides.primary.calls, slides.fallback.calls) == (1, 1)

    # Kesinti sürerken aynı token'la diğer uçlar çalışır; indeksleme LLM kullanmaz.
    for path in (
        f"/slides/courses/{slides.course_id}/documents",
        "/courses",
        "/communities/mine",
        "/notifications",
    ):
        assert api.get(f"{API}{path}", headers=slides.student.headers).status_code == 200, path
    assert _upload(api, slides.admin, slides.course_id, _pdf("Yeni hafta")).status_code == 201
    not_covered = _ask(api, slides.student, slides.document_id, NOT_COVERED)
    assert not_covered.status_code == 200, not_covered.text
    assert not_covered.json()["is_not_covered"] is True
    assert slides.calls == 2  # slaytta olmayan soru LLM'e hiç gitmedi

    slides.primary.failure = slides.fallback.failure = None
    recovered = _ask(api, slides.student, slides.document_id, COVERED)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["answer_text"] == slides.primary.reply
    assert recovered.json()["page_refs"] == [2]
    assert recovered.json()["is_not_covered"] is False


def test_llm_fallback_answers_when_the_primary_is_down(api: TestClient, slides: Slides) -> None:
    slides.primary.failure = "transient"

    response = _ask(api, slides.student, slides.document_id, COVERED)

    assert response.status_code == 200, response.text
    assert response.json()["answer_text"] == slides.fallback.reply
    assert response.json()["page_refs"] == [2]
    assert (slides.primary.calls, slides.fallback.calls) == (1, 1)
