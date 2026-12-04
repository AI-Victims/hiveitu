"""`auth` modülünün diğer modüllere açık arayüzü (FR-04).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
Roller için: `from app.modules.users.public import Role`.
"""

from .dependencies import CurrentUser, get_current_user, require_roles
from .service import delete_finished_sessions

__all__ = [
    "CurrentUser",
    "delete_finished_sessions",
    "get_current_user",
    "require_roles",
]
