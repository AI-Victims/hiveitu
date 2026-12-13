"""T-09.1 (#29) testlerinin ortak yardımcıları.

`conftest` adıyla import edilemediği için (pytest prepend modu) burada durur.
"""

import math
from collections.abc import Callable
from datetime import datetime

from fastapi.testclient import TestClient

from app.modules.locations.public import LocationOut
from app.modules.users.public import User

CHECKINS_API = "/api/v1/checkins"
BADGES_API = "/api/v1/badges"

# Testlerde sunucunun "şimdi"si (badges/clock.py dondurulur): İstanbul'da 15:00.
NOW = datetime(2027, 3, 10, 12, 0, 0)

# Haversine yarıçapı (badges/distance.py ile aynı). Meridyen boyunca mesafe tam olarak
# R · Δφ olduğundan kuzeye kaydırılan nokta beklenen mesafeyi verir.
EARTH_RADIUS_M = 6_371_000

MakeUser = Callable[..., User]
ClientFor = Callable[[User], TestClient]
MakePlace = Callable[..., LocationOut]


def north_of(latitude: float, metres: float) -> float:
    """`latitude`'un `metres` kuzeyindeki enlem (aynı boylamda)."""
    return latitude + math.degrees(metres / EARTH_RADIUS_M)


def body(location_id: int, latitude: float, longitude: float, **extra: object) -> dict:
    return {"location_id": location_id, "latitude": latitude, "longitude": longitude, **extra}
