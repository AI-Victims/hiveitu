"""T-04.1 (#155, #499): dilekçenin PDF'i (FR-16, UC-05 A3, MT-US06-01).

Dilekçeyi imzalayan herkes kendi nüshasını indirir; imzalamayan herkes (dilekçeyi açan ve yönetici
dahil) `403 PETITION_NOT_SIGNED` alır. PDF metni, güncel imza sayısını ve indirenin imza tarihini,
adını ve e-postasını içerir; diğer imzalayanların bilgisi yer almaz. Metin `pypdf` ile
okunur: Türkçe harflerin doğru çıkması, fontun gömüldüğünü ve harflerin
metin olarak eşlendiğini gösterir.
"""

import io
import re
from datetime import UTC, datetime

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

from app.modules.petitions.models import BODY_MAX, PetitionSignature
from app.modules.users.public import Role

TURKISH = "Çığır açan ŞİŞLİ dersi: ğüşıöç İĞÜŞÖÇ"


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
    petition = _signed(as_creator, unoffered(title=f"BLG 999E açılsın — {TURKISH}"))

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
    assert f"BLG 999E açılsın — {TURKISH}" in text
    assert _flat(petition["body"]) in text
    assert "İmza sayısı: 1" in text


def test_pdf_shows_type_course_and_creator(as_creator, courses) -> None:
    unoffered_pdf = _text(_pdf(as_creator, _signed(as_creator, unoffered())["id"]))
    catalog_pdf = _text(_pdf(as_creator, _signed(as_creator, catalog(courses["BLG 101E"]))["id"]))

    assert "Açılmayan ders" in unoffered_pdf
    assert "BLG 999E Kuantum Hesaplama" in unoffered_pdf
    assert "Ayşe Açan" in unoffered_pdf
    assert "Kontenjan artırma" in catalog_pdf
    # Katalog dilekçesinde ders kodu ve adı katalogdan gelir.
    assert "BLG 101E Bilgisayar Mühendisliğine Giriş" in catalog_pdf


def test_new_section_petition_has_its_own_type_label(as_creator, courses) -> None:
    petition = _signed(as_creator, catalog(courses["MAT 103E"], kind="new_section"))

    assert "Yeni şube" in _text(_pdf(as_creator, petition["id"]))


def test_pdf_has_the_current_signature_count(as_creator, signers) -> None:
    petition = _signed(as_creator, unoffered())
    (_, first), (_, second) = signers[:2]
    sign(first, petition["id"])
    sign(second, petition["id"])

    assert "İmza sayısı: 3" in _text(_pdf(as_creator, petition["id"]))

    withdraw(second, petition["id"])

    assert "İmza sayısı: 2" in _text(_pdf(as_creator, petition["id"]))


def test_every_signer_gets_a_copy_with_only_their_own_details(as_creator, signers) -> None:
    petition = create(as_creator, unoffered())
    for _, client in signers:
        sign(client, petition["id"])

    for user, client in signers:
        text = _text(_pdf(client, petition["id"]))

        assert "İmza sayısı: 4" in text
        assert f"Ad Soyad: {user.full_name}" in text
        assert f"E-posta: {user.email}" in text
        for other, _ in signers:
            if other.id != user.id:
                assert other.full_name not in text
                assert other.email not in text


def test_signing_date_is_at_the_top_and_signature_block_at_the_bottom(
    as_creator, creator, db: Session
) -> None:
    petition = _signed(as_creator, unoffered())
    # UTC 21:30 Türkiye'de ertesi gündür: tarih Türkiye saatiyle yazılır.
    db.execute(
        update(PetitionSignature)
        .where(PetitionSignature.petition_id == petition["id"])
        .values(signed_at=datetime(2026, 12, 24, 21, 30, tzinfo=UTC))
    )
    db.commit()

    text = _text(_pdf(as_creator, petition["id"]))

    positions = [
        text.index(part)
        for part in (
            "İmza tarihi: 25.12.2026",
            petition["title"],
            _flat(petition["body"]),
            f"Ad Soyad: {creator.full_name}",
            f"E-posta: {creator.email}",
            "İmza:",
        )
    ]
    assert positions == sorted(positions)


@pytest.mark.parametrize("lines", range(20, 45, 2))
def test_signature_block_is_never_split_across_pages(as_creator, creator, lines: int) -> None:
    petition = _signed(as_creator, unoffered(body="\n".join(["satır"] * lines)))

    last = _flat(_pages(_pdf(as_creator, petition["id"]))[-1])

    for part in ("Ad Soyad:", creator.email, "İmza:"):
        assert part in last


def test_petition_text_is_printed_as_plain_text(as_creator) -> None:
    body = "Koşul: 40 < kontenjan & <b>kalın değil</b> **yıldız** __alt__ çizgi."
    petition = _signed(as_creator, unoffered(body=body))

    assert body in _text(_pdf(as_creator, petition["id"]))


def test_characters_missing_from_the_font_do_not_break_the_pdf(as_creator) -> None:
    """Noto Sans'ta emoji ve CJK yok: fpdf2 yalnızca uyarı yazar, harf atlanır, PDF üretilir."""
    petition = _signed(as_creator, unoffered(body="Mezuniyet 🎓 için gerekli ✓ 中文 son."))

    text = _text(_pdf(as_creator, petition["id"]))

    assert "Mezuniyet" in text
    assert "son." in text


def test_long_petition_flows_onto_more_pages_without_losing_text(as_creator) -> None:
    words = [f"k{i:04d}" for i in range(BODY_MAX // 6)]  # "k0001 " = 6 karakter
    body = " ".join(words)
    assert len(body) <= BODY_MAX
    petition = _signed(as_creator, unoffered(body=body))

    pages = _pages(_pdf(as_creator, petition["id"]))

    assert len(pages) >= 2
    text = _flat(" ".join(pages))
    # Her kelime bir kez ve sırasıyla var: sayfa geçişinde metin kaybolmadı, tekrarlanmadı.
    assert re.findall(r"\bk\d{4}\b", text) == words
    for number, page in enumerate(pages, start=1):
        assert f"Sayfa {number} / {len(pages)}" in _flat(page)
    # Dilekçenin ana bilgisi: okuyan sayıyı ilk sayfada görür, sonda da tekrar eder.
    assert "İmza sayısı: 1" in _flat(pages[0])
    assert "İmza sayısı: 1" in _flat(pages[-1])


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


# --- Sözleşme ----------------------------------------------------------------------------------
@pytest.mark.parametrize("code", ["401", "403", "404", "422"])
def test_openapi_documents_the_pdf_endpoint(openapi_schema, code: str) -> None:
    operation = openapi_schema["paths"][f"{API}/{{petition_id}}/pdf"]["get"]

    ok = operation["responses"]["200"]["content"]
    assert set(ok) == {"application/pdf"}
    assert ok["application/pdf"]["schema"] == {"type": "string", "format": "binary"}
    assert code in operation["responses"]
