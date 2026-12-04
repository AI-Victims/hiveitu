"""Kayıt, e-posta doğrulama, giriş/çıkış ve oturum yönetimi (T-01.1).

Oturum modeli:
- Girişte bir `AuthSession` açılır; kesin bitişi girişte sabitlenir (web 1 gün, mobil 30 gün).
- Access token kısa ömürlüdür (`ACCESS_TOKEN_TTL`); refresh token ile yenilenir. Refresh token
  her kullanımda değişir (rotation), ama oturumun bitişi uzamaz.
- Her istekte oturum ve kullanıcı DB'den okunur: rol değişikliği bir sonraki istekte geçerli
  olur, askıya alınan kullanıcının oturumları hemen reddedilir (FR-43).
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    UnauthorizedError,
)
from app.modules.users.public import (
    User,
    create_user,
    get_user,
    get_user_by_email,
    mark_email_verified,
    to_user_out,
)

from . import clock, schemas
from .email import EmailDeliveryError, EmailSender
from .models import AuthSession, ClientType, EmailVerification
from .security import (
    ACCESS_TOKEN_TTL,
    create_access_token,
    hash_password,
    hash_token,
    new_token,
    verify_password,
)

logger = logging.getLogger(__name__)

VERIFICATION_LINK_TTL = timedelta(hours=24)
# Aynı hesaba bu süre içinde ikinci doğrulama e-postası gönderilmez (e-posta kotası, NFR-09).
RESEND_COOLDOWN = timedelta(seconds=60)
SESSION_TTL: dict[ClientType, timedelta] = {
    ClientType.WEB: timedelta(days=1),
    ClientType.MOBILE: timedelta(days=30),
}

_BEARER = {"WWW-Authenticate": "Bearer"}
# Bilinmeyen e-postayla girişte de bir hash hesaplanır; yanıt süresi hesabın varlığını sızdırmaz.
_DUMMY_PASSWORD_HASH = hash_password("hiveitu-olmayan-kullanici")


# --- Hatalar ----------------------------------------------------------------------
def _session_expired() -> UnauthorizedError:
    return UnauthorizedError(
        "SESSION_EXPIRED", "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.", headers=_BEARER
    )


def _account_suspended() -> ForbiddenError:
    return ForbiddenError("ACCOUNT_SUSPENDED", "Hesabınız askıya alındı.")


# --- E-posta alan adı (FR-01) ----------------------------------------------------
def normalize_email(email: str) -> str:
    return email.strip().lower()


def is_allowed_email(email: str) -> bool:
    local, at, domain = normalize_email(email).rpartition("@")
    allowed = get_settings().allowed_email_domain.lower()
    return bool(at) and bool(local) and "@" not in local and domain == allowed


# --- Doğrulama linki ----------------------------------------------------------------
def _issue_verification_token(db: Session, user: User, now: datetime) -> str:
    """Yeni link üretir; kullanılmamış eski linkler geçersiz olur."""
    db.execute(
        delete(EmailVerification).where(
            EmailVerification.user_id == user.id, EmailVerification.used_at.is_(None)
        )
    )
    token = new_token()
    db.add(
        EmailVerification(
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=now,
            expires_at=now + VERIFICATION_LINK_TTL,
        )
    )
    return token


def _send_verification(db: Session, sender: EmailSender, user: User, token: str) -> bool:
    """Linki gönderir. Gönderilemezse link silinir: kimseye ulaşmamış bir link olmamalı ve
    yeniden gönderim bekleme süresini başlatmamalı."""
    link = f"{get_settings().web_base_url.rstrip('/')}/verify-email?token={token}"
    try:
        sender.send_verification(to=user.email, full_name=user.full_name, link=link)
    except EmailDeliveryError as exc:
        logger.warning("Doğrulama e-postası gönderilemedi (user_id=%s): %s", user.id, exc)
        db.execute(
            delete(EmailVerification).where(EmailVerification.token_hash == hash_token(token))
        )
        db.commit()
        return False
    return True


def _recently_sent(db: Session, user: User, now: datetime) -> bool:
    latest = db.scalar(
        select(EmailVerification.created_at)
        .where(EmailVerification.user_id == user.id, EmailVerification.used_at.is_(None))
        .order_by(EmailVerification.created_at.desc())
        .limit(1)
    )
    return latest is not None and now < latest + RESEND_COOLDOWN


def register(db: Session, sender: EmailSender, payload: schemas.RegisterIn) -> schemas.RegisterOut:
    email = normalize_email(payload.email)
    if not is_allowed_email(email):
        domain = get_settings().allowed_email_domain
        raise AppError(
            "EMAIL_DOMAIN_NOT_ALLOWED",
            f"Yalnızca @{domain} uzantılı adreslerle kayıt olunabilir.",
            status_code=422,
        )
    existing = get_user_by_email(db, email)
    if existing is not None:
        raise _already_registered(existing)

    now = clock.utcnow()
    try:
        user = create_user(
            db,
            email=email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
        )
        token = _issue_verification_token(db, user, now)
        db.commit()  # e-posta gönderilemese bile hesap kalır (UC-01 E2)
    except IntegrityError as exc:  # aynı anda iki kayıt isteği
        db.rollback()
        raced = get_user_by_email(db, email)
        if raced is None:
            raise
        raise _already_registered(raced) from exc

    sent = _send_verification(db, sender, user, token)
    return schemas.RegisterOut(user=to_user_out(user), verification_email_sent=sent)


def _already_registered(user: User) -> ConflictError:
    return ConflictError(
        "EMAIL_ALREADY_REGISTERED",
        "Bu adresle zaten bir hesap var. Giriş yapabilirsiniz.",
        details={"can_resend_verification": not user.email_verified},
    )


def verify_email(db: Session, token: str) -> User:
    now = clock.utcnow()
    row = db.scalar(
        select(EmailVerification).where(EmailVerification.token_hash == hash_token(token))
    )
    expired = row is not None and now >= row.expires_at
    if row is None or (expired and row.used_at is not None):
        raise BadRequestError("VERIFICATION_LINK_INVALID", "Doğrulama linki geçersiz.")
    if expired:
        raise BadRequestError(
            "VERIFICATION_LINK_EXPIRED", "Doğrulama linkinin süresi doldu. Yeni bir link isteyin."
        )
    user = get_user(db, row.user_id)
    if user is None:
        raise BadRequestError("VERIFICATION_LINK_INVALID", "Doğrulama linki geçersiz.")
    if row.used_at is not None:
        # Süresi içinde tekrar açılan link (çift tıklama, e-posta link tarayıcısı):
        # hesap zaten doğrulandı, aynı sonucu döndür.
        return user
    mark_email_verified(db, user, at=now)
    row.used_at = now
    db.commit()
    return user


def resend_verification(db: Session, sender: EmailSender, email: str) -> None:
    """Doğrulanmamış hesaba yeni link gönderir. Hesap yoksa, doğrulanmışsa veya son link
    `RESEND_COOLDOWN` içinde gönderildiyse sessizce biter (yanıt hesabın durumunu sızdırmaz;
    bekleme süresinde önceki link geçerli kalır)."""
    user = get_user_by_email(db, normalize_email(email))
    if user is None or user.email_verified:
        return
    now = clock.utcnow()
    if _recently_sent(db, user, now):
        return
    token = _issue_verification_token(db, user, now)
    db.commit()
    if not _send_verification(db, sender, user, token):
        raise AppError(
            "EMAIL_SERVICE_UNAVAILABLE",
            "Doğrulama e-postası şu anda gönderilemiyor. Lütfen biraz sonra tekrar deneyin.",
            status_code=503,
        )


# --- Giriş / oturum (FR-03, FR-05, NFR-02) -----------------------------------------
@dataclass(frozen=True)
class _IssuedTokens:
    access_token: str
    refresh_token: str
    session: AuthSession


def _token_out(issued: _IssuedTokens) -> schemas.TokenOut:
    return schemas.TokenOut(
        access_token=issued.access_token,
        refresh_token=issued.refresh_token,
        expires_in=int(ACCESS_TOKEN_TTL.total_seconds()),
        session_expires_at=issued.session.expires_at.replace(tzinfo=UTC),
    )


def login(db: Session, payload: schemas.LoginIn) -> schemas.TokenOut:
    user = get_user_by_email(db, normalize_email(payload.email))
    password_ok = verify_password(
        payload.password, user.password_hash if user else _DUMMY_PASSWORD_HASH
    )
    if user is None or not password_ok:
        raise UnauthorizedError("INVALID_CREDENTIALS", "E-posta adresi veya şifre hatalı.")
    if user.is_suspended:
        raise _account_suspended()
    if not user.email_verified:
        raise ForbiddenError(
            "EMAIL_NOT_VERIFIED",
            "Giriş yapmadan önce e-posta adresinizi doğrulayın.",
            details={"can_resend_verification": True},
        )

    now = clock.utcnow()
    refresh_token = new_token()
    session = AuthSession(
        user_id=user.id,
        client=payload.client.value,
        refresh_token_hash=hash_token(refresh_token),
        session_version=user.session_version,
        created_at=now,
        expires_at=now + SESSION_TTL[payload.client],
    )
    db.add(session)
    db.flush()
    issued = _IssuedTokens(
        create_access_token(user_id=user.id, session_id=session.id, now=now), refresh_token, session
    )
    db.commit()
    return _token_out(issued)


def check_session(db: Session, session: AuthSession | None, now: datetime) -> User:
    """Oturum ve kullanıcı hâlâ geçerli mi? Geçerliyse kullanıcıyı döndürür."""
    if session is None or session.revoked_at is not None:
        raise _session_expired()
    user = get_user(db, session.user_id)
    if user is None:
        raise _session_expired()
    if user.is_suspended:
        raise _account_suspended()
    if session.session_version != user.session_version or now >= session.expires_at:
        raise _session_expired()
    return user


def refresh(db: Session, refresh_token: str) -> schemas.TokenOut:
    now = clock.utcnow()
    session = db.scalar(
        select(AuthSession).where(AuthSession.refresh_token_hash == hash_token(refresh_token))
    )
    if session is None:
        raise _session_expired()
    user = check_session(db, session, now)
    new_refresh = new_token()
    session.refresh_token_hash = hash_token(new_refresh)
    issued = _IssuedTokens(
        create_access_token(user_id=user.id, session_id=session.id, now=now), new_refresh, session
    )
    db.commit()
    return _token_out(issued)


def logout(db: Session, session_id: int) -> None:
    session = db.get(AuthSession, session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = clock.utcnow()
        db.commit()
