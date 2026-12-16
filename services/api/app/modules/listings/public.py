"""`listings` modülünün diğer modüllere açık arayüzü (T-07.1, #23).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #23 moderasyon (FR-40–FR-42): `get_reportable_listings`, `remove_listing`.
"""

from .service import ReportableListing, get_reportable_listings, remove_listing

__all__ = ["ReportableListing", "get_reportable_listings", "remove_listing"]
