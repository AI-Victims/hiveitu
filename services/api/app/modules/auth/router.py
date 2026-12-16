"""Kimlik doğrulama uç noktaları.

Kayıt, doğrulama, giriş, yenileme ve `handoff/exchange` doğası gereği kimliksiz (public)
uç noktalardır; `logout` ve `handoff` giriş ister.
"""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.errors import AppError, error_responses
from app.db.session import get_db

from . import limits, schemas, service
from .dependencies import CurrentUser, get_current_user
from .email import EmailSender, get_email_sender
from .limits import RateLimiter, get_rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=schemas.RegisterOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422, 429),
)
def register(
    payload: schemas.RegisterIn,
    request: Request,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> schemas.RegisterOut:
    # Sınır scrypt'ten ve e-postadan önce: sınırı aşan istek CPU harcamaz, e-posta göndermez.
    limiter.hit(
        (limits.REGISTER_PER_IP, limits.client_ip(request)),
        (limits.REGISTER_PER_EMAIL, service.normalize_email(payload.email)),
    )
    return service.register(db, sender, payload)


@router.post(
    "/verify-email",
    response_model=schemas.VerifyEmailOut,
    responses=error_responses(400, 401, 429),
)
def verify_email(
    payload: schemas.VerifyEmailIn,
    request: Request,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> schemas.VerifyEmailOut:
    # Token tahmin edilemez; IP sınırı her istekteki scrypt maliyetini sınırlar.
    limiter.hit((limits.VERIFY_PER_IP, limits.client_ip(request)))
    user = service.verify_email(db, sender, payload.token, payload.password)
    return schemas.VerifyEmailOut(user=service.to_user_out(user))


@router.post(
    "/resend-verification",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(429, 503),
)
def resend_verification(
    payload: schemas.ResendVerificationIn,
    request: Request,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> schemas.MessageOut:
    # Var olan ve olmayan adresler aynı sayılır: 429 hesabın varlığını sızdırmaz.
    limiter.hit(
        (limits.RESEND_PER_IP, limits.client_ip(request)),
        (limits.RESEND_PER_EMAIL, service.normalize_email(payload.email)),
    )
    service.resend_verification(db, sender, payload.email)
    return schemas.MessageOut(
        message="Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi."
    )


@router.post("/login", response_model=schemas.TokenOut, responses=error_responses(401, 403, 429))
def login(
    payload: schemas.LoginIn,
    request: Request,
    db: Session = Depends(get_db),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> schemas.TokenOut:
    # Deneme scrypt'ten ÖNCE sayılır; aynı anda gelen istekler sınırı birlikte aşamaz. Şifre
    # doğru çıkarsa (giriş, doğrulanmamış veya askıdaki hesap) adresin sayacı sıfırlanır;
    # böylece adres başına yalnızca yanlış şifreler birikir. Sınır doluyken doğru şifre de 429.
    email = service.normalize_email(payload.email)
    limiter.hit(
        (limits.LOGIN_PER_IP, limits.client_ip(request)),
        (limits.LOGIN_FAILURES_PER_EMAIL, email),
    )
    try:
        tokens = service.login(db, payload)
    except AppError as exc:
        if exc.code != "INVALID_CREDENTIALS":
            limiter.reset(limits.LOGIN_FAILURES_PER_EMAIL, email)
        raise
    limiter.reset(limits.LOGIN_FAILURES_PER_EMAIL, email)
    return tokens


@router.post("/refresh", response_model=schemas.TokenOut, responses=error_responses(401, 403))
def refresh(payload: schemas.RefreshIn, db: Session = Depends(get_db)) -> schemas.TokenOut:
    return service.refresh(db, payload.refresh_token)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=error_responses(401),
)
def logout(
    current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    service.logout(db, current.session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/handoff",
    response_model=schemas.HandoffOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(401, 403),
)
def create_handoff(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> schemas.HandoffOut:
    return service.create_handoff_code(db, user_id=current.id, session_id=current.session_id)


@router.post(
    "/handoff/exchange",
    response_model=schemas.TokenOut,
    responses=error_responses(401, 403),
)
def exchange_handoff(
    payload: schemas.HandoffExchangeIn,
    db: Session = Depends(get_db),
) -> schemas.TokenOut:
    return service.exchange_handoff_code(db, payload.code)
