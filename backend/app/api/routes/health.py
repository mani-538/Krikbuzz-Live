"""Health check endpoint."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Response schema for GET /api/health."""

    status: str


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    """Return service liveness status."""
    return HealthResponse(status="ok")
