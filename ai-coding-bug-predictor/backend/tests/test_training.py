"""Tests for app.ml.training.

Uses a synthetic-but-realistic feature table (real column names, random
values with a real class-separating signal) rather than a live repo —
Phase 6 already covers verifying that real repo history produces a
correctly-shaped table; this suite is about the training mechanics on
top of that shape.
"""
import numpy as np
import pandas as pd
import pytest

from app.ml.training import (
    FEATURE_COLUMNS,
    check_dataset_sufficiency,
    run_training_pipeline,
    select_best_model,
    time_based_split,
    train_and_compare,
)


def _synthetic_dataset(n, seed=0, positive_rate=0.35):
    rng = np.random.RandomState(seed)
    y = (rng.rand(n) < positive_rate).astype(int)
    X = rng.rand(n, len(FEATURE_COLUMNS)) + y[:, None] * 0.6  # real, if easy, signal
    df = pd.DataFrame(X, columns=FEATURE_COLUMNS)
    df["label"] = y
    df["snapshot_date"] = pd.date_range("2025-01-01", periods=n, freq="3D")
    df["snapshot_commit"] = [f"sha{i}" for i in range(n)]
    df["path"] = [f"file_{i}.py" for i in range(n)]
    return df


def test_time_based_split_preserves_chronological_order():
    df = _synthetic_dataset(20)
    train_df, val_df, test_df = time_based_split(df, train_frac=0.6, val_frac=0.2)

    assert len(train_df) == 12
    assert len(val_df) == 4
    assert len(test_df) == 4
    assert train_df["snapshot_date"].max() <= val_df["snapshot_date"].min()
    assert val_df["snapshot_date"].max() <= test_df["snapshot_date"].min()


def test_sufficiency_check_flags_small_and_single_class_splits():
    tiny_one_class = _synthetic_dataset(3, positive_rate=0.0)  # all label 0
    warnings = check_dataset_sufficiency(tiny_one_class, tiny_one_class, tiny_one_class)

    assert any("below the" in w for w in warnings)
    assert any("only class" in w for w in warnings)


def test_sufficiency_check_is_quiet_for_adequate_balanced_data():
    df = _synthetic_dataset(60)
    train_df, val_df, test_df = time_based_split(df)
    warnings = check_dataset_sufficiency(train_df, val_df, test_df)
    assert warnings == [] or all("only class" not in w for w in warnings)


def test_train_and_compare_returns_all_three_fitted_models():
    df = _synthetic_dataset(60)
    train_df, val_df, _ = time_based_split(df)

    results = train_and_compare(train_df, val_df)

    assert {r.model_name for r in results} == {"logistic_regression", "random_forest", "xgboost"}
    for r in results:
        assert r.val_metrics["accuracy"] is not None
        assert 0.0 <= r.val_metrics["accuracy"] <= 1.0


def test_select_best_model_prefers_higher_pr_auc():
    df = _synthetic_dataset(60)
    train_df, val_df, _ = time_based_split(df)
    results = train_and_compare(train_df, val_df)

    best = select_best_model(results)

    best_pr_auc = best.val_metrics["pr_auc"] or -1.0
    assert all((r.val_metrics["pr_auc"] or -1.0) <= best_pr_auc for r in results)


def test_run_training_pipeline_saves_artifacts_and_reports_reliability(tmp_path):
    df = _synthetic_dataset(60)
    report, results = run_training_pipeline(df, tmp_path)

    assert report.reliable is True
    assert report.warnings == []
    assert {r.model_name for r in results} == {"logistic_regression", "random_forest", "xgboost"}
    assert (tmp_path / "model.joblib").exists()
    assert (tmp_path / "scaler.joblib").exists()
    assert (tmp_path / "feature_names.json").exists()
    assert (tmp_path / "training_report.json").exists()


def test_run_training_pipeline_flags_unreliable_on_tiny_dataset(tmp_path):
    """The demo repo's actual scale (~10 examples) — this must not crash,
    and must not silently report clean-looking numbers."""
    df = _synthetic_dataset(10)
    report, _results = run_training_pipeline(df, tmp_path)

    assert report.reliable is False
    assert len(report.warnings) > 0
