"""Tests for app.ml.mlflow_tracking.

log_training_run is exercised against a real, temporary SQLite-backed
tracking URI (not mocked) — same "real backend, throwaway location"
pattern as every git-backed test suite in this project. SQLite because
MLflow's registry specifically needs a database backend; a plain
file:// URI would let tracking pass while silently failing registration.
"""
import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.ml.training import TrainingReport, TrainingResult


def _fitted_result(name="logistic_regression") -> TrainingResult:
    model = LogisticRegression().fit(np.random.rand(20, 3), (np.random.rand(20) > 0.5).astype(int))
    metrics = {
        "accuracy": 0.8, "precision": 0.7, "recall": 0.6, "f1": 0.65,
        "roc_auc": 0.75, "pr_auc": 0.7, "confusion_matrix": [[5, 1], [2, 4]],
        "n_examples": 12, "n_positive": 6,
    }
    return TrainingResult(name, model, StandardScaler(), metrics)


def test_log_training_run_returns_a_run_id_and_registers_the_model(tmp_path):
    from app.ml.mlflow_tracking import log_training_run

    result = _fitted_result()
    report = TrainingReport(
        dataset_size=60, train_size=36, val_size=12, test_size=12, warnings=[], reliable=True,
        candidates=[{"name": result.model_name, "val_metrics": result.val_metrics}],
        selected_model=result.model_name, test_metrics=result.val_metrics,
        feature_names=["loc", "churn", "commit_count"], trained_at="2026-01-01T00:00:00+00:00",
    )

    run_id, version = log_training_run(
        dataset_source="/tmp/demo_repo",
        report=report,
        results=[result],
        tracking_uri=f"sqlite:///{tmp_path / 'mlflow_test.db'}",
        experiment_name="test-experiment",
    )

    assert run_id is not None
    assert version is not None  # registration succeeded against the SQLite-backed registry


def test_log_training_run_with_unreliable_report_still_tracks(tmp_path):
    """A too-small training run (section 27's warnings) should still be
    trackable — MLflow is a record of what happened, not a gate on it."""
    from app.ml.mlflow_tracking import log_training_run

    result = _fitted_result()
    report = TrainingReport(
        dataset_size=10, train_size=6, val_size=2, test_size=2,
        warnings=["train split has only 6 example(s)..."], reliable=False,
        candidates=[{"name": result.model_name, "val_metrics": result.val_metrics}],
        selected_model=result.model_name, test_metrics=None,
        feature_names=["loc"], trained_at="2026-01-01T00:00:00+00:00",
    )

    run_id, _version = log_training_run(
        dataset_source="/tmp/demo_repo", report=report, results=[result],
        tracking_uri=f"sqlite:///{tmp_path / 'mlflow_test2.db'}", experiment_name="test-experiment",
    )
    assert run_id is not None
