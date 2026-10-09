"""Tests for app.services.sql_analysis_store, run against an in-memory
SQLite database rather than a real Postgres instance — SQLAlchemy's ORM
layer is largely database-agnostic, so this is strong (if not perfectly
Postgres-identical) coverage of the relationship/query logic without
needing a running Postgres locally or in CI.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.orm import Base
from app.services.analysis_store import AnalysisStatus, FileResult
from app.services.sql_analysis_store import SqlAnalysisStore


@pytest.fixture
def store():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return SqlAnalysisStore(sessionmaker(bind=engine, expire_on_commit=False))


def test_create_and_get(store):
    record = store.create(source_type="demo", source_ref="/demo_repo")
    assert record.status == AnalysisStatus.PENDING

    fetched = store.get(record.id)
    assert fetched is not None
    assert fetched.source_type == "demo"
    assert fetched.source_ref == "/demo_repo"
    assert fetched.files == []


def test_get_unknown_id_returns_none(store):
    assert store.get("nonexistent") is None


def test_repeated_create_for_same_source_reuses_the_repository(store):
    first = store.create(source_type="github", source_ref="https://github.com/a/b")
    second = store.create(source_type="github", source_ref="https://github.com/a/b")

    assert first.id != second.id  # two distinct analyses...
    assert store.get(first.id).source_ref == store.get(second.id).source_ref  # ...of the same repo


def test_update_status(store):
    record = store.create(source_type="demo", source_ref="/demo_repo")
    store.update(record.id, status=AnalysisStatus.ANALYZING)
    assert store.get(record.id).status == AnalysisStatus.ANALYZING


def _sample_file_result() -> FileResult:
    return FileResult(
        id="f1", path="storage.py", extension=".py", size_bytes=640,
        bug_probability=0.91, risk_label="HIGH",
        top_factors=[{"feature": "cyclomatic_complexity", "label": "High cyclomatic complexity", "shap_value": 0.21}],
        features={
            "path": "storage.py", "extension": ".py", "size_bytes": 640,
            "loc": 120, "sloc": 100, "comment_loc": 10, "blank_loc": 10,
            "num_functions": 8, "num_classes": 1, "avg_function_length": 12.0,
            "max_function_length": 30, "max_nesting_depth": 3, "num_imports": 4,
            "num_dependencies": 3, "num_exception_handlers": 2, "todo_count": 1,
            "cyclomatic_complexity": 18, "max_function_complexity": 6, "parse_error": None,
            "commit_count": 6, "commits_30d": 1, "commits_90d": 4, "commits_180d": 6,
            "unique_authors": 3, "lines_added": 80, "lines_deleted": 20, "churn": 100,
            "avg_change_size": 16.6, "max_change_size": 40, "bugfix_commit_count": 2,
            "days_since_last_modified": 10, "file_age_days": 170,
        },
        snippet="class Storage:\n    ...",
    )


def test_update_with_files_persists_metrics_and_prediction(store):
    record = store.create(source_type="demo", source_ref="/demo_repo")
    store.update(record.id, status=AnalysisStatus.DONE, files=[_sample_file_result()])

    fetched = store.get(record.id)
    assert len(fetched.files) == 1
    assert fetched.overall_risk == "HIGH"

    found = store.get_file("f1")
    assert found is not None
    _record, result = found
    assert result.path == "storage.py"
    assert result.features["cyclomatic_complexity"] == 18
    assert result.features["commit_count"] == 6
    assert result.snippet.startswith("class Storage")
    assert result.top_factors[0]["feature"] == "cyclomatic_complexity"


def test_get_file_unknown_id_returns_none(store):
    assert store.get_file("nonexistent") is None
