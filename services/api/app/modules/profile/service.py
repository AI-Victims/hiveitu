"""#31 profil: rozetler, topluluklar, aktif ilanlar (FR-38) ve rozet gizleme (FR-48)."""

from datetime import UTC, datetime

from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.auth.public import CurrentUser
from app.modules.badges.public import list_user_badges
from app.modules.communities.public import list_user_communities
from app.modules.listings.public import list_active_listings_by_author
from app.modules.users.public import UserStatus, get_user

from .models import ProfileSettings
from .schemas import ProfileCommunityOut, ProfileOut, ProfileSettingsIn, ProfileSettingsOut


def _hides_location_badges(db: Session, user_id: int) -> bool:
    settings = db.get(ProfileSettings, user_id)
    return settings is not None and settings.hide_location_badges


def get_profile(db: Session, viewer: CurrentUser, user_id: int) -> ProfileOut:
    """Herkese açık profil. Gizlenen lokasyon rozetleri yalnızca sahibine döner; gizleme
    sunucuda uygulanır (ADR-0010 §5, NFR-01). Olmayan, askıdaki veya e-postasını doğrulamamış
    hesap: 404 (doğrulanmamış hesabın adı id tahminiyle görülmesin)."""
    user = get_user(db, user_id)
    if user is None or user.status != UserStatus.ACTIVE or user.email_verified_at is None:
        raise NotFoundError("USER_NOT_FOUND", "Kullanıcı bulunamadı.")
    hidden = _hides_location_badges(db, user.id)
    badges = list_user_badges(
        db, user.id, include_location_badges=not hidden or viewer.id == user.id
    )
    communities = [
        ProfileCommunityOut(id=c.id, code=c.code, name=c.name)
        for c in list_user_communities(db, user.id)
    ]
    return ProfileOut(
        id=user.id,
        full_name=user.full_name,
        hide_location_badges=hidden,
        badges=badges,
        communities=communities,
        active_listings=list_active_listings_by_author(db, user.id),
    )


def get_settings(db: Session, user: CurrentUser) -> ProfileSettingsOut:
    return ProfileSettingsOut(hide_location_badges=_hides_location_badges(db, user.id))


def update_settings(
    db: Session, user: CurrentUser, payload: ProfileSettingsIn
) -> ProfileSettingsOut:
    """Tek sorguda ekler ya da günceller: satır yokken aynı anda gelen iki istekten ikincisi
    çakışan anahtar hatası almaz, ilkini bekleyip kendi değerini yazar."""
    values = {"hide_location_badges": payload.hide_location_badges, "updated_at": datetime.now(UTC)}
    upsert = mysql_insert(ProfileSettings).values(user_id=user.id, **values)
    db.execute(upsert.on_duplicate_key_update(**values))
    db.commit()
    return ProfileSettingsOut(hide_location_badges=payload.hide_location_badges)
