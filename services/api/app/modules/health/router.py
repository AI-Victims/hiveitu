from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__
from app.core.config import get_settings

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    env: str
    # Çalışan imajın commit SHA'sı; yerelde ve testte `null` (#88).
    commit: str | None


@router.get("", response_model=HealthResponse)
def get_health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok", version=__version__, env=settings.env, commit=settings.git_sha
    )
