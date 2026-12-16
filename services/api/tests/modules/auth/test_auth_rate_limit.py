"""Giriş, kayıt ve doğrulama uçlarında istek sınırı (#86, NFR-01, NFR-09)."""

from datetime import timedelta

import pytest

from app.main import create_app
from app.modules.auth import limits, service
from app.modules.auth.limits import RateLimitedError, RateLimiter, Rule

WRONG_PASSWORD = "Yanlis-Sifre-999"


def ip(address: str) -> dict[str, str]:
    return {"X-Real-IP": address}


def assert_rate_limited(response) -> None:
    assert response.status_code == 429, response.text
    error = response.json()["error"]
    assert error["code"] == "TOO_MANY_REQUESTS"
    assert error["message"].startswith("Çok fazla deneme yapıldı.")
    assert "dakika sonra tekrar deneyin" in error["message"]
    retry_after = int(response.headers["Retry-After"])
    assert retry_after > 0
    assert error["details"] == {"retry_after_seconds": retry_after}


# --- Onaylanan sınırlar (plan yorumu, #86) -------------------------------------------
def test_limits_match_the_approved_plan() -> None:
    assert (limits.LOGIN_FAILURES_PER_EMAIL.limit, limits.LOGIN_FAILURES_PER_EMAIL.window) == (
        10,
        timedelta(minutes=15),
    )
    assert (limits.LOGIN_PER_IP.limit, limits.LOGIN_PER_IP.window) == (50, timedelta(minutes=5))
    assert (limits.REGISTER_PER_EMAIL.limit, limits.REGISTER_PER_EMAIL.window) == (
        3,
        timedelta(hours=1),
    )
    assert (limits.REGISTER_PER_IP.limit, limits.REGISTER_PER_IP.window) == (
        20,
        timedelta(hours=1),
    )
    assert (limits.RESEND_PER_EMAIL.limit, limits.RESEND_PER_EMAIL.window) == (
        3,
        timedelta(hours=1),
    )
    assert (limits.RESEND_PER_IP.limit, limits.RESEND_PER_IP.window) == (20, timedelta(hours=1))
    assert (limits.VERIFY_PER_IP.limit, limits.VERIFY_PER_IP.window) == (
        30,
        timedelta(minutes=15),
    )


# --- Sınırlayıcının kendisi -----------------------------------------------------------
RULE = Rule("test", limit=2, window=timedelta(minutes=10))


def test_limiter_blocks_after_the_limit_and_reopens_when_the_window_passes(frozen_clock) -> None:
    limiter = RateLimiter()
    limiter.hit((RULE, "a"))
    limiter.hit((RULE, "a"))

    with pytest.raises(RateLimitedError):
        limiter.hit((RULE, "a"))

    frozen_clock.advance(minutes=10)
    limiter.hit((RULE, "a"))


def test_retry_after_counts_until_the_oldest_hit_leaves_the_window(frozen_clock) -> None:
    limiter = RateLimiter()
    limiter.hit((RULE, "a"))
    frozen_clock.advance(minutes=4)
    limiter.hit((RULE, "a"))
    frozen_clock.advance(minutes=2)

    with pytest.raises(RateLimitedError) as caught:
        limiter.hit((RULE, "a"))

    assert caught.value.status_code == 429
    assert caught.value.headers == {"Retry-After": str(4 * 60)}
    assert caught.value.message == "Çok fazla deneme yapıldı. 4 dakika sonra tekrar deneyin."


def test_rejected_hit_is_not_counted(frozen_clock) -> None:
    limiter = RateLimiter()
    limiter.hit((RULE, "a"))
    limiter.hit((RULE, "a"))
    for _ in range(5):
        with pytest.raises(RateLimitedError):
            limiter.hit((RULE, "a"))

    frozen_clock.advance(minutes=10)
    limiter.hit((RULE, "a"))
    limiter.hit((RULE, "a"))


def test_a_full_key_blocks_without_spending_the_other_keys(frozen_clock) -> None:
    other = Rule("other", limit=1, window=timedelta(minutes=10))
    limiter = RateLimiter()
    limiter.hit((RULE, "a"))
    limiter.hit((RULE, "a"))

    with pytest.raises(RateLimitedError):
        limiter.hit((other, "b"), (RULE, "a"))

    limiter.hit((other, "b"))


def test_keys_and_rules_are_counted_separately(frozen_clock) -> None:
    other = Rule("other", limit=2, window=timedelta(minutes=10))
    limiter = RateLimiter()
    for _ in range(2):
        limiter.hit((RULE, "a"))
        limiter.hit((RULE, "b"))
        limiter.hit((other, "a"))


def test_check_does_not_count_and_reset_clears(frozen_clock) -> None:
    limiter = RateLimiter()
    for _ in range(5):
        limiter.check((RULE, "a"))
    limiter.record((RULE, "a"))
    limiter.record((RULE, "a"))
    with pytest.raises(RateLimitedError):
        limiter.check((RULE, "a"))

    limiter.reset(RULE, "a")
    limiter.check((RULE, "a"))


def test_memory_is_bounded(frozen_clock) -> None:
    limiter = RateLimiter(max_keys=3)
    for n in range(10):
        limiter.hit((RULE, f"key-{n}"))

    assert len(limiter) <= 3


def test_expired_keys_are_dropped_first(frozen_clock) -> None:
    limiter = RateLimiter(max_keys=2)
    limiter.hit((RULE, "old"))
    limiter.hit((RULE, "busy"))
    limiter.hit((RULE, "busy"))
    frozen_clock.advance(minutes=10)
    limiter.hit((RULE, "busy"))
    limiter.hit((RULE, "busy"))
    limiter.hit((RULE, "new"))

    # `old` süresi dolduğu için silindi; dolu `busy` anahtarı kalır ve hâlâ sayılır.
    assert len(limiter) == 2
    with pytest.raises(RateLimitedError):
        limiter.hit((RULE, "busy"))


# --- Giriş -----------------------------------------------------------------------------
def test_login_is_blocked_after_ten_failures_even_with_the_right_password(
    auth, frozen_clock
) -> None:
    auth.verified_user()
    for _ in range(10):
        assert auth.login(password=WRONG_PASSWORD).status_code == 401

    blocked = auth.login()

    assert_rate_limited(blocked)
    assert int(blocked.headers["Retry-After"]) == 15 * 60

    frozen_clock.advance(minutes=15)
    assert auth.login().status_code == 200


def test_login_failures_for_one_address_are_counted_across_ips(auth) -> None:
    auth.verified_user()
    for n in range(10):
        response = auth.api.post(
            f"{auth.API}/auth/login",
            json={"email": auth.EMAIL, "password": WRONG_PASSWORD, "client": "web"},
            headers=ip(f"10.0.0.{n}"),
        )
        assert response.status_code == 401

    response = auth.api.post(
        f"{auth.API}/auth/login",
        json={"email": auth.EMAIL, "password": auth.PASSWORD, "client": "web"},
        headers=ip("10.0.1.1"),
    )
    assert_rate_limited(response)


def test_failures_for_unknown_and_normalized_addresses_are_counted_the_same(auth) -> None:
    for _ in range(10):
        assert auth.login(email="  YOK@itu.edu.tr ", password=WRONG_PASSWORD).status_code == 401

    assert_rate_limited(auth.login(email="yok@itu.edu.tr", password=WRONG_PASSWORD))


def test_login_attempt_is_counted_before_the_password_check(auth, monkeypatch) -> None:
    # Sayım scrypt'ten sonra yapılsaydı aynı anda gelen yanlış denemelerin hepsi kontrolden
    # geçerdi (thread havuzu kadar). Şifre kontrolü sürerken bu deneme zaten sayılmış olmalı.
    for _ in range(9):
        assert auth.login(password=WRONG_PASSWORD).status_code == 401
    seen: list[bool] = []
    real_login = service.login

    def login_and_peek(db, payload):
        limiter = auth.api.app.state.auth_rate_limiter
        try:
            limiter.check((limits.LOGIN_FAILURES_PER_EMAIL, auth.EMAIL))
            seen.append(False)
        except RateLimitedError:
            seen.append(True)
        return real_login(db, payload)

    monkeypatch.setattr(service, "login", login_and_peek)
    assert auth.login(password=WRONG_PASSWORD).status_code == 401

    assert seen == [True]


def test_correct_password_on_an_unverified_account_is_not_counted(auth) -> None:
    assert auth.register().status_code == 201

    for _ in range(12):
        assert auth.code(auth.login()) == "EMAIL_NOT_VERIFIED"


def test_successful_login_resets_the_failure_count(auth) -> None:
    auth.verified_user()
    for _ in range(2):
        for _ in range(9):
            assert auth.login(password=WRONG_PASSWORD).status_code == 401
        assert auth.login().status_code == 200


def test_repeated_successful_logins_are_not_blocked(auth) -> None:
    auth.verified_user()

    for _ in range(15):
        assert auth.login().status_code == 200


def test_login_is_limited_per_ip(auth, frozen_clock) -> None:
    for n in range(50):
        response = auth.api.post(
            f"{auth.API}/auth/login",
            json={"email": f"kisi{n}@itu.edu.tr", "password": WRONG_PASSWORD, "client": "web"},
            headers=ip("10.1.1.1"),
        )
        assert response.status_code == 401

    body = {"email": "baska@itu.edu.tr", "password": WRONG_PASSWORD, "client": "web"}
    assert_rate_limited(auth.api.post(f"{auth.API}/auth/login", json=body, headers=ip("10.1.1.1")))
    other_ip = auth.api.post(f"{auth.API}/auth/login", json=body, headers=ip("10.1.1.2"))
    assert other_ip.status_code == 401

    frozen_clock.advance(minutes=5)
    again = auth.api.post(f"{auth.API}/auth/login", json=body, headers=ip("10.1.1.1"))
    assert again.status_code == 401


# --- Kayıt -----------------------------------------------------------------------------
def test_register_is_limited_per_address_and_sends_no_email(auth, frozen_clock) -> None:
    for _ in range(3):
        assert auth.register().status_code == 201
        frozen_clock.advance(minutes=2)
    sent = len(auth.sender.sent_to(auth.EMAIL))
    assert sent == 3

    assert_rate_limited(auth.register())
    assert len(auth.sender.sent_to(auth.EMAIL)) == sent

    frozen_clock.advance(hours=1)
    assert auth.register().status_code == 201


def test_register_is_limited_per_ip_and_sends_no_email(auth) -> None:
    for n in range(20):
        response = auth.api.post(
            f"{auth.API}/auth/register",
            json={"email": f"ogr{n}@itu.edu.tr", "password": auth.PASSWORD, "full_name": "Öğr"},
            headers=ip("10.2.2.2"),
        )
        assert response.status_code == 201

    body = {"email": "son@itu.edu.tr", "password": auth.PASSWORD, "full_name": "Öğr"}
    assert_rate_limited(
        auth.api.post(f"{auth.API}/auth/register", json=body, headers=ip("10.2.2.2"))
    )
    assert auth.sender.sent_to("son@itu.edu.tr") == []

    other_ip = auth.api.post(f"{auth.API}/auth/register", json=body, headers=ip("10.2.2.3"))
    assert other_ip.status_code == 201


# --- Doğrulama linkini yeniden gönderme ------------------------------------------------
def test_resend_is_limited_per_address_and_sends_no_email(auth, frozen_clock) -> None:
    assert auth.register().status_code == 201
    for _ in range(3):
        frozen_clock.advance(minutes=2)
        assert auth.resend().status_code == 202
    sent = len(auth.sender.sent_to(auth.EMAIL))
    assert sent == 4

    frozen_clock.advance(minutes=2)
    assert_rate_limited(auth.resend())
    assert len(auth.sender.sent_to(auth.EMAIL)) == sent


def test_resend_limit_does_not_reveal_whether_the_account_exists(auth) -> None:
    for _ in range(3):
        assert auth.resend(email="yok@itu.edu.tr").status_code == 202

    assert_rate_limited(auth.resend(email="yok@itu.edu.tr"))


def test_resend_is_limited_per_ip(auth) -> None:
    for n in range(20):
        response = auth.api.post(
            f"{auth.API}/auth/resend-verification",
            json={"email": f"ogr{n}@itu.edu.tr"},
            headers=ip("10.3.3.3"),
        )
        assert response.status_code == 202

    body = {"email": "son@itu.edu.tr"}
    assert_rate_limited(
        auth.api.post(f"{auth.API}/auth/resend-verification", json=body, headers=ip("10.3.3.3"))
    )


# --- E-posta doğrulama -----------------------------------------------------------------
def test_verify_email_is_limited_per_ip(auth) -> None:
    body = {"token": "uydurma-token", "password": auth.PASSWORD}
    for _ in range(30):
        response = auth.api.post(f"{auth.API}/auth/verify-email", json=body, headers=ip("10.4.4.4"))
        assert response.status_code == 400

    assert_rate_limited(
        auth.api.post(f"{auth.API}/auth/verify-email", json=body, headers=ip("10.4.4.4"))
    )
    other_ip = auth.api.post(f"{auth.API}/auth/verify-email", json=body, headers=ip("10.4.4.5"))
    assert other_ip.status_code == 400


# --- İstemci IP'si ---------------------------------------------------------------------
def test_without_x_real_ip_the_connection_address_is_used(auth) -> None:
    body = {"token": "uydurma-token", "password": auth.PASSWORD}
    for _ in range(30):
        assert auth.api.post(f"{auth.API}/auth/verify-email", json=body).status_code == 400

    assert_rate_limited(auth.api.post(f"{auth.API}/auth/verify-email", json=body))


def test_long_x_real_ip_values_are_cut_to_one_key(auth) -> None:
    # Başlık sınırsız uzunlukta gelebilir; anahtar 64 karakterle kesilir (IPv6 en fazla 45).
    body = {"token": "uydurma-token", "password": auth.PASSWORD}
    prefix = "1" * 64
    for n in range(30):
        response = auth.api.post(
            f"{auth.API}/auth/verify-email", json=body, headers=ip(f"{prefix}{n:04d}" * 50)
        )
        assert response.status_code == 400

    assert_rate_limited(
        auth.api.post(f"{auth.API}/auth/verify-email", json=body, headers=ip(prefix + "x"))
    )


# --- Sözleşme --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "path", ["/auth/login", "/auth/register", "/auth/resend-verification", "/auth/verify-email"]
)
def test_openapi_documents_429(path: str) -> None:
    spec = create_app().openapi()

    assert "429" in spec["paths"][f"/api/v1{path}"]["post"]["responses"]
