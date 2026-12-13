"""`events` modülünün diğer modüllere açık arayüzü (T-08.1, #26).

- `admin` (#34, FR-47): kulüp oluşturma ve temsilci atama/geri alma. Temsilciliği geri almak
  kullanıcının o kulüp adına etkinlik açmasını hemen engeller (MT-US12-07).
- `admin` (#34, FR-45): lokasyonu kaldırmadan önce `location_has_upcoming_events`.
Bu fonksiyonlar flush eder; commit çağıranındır.
"""

from .schemas import ClubRef
from .service import (
    add_club_representative,
    create_club,
    location_has_upcoming_events,
    remove_club_representative,
)

__all__ = [
    "ClubRef",
    "add_club_representative",
    "create_club",
    "location_has_upcoming_events",
    "remove_club_representative",
]
