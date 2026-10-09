"""Model training and comparison (spec section 9), with the section 8
time-based split and section 10 class-imbalance handling built in from
the start rather than bolted on afterward.

Section 27 is explicit: "if the available data is insufficient for a
reliable model, explicitly tell me rather than fabricating results."
`check_dataset_sufficiency` is that instruction as code, not just a
comment — every split still gets trained and evaluated (the caller needs
the numbers to see *why* they're unreliable), but insufficient splits
come back tagged with warnings rather than silently presented as a real
evaluation. Given the bundled demo repo produces ~10 total examples, this
isn't a hypothetical edge case — it's the default path.
"""
import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

logger = logging.getLogger(__name__)

MIN_EXAMPLES_PER_SPLIT = 10

FEATURE_COLUMNS = [
    "size_bytes", "loc", "sloc", "comment_loc", "blank_loc",
    "num_functions", "num_classes", "avg_function_length", "max_function_length",
    "max_nesting_depth", "num_imports", "num_dependencies", "num_exception_handlers",
    "todo_count", "cyclomatic_complexity", "max_function_complexity",
    "commit_count", "commits_30d", "commits_90d", "commits_180d", "unique_authors",
    "lines_added", "lines_deleted", "churn", "avg_change_size", "max_change_size",
    "bugfix_commit_count", "days_since_last_modified", "file_age_days",
]


def time_based_split(df: pd.DataFrame, train_frac: float = 0.6, val_frac: float = 0.2):
    """Old commits -> train, later -> validation, newest -> test (section
    8). Sorted once by snapshot_date; never shuffled — shuffling here is
    exactly the leakage this whole pipeline exists to avoid."""
    ordered = df.sort_values("snapshot_date").reset_index(drop=True)
    n = len(ordered)
    train_end = int(n * train_frac)
    val_end = train_end + int(n * val_frac)
    return ordered.iloc[:train_end], ordered.iloc[train_end:val_end], ordered.iloc[val_end:]


def check_dataset_sufficiency(train_df, val_df, test_df) -> list[str]:
    """Spec section 27, as code. Empty list = no concerns."""
    warnings: list[str] = []
    for name, split_df in [("train", train_df), ("validation", val_df), ("test", test_df)]:
        if len(split_df) < MIN_EXAMPLES_PER_SPLIT:
            warnings.append(
                f"{name} split has only {len(split_df)} example(s) — below the "
                f"{MIN_EXAMPLES_PER_SPLIT}-example floor for any reliable metric."
            )
        if len(split_df) > 0 and split_df["label"].nunique() < 2:
            only_class = int(split_df["label"].iloc[0])
            warnings.append(
                f"{name} split contains only class {only_class} — precision/recall/"
                f"ROC-AUC/PR-AUC for the other class are undefined there."
            )
    return warnings


def _prepare_xy(df: pd.DataFrame):
    X = df[FEATURE_COLUMNS].fillna(0).to_numpy(dtype=float)
    y = df["label"].to_numpy(dtype=int)
    return X, y


def _safe_metric(fn, y_true, y_pred_or_score, **kwargs):
    """Several sklearn metrics are undefined (and either raise or silently
    return a misleading value) when y_true has one class. None beats a
    fabricated number."""
    if len(set(y_true)) < 2:
        return None
    try:
        return float(fn(y_true, y_pred_or_score, **kwargs))
    except ValueError:
        return None


def evaluate_model(model, X, y) -> dict:
    y_pred = model.predict(X)
    y_proba = model.predict_proba(X)[:, 1]
    return {
        "accuracy": _safe_metric(accuracy_score, y, y_pred),
        "precision": _safe_metric(precision_score, y, y_pred, zero_division=0),
        "recall": _safe_metric(recall_score, y, y_pred, zero_division=0),
        "f1": _safe_metric(f1_score, y, y_pred, zero_division=0),
        "roc_auc": _safe_metric(roc_auc_score, y, y_proba),
        "pr_auc": _safe_metric(average_precision_score, y, y_proba),
        "confusion_matrix": confusion_matrix(y, y_pred, labels=[0, 1]).tolist(),
        "n_examples": int(len(y)),
        "n_positive": int(y.sum()),
    }


@dataclass
class TrainingResult:
    model_name: str
    model: object
    scaler: StandardScaler
    val_metrics: dict


def train_and_compare(train_df: pd.DataFrame, val_df: pd.DataFrame) -> list[TrainingResult]:
    """Fits all three baselines on train, evaluates each on validation
    only — the test set isn't touched here, see run_training_pipeline."""
    X_train, y_train = _prepare_xy(train_df)
    X_val, y_val = _prepare_xy(val_df)

    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_val_scaled = scaler.transform(X_val)

    n_pos = max(int(y_train.sum()), 1)
    n_neg = max(int(len(y_train) - y_train.sum()), 1)
    scale_pos_weight = n_neg / n_pos  # XGBoost's equivalent of class_weight="balanced"

    candidates = {
        "logistic_regression": LogisticRegression(class_weight="balanced", max_iter=1000),
        "random_forest": RandomForestClassifier(
            class_weight="balanced", n_estimators=200, random_state=42
        ),
        "xgboost": XGBClassifier(
            scale_pos_weight=scale_pos_weight, eval_metric="logloss",
            random_state=42, n_estimators=200,
        ),
    }

    results = []
    for name, model in candidates.items():
        model.fit(X_train_scaled, y_train)
        val_metrics = evaluate_model(model, X_val_scaled, y_val)
        results.append(TrainingResult(name, model, scaler, val_metrics))
        logger.info(
            "%s — val PR-AUC=%s ROC-AUC=%s accuracy=%s",
            name, val_metrics["pr_auc"], val_metrics["roc_auc"], val_metrics["accuracy"],
        )
    return results


def select_best_model(results: list[TrainingResult]) -> TrainingResult:
    """PR-AUC is the primary selection metric — spec section 9's "do not
    rely on accuracy alone", applied, since bug-prone files are typically
    the minority class. Falls back to accuracy only if PR-AUC is
    undefined for every candidate (e.g. a single-class validation split)."""
    scored = [(r, r.val_metrics["pr_auc"]) for r in results]
    if all(score is None for _, score in scored):
        logger.warning("PR-AUC undefined for every candidate — falling back to accuracy.")
        return max(results, key=lambda r: r.val_metrics["accuracy"] or 0.0)
    return max(scored, key=lambda pair: pair[1] if pair[1] is not None else -1.0)[0]


@dataclass
class TrainingReport:
    dataset_size: int
    train_size: int
    val_size: int
    test_size: int
    warnings: list[str]
    reliable: bool
    candidates: list[dict]
    selected_model: str
    test_metrics: dict | None
    feature_names: list[str]
    trained_at: str


def run_training_pipeline(
    dataset: pd.DataFrame, output_dir: Path
) -> tuple[TrainingReport, list[TrainingResult]]:
    """End-to-end: split, compare, select, evaluate once on test, save
    artifacts. This is what scripts/train.py calls.

    Returns both the (JSON-serializable) report and the fitted
    TrainingResult objects — the latter carry actual model instances,
    which don't belong inside TrainingReport but which Phase 12's MLflow
    logging needs directly (mlflow.sklearn.log_model takes a model
    object, not a metrics summary).
    """
    train_df, val_df, test_df = time_based_split(dataset)
    warnings = check_dataset_sufficiency(train_df, val_df, test_df)
    for w in warnings:
        logger.warning(w)

    results = train_and_compare(train_df, val_df)
    best = select_best_model(results)

    test_metrics = None
    if len(test_df) > 0:
        X_test, y_test = _prepare_xy(test_df)
        test_metrics = evaluate_model(best.model, best.scaler.transform(X_test), y_test)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(best.model, output_dir / "model.joblib")
    joblib.dump(best.scaler, output_dir / "scaler.joblib")
    (output_dir / "feature_names.json").write_text(json.dumps(FEATURE_COLUMNS, indent=2))

    report = TrainingReport(
        dataset_size=len(dataset), train_size=len(train_df), val_size=len(val_df), test_size=len(test_df),
        warnings=warnings, reliable=(len(warnings) == 0),
        candidates=[{"name": r.model_name, "val_metrics": r.val_metrics} for r in results],
        selected_model=best.model_name, test_metrics=test_metrics,
        feature_names=FEATURE_COLUMNS, trained_at=datetime.now(timezone.utc).isoformat(),
    )
    (output_dir / "training_report.json").write_text(json.dumps(asdict(report), indent=2, default=str))
    return report, results
