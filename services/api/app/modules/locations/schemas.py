from pydantic import BaseModel, ConfigDict, Field

from .models import LocationCategory


class LocationOut(BaseModel):
    """Haritada işaret ve check-in için kampüs noktası (FR-31, ADR-0010 §1)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str = Field(description="Kalıcı kısa ad (ör. `mustafa-inan-kutuphanesi`).")
    name: str
    category: LocationCategory
    latitude: float
    longitude: float
    checkin_radius_m: int = Field(description="Check-in yarıçapı (metre).")
