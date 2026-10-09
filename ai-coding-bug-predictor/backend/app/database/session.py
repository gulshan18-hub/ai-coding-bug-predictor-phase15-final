"""SQLAlchemy engine and session factory."""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.orm import Base


def create_session_factory() -> sessionmaker:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is not set — copy .env.example to .env and configure it, "
            "or run via Docker Compose (Phase 13), which sets it automatically."
        )
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    # Dev/test convenience so a fresh database is usable immediately; Alembic
    # (backend/alembic/) is the real migration path once the schema needs to
    # change without dropping data — see backend/alembic/README in the repo root.
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)
