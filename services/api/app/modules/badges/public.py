"""`badges` modülünün diğer modüllere açık arayüzü (T-09.1, #29).

- `profile` (#31, FR-38, FR-48): `list_user_badges(db, user_id, include_location_badges=...)`.
  Lokasyon rozetlerini gizleme tercihi profil ucunda bu parametreyle uygulanır.
"""

from .models import BadgeKind
from .schemas import BadgeOut
from .service import list_user_badges

__all__ = ["BadgeKind", "BadgeOut", "list_user_badges"]
