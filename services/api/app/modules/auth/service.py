"""Kayıt, e-posta doğrulama, giriş/çıkış ve oturum yönetimi (T-01.1).

Oturum modeli:
- Girişte bir `AuthSession` açılır; kesin bitişi girişte sabitlenir (web 1 gün, mobil 30 gün).
- Access token kısa ömürlüdür (`ACCESS_TOKEN_TTL`); refresh token ile yenilenir. Refresh token
  her kullanımda değişir (rotation), ama oturumun bitişi uzamaz.
- Yerine yenisi verilmiş her refresh token hatırlanır (`UsedRefreshToken`, #66). Böyle bir
  token, değiştirildikten sonraki `REFRESH_REUSE_GRACE` içinde gelirse (ör. iki sekme, ağ
  tekrarı) yeni token verilmez ama oturum açık kalır; daha sonra gelirse token çalınmış
  sayılır ve oturum kapatılır. Aynı token'la eşzamanlı iki yenilemeden yalnızca biri
  başarılı olur ve kapatılmış bir oturum yenilenmez (koşullu `UPDATE`).
- Doğrulama linki şifreyle birlikte kullanılır ve doğrulanmamış bir adrese yeniden kayıt,
  hesabın ad/şifresini yeniler. Böylece başkasının şifresiyle önceden açılmış bir hesap,
  adresin gerçek sahibi linki açtığında saldırganın şifresiyle doğrulanamaz.
- Her istekte oturum ve kullanıcı DB'den okunur: rol değişikliği bir sonraki istekte geçerli
  olur, askıya alınan kullanıcının oturumları hemen reddedilir (FR-43).
"""

import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import NoReturn

from sqlalchemy import delete, or_, select, update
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
    update_unverified_user,
)

from . import clock, schemas
from .email import EmailDeliveryError, EmailSender
from .models import (
    AuthHandoffCode,
    AuthSession,
    ClientType,
    EmailVerification,
    UsedRefreshToken,
)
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
# Bir refresh token'ın, yerine yenisi verildikten sonra oturumu kapatmadan gelebileceği
# süre (#66).
REFRESH_REUSE_GRACE = timedelta(seconds=30)
# Bitişi veya kapatılışı bu süreden eski oturumlar `delete_finished_sessions` ile silinir.
FINISHED_SESSION_RETENTION = timedelta(days=30)
# Gömülü WebView oturum aktarım kodunun geçerlilik süresi (ADR-0003, #10).
HANDOFF_CODE_TTL = timedelta(seconds=60)

_BEARER = {"WWW-Authenticate": "Bearer"}
# Bilinmeyen e-postayla girişte de bir hash hesaplanır; yanıt süresi hesabın varlığını sızdırmaz.
_DUMMY_PASSWORD_HASH = hash_password("hiveitu-olmayan-kullanici")


# --- Hatalar ----------------------------------------------------------------------
def _session_expired() -> UnauthorizedError:
    return UnauthorizedError(
        "SESSION_EXPIRED", "Oturumunuz sona erdi. Lütfen yeniden giriş yapın.", headers=_BEARER
    )


def _refresh_token_rotated() -> UnauthorizedError:
    # Oturum açık; istemci sakladığı güncel refresh token'la bir kez tekrar dener (#66).
    return UnauthorizedError(
        "REFRESH_TOKEN_ROTATED",
        "Oturumunuz az önce yenilendi. Lütfen tekrar deneyin.",
        headers=_BEARER,
    )


def _invalid_handoff_code() -> UnauthorizedError:
    return UnauthorizedError(
        "INVALID_HANDOFF_CODE",
        "Oturum aktarım kodu geçersiz veya süresi dolmuş.",
        headers=_BEARER,
    )


def _account_suspended() -> ForbiddenError:
    return ForbiddenError("ACCOUNT_SUSPENDED", "Hesabınız askıya alındı.")


# --- E-posta alan adı (FR-01) ----------------------------------------------------
def normalize_email(email: str) -> str:
    return email.strip().lower()


# İTÜ adresleri ASCII'dir. Aksanlı harflere izin verilmez: MySQL karşılaştırması aksanları
# yok sayar (`ayşe@` = `ayse@`), varyantlar gerçek adresin kaydını engelleyebilirdi.
# `+` ve `%` da yok: posta sunucusu `ali+1@` gibi adresleri aynı kutuya teslim eder; tek
# kutuyla sınırsız hesap açılıp imza/talep sayıları şişirilebilirdi. İTÜ kullanıcı
# adlarında bu karakterler bulunmaz.
_LOCAL_PART = re.compile(r"[a-z0-9._-]+", re.ASCII)


def _email_problem(email: str) -> AppError | None:
    local, at, domain = normalize_email(email).rpartition("@")
    allowed = get_settings().allowed_email_domain.lower()
    if not at or domain != allowed:
        return AppError(
            "EMAIL_DOMAIN_NOT_ALLOWED",
            f"Yalnızca @{allowed} uzantılı adreslerle kayıt olunabilir.",
            status_code=422,
        )
    if not _LOCAL_PART.fullmatch(local):
        return AppError(
            "EMAIL_INVALID", "E-posta adresi geçersiz. İTÜ adresinizi girin.", status_code=422
        )
    return None


def is_allowed_email(email: str) -> bool:
    return _email_problem(email) is None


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
        sender.send_verification(to=user.email, link=link)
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
    """Yeni hesap açar. Adres doğrulanmamış bir hesaba aitse o hesabın ad ve şifresi yenilenir
    ve akış yeni kayıt gibi sürer (UC-01 A1). Doğrulanmış hesap varsa 409."""
    email = normalize_email(payload.email)
    if (problem := _email_problem(email)) is not None:
        raise problem
    password_hash = hash_password(payload.password)
    now = clock.utcnow()

    existing = get_user_by_email(db, email)
    if existing is not None:
        if existing.email_verified:
            raise _already_registered()
        update_unverified_user(
            db, existing, full_name=payload.full_name, password_hash=password_hash
        )
        if _recently_sent(db, existing, now):
            # Bekleme süresinde yeni e-posta yok; az önce gönderilen link yeni şifreyle çalışır.
            db.commit()
            return schemas.RegisterOut(user=to_user_out(existing), verification_email_sent=True)
        user = existing
        token = _issue_verification_token(db, user, now)
        db.commit()
    else:
        try:
            user = create_user(
                db, email=email, full_name=payload.full_name, password_hash=password_hash
            )
            token = _issue_verification_token(db, user, now)
            db.commit()  # e-posta gönderilemese bile hesap kalır (UC-01 E2)
        except IntegrityError as exc:  # aynı anda iki kayıt isteği
            db.rollback()
            if get_user_by_email(db, email) is None:
                raise
            raise _already_registered() from exc

    sent = _send_verification(db, sender, user, token)
    return schemas.RegisterOut(user=to_user_out(user), verification_email_sent=sent)


def _already_registered() -> ConflictError:
    return ConflictError(
        "EMAIL_ALREADY_REGISTERED", "Bu adresle zaten bir hesap var. Giriş yapabilirsiniz."
    )


def verify_email(db: Session, sender: EmailSender, token: str, password: str) -> User:
    """Linki ve hesabın şifresini birlikte doğrular. Link posta kutusuna, şifre hesaba
    sahip olunduğunu kanıtlar. Süresi dolmuş link açılırsa yeni link kendiliğinden
    gönderilir (UC-01 A2)."""
    now = clock.utcnow()
    row = db.scalar(
        select(EmailVerification).where(EmailVerification.token_hash == hash_token(token))
    )
    expired = row is not None and now >= row.expires_at
    if row is None or (expired and row.used_at is not None):
        raise BadRequestError("VERIFICATION_LINK_INVALID", "Doğrulama linki geçersiz.")
    if expired:
        _send_new_link_for_expired(db, sender, row, now)
    user = get_user(db, row.user_id)
    if user is None:
        raise BadRequestError("VERIFICATION_LINK_INVALID", "Doğrulama linki geçersiz.")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("INVALID_CREDENTIALS", "Şifre hatalı.")
    if row.used_at is not None:
        # Süresi içinde tekrar açılan link (çift tıklama, e-posta link tarayıcısı):
        # hesap zaten doğrulandı, aynı sonucu döndür.
        return user
    mark_email_verified(db, user, at=now)
    row.used_at = now
    db.commit()
    return user


def _send_new_link_for_expired(
    db: Session, sender: EmailSender, row: EmailVerification, now: datetime
) -> NoReturn:
    """Süresi dolmuş, kullanılmamış link: yeni link gönderip hatayı fırlatır (UC-01 A2).

    Yeni link eski linki siler; aynı eski link tekrar açılırsa geçersiz sayılır ve e-posta
    gönderilmez. Şifre sorulmaz: `resend-verification` da şifresiz çalışır.
    """
    user = get_user(db, row.user_id)
    sent = False
    if user is not None and not user.email_verified:
        token = _issue_verification_token(db, user, now)
        db.commit()
        sent = _send_verification(db, sender, user, token)
    message = (
        "Doğrulama linkinin süresi doldu. Yeni bir link e-posta adresinize gönderildi."
        if sent
        else "Doğrulama linkinin süresi doldu. Yeni bir link isteyin."
    )
    raise BadRequestError("VERIFICATION_LINK_EXPIRED", message, details={"new_link_sent": sent})


def resend_verification(db: Session, sender: EmailSender, email: str) -> None:
    """Doğrulanmamış hesaba yeni link gönderir. Hesap yoksa, doğrulanmışsa veya son link
    `RESEND_COOLDOWN` içinde gönderildiyse sessizce biter (yanıt hesabın durumunu sızdırmaz;
    bekleme süresinde önceki link geçerli kalır)."""
    if not is_allowed_email(email):
        return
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
    # Geçersiz adres (ör. aksanlı varyant) aranmaz; MySQL karşılaştırması onu başka bir
    # hesapla eşleştirebilirdi.
    email = normalize_email(payload.email)
    user = get_user_by_email(db, email) if is_allowed_email(email) else None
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
    token_hash = hash_token(refresh_token)
    session = db.scalar(select(AuthSession).where(AuthSession.refresh_token_hash == token_hash))
    if session is None:
        _reject_used_or_unknown_token(db, token_hash, now)
    user = check_session(db, session, now)
    new_refresh = new_token()
    # Koşullu güncelleme: aynı token'la az önce tamamlanan bir yenileme varsa ya da oturum bu
    # arada kapatıldıysa satır değişmez ve yeni token verilmez. İstemci sakladığı token'ı
    # tekrar okur; değişmemişse çıkış yapmış sayar.
    rotated = db.execute(
        update(AuthSession)
        .where(
            AuthSession.id == session.id,
            AuthSession.refresh_token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
        )
        .values(refresh_token_hash=hash_token(new_refresh))
    )
    if rotated.rowcount != 1:
        raise _refresh_token_rotated()
    db.add(UsedRefreshToken(session_id=session.id, token_hash=token_hash, replaced_at=now))
    issued = _IssuedTokens(
        create_access_token(user_id=user.id, session_id=session.id, now=now), new_refresh, session
    )
    db.commit()
    return _token_out(issued)


def _reject_used_or_unknown_token(db: Session, token_hash: str, now: datetime) -> NoReturn:
    """Güncel olmayan bir refresh token geldi. Her durumda hata fırlatır."""
    used = db.scalar(select(UsedRefreshToken).where(UsedRefreshToken.token_hash == token_hash))
    if used is None:
        raise _session_expired()
    session = db.get(AuthSession, used.session_id)
    check_session(db, session, now)  # kapatılmış/bitmiş → 401, askıya alınmış → 403
    if now - used.replaced_at <= REFRESH_REUSE_GRACE:
        raise _refresh_token_rotated()
    # Kullanılmış token tolerans süresinden sonra geldi: token çalınmış olabilir. Hem
    # saldırganı hem kullanıcıyı dışarı atmak için oturumun tamamı kapatılır.
    session.revoked_at = now
    db.commit()
    logger.warning(
        "Refresh token yeniden kullanıldı; oturum kapatıldı (session_id=%s, user_id=%s).",
        session.id,
        session.user_id,
    )
    raise _session_expired()


def delete_finished_sessions(
    db: Session, *, older_than: timedelta = FINISHED_SESSION_RETENTION
) -> int:
    """Bitişi veya kapatılışı `older_than`'dan eski oturumları siler; silinen sayıyı döndürür.

    Oturumların kullanılmış refresh token kayıtları da silinir (CASCADE).

    Periyodik çalıştırma bu modülün işi değildir (#66); bir iş bu fonksiyonu çağırır.
    """
    cutoff = clock.utcnow() - older_than
    deleted = db.execute(
        delete(AuthSession).where(
            or_(AuthSession.expires_at < cutoff, AuthSession.revoked_at < cutoff)
        )
    )
    db.commit()
    return deleted.rowcount


def logout(db: Session, session_id: int) -> None:
    session = db.get(AuthSession, session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = clock.utcnow()
        db.commit()


# --- Mobil-Web Auth Handoff (ADR-0003, #10) ---------------------------------------
def create_handoff_code(db: Session, *, user_id: int, session_id: int) -> schemas.HandoffOut:
    """Gömülü WebView için 60 saniye geçerli tek kullanımlık handoff kodu üretir."""
    now = clock.utcnow()
    expires_at = now + HANDOFF_CODE_TTL
    code = new_token()
    db.add(
        AuthHandoffCode(
            user_id=user_id,
            session_id=session_id,
            code_hash=hash_token(code),
            created_at=now,
            expires_at=expires_at,
        )
    )
    db.commit()
    return schemas.HandoffOut(
        handoff_code=code,
        expires_in=int(HANDOFF_CODE_TTL.total_seconds()),
        expires_at=expires_at.replace(tzinfo=UTC),
    )


def exchange_handoff_code(db: Session, code: str) -> schemas.TokenOut:
    """Tek kullanımlık handoff kodunu yeni bir `web` oturumu token çiftiyle takas eder."""
    now = clock.utcnow()
    code_hash = hash_token(code)
    row = db.scalar(select(AuthHandoffCode).where(AuthHandoffCode.code_hash == code_hash))
    if row is None or row.used_at is not None or now >= row.expires_at:
        raise _invalid_handoff_code()

    source_session = db.get(AuthSession, row.session_id)
    user = check_session(db, source_session, now)

    refresh_token = new_token()
    # Koşullu güncelleme: aynı kod eşzamanlı iki istekte gelirse yalnızca biri kullanır.
    claimed = db.execute(
        update(AuthHandoffCode)
        .where(
            AuthHandoffCode.id == row.id,
            AuthHandoffCode.used_at.is_(None),
            AuthHandoffCode.expires_at > now,
        )
        .values(used_at=now)
    )
    if claimed.rowcount != 1:
        raise _invalid_handoff_code()

    web_expires_at = min(now + SESSION_TTL[ClientType.WEB], source_session.expires_at)
    session = AuthSession(
        user_id=user.id,
        client=ClientType.WEB.value,
        refresh_token_hash=hash_token(refresh_token),
        session_version=user.session_version,
        created_at=now,
        expires_at=web_expires_at,
    )
    db.add(session)
    db.flush()
    issued = _IssuedTokens(
        create_access_token(user_id=user.id, session_id=session.id, now=now),
        refresh_token,
        session,
    )
    db.commit()
    return _token_out(issued)
