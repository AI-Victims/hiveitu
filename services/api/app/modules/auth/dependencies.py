"""Kimlik ve rol bağımlılıkları (`public.py` üzerinden dışa açılır).

Kullanım (başka bir modülün router'ında):

    from app.modules.auth.public import CurrentUser, get_current_user, require_roles
    from app.modules.users.public import Role

    @router.get("/me/things")
    def my_things(user: CurrentUser = Depends(get_current_user)): ...

    moderators = require_roles(Role.COMMUNITY_MODERATOR, Role.ADMIN)

    @router.delete("/{id}", dependencies=[Depends(moderators)])
    def delete_thing(id: int): ...

Yetkisiz istek 401 (`UNAUTHORIZED`, `INVALID_TOKEN`, `TOKEN_EXPIRED`, `SESSION_EXPIRED`),
izin verilmeyen rol 403 (`FORBIDDEN`), askıdaki hesap 403 (`ACCOUNT_SUSPENDED`) döner.
"""

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError
from app.db.session import get_db
from app.modules.users.public import Role

from . import clock
from .models import AuthSession
from .security import decode_access_token
from .service import check_session

# auto_error=False: framework'ün İngilizce "Not authenticated" hatası yerine kendi zarfımız.
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    full_name: str
    roles: frozenset[Role]
    session_id: int

    def has_any_role(self, *roles: Role) -> bool:
        return bool(self.roles.intersection(roles))


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if credentials is None or not credentials.credentials:
        raise UnauthorizedError(headers={"WWW-Authenticate": "Bearer"})
    now = clock.utcnow()
    claims = decode_access_token(credentials.credentials, now=now)
    session = db.get(AuthSession, claims.session_id)
    if session is not None and session.user_id != claims.user_id:
        session = None
    user = check_session(db, session, now)
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=user.role_set,
        session_id=claims.session_id,
    )


def require_roles(*roles: Role) -> Callable[..., CurrentUser]:
    """Verilen rollerden en az birine sahip kullanıcıyı ister (FR-04, NFR-01)."""
    if not roles:
        raise ValueError("require_roles en az bir rol almalı.")
    allowed = frozenset(Role(r) for r in roles)

    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has_any_role(*allowed):
            raise ForbiddenError()
        return user

    return dependency
