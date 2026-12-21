"""Slayt asistanında kullanıcı başına günlük AI sınırı (#364; ADR-0013 §3.4; NFR-09, NFR-12).

Sınır doluysa LLM gerektiren soru 429 `AI_USER_LIMIT_REACHED` alır: AI çağrılmaz, kullanım kaydı ve
cevap yazılmaz. Saklı cevaplar ve "slaytlarda yok" cevabı yine döner. 404/403/422 ve aylık bütçenin
503'ü sınırdan önce gelir. Yalnızca yöneticiler sınırsızdır. Benzer isabet
`test_question_cache_similar.py`'de.

`fake_llm` `fake` sağlayıcısını döndüğü için sınıra sayılmaz; kullanıcının günü gerçek bir
sağlayıcının kaydıyla doldurulur.
"""

from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.llm import LLMResult
from app.modules.ai_usage import service as ai_usage_service
from app.modules.ai_usage.models import AIUsageRecord
from app.modules.ai_usage.public import record_usage
from app.modules.slides.models import DocumentQA

API = "/api/v1/slides"
QUESTION = "TCP el sıkışması nasıl yapılır?"
NOT_COVERED_QUESTION = "Fotosentez hangi organelde olur"
LIMIT = 100
LIMIT_MESSAGE = (
    "Bugünkü AI kullanım hakkınız doldu. Hakkınız her gün saat 03:00'te (Türkiye saati) yenilenir."
)
NOW = datetime(2026, 12, 15, 23, 0, 0)  # gün dönümüne 3600 sn


@pytest.fixture(autouse=True)
def _clock_and_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_usage_service, "_now", lambda: NOW)
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", LIMIT)


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf, fake_llm) -> dict:
    pdf = make_pdf("Giriş", "TCP üç yollu el sıkışması kullanır", "UDP bağlantısız iletişim")
    response = upload(as_moderator, course_id, pdf)
    assert response.status_code == 201, response.text
    fake_llm.reply = "TCP üç yollu el sıkışma kullanır [Slayt #2]."
    return response.json()


def _ask(client, document_id: int, question: str = QUESTION):
    return client.post(f"{API}/documents/{document_id}/questions", json={"question": question})


def _spend(db: Session, user_id: int, tokens: int, *, provider: str = "anthropic") -> None:
    """Kullanıcının bugünkü kullanımı; dilekçe kaydı da aynı havuza sayılır."""
    used = LLMResult("", provider, "claude-haiku-5-5", input_tokens=tokens, output_tokens=0)
    record_usage(db, used, module="petitions", operation="draft", user_id=user_id)
    db.commit()


def _usage(db: Session) -> list[tuple[str, int | None]]:
    db.expire_all()
    rows = db.execute(
        select(AIUsageRecord.module, AIUsageRecord.user_id).order_by(AIUsageRecord.id)
    )
    return [tuple(row) for row in rows]


def _assert_limit_reached(response) -> None:
    assert response.status_code == 429, response.text
    error = response.json()["error"]
    assert error["code"] == "AI_USER_LIMIT_REACHED"
    assert error["details"] == {"retry_after_seconds": 3600}
    assert response.headers["Retry-After"] == "3600"
    assert error["message"] == LIMIT_MESSAGE


# --- Başarılı yol ---------------------------------------------------------------------------------
def test_answer_below_the_limit_records_the_user(db, member, as_member, document, fake_llm) -> None:
    _spend(db, member.id, LIMIT - 1)

    response = _ask(as_member, document["id"])

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1
    assert _usage(db) == [("petitions", member.id), ("slides", member.id)]


def test_fake_provider_records_do_not_use_the_limit(
    db, member, as_member, document, fake_llm
) -> None:
    _spend(db, member.id, 10 * LIMIT, provider="fake")

    assert _ask(as_member, document["id"]).status_code == 200
    assert fake_llm.calls == 1


def test_other_users_usage_does_not_count(db, moderator, as_member, document, fake_llm) -> None:
    _spend(db, moderator.id, LIMIT)

    assert _ask(as_member, document["id"]).status_code == 200


# --- Sınır dolu -----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "question", [QUESTION, f"[yeni] {QUESTION}", f"[ai] {QUESTION}", "[slayt 2]"]
)
def test_full_limit_is_429_without_asking_the_ai(
    db, member, as_member, document, fake_llm, question: str
) -> None:
    _spend(db, member.id, LIMIT)

    _assert_limit_reached(_ask(as_member, document["id"], question))

    assert fake_llm.calls == 0
    assert _usage(db) == [("petitions", member.id)]  # yeni kullanım kaydı yok
    assert db.scalars(select(DocumentQA)).all() == []  # cevap saklanmaz


def test_stored_answer_is_served_when_the_limit_is_full(
    db, member, as_member, document, fake_llm
) -> None:
    first = _ask(as_member, document["id"])
    _spend(db, member.id, LIMIT)

    again = _ask(as_member, document["id"])

    assert again.status_code == 200, again.text
    assert again.json() == first.json()
    assert fake_llm.calls == 1


def test_not_covered_answer_is_served_when_the_limit_is_full(
    db, member, as_member, document, fake_llm
) -> None:
    _spend(db, member.id, LIMIT)

    response = _ask(as_member, document["id"], NOT_COVERED_QUESTION)

    assert response.status_code == 200, response.text
    assert response.json()["is_not_covered"] is True
    assert fake_llm.calls == 0


def test_limit_starts_again_with_the_next_utc_day(
    db, member, as_member, document, fake_llm, monkeypatch: pytest.MonkeyPatch
) -> None:
    _spend(db, member.id, LIMIT)
    _assert_limit_reached(_ask(as_member, document["id"]))

    monkeypatch.setattr(ai_usage_service, "_now", lambda: datetime(2026, 12, 16, 0, 0, 0))

    assert _ask(as_member, document["id"]).status_code == 200
    assert fake_llm.calls == 1


def test_no_limit_when_the_setting_is_unset(
    db, member, as_member, document, fake_llm, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_user_daily_token_limit", None)
    _spend(db, member.id, 10 * LIMIT)

    assert _ask(as_member, document["id"]).status_code == 200


# --- Roller ---------------------------------------------------------------------------------------
def test_admin_is_not_limited(db, admin, as_admin, document, fake_llm) -> None:
    _spend(db, admin.id, 10 * LIMIT)

    response = _ask(as_admin, document["id"])

    assert response.status_code == 200, response.text
    assert fake_llm.calls == 1


def test_moderator_is_limited(db, moderator, as_moderator, document, fake_llm) -> None:
    _spend(db, moderator.id, LIMIT)

    _assert_limit_reached(_ask(as_moderator, document["id"]))
    assert fake_llm.calls == 0


def test_demo_account_is_limited(db, member, as_member, document, fake_llm) -> None:
    member.is_demo = True
    db.commit()
    _spend(db, member.id, LIMIT)

    _assert_limit_reached(_ask(as_member, document["id"]))


# --- Sıra: 401/403/404/422 ve aylık bütçe sınırdan önce -------------------------------------------
def test_anonymous_is_401(anonymous, document) -> None:
    assert _ask(anonymous, document["id"]).status_code == 401


def test_access_error_comes_before_the_limit(db, outsider, as_outsider, document, fake_llm) -> None:
    _spend(db, outsider.id, LIMIT)

    assert _ask(as_outsider, document["id"]).status_code == 403
    assert fake_llm.calls == 0


def test_missing_document_comes_before_the_limit(db, member, as_member, document) -> None:
    _spend(db, member.id, LIMIT)

    assert _ask(as_member, document["id"] + 1000).status_code == 404


@pytest.mark.parametrize("question", ["", "x" * 1001, "[slayt 99]"])
def test_invalid_question_comes_before_the_limit(
    db, member, as_member, document, fake_llm, question: str
) -> None:
    _spend(db, member.id, LIMIT)

    assert _ask(as_member, document["id"], question).status_code == 422
    assert fake_llm.calls == 0


def test_used_up_budget_stays_503_when_the_limit_is_also_full(
    db, member, as_member, document, fake_llm, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_monthly_token_budget", LIMIT)
    _spend(db, member.id, LIMIT)

    response = _ask(as_member, document["id"])

    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "LLM_UNAVAILABLE"
    assert fake_llm.calls == 0


# --- Sözleşme (#414) ------------------------------------------------------------------------------
def test_openapi_documents_the_limit(openapi_schema) -> None:
    operation = openapi_schema["paths"][f"{API}/documents/{{document_id}}/questions"]["post"]

    assert set(operation["responses"]) == {"200", "401", "403", "404", "422", "429", "503"}
    assert "`AI_USER_LIMIT_REACHED`" in operation["description"]
    assert "`Retry-After`" in operation["description"]
