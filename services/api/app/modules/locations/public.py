"""`locations` modülünün diğer modüllere açık arayüzü (T-08.1, #26).

- `events`: etkinliğin lokasyonu (`CampusLocation` ilişkisi, `get_location`).
- `badges` (#29): check-in noktaları ve yarıçap (`get_location`).
- `admin` (#34, FR-45): `create_location`, `update_location`. Kaldırma için
  `events.public.remove_location_unless_upcoming` (kilitli; yaklaşan etkinliği olanı reddeder).
- `events`: `get_location(for_share=True)` ve `lock_location` (kaldırma ile etkinlik açma sırayla).
- `admin` (#218): `CODE_MAX`, `NAME_MAX` nokta doğrulaması için.
- Dev/test: `seed_campus_locations` (idempotent; migration aynı listeyi prod'a ekler).
"""

from .models import CODE_MAX, NAME_MAX, CampusLocation, LocationCategory
from .schemas import LocationOut
from .service import (
    LOCATION_NOT_FOUND,
    create_location,
    get_location,
    lock_location,
    remove_location,
    seed_campus_locations,
    update_location,
)

__all__ = [
    "CODE_MAX",
    "NAME_MAX",
    "LOCATION_NOT_FOUND",
    "CampusLocation",
    "LocationCategory",
    "LocationOut",
    "create_location",
    "get_location",
    "lock_location",
    "remove_location",
    "seed_campus_locations",
    "update_location",
]
