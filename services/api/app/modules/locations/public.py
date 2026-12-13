"""`locations` modülünün diğer modüllere açık arayüzü (T-08.1, #26).

- `events`: etkinliğin lokasyonu (`CampusLocation` ilişkisi, `get_location`).
- `badges` (#29): check-in noktaları ve yarıçap (`get_location`).
- `admin` (#34, FR-45): `create_location`, `update_location`, `remove_location`. Yaklaşan
  etkinliği olan noktayı kaldırmadan önce `events.public.location_has_upcoming_events` sorulur.
- Dev/test: `seed_campus_locations` (idempotent; migration aynı listeyi prod'a ekler).
"""

from .models import CampusLocation, LocationCategory
from .schemas import LocationOut
from .service import (
    LOCATION_NOT_FOUND,
    create_location,
    get_location,
    remove_location,
    seed_campus_locations,
    update_location,
)

__all__ = [
    "LOCATION_NOT_FOUND",
    "CampusLocation",
    "LocationCategory",
    "LocationOut",
    "create_location",
    "get_location",
    "remove_location",
    "seed_campus_locations",
    "update_location",
]
