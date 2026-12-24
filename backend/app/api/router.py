"""Central API router aggregating all /api endpoints."""

from fastapi import APIRouter

from .routes import auth, health

api_router = APIRouter(prefix="/api")
api_router.include_router(health.router)
api_router.include_router(auth.router)
