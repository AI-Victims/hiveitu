"""`listings` modülünün diğer modüllere açık arayüzü (T-07.1, #23).

Diğer modüller YALNIZCA bu dosyayı import edebilir (`tests/test_architecture.py`).
- #23 moderasyon (FR-40–FR-42): `get_reportable_listings`, `remove_listing`.
- #31 profil (FR-38): `list_active_listings_by_author`, `ListingSummaryOut`.
"""

from .schemas import ListingSummaryOut
from .service import (
    ReportableListing,
    get_reportable_listings,
    list_active_listings_by_author,
    remove_listing,
)

__all__ = [
    "ListingSummaryOut",
    "ReportableListing",
    "get_reportable_listings",
    "list_active_listings_by_author",
    "remove_listing",
]
