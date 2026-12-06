from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, error_responses
from app.db.session import get_db
from app.modules.auth.public import CurrentUser, get_current_user

from . import schemas, service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=schemas.UserOut, responses=error_responses(401, 403))
def get_me(
    current: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
) -> schemas.UserOut:
    user = service.get_user(db, current.id)
    if user is None:  # get_current_user az önce doğruladı; yalnızca yarış durumunda
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    return service.to_user_out(user)
