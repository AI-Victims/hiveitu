"""Doküman uçları (#21): listeleme, ekleme, değiştirme, kaldırma (FR-22, FR-27).

Kontrol sırası: 401 → 404 (ders/doküman) → 403 → dosya doğrulaması. Hatalar F-02 zarfındadır.
"""

import pytest
from sqlalchemy import select

from app.modules.slides.models import CourseDocument

API = "/api/v1/slides"
MB = 1024 * 1024


def _code(response) -> str:
    return response.json()["error"]["code"]


def _versions(store, course_id: int, document_id: int) -> set[int]:
    return {
        chunk.metadata["document_version"]
        for chunk, _ in store._items.get(course_id, {}).values()
        if chunk.metadata["document_id"] == document_id
    }


@pytest.fixture
def document(as_moderator, course_id, upload, make_pdf) -> dict:
    response = upload(
        as_moderator, course_id, make_pdf("TCP üç yollu el sıkışması", "UDP bağlantısız")
    )
    assert response.status_code == 201, response.text
    return response.json()


# --- Ekleme -------------------------------------------------------------------------------------
def test_moderator_adds_document_and_it_is_indexed(
    as_moderator, moderator, course_id, upload, make_pdf, store, db
) -> None:
    response = upload(as_moderator, course_id, make_pdf("TCP el sıkışması", "", "UDP"))

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["course_id"] == course_id
    assert body["title"] == "Hafta 3: Taşıma Katmanı"
    assert body["original_filename"] == "hafta3.pdf"
    assert body["document_version"] == 1
    assert body["page_count"] == 3
    assert _versions(store, course_id, body["id"]) == {1}
    row = db.get(CourseDocument, body["id"])
    assert row.uploaded_by == moderator.id
    assert row.chunk_count == 2  # boş sayfa atlandı
    assert row.share_consent_at is not None
    chunk = next(iter(store._items[course_id].values()))[0]
    assert chunk.metadata["deck_id"] == body["id"]


def test_admin_adds_document_without_being_member(as_admin, course_id, upload, make_pdf) -> None:
    assert upload(as_admin, course_id, make_pdf("TCP")).status_code == 201


def test_add_requires_login(anonymous, course_id, upload, make_pdf) -> None:
    response = upload(anonymous, course_id, make_pdf("TCP"))

    assert response.status_code == 401
    assert _code(response) == "UNAUTHORIZED"


@pytest.mark.parametrize("who", ["as_member", "as_outsider"])
def test_add_is_forbidden_for_non_moderators(
    who, request, course_id, upload, make_pdf, store
) -> None:
    response = upload(request.getfixturevalue(who), course_id, make_pdf("TCP"))

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MODERATOR"
    assert store._items == {}


def test_moderator_of_another_course_cannot_add(as_moderator, courses, upload, make_pdf) -> None:
    response = upload(as_moderator, courses["MAT 103E"], make_pdf("Türev"))

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MODERATOR"


def test_add_to_unknown_course_is_404_even_for_admin(as_admin, courses, upload, make_pdf) -> None:
    response = upload(as_admin, 999_999, make_pdf("TCP"))

    assert response.status_code == 404
    assert _code(response) == "COURSE_NOT_FOUND"


def test_add_without_share_consent_is_rejected(as_moderator, course_id, upload, make_pdf, db):
    response = upload(as_moderator, course_id, make_pdf("TCP"), consent="false")

    assert response.status_code == 422
    assert _code(response) == "SHARE_CONSENT_REQUIRED"
    assert db.scalars(select(CourseDocument)).all() == []


def test_add_with_missing_fields_is_validation_error(as_moderator, course_id) -> None:
    response = as_moderator.post(f"{API}/courses/{course_id}/documents", data={"title": "x"})

    assert response.status_code == 422
    assert _code(response) == "VALIDATION_ERROR"


def test_add_with_blank_title_is_validation_error(
    as_moderator, course_id, upload, make_pdf
) -> None:
    response = upload(as_moderator, course_id, make_pdf("TCP"), title="   ")

    assert response.status_code == 422
    assert _code(response) == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("notlar.docx", b"%PDF-1.7\nTCP"),  # uzantı yanlış
        ("sahte.pdf", b"PK\x03\x04 zip"),  # imza yok
    ],
)
def test_add_rejects_non_pdf(as_moderator, course_id, upload, filename, content) -> None:
    response = upload(as_moderator, course_id, content, filename=filename)

    assert response.status_code == 422
    assert _code(response) == "DOCUMENT_NOT_PDF"


def test_add_accepts_upper_case_extension(as_moderator, course_id, upload, make_pdf) -> None:
    assert upload(as_moderator, course_id, make_pdf("TCP"), filename="H3.PDF").status_code == 201


def test_add_rejects_file_over_20_mb(as_moderator, course_id, upload, make_pdf) -> None:
    pdf = make_pdf("TCP")
    pdf += b" " * (20 * MB + 1 - len(pdf))

    response = upload(as_moderator, course_id, pdf)

    assert response.status_code == 413
    assert _code(response) == "DOCUMENT_TOO_LARGE"


def test_add_accepts_file_of_exactly_20_mb(as_moderator, course_id, upload, make_pdf) -> None:
    pdf = make_pdf("TCP")
    pdf += b" " * (20 * MB - len(pdf))

    assert upload(as_moderator, course_id, pdf).status_code == 201


def test_body_far_over_limit_is_rejected_from_content_length(
    as_moderator, course_id, upload, make_pdf, monkeypatch
) -> None:
    # Gövde okunmadan, Content-Length'ten reddedilir: uç fonksiyonu hiç çalışmaz.
    from app.modules.slides import router as slides_router

    def must_not_run(_file):
        raise AssertionError("dosya okunmamalıydı")

    monkeypatch.setattr(slides_router, "_read", must_not_run)

    response = upload(as_moderator, course_id, make_pdf("TCP") + b" " * (22 * MB))

    assert response.status_code == 413
    assert _code(response) == "DOCUMENT_TOO_LARGE"


def test_add_rejects_corrupt_pdf(as_moderator, course_id, upload, db) -> None:
    response = upload(as_moderator, course_id, b"%PDF-1.7\nBOZUK")

    assert response.status_code == 422
    assert _code(response) == "DOCUMENT_UNREADABLE"
    assert db.scalars(select(CourseDocument)).all() == []


def test_missing_pdf_library_is_503_not_422(
    as_moderator, course_id, upload, make_pdf, db, caplog
) -> None:
    from app.modules.slides import router as slides_router

    def no_pypdf(_stream):
        raise ImportError("No module named 'pypdf'")

    as_moderator.app.dependency_overrides[slides_router.get_reader_factory] = lambda: no_pypdf

    response = upload(as_moderator, course_id, make_pdf("TCP"))

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"
    assert db.scalars(select(CourseDocument)).all() == []
    assert "PDF okuyucu yüklenemedi" in caplog.text


def test_add_rejects_pdf_without_text(as_moderator, course_id, upload, make_pdf) -> None:
    response = upload(as_moderator, course_id, make_pdf("", "  "))

    assert response.status_code == 422
    assert _code(response) == "DOCUMENT_NO_TEXT"


def test_index_failure_on_add_is_503_and_leaves_no_row(
    as_moderator, course_id, upload, make_pdf, store, db, monkeypatch
) -> None:
    def broken_upsert(*args, **kwargs):
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "upsert", broken_upsert)

    response = upload(as_moderator, course_id, make_pdf("TCP"))

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"
    assert db.scalars(select(CourseDocument)).all() == []


# --- Listeleme ----------------------------------------------------------------------------------
def test_member_lists_documents_newest_first(
    as_member, as_moderator, course_id, upload, make_pdf
) -> None:
    first = upload(as_moderator, course_id, make_pdf("A"), title="Hafta 1").json()
    second = upload(as_moderator, course_id, make_pdf("B"), title="Hafta 2").json()

    response = as_member.get(f"{API}/courses/{course_id}/documents")

    assert response.status_code == 200, response.text
    assert [d["id"] for d in response.json()["items"]] == [second["id"], first["id"]]
    assert response.json()["next_cursor"] is None


def test_list_is_paginated(as_member, as_moderator, course_id, upload, make_pdf) -> None:
    ids = [upload(as_moderator, course_id, make_pdf(str(i))).json()["id"] for i in range(3)]

    page1 = as_member.get(f"{API}/courses/{course_id}/documents?limit=2").json()
    page2 = as_member.get(
        f"{API}/courses/{course_id}/documents", params={"limit": 2, "cursor": page1["next_cursor"]}
    ).json()

    assert [d["id"] for d in page1["items"] + page2["items"]] == ids[::-1]
    assert page2["next_cursor"] is None


def test_admin_lists_without_being_member(as_admin, document, course_id) -> None:
    response = as_admin.get(f"{API}/courses/{course_id}/documents")

    assert [d["id"] for d in response.json()["items"]] == [document["id"]]


def test_list_requires_login(anonymous, course_id) -> None:
    assert anonymous.get(f"{API}/courses/{course_id}/documents").status_code == 401


def test_non_member_cannot_list(as_outsider, document, course_id) -> None:
    response = as_outsider.get(f"{API}/courses/{course_id}/documents")

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MEMBER"


def test_list_of_unknown_course_is_404(as_member) -> None:
    response = as_member.get(f"{API}/courses/999999/documents")

    assert response.status_code == 404
    assert _code(response) == "COURSE_NOT_FOUND"


def test_list_with_invalid_cursor_is_400(as_member, course_id) -> None:
    response = as_member.get(f"{API}/courses/{course_id}/documents?cursor=bozuk")

    assert response.status_code == 400


# --- Değiştirme ---------------------------------------------------------------------------------
def _replace(client, document_id: int, pdf: bytes, *, consent: str = "true", title=None):
    data = {"share_consent": consent}
    if title is not None:
        data["title"] = title
    return client.put(
        f"{API}/documents/{document_id}/file",
        data=data,
        files={"file": ("yeni.pdf", pdf, "application/pdf")},
    )


def test_replace_increments_version_and_prunes_old_chunks(
    as_moderator, moderator, document, course_id, make_pdf, store, db
) -> None:
    response = _replace(as_moderator, document["id"], make_pdf("QUIC", "HTTP/3", "TLS"))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["document_version"] == 2
    assert body["page_count"] == 3
    assert body["original_filename"] == "yeni.pdf"
    assert body["title"] == document["title"]
    assert _versions(store, course_id, document["id"]) == {2}
    assert db.get(CourseDocument, document["id"]).updated_by == moderator.id


def test_replace_can_change_title(as_moderator, document, make_pdf) -> None:
    response = _replace(as_moderator, document["id"], make_pdf("QUIC"), title="Hafta 3 (güncel)")

    assert response.json()["title"] == "Hafta 3 (güncel)"


def test_admin_can_replace(as_admin, document, make_pdf) -> None:
    assert _replace(as_admin, document["id"], make_pdf("QUIC")).status_code == 200


def test_replace_requires_login(anonymous, document, make_pdf) -> None:
    assert _replace(anonymous, document["id"], make_pdf("QUIC")).status_code == 401


@pytest.mark.parametrize("who", ["as_member", "as_outsider"])
def test_replace_is_forbidden_for_non_moderators(who, request, document, make_pdf) -> None:
    response = _replace(request.getfixturevalue(who), document["id"], make_pdf("QUIC"))

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MODERATOR"


def test_replace_unknown_document_is_404(as_admin, make_pdf) -> None:
    response = _replace(as_admin, 999_999, make_pdf("QUIC"))

    assert response.status_code == 404
    assert _code(response) == "DOCUMENT_NOT_FOUND"


def test_replace_validates_file_and_keeps_version(
    as_moderator, document, course_id, make_pdf, store
) -> None:
    no_consent = _replace(as_moderator, document["id"], make_pdf("QUIC"), consent="false")
    corrupt = _replace(as_moderator, document["id"], b"%PDF-1.7\nBOZUK")
    not_pdf = _replace(as_moderator, document["id"], b"merhaba")

    assert (no_consent.status_code, _code(no_consent)) == (422, "SHARE_CONSENT_REQUIRED")
    assert (corrupt.status_code, _code(corrupt)) == (422, "DOCUMENT_UNREADABLE")
    assert (not_pdf.status_code, _code(not_pdf)) == (422, "DOCUMENT_NOT_PDF")
    assert _versions(store, course_id, document["id"]) == {1}


def test_index_failure_on_replace_keeps_old_version_answering(
    as_moderator, as_member, document, course_id, make_pdf, store, db, monkeypatch
) -> None:
    real_upsert = store.upsert

    def half_upsert(course, chunks, vectors):
        real_upsert(course, chunks[:1], vectors[:1])  # yarım yazdı, sonra çöktü
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "upsert", half_upsert)

    response = _replace(as_moderator, document["id"], make_pdf("QUIC", "HTTP/3"))

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"
    db.expire_all()
    assert db.get(CourseDocument, document["id"]).document_version == 1
    assert _versions(store, course_id, document["id"]) == {1}  # yarım v2 temizlendi
    monkeypatch.undo()
    answer = as_member.post(
        f"{API}/documents/{document['id']}/questions", json={"question": "TCP el sıkışması"}
    )
    assert answer.json()["document_version"] == 1
    assert answer.json()["is_not_covered"] is False


def test_store_down_on_replace_is_503_and_keeps_version(
    as_moderator, document, make_pdf, store, db, monkeypatch, caplog
) -> None:
    def broken(*args, **kwargs):
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "delete", broken)
    monkeypatch.setattr(store, "upsert", broken)

    response = _replace(as_moderator, document["id"], make_pdf("QUIC"))

    assert response.status_code == 503
    assert _code(response) == "SLIDES_INDEX_UNAVAILABLE"
    db.expire_all()
    assert db.get(CourseDocument, document["id"]).document_version == 1


def test_cleanup_failure_after_index_failure_is_logged(
    as_moderator, course_id, upload, make_pdf, store, monkeypatch, caplog
) -> None:
    def broken(*args, **kwargs):
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "upsert", broken)
    monkeypatch.setattr(store, "delete", broken)

    response = upload(as_moderator, course_id, make_pdf("TCP"))

    assert response.status_code == 503
    assert "Yarım indeksleme temizlenemedi" in caplog.text


def test_replace_clears_leftover_chunks_of_the_new_version(
    as_moderator, document, course_id, make_pdf, store, embedder
) -> None:
    # Çöken bir önceki denemeden kalan v2 parçası yeni v2'ye karışmamalı.
    from app.modules.slides.chunking import chunk_pages

    leftover = chunk_pages(
        [(9, "eski deneme")],
        course_id=course_id,
        deck_id=document["id"],
        document_id=document["id"],
        document_version=2,
    )
    store.upsert(course_id, leftover, embedder.embed([c.text for c in leftover]))

    _replace(as_moderator, document["id"], make_pdf("QUIC"))

    slides = {
        chunk.slide_number
        for chunk, _ in store._items[course_id].values()
        if chunk.metadata["document_id"] == document["id"]
    }
    assert slides == {1}


def test_prune_failure_after_replace_still_succeeds(
    as_moderator, document, make_pdf, store, monkeypatch, caplog
) -> None:
    real_delete = store.delete

    def delete(course_id, *, document_id, older_than=None, version=None):
        if older_than is not None:
            raise RuntimeError("chroma kapalı")
        real_delete(course_id, document_id=document_id, version=version)

    monkeypatch.setattr(store, "delete", delete)

    response = _replace(as_moderator, document["id"], make_pdf("QUIC"))

    assert response.status_code == 200
    assert response.json()["document_version"] == 2
    assert "eski sürüm" in caplog.text


# --- Kaldırma -----------------------------------------------------------------------------------
def test_moderator_removes_document(
    as_moderator, moderator, as_member, document, course_id, store, db
) -> None:
    response = as_moderator.delete(f"{API}/documents/{document['id']}")

    assert response.status_code == 204
    row = db.get(CourseDocument, document["id"])
    assert row.removed_at is not None and row.removed_by == moderator.id
    assert _versions(store, course_id, document["id"]) == set()
    assert as_member.get(f"{API}/courses/{course_id}/documents").json()["items"] == []
    asked = as_member.post(f"{API}/documents/{document['id']}/questions", json={"question": "TCP"})
    assert asked.status_code == 404
    again = as_moderator.delete(f"{API}/documents/{document['id']}")
    assert again.status_code == 404


def test_admin_can_remove(as_admin, document) -> None:
    assert as_admin.delete(f"{API}/documents/{document['id']}").status_code == 204


def test_remove_requires_login(anonymous, document) -> None:
    assert anonymous.delete(f"{API}/documents/{document['id']}").status_code == 401


@pytest.mark.parametrize("who", ["as_member", "as_outsider"])
def test_remove_is_forbidden_for_non_moderators(who, request, document, course_id, store):
    response = request.getfixturevalue(who).delete(f"{API}/documents/{document['id']}")

    assert response.status_code == 403
    assert _code(response) == "NOT_COMMUNITY_MODERATOR"
    assert _versions(store, course_id, document["id"]) == {1}


def test_remove_unknown_document_is_404(as_admin) -> None:
    response = as_admin.delete(f"{API}/documents/999999")

    assert response.status_code == 404
    assert _code(response) == "DOCUMENT_NOT_FOUND"


def test_vector_failure_on_remove_still_removes(
    as_moderator, document, store, db, monkeypatch, caplog
) -> None:
    def broken_delete(*args, **kwargs):
        raise RuntimeError("chroma kapalı")

    monkeypatch.setattr(store, "delete", broken_delete)

    response = as_moderator.delete(f"{API}/documents/{document['id']}")

    assert response.status_code == 204
    assert db.get(CourseDocument, document["id"]).removed_at is not None
    assert "vektörleri silinemedi" in caplog.text


# --- Zamanlar (ADR-0008 §1: ISO 8601, UTC) ------------------------------------------------------
TIME_FIELDS = ("created_at", "updated_at")


def _is_utc(value: str) -> bool:
    return value.endswith(("Z", "+00:00"))


def _listed(client, course_id: int, document_id: int, db) -> dict:
    # Uçlar testin oturumunu paylaşır: GET, kimlik haritasındaki (POST'un bellekteki) nesneyi
    # değil, MySQL'in sakladığı değeri okusun.
    db.expire_all()
    response = client.get(f"{API}/courses/{course_id}/documents")
    assert response.status_code == 200, response.text
    return next(d for d in response.json()["items"] if d["id"] == document_id)


def test_add_and_list_return_utc_times(
    as_moderator, as_member, course_id, upload, make_pdf, db
) -> None:
    created = upload(as_moderator, course_id, make_pdf("TCP")).json()
    listed = _listed(as_member, course_id, created["id"], db)

    for field in TIME_FIELDS:
        assert _is_utc(created[field]), created
        assert _is_utc(listed[field]), listed


def test_replace_returns_utc_times(as_moderator, document, make_pdf) -> None:
    replaced = _replace(as_moderator, document["id"], make_pdf("QUIC")).json()

    for field in TIME_FIELDS:
        assert _is_utc(replaced[field]), replaced


def test_add_returns_the_times_the_list_returns(
    as_moderator, as_member, course_id, upload, make_pdf, db
) -> None:
    created = upload(as_moderator, course_id, make_pdf("TCP")).json()
    listed = _listed(as_member, course_id, created["id"], db)

    assert {f: created[f] for f in TIME_FIELDS} == {f: listed[f] for f in TIME_FIELDS}


def test_replace_returns_the_times_the_list_returns(
    as_moderator, as_member, document, course_id, make_pdf, db
) -> None:
    replaced = _replace(as_moderator, document["id"], make_pdf("QUIC")).json()
    listed = _listed(as_member, course_id, document["id"], db)

    assert {f: replaced[f] for f in TIME_FIELDS} == {f: listed[f] for f in TIME_FIELDS}
