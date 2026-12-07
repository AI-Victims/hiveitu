"""`notifications` modülünün diğer modüllere açık arayüzü (ADR-0009 §2).

Diğer modüller bildirimi YALNIZCA buradan üretir:

    from app.modules.notifications.public import NotificationEvent, NotificationTarget, notify

    db.commit()  # önce kendi işlemin
    notify(db, user_id=..., event=NotificationEvent.LISTING_JOINED,
           target_type=NotificationTarget.LISTING, target_id=listing.id,
           actor_id=user.id, target_title=listing.title)

Her FR-36 olayının tek bir çağrı noktası olmalı ve o modülün testi bunu doğrulamalı.
Buradaki imzaları değiştirmek, kullanan modülleri bozar.
"""

from .models import NotificationEvent, NotificationTarget
from .service import notify, notify_many

__all__ = ["NotificationEvent", "NotificationTarget", "notify", "notify_many"]
