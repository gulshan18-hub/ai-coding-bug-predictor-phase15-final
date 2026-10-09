"""Aggregates all versioned API routers into a single include-able router."""
from fastapi import APIRouter

from app.api.routes import analysis, file, health, model, repository

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(repository.router)
api_router.include_router(analysis.router)
api_router.include_router(file.router)
api_router.include_router(model.router)
