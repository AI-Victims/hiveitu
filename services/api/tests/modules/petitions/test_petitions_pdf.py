"""T-04.1 (#155, #499): dilekçenin PDF'i (FR-16, UC-05 A3, MT-US06-01).

Dilekçeyi imzalayan herkes kendi nüshasını indirir; imzalamayan herkes (dilekçeyi açan ve yönetici
dahil) `403 PETITION_NOT_SIGNED` alır. PDF tek sayfalık resmî dilekçe şablonudur: ders ve indirenin
imza tarihi, adı ve e-postası doludur; uygulamada olmayan bilgiler (bölüm, sınıf, numara, dönem,
gerekçe, telefon) elle yazılsın diye noktalıdır. Metin `pypdf` ile okunur: Türkçe harflerin doğru
çıkması, fontun gömüldüğünü ve harflerin metin olarak eşlendiğini gösterir.
"""

import io
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from petitions_testdata import (
    API,
    ClientFor,
    catalog,
    create,
    error_code,
    sign,
    unoffered,
    withdraw,
)
from pypdf import PdfReader
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.errors import UnauthorizedError
from app.modules.auth.security import create_access_token, decode_access_token
from app.modules.petitions import service
from app.modules.petitions.models import PetitionSignature
from app.modules.users.public import Role

TURKISH = "Çığır açan ŞİŞLİ dersi: ğüşıöç İĞÜŞÖÇ"
DOTS = r"\.{5,}"


def _pdf(client: TestClient, petition_id: int) -> bytes:
    response = client.get(f"{API}/{petition_id}/pdf")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    return response.content


def _signed(client: TestClient, payload: dict) -> dict:
    """Dilekçe açar ve açan kişi imzalar: PDF yalnızca imzalayana açıktır."""
    petition = create(client, payload)
    sign(client, petition["id"])
    return petition


def _pages(content: bytes) -> list[str]:
    return [page.extract_text() for page in PdfReader(io.BytesIO(content)).pages]


def _flat(text: str) -> str:
    """Satır sonlarını ve fazla boşlukları tek boşluğa indirir (PDF satırlara böler)."""
    return " ".join(text.split())


def _text(content: bytes) -> str:
    return _flat(" ".join(_pages(content)))


# --- İmzalayan indirir --------------------------------------------------------------------
def test_signer_downloads_the_petition_as_pdf(as_creator) -> None:
    petition = _signed(as_creator, unoffered(course_name=TURKISH))

    response = as_creator.get(f"{API}/{petition['id']}/pdf")

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == (
        f'attachment; filename="dilekce-{petition["id"]}.pdf"'
    )
    # İmza sayısı değişince tarayıcı eski PDF'i önbellekten göstermesin.
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"%PDF-")
    text = _text(response.content)
    assert f"BLG 999E - {TURKISH} dersinin açılmasını;" in text
    assert "Bu dilekçeyi 1 öğrenci imzaladı" in text


def test_request_sentence_depends_on_the_petition_type(as_creator, courses) -> None:
    # Katalog dilekçesinde ders kodu ve adı katalogdan gelir.
    expected = {
        "BLG 999E - Kuantum Hesaplama dersinin açılmasını;": unoffered(),
        "BLG 101E - Bilgisayar Mühendisliğine Giriş dersinin kontenjanının artırılmasını;": catalog(
            courses["BLG 101E"]
        ),
        "MAT 103E - Matematik I dersine yeni şube açılmasını;": catalog(
            courses["MAT 103E"], kind="new_section"
        ),
    }

    for sentence, payload in expected.items():
        petition = _signed(as_creator, payload)
        assert sentence in _text(_pdf(as_creator, petition["id"]))


def test_pdf_has_the_current_signature_count(as_creator, signers) -> None:
    petition = _signed(as_creator, unoffered())
    (_, first), (_, second) = signers[:2]
    sign(first, petition["id"])
    sign(second, petition["id"])

    assert "Bu dilekçeyi 3 öğrenci imzaladı" in _text(_pdf(as_creator, petition["id"]))

    withdraw(second, petition["id"])

    assert "Bu dilekçeyi 2 öğrenci imzaladı" in _text(_pdf(as_creator, petition["id"]))


def test_every_signer_gets_a_copy_with_only_their_own_details(as_creator, signers) -> None:
    petition = create(as_creator, unoffered())
    for _, client in signers:
        sign(client, petition["id"])

    for user, client in signers:
        text = _text(_pdf(client, petition["id"]))

        assert "Bu dilekçeyi 4 öğrenci imzaladı" in text
        assert f"Adı Soyadı: {user.full_name}" in text
        assert f"E-posta: {user.email}" in text
        for other, _ in signers:
            if other.id != user.id:
                assert other.full_name not in text
                assert other.email not in text


def test_pdf_follows_the_official_petition_layout(as_creator, creator, db: Session) -> None:
    petition = _signed(as_creator, unoffered())
    # UTC 21:30 Türkiye'de ertesi gündür: tarih Türkiye saatiyle yazılır.
    db.execute(
        update(PetitionSignature)
        .where(PetitionSignature.petition_id == petition["id"])
        .values(signed_at=datetime(2026, 12, 24, 21, 30, tzinfo=UTC))
    )
    db.commit()

    text = _text(_pdf(as_creator, petition["id"]))

    layout = (
        rf"İSTANBUL TEKNİK ÜNİVERSİTESİ {DOTS} FAKÜLTESİ DEKANLIĞINA / {DOTS} BAŞKANLIĞINA "
        rf"Fakülteniz {DOTS} Programı {DOTS} sınıf, {DOTS} numaralı öğrencisiyim\. "
        rf"{DOTS} döneminde BLG 999E - Kuantum Hesaplama dersinin açılmasını; "
        rf"(?:{DOTS} )+nedeniyle gereğini bilgilerinize saygılarımla arz ederim\. "
        rf"Tarih: 25\.12\.2026 Adı Soyadı: {re.escape(creator.full_name)} İmza: "
        rf"Telefon: {DOTS} E-posta: {re.escape(creator.email)}"
    )
    assert re.search(layout, text), text


def test_petition_title_and_body_stay_in_the_app(as_creator) -> None:
    petition = _signed(as_creator, unoffered(title="Uygulama başlığı", body="Uygulama metni."))

    text = _text(_pdf(as_creator, petition["id"]))

    assert "Uygulama başlığı" not in text
    assert "Uygulama metni" not in text


def test_course_name_is_printed_as_plain_text(as_creator) -> None:
    name = "<b>Kalın</b> & **yıldız** __alt__"
    petition = _signed(as_creator, unoffered(course_name=name))

    assert name in _text(_pdf(as_creator, petition["id"]))


def test_characters_missing_from_the_font_do_not_break_the_pdf(as_creator) -> None:
    """Noto Sans'ta emoji ve CJK yok: fpdf2 yalnızca uyarı yazar, harf atlanır, PDF üretilir."""
    petition = _signed(as_creator, unoffered(course_name="Kuantum 🎓 中文 Hesaplama"))

    text = _text(_pdf(as_creator, petition["id"]))

    assert "Kuantum" in text
    assert "Hesaplama dersinin açılmasını;" in text


def test_longest_course_name_still_fits_on_one_page(as_creator) -> None:
    petition = _signed(as_creator, unoffered(course_name=("Uzun ders adı " * 20)[:200].strip()))

    pages = _pages(_pdf(as_creator, petition["id"]))

    assert len(pages) == 1
    assert "E-posta:" in pages[0]


# --- Yetki ve hatalar --------------------------------------------------------------------------
def test_student_who_did_not_sign_cannot_download(as_creator, signers) -> None:
    petition = _signed(as_creator, unoffered())
    (_, other), *_ = signers

    response = other.get(f"{API}/{petition['id']}/pdf")

    assert response.status_code == 403, response.text
    assert error_code(response) == "PETITION_NOT_SIGNED"


def test_creator_must_sign_before_downloading(as_creator, signers) -> None:
    petition = create(as_creator, unoffered())
    (_, signer), *_ = signers
    sign(signer, petition["id"])

    response = as_creator.get(f"{API}/{petition['id']}/pdf")

    assert response.status_code == 403, response.text
    assert error_code(response) == "PETITION_NOT_SIGNED"


def test_withdrawn_signature_closes_the_pdf(as_creator, signers) -> None:
    petition = create(as_creator, unoffered())
    (_, signer), *_ = signers
    sign(signer, petition["id"])
    withdraw(signer, petition["id"])

    response = signer.get(f"{API}/{petition['id']}/pdf")

    assert response.status_code == 403, response.text
    assert error_code(response) == "PETITION_NOT_SIGNED"


def test_admin_cannot_download_someone_elses_petition(
    as_creator, client_for: ClientFor, make_user
) -> None:
    petition = _signed(as_creator, unoffered())
    admin = client_for(make_user(Role.ADMIN))

    response = admin.get(f"{API}/{petition['id']}/pdf")

    assert response.status_code == 403, response.text
    assert error_code(response) == "PETITION_NOT_SIGNED"


def test_pdf_needs_a_login(client: TestClient, db: Session) -> None:
    # `db`: uç bağımlılık olarak oturum açar; test DB'si olmadan çalışmaz (bkz. test_petitions).
    response = client.get(f"{API}/1/pdf")

    assert response.status_code == 401
    assert error_code(response) == "UNAUTHORIZED"


def test_unknown_petition_is_404(as_creator) -> None:
    response = as_creator.get(f"{API}/999999/pdf")

    assert response.status_code == 404, response.text
    assert error_code(response) == "PETITION_NOT_FOUND"


def test_invalid_petition_id_is_422(as_creator) -> None:
    response = as_creator.get(f"{API}/abc/pdf")

    assert response.status_code == 422, response.text
    assert error_code(response) == "VALIDATION_ERROR"


# --- Tarayıcıda açılan bağlantı (#499) ---------------------------------------------------------
def _link(client: TestClient, petition_id: int) -> str:
    response = client.post(f"{API}/{petition_id}/pdf-link")
    assert response.status_code == 201, response.text
    link = response.json()
    assert link["path"] == f"{API}/pdf/{link['token']}"
    return link["path"]


def test_link_opens_the_signers_copy_without_a_login(
    client: TestClient, as_creator, creator
) -> None:
    petition = _signed(as_creator, unoffered())
    path = _link(as_creator, petition["id"])

    # Görüntüleyici indirirken adresi yeniden ister: ikinci istek de çalışır.
    for _ in range(2):
        response = client.get(path)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["content-disposition"] == (
            f'inline; filename="dilekce-{petition["id"]}.pdf"'
        )
        assert response.headers["cache-control"] == "no-store"
        assert f"E-posta: {creator.email}" in _text(response.content)


def test_link_expires(client: TestClient, as_creator, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _link(as_creator, _signed(as_creator, unoffered())["id"])
    now = datetime.now(UTC)

    monkeypatch.setattr(service, "_now", lambda: now + timedelta(minutes=4))
    assert client.get(path).status_code == 200
    monkeypatch.setattr(service, "_now", lambda: now + timedelta(minutes=6))
    response = client.get(path)

    assert response.status_code == 404
    assert error_code(response) == "PDF_LINK_INVALID"


def test_link_stops_working_when_the_signature_is_withdrawn(client: TestClient, as_creator) -> None:
    petition = _signed(as_creator, unoffered())
    path = _link(as_creator, petition["id"])
    withdraw(as_creator, petition["id"])

    response = client.get(path)

    assert response.status_code == 403
    assert error_code(response) == "PETITION_NOT_SIGNED"


def test_access_token_and_pdf_link_do_not_replace_each_other(
    client: TestClient, as_creator, creator
) -> None:
    path = _link(as_creator, _signed(as_creator, unoffered())["id"])
    access = create_access_token(
        user_id=creator.id, session_id=1, now=datetime.now(UTC).replace(tzinfo=None)
    )

    for token in (access, "bozuk", path.rsplit("/", 1)[1][:-2] + "xx"):
        response = client.get(f"{API}/pdf/{token}")
        assert response.status_code == 404
        assert error_code(response) == "PDF_LINK_INVALID"
    with pytest.raises(UnauthorizedError):
        decode_access_token(path.rsplit("/", 1)[1], now=datetime.now(UTC).replace(tzinfo=None))


def test_only_signers_get_a_link(client: TestClient, as_creator, signers) -> None:
    petition = _signed(as_creator, unoffered())
    (_, other), *_ = signers

    for actor, path, status, code in (
        (other, f"{petition['id']}", 403, "PETITION_NOT_SIGNED"),
        (as_creator, "999999", 404, "PETITION_NOT_FOUND"),
        (as_creator, "abc", 422, "VALIDATION_ERROR"),
        (client, f"{petition['id']}", 401, "UNAUTHORIZED"),
    ):
        response = actor.post(f"{API}/{path}/pdf-link")
        assert response.status_code == status, response.text
        assert error_code(response) == code


# --- Sözleşme ----------------------------------------------------------------------------------
@pytest.mark.parametrize("code", ["401", "403", "404", "422"])
def test_openapi_documents_the_pdf_endpoint(openapi_schema, code: str) -> None:
    operation = openapi_schema["paths"][f"{API}/{{petition_id}}/pdf"]["get"]

    ok = operation["responses"]["200"]["content"]
    assert set(ok) == {"application/pdf"}
    assert ok["application/pdf"]["schema"] == {"type": "string", "format": "binary"}
    assert code in operation["responses"]
