"""Kimlik doğrulama uç noktaları.

Kayıt, doğrulama, giriş, yenileme ve `handoff/exchange` doğası gereği kimliksiz (public)
uç noktalardır; `logout` ve `handoff` giriş ister.
"""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.errors import error_responses
from app.db.session import get_db

from . import schemas, service
from .dependencies import CurrentUser, get_current_user
from .email import EmailSender, get_email_sender

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=schemas.RegisterOut,
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(409, 422),
)
def register(
    payload: schemas.RegisterIn,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
) -> schemas.RegisterOut:
    return service.register(db, sender, payload)


@router.post(
    "/verify-email", response_model=schemas.VerifyEmailOut, responses=error_responses(400, 401)
)
def verify_email(
    payload: schemas.VerifyEmailIn,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
) -> schemas.VerifyEmailOut:
    user = service.verify_email(db, sender, payload.token, payload.password)
    return schemas.VerifyEmailOut(user=service.to_user_out(user))


@router.post(
    "/resend-verification",
    response_model=schemas.MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=error_responses(503),
)
def resend_verification(
    payload: schemas.ResendVerificationIn,
    db: Session = Depends(get_db),
    sender: EmailSender = Depends(get_email_sender),
) -> schemas.MessageOut:
    service.resend_verification(db, sender, payload.email)
    return schemas.MessageOut(
        message="Hesap doğrulanmamışsa adresinize yeni bir doğrulama linki gönderildi."
    )


@router.post("/login", response_model=schemas.TokenOut, responses=error_responses(401, 403))
def login(payload: schemas.LoginIn, db: Session = Depends(get_db)) -> schemas.TokenOut:
    return service.login(db, payload)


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
