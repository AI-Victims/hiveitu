"""Kayıt ve e-posta doğrulama (FR-01, FR-02, UC-01, NFR-09)."""

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.users.public import User


# --- Kayıt (FR-01) ------------------------------------------------------------
def test_register_creates_unverified_student_and_sends_link(auth, email_sender) -> None:
    response = auth.register(email="Ayse@ITU.edu.tr")

    assert response.status_code == 201
    body = response.json()
    assert body["verification_email_sent"] is True
    user = body["user"]
    assert user["email"] == "ayse@itu.edu.tr"
    assert user["full_name"] == auth.FULL_NAME
    assert user["roles"] == ["student"]
    assert user["email_verified"] is False
    assert "password" not in response.text.lower()

    [mail] = email_sender.outbox
    assert mail.to == "ayse@itu.edu.tr"
    assert mail.link.startswith(f"{get_settings().web_base_url}/verify-email?token=")


@pytest.mark.parametrize(
    "email", ["ayse@gmail.com", "ayse@itu.edu.tr.evil.com", "ayse@student.itu.edu.tr"]
)
def test_register_rejects_other_domains(auth, email_sender, email: str) -> None:
    response = auth.register(email=email)

    assert response.status_code == 422
    assert auth.code(response) == "EMAIL_DOMAIN_NOT_ALLOWED"
    assert email_sender.outbox == []


@pytest.mark.parametrize("email", ["ayşe@itu.edu.tr", "çağrı@itu.edu.tr"])
def test_register_rejects_non_ascii_addresses(auth, email_sender, email: str) -> None:
    # MySQL karşılaştırması aksanları yok sayar (`ayşe@` = `ayse@`). Aksanlı bir varyant,
    # gerçek adresin sahibinin kaydını engellememeli.
    response = auth.register(email=email)

    assert response.status_code == 422
    assert auth.code(response) == "EMAIL_INVALID"
    assert email_sender.outbox == []


@pytest.mark.parametrize("email", ["ayse+1@itu.edu.tr", "ayse+oy@itu.edu.tr", "ayse%x@itu.edu.tr"])
def test_register_rejects_plus_and_percent_addresses(auth, email_sender, email: str) -> None:
    # Posta sunucusu `+` adreslerini aynı kutuya teslim eder (plus addressing). Kabul
    # edilseydi bir öğrenci tek kutuyla sınırsız doğrulanmış hesap açıp imza ve talep
    # sayılarını şişirebilirdi. İTÜ kullanıcı adlarında `+` ve `%` yok.
    response = auth.register(email=email)

    assert response.status_code == 422
    assert auth.code(response) == "EMAIL_INVALID"
    assert email_sender.outbox == []


@pytest.mark.parametrize(
    "email", ["ayse.yilmaz@itu.edu.tr", "ayse_y@itu.edu.tr", "a-yilmaz23@itu.edu.tr"]
)
def test_register_accepts_dots_underscores_and_hyphens(auth, email: str) -> None:
    assert auth.register(email=email).status_code == 201


def test_verified_address_cannot_register_again(auth, email_sender) -> None:
    auth.register()
    auth.verify(email_sender.last_token())

    again = auth.register(email=auth.EMAIL.upper(), full_name="Başka Biri")

    assert again.status_code == 409
    assert auth.code(again) == "EMAIL_ALREADY_REGISTERED"
    assert again.json()["error"]["details"] == {}
    assert auth.login().status_code == 200  # mevcut hesap değişmez


def test_registering_an_unverified_address_again_replaces_its_details(auth, email_sender) -> None:
    # UC-01 A1: doğrulanmamış adres yeniden kaydedilirse akış yeni kayıt gibi sürer.
    assert auth.register(password="Ilk-Sifre-123", full_name="İlk Ad").status_code == 201

    again = auth.register(email=auth.EMAIL.upper(), full_name="Son Ad")

    assert again.status_code == 201
    assert again.json()["user"]["full_name"] == "Son Ad"
    assert again.json()["verification_email_sent"] is True
    # Bekleme süresinde yeni e-posta gitmez; önceki link yeni şifreyle çalışır.
    assert len(email_sender.outbox) == 1
    token = email_sender.last_token()
    assert auth.code(auth.verify(token, password="Ilk-Sifre-123")) == "INVALID_CREDENTIALS"
    verified = auth.verify(token)
    assert verified.status_code == 200
    assert verified.json()["user"]["full_name"] == "Son Ad"
    assert auth.code(auth.login(password="Ilk-Sifre-123")) == "INVALID_CREDENTIALS"
    assert auth.login().status_code == 200


def test_preregistered_address_cannot_be_hijacked(auth, email_sender, frozen_clock) -> None:
    # Saldırgan, Ayşe'nin adresini kendi şifresiyle önceden kaydeder. Link Ayşe'ye gider.
    auth.register(password="Saldirgan-Sifre-1")
    frozen_clock.advance(minutes=1)

    # Ayşe kendi şifresiyle kayıt olur ve kendisine gelen linki açar.
    assert auth.register().status_code == 201
    assert auth.verify(email_sender.last_token()).status_code == 200

    assert auth.code(auth.login(password="Saldirgan-Sifre-1")) == "INVALID_CREDENTIALS"
    assert auth.login().status_code == 200


def test_attacker_reregistering_cannot_get_their_password_verified(
    auth, email_sender, frozen_clock
) -> None:
    # Ayşe kayıt olur; saldırgan linke tıklanmadan önce aynı adresi kendi şifresiyle
    # yeniden kaydeder. Ayşe linki kendi şifresiyle açar: doğrulama olmaz, hesap
    # saldırganın şifresine bağlanmaz.
    auth.register()
    frozen_clock.advance(minutes=1)
    auth.register(password="Saldirgan-Sifre-1")

    first, latest = email_sender.sent_to(auth.EMAIL)
    assert auth.code(auth.verify(first.token)) == "VERIFICATION_LINK_INVALID"  # yenisi geldi
    assert auth.code(auth.verify(latest.token)) == "INVALID_CREDENTIALS"
    assert auth.code(auth.login(password="Saldirgan-Sifre-1")) == "EMAIL_NOT_VERIFIED"

    # Ayşe yeniden kayıt olunca kendi şifresiyle doğrular.
    frozen_clock.advance(minutes=1)
    auth.register()
    assert auth.verify(email_sender.last_token()).status_code == 200
    assert auth.login().status_code == 200


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "ayse@itu.edu.tr", "password": "kisa", "full_name": "Ayşe"},
        {"email": "ayse@itu.edu.tr", "password": "Guclu-Sifre-123", "full_name": ""},
        {"email": "ayse@itu.edu.tr", "password": "Guclu-Sifre-123"},
        {"email": "e-posta-degil", "password": "Guclu-Sifre-123", "full_name": "Ayşe"},
    ],
    ids=["short-password", "empty-name", "missing-name", "not-an-email"],
)
def test_register_validation(api, payload: dict) -> None:
    response = api.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "Guclu-Sifre-123" not in response.text


def test_password_is_not_stored_readably(auth, db: Session) -> None:
    auth.register()

    user = db.scalar(select(User).where(User.email == auth.EMAIL))

    assert user is not None
    assert user.password_hash
    assert auth.PASSWORD not in user.password_hash


# --- Doğrulama (FR-02) --------------------------------------------------------
def test_verification_requires_the_accounts_password(auth, email_sender) -> None:
    auth.register()
    token = email_sender.last_token()

    wrong = auth.verify(token, password="Yanlis-Sifre-123")

    assert wrong.status_code == 401
    assert auth.code(wrong) == "INVALID_CREDENTIALS"
    assert auth.code(auth.login()) == "EMAIL_NOT_VERIFIED"
    assert auth.verify(token).status_code == 200


def test_verification_without_password_is_a_validation_error(auth, email_sender) -> None:
    auth.register()

    response = auth.api.post(
        f"{auth.API}/auth/verify-email", json={"token": email_sender.last_token()}
    )

    assert response.status_code == 422
    assert auth.code(response) == "VALIDATION_ERROR"


def test_unverified_account_cannot_log_in_until_link_is_used(auth, email_sender) -> None:
    auth.register()

    before = auth.login()
    assert before.status_code == 403
    assert auth.code(before) == "EMAIL_NOT_VERIFIED"

    verified = auth.verify(email_sender.last_token())
    assert verified.status_code == 200
    assert verified.json()["user"]["email_verified"] is True

    assert auth.login().status_code == 200


def test_expired_link_is_refused_and_resend_after_cooldown_sends_a_working_link(
    auth, email_sender, frozen_clock
) -> None:
    auth.register()
    old_token = email_sender.last_token()

    frozen_clock.advance(hours=24, minutes=1)
    expired = auth.verify(old_token)

    assert expired.status_code == 400
    assert auth.code(expired) == "VERIFICATION_LINK_EXPIRED"
    assert auth.code(auth.login()) == "EMAIL_NOT_VERIFIED"
    auto_token = email_sender.last_token()  # UC-01 A2: kendiliğinden giden link

    # Otomatik linkten sonraki 60 sn'lik bekleme süresinin dışında: resend gerçekten gönderir.
    frozen_clock.advance(seconds=61)
    assert auth.resend().status_code == 202
    assert len(email_sender.sent_to(auth.EMAIL)) == 3
    resent_token = email_sender.last_token()
    assert resent_token not in (old_token, auto_token)

    assert auth.code(auth.verify(auto_token)) == "VERIFICATION_LINK_INVALID"
    assert auth.verify(resent_token).status_code == 200


def test_expired_link_sends_a_new_link_automatically(auth, email_sender, frozen_clock) -> None:
    # UC-01 A2 (Requirements Spec v1.1): süresi dolmuş link açılınca yeni linki sistem
    # kendisi gönderir; kullanıcının ayrıca "yeni link iste" demesi gerekmez.
    auth.register()
    old_token = email_sender.last_token()

    frozen_clock.advance(hours=24, minutes=1)
    expired = auth.verify(old_token)

    assert expired.status_code == 400
    assert auth.code(expired) == "VERIFICATION_LINK_EXPIRED"
    error = expired.json()["error"]
    assert error["details"] == {"new_link_sent": True}
    assert "gönderildi" in error["message"]
    assert len(email_sender.sent_to(auth.EMAIL)) == 2
    new_token = email_sender.last_token()
    assert new_token != old_token
    assert auth.verify(new_token).status_code == 200


def test_expired_link_opened_again_sends_no_more_emails(auth, email_sender, frozen_clock) -> None:
    # Yeni link gönderilince eski link geçersiz olur; aynı eski linki tekrar açmak (ör. e-posta
    # link tarayıcısı) e-posta yağdıramaz.
    auth.register()
    old_token = email_sender.last_token()
    frozen_clock.advance(hours=24, minutes=1)
    assert auth.code(auth.verify(old_token)) == "VERIFICATION_LINK_EXPIRED"

    again = auth.verify(old_token)

    assert again.status_code == 400
    assert auth.code(again) == "VERIFICATION_LINK_INVALID"
    assert len(email_sender.sent_to(auth.EMAIL)) == 2


def test_expired_link_when_email_service_is_down(auth, email_sender, frozen_clock) -> None:
    # Yeni link gönderilemezse kullanıcı bunu öğrenir ve sonra yeni link isteyebilir (NFR-09).
    auth.register()
    old_token = email_sender.last_token()
    frozen_clock.advance(hours=24, minutes=1)
    email_sender.fail = True

    expired = auth.verify(old_token)

    assert expired.status_code == 400
    assert auth.code(expired) == "VERIFICATION_LINK_EXPIRED"
    error = expired.json()["error"]
    assert error["details"] == {"new_link_sent": False}
    assert "Yeni bir link isteyin" in error["message"]

    email_sender.fail = False
    assert auth.resend().status_code == 202
    assert auth.verify(email_sender.last_token()).status_code == 200


def test_link_is_valid_just_before_expiry(auth, email_sender, frozen_clock) -> None:
    auth.register()
    frozen_clock.advance(hours=23, minutes=59)

    assert auth.verify(email_sender.last_token()).status_code == 200


def test_used_link_reports_success_again(auth, email_sender, db: Session) -> None:
    # Çift tıklama veya e-posta sistemindeki link tarayıcısı (ör. Safe Links) linki
    # kullanıcıdan önce açabilir. Hesap zaten doğrulandığı için kullanıcı hata görmemeli.
    auth.register()
    token = email_sender.last_token()
    first = auth.verify(token)
    assert first.status_code == 200
    verified_at = db.scalar(select(User.email_verified_at).where(User.email == auth.EMAIL))

    again = auth.verify(token)

    assert again.status_code == 200
    assert again.json() == first.json()
    # Linki ele geçiren biri şifre olmadan kullanıcı bilgisini alamaz.
    assert auth.code(auth.verify(token, password="Yanlis-Sifre-123")) == "INVALID_CREDENTIALS"
    # İkinci açılış doğrulama zamanını değiştirmez.
    db.expire_all()
    assert db.scalar(select(User.email_verified_at).where(User.email == auth.EMAIL)) == (
        verified_at
    )


def test_used_link_is_refused_after_it_expires(auth, email_sender, frozen_clock) -> None:
    auth.register()
    token = email_sender.last_token()
    assert auth.verify(token).status_code == 200

    frozen_clock.advance(hours=24, minutes=1)
    response = auth.verify(token)

    assert response.status_code == 400
    assert auth.code(response) == "VERIFICATION_LINK_INVALID"


def test_forged_link_is_refused(auth) -> None:
    response = auth.verify("uydurma-token")

    assert response.status_code == 400
    assert auth.code(response) == "VERIFICATION_LINK_INVALID"


def test_resend_replaces_previous_link(auth, email_sender, frozen_clock) -> None:
    auth.register()
    old_token = email_sender.last_token()

    frozen_clock.advance(minutes=1)  # yeniden gönderim bekleme süresinin dışında
    assert auth.resend().status_code == 202
    new_token = email_sender.last_token()

    assert new_token != old_token
    assert auth.code(auth.verify(old_token)) == "VERIFICATION_LINK_INVALID"
    assert auth.verify(new_token).status_code == 200


@pytest.mark.parametrize("case", ["unknown", "already-verified"])
def test_resend_does_not_reveal_accounts(auth, email_sender, case: str) -> None:
    if case == "already-verified":
        auth.register()
        auth.verify(email_sender.last_token())
    sent_before = len(email_sender.outbox)

    response = auth.resend(email="kimse@itu.edu.tr" if case == "unknown" else auth.EMAIL)

    assert response.status_code == 202
    assert len(email_sender.outbox) == sent_before


def test_resend_ignores_accent_variants_of_an_address(auth, email_sender, frozen_clock) -> None:
    auth.register()
    frozen_clock.advance(minutes=1)

    assert auth.resend(email="ayşe@itu.edu.tr").status_code == 202

    assert len(email_sender.outbox) == 1


def test_resend_has_a_cooldown(auth, email_sender, frozen_clock) -> None:
    # Sınırsız yeniden gönderim, e-posta servisinin günlük kotasını tüketebilir (NFR-09).
    auth.register()
    first_token = email_sender.last_token()

    frozen_clock.advance(seconds=59)
    response = auth.resend()

    assert response.status_code == 202  # yanıt değişmez; hesabın durumu sızmaz
    assert len(email_sender.sent_to(auth.EMAIL)) == 1

    frozen_clock.advance(seconds=1)  # kayıttan 60 sn sonra
    assert auth.resend().status_code == 202
    assert len(email_sender.sent_to(auth.EMAIL)) == 2
    assert email_sender.last_token() != first_token


def test_link_sent_before_a_suppressed_resend_still_works(auth, email_sender) -> None:
    auth.register()
    token = email_sender.last_token()

    assert auth.resend().status_code == 202  # bekleme süresinde: gönderilmez

    assert auth.verify(token).status_code == 200


def test_resend_cooldown_is_per_account(auth, email_sender) -> None:
    auth.register()
    auth.register(email="mehmet@itu.edu.tr")

    assert auth.resend(email="mehmet@itu.edu.tr").status_code == 202
    assert auth.resend().status_code == 202

    assert len(email_sender.outbox) == 2  # yalnızca kayıt e-postaları


# --- E-posta servisi çalışmıyor (UC-01 E2, NFR-09) -----------------------------
def test_account_is_created_when_email_service_is_down(auth, email_sender) -> None:
    email_sender.fail = True

    response = auth.register()

    assert response.status_code == 201
    assert response.json()["verification_email_sent"] is False
    assert response.json()["user"]["email_verified"] is False
    assert auth.code(auth.login()) == "EMAIL_NOT_VERIFIED"

    # Servis geri gelince link hemen yeniden istenebilir: gönderilemeyen e-posta
    # bekleme süresini başlatmaz.
    email_sender.fail = False
    assert auth.resend().status_code == 202
    assert auth.verify(email_sender.last_token()).status_code == 200
    assert auth.login().status_code == 200


def test_resend_while_email_service_is_down_reports_failure(
    auth, email_sender, frozen_clock
) -> None:
    auth.register()
    frozen_clock.advance(minutes=1)
    email_sender.fail = True

    response = auth.resend()

    assert response.status_code == 503
    assert auth.code(response) == "EMAIL_SERVICE_UNAVAILABLE"

    # Başarısız gönderim bekleme süresini başlatmaz; servis dönünce hemen denenebilir.
    email_sender.fail = False
    assert auth.resend().status_code == 202
    assert len(email_sender.sent_to(auth.EMAIL)) == 2
    assert auth.verify(email_sender.last_token()).status_code == 200
