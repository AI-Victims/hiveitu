"""`moderation` modülünün diğer modüllere açık arayüzü (T-12.1, #34).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #15 topluluklar (FR-41): içerik eklenirken `register_check` (aynı transaction), commit'ten sonra
  `BackgroundTasks` ile `check_and_flag_content`.
- #23 ilanlar: aynı ikisi; düzenlemede önce `lock_check`, metin değiştiyse `recheck_content`.
- `app/jobs.py`: `retry_checks_once`, kontrol edilemeyen içeriği periyodik olarak dener.
"""

from .checks import (
    check_and_flag_content,
    lock_check,
    recheck_content,
    register_check,
    retry_checks_once,
)
from .models import ItemType

__all__ = [
    "ItemType",
    "check_and_flag_content",
    "lock_check",
    "recheck_content",
    "register_check",
    "retry_checks_once",
]
