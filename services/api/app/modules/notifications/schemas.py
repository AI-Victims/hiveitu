from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from .models import NotificationEvent, NotificationTarget


def _as_utc(value: datetime) -> datetime:
    """MySQL DATETIME saat dilimsiz döner; değer UTC'dir. Yanıtta `Z` ile gösterilir."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


class ActorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: NotificationEvent = Field(
        description=(
            "FR-36 olayı. `group_request_decision` yalnızca eski kayıtlarda görünür; yeni kararlar "
            "`group_request_accepted` / `group_request_rejected` olarak gelir (#128)."
        )
    )
    target_type: NotificationTarget = Field(description="Bildirimin açtığı öğenin türü.")
    target_id: int
    target_title: str | None = Field(
        description="Olay anındaki başlığın kopyası; sonra değişmiş olabilir."
    )
    actor: ActorOut | None = Field(description="Olayı yapan kişi; rozet gibi olaylarda yok.")
    created_at: UtcDatetime
    is_read: bool


class UnreadCount(BaseModel):
    count: int = Field(description="Okunmamış bildirim sayısı.")
