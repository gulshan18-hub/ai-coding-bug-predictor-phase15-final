"""Tests for app.services.model_registry, against SQLite — same pattern
as test_sql_analysis_store.py.
"""
from app.services.model_registry import record_model_version


def test_record_model_version_skips_silently_without_database_url(monkeypatch):
    from app.config import get_settings
    get_settings.cache_clear()
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # should not raise even though nothing is persisted
    record_model_version(
        name="test-model", algorithm="logistic_regression", metrics={}, artifact_path="x", mlflow_run_id=None,
    )
    get_settings.cache_clear()


def test_record_model_version_persists_and_deactivates_previous(tmp_path, monkeypatch):
    from app.config import get_settings
    get_settings.cache_clear()
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")

    record_model_version(
        name="v1", algorithm="logistic_regression", metrics={"pr_auc": 0.5}, artifact_path="/m1.joblib", mlflow_run_id="run1",
    )
    record_model_version(
        name="v2", algorithm="random_forest", metrics={"pr_auc": 0.7}, artifact_path="/m2.joblib", mlflow_run_id="run2",
    )

    from sqlalchemy import select
    from app.database.session import create_session_factory
    from app.models.orm import ModelVersion

    session_factory = create_session_factory()
    with session_factory() as session:
        versions = session.scalars(select(ModelVersion).order_by(ModelVersion.trained_at)).all()
        assert [v.name for v in versions] == ["v1", "v2"]
        assert [v.is_active for v in versions] == [False, True]  # only the most recent stays active

    get_settings.cache_clear()
