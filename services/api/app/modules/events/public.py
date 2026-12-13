"""`events` modülünün diğer modüllere açık arayüzü (T-08.1, #26).

- `admin` (#34, FR-47): kulüp oluşturma ve temsilci atama/geri alma. Temsilciliği geri almak
  kullanıcının o kulüp adına etkinlik açmasını hemen engeller (MT-US12-07).
- `admin` (#34, FR-45): `remove_location_unless_upcoming` lokasyonu kilitler, süren veya
  yaklaşan etkinlik varsa 409 `LOCATION_HAS_UPCOMING_EVENTS` verir, yoksa kaldırır. Aynı anda
  açılan etkinlikle yarışmaz. `location_has_upcoming_events` yalnızca bilgi içindir.
Bu fonksiyonlar flush eder; commit çağıranındır.
"""

from .schemas import ClubRef
from .service import (
    add_club_representative,
    create_club,
    location_has_upcoming_events,
    remove_club_representative,
    remove_location_unless_upcoming,
)

__all__ = [
    "ClubRef",
    "add_club_representative",
    "create_club",
    "location_has_upcoming_events",
    "remove_club_representative",
    "remove_location_unless_upcoming",
]
