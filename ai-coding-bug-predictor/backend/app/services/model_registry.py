"""Persists a ModelVersion row after training — only runs when
DATABASE_URL is configured, mirroring analysis_store.get_analysis_store's
"degrade gracefully without a database" pattern from Phase 11.
"""
import logging

from app.config import get_settings

logger = logging.getLogger(__name__)


def record_model_version(
    name: str,
    algorithm: str,
    metrics: dict,
    artifact_path: str,
    mlflow_run_id: str | None,
) -> None:
    settings = get_settings()
    if not settings.database_url:
        logger.info("DATABASE_URL not set — skipping ModelVersion persistence.")
        return

    from sqlalchemy import update

    from app.database.session import create_session_factory
    from app.models.orm import ModelVersion

    session_factory = create_session_factory()
    with session_factory() as session:
        # only one active model at a time — deactivate any previous one
        session.execute(update(ModelVersion).values(is_active=False))
        session.add(ModelVersion(
            name=name,
            algorithm=algorithm,
            metrics=metrics,
            mlflow_run_id=mlflow_run_id,
            artifact_path=artifact_path,
            is_active=True,
        ))
        session.commit()
    logger.info("Recorded ModelVersion for %s (mlflow_run_id=%s)", algorithm, mlflow_run_id)
