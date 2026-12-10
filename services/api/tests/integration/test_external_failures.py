"""Dış servis hataları (Q-06, #46; NFR-09): e-posta servisi çökünce sistemin geri kalanı çalışır.

E-posta göndericisi sahte (ağ yok). Brevo istemcisinin kendi hata dönüşümleri auth modülünün
testlerinde; burada servis kapalıyken diğer modüllerin etkilenmediği denenir.

AI sağlayıcısı: main'de henüz LLM kullanan bir uç yok; #125 (slides) merge olunca bu dosyaya
"LLM çökünce 503, diğer uçlar çalışır" testi eklenecek.
"""

from fastapi.testclient import TestClient
from integration_support import API, Accounts, FakeEmailSender, bearer, code, load_courses
from sqlalchemy.orm import Session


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
