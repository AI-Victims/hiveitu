"""`auth` modülünün diğer modüllere açık arayüzü (FR-04).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
Roller için: `from app.modules.users.public import Role`.
"""

from .dependencies import CurrentUser, get_current_user, require_roles

__all__ = ["CurrentUser", "get_current_user", "require_roles"]
