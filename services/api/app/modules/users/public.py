"""`users` modülünün diğer modüllere açık arayüzü.

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
Buradaki imzaları değiştirmek, kullanan modülleri (auth, T-12 admin vb.) bozar.
"""

from .models import Role, User, UserStatus
from .schemas import UserOut
from .service import (
    create_user,
    get_user,
    get_user_by_email,
    grant_role,
    is_demo_account,
    list_users,
    lock_active_admin,
    locked_roles,
    mark_email_verified,
    revoke_role,
    set_demo_account,
    set_user_roles,
    set_user_status,
    to_user_out,
    update_unverified_user,
)

__all__ = [
    "Role",
    "User",
    "UserOut",
    "UserStatus",
    "create_user",
    "get_user",
    "get_user_by_email",
    "grant_role",
    "is_demo_account",
    "list_users",
    "lock_active_admin",
    "locked_roles",
    "mark_email_verified",
    "revoke_role",
    "set_demo_account",
    "set_user_roles",
    "set_user_status",
    "to_user_out",
    "update_unverified_user",
]
