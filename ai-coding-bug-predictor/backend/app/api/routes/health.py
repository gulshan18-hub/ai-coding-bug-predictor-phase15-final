"""Liveness/readiness endpoint used by Docker Compose and uptime checks."""
from datetime import datetime, timezone

from fastapi import APIRouter

from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Return basic service status.

    Intentionally has no database dependency yet — Phase 11 adds a DB
    connectivity check once PostgreSQL is wired in.
    """
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
