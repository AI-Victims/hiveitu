"""`study_groups` modülünün diğer modüllere açık arayüzü (T-05.1).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #34 moderasyon (FR-42): `remove_message`.
"""

from .service import remove_message

__all__ = ["remove_message"]
