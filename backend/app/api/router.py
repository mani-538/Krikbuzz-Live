"""Central API router aggregating all /api endpoints."""

from fastapi import APIRouter

from .routes import health

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
