"""SHAP explainability (spec section 11).

Explains whatever model Phase 7 selected — `select_best_model` can pick
any of the three baselines depending on the data, so this has to handle
both families: TreeExplainer for RandomForest/XGBoost, LinearExplainer
for the logistic baseline. `build_explainer` hides that choice from
everything downstream.

SHAP's `.shap_values()` / `Explainer(...)()` output shape has genuinely
changed across versions and differs by explainer type — a list of one
array per class in older releases, a single 2D array for some binary
cases, a 3D (samples, features, classes) array in others. This module
was written without SHAP installed in the dev sandbox (no network to
fetch it), so `_shap_values_for_positive_class` normalizes defensively
rather than assuming one shape — see its docstring for exactly what it
handles, and the note in this phase's summary for what's still unverified.

Language discipline (spec section 12): everything here is phrased as
*predicted risk*, never as a claim that a bug exists.
"""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import shap
from sklearn.linear_model import LogisticRegression

from app.config import get_settings
from app.ml.training import FEATURE_COLUMNS

FEATURE_LABELS: dict[str, str] = {
    "size_bytes": "file size",
    "loc": "lines of code",
    "sloc": "source lines of code",
    "comment_loc": "comment density",
    "blank_loc": "blank line count",
    "num_functions": "number of functions",
    "num_classes": "number of classes",
    "avg_function_length": "average function length",
    "max_function_length": "longest function",
    "max_nesting_depth": "control-flow nesting depth",
    "num_imports": "import statement count",
    "num_dependencies": "number of dependencies",
    "num_exception_handlers": "exception handler count",
    "todo_count": "TODO/FIXME comment count",
    "cyclomatic_complexity": "cyclomatic complexity",
    "max_function_complexity": "most complex function's complexity",
    "commit_count": "total commit count",
    "commits_30d": "commits in the last 30 days",
    "commits_90d": "commits in the last 90 days",
    "commits_180d": "commits in the last 180 days",
    "unique_authors": "number of contributors",
    "lines_added": "lines added historically",
    "lines_deleted": "lines deleted historically",
    "churn": "code churn",
    "avg_change_size": "average change size",
    "max_change_size": "largest single change",
    "bugfix_commit_count": "historical bug-fix commits",
    "days_since_last_modified": "days since last modified",
    "file_age_days": "file age",
}


def build_explainer(model, background_X: np.ndarray):
    """LinearExplainer for the logistic baseline (needs a background
    distribution to estimate expected values against); TreeExplainer for
    RandomForest/XGBoost (exact, doesn't need one)."""
    if isinstance(model, LogisticRegression):
        return shap.LinearExplainer(model, background_X)
    return shap.TreeExplainer(model)


def _shap_values_for_positive_class(explainer, X: np.ndarray) -> np.ndarray:
    """Normalizes SHAP's several possible output shapes into a single
    (n_samples, n_features) array of "pushes toward bug-prone" values.

    Handles, in order: a list of per-class arrays (take the last, i.e.
    positive class, for binary problems); a 3D (samples, features,
    classes) array (same rule); already-2D output, returned as-is.
    """
    raw = explainer.shap_values(X)
    if isinstance(raw, list):
        return np.asarray(raw[-1])
    raw = np.asarray(raw)
    if raw.ndim == 3:
        return raw[:, :, -1]
    return raw


def risk_label(probability: float) -> str:
    """LOW / MEDIUM / HIGH per spec section 5's configurable thresholds."""
    settings = get_settings()
    if probability < settings.risk_threshold_low:
        return "LOW"
    if probability < settings.risk_threshold_medium:
        return "MEDIUM"
    return "HIGH"


@dataclass
class ContributingFactor:
    feature: str
    label: str  # e.g. "High cyclomatic complexity"
    shap_value: float
    feature_value: float


def compute_reference_medians(
    dataset: pd.DataFrame, feature_names: list[str] = FEATURE_COLUMNS
) -> dict[str, float]:
    """Median per feature across the given dataset, used only to frame a
    factor as "High X" vs "Low X" — a descriptive reference point, not
    something the model is fit against, so using the whole dataset here
    (rather than train-only) doesn't leak anything a held-out split
    protects against."""
    return {name: float(dataset[name].median()) for name in feature_names if name in dataset.columns}


def _describe_factor(feature_name: str, feature_value: float, reference_median: float) -> str:
    base_label = FEATURE_LABELS.get(feature_name, feature_name.replace("_", " "))
    level = "High" if feature_value >= reference_median else "Low"
    return f"{level} {base_label}"


def explain_prediction(
    explainer,
    X_row: np.ndarray,
    feature_names: list[str],
    reference_medians: dict[str, float],
    top_k: int = 5,
) -> list[ContributingFactor]:
    """The per-file "top contributing factors" list from spec section 11.
    Ranked by |SHAP value|, not raw value — a factor that strongly pushes
    risk *down* is exactly as informative as one pushing it up."""
    shap_values = _shap_values_for_positive_class(explainer, X_row.reshape(1, -1))[0]

    factors = [
        ContributingFactor(
            feature=name,
            label=_describe_factor(name, X_row[i], reference_medians.get(name, 0.0)),
            shap_value=float(shap_values[i]),
            feature_value=float(X_row[i]),
        )
        for i, name in enumerate(feature_names)
    ]
    factors.sort(key=lambda f: abs(f.shap_value), reverse=True)
    return factors[:top_k]


def global_feature_importance(
    explainer, X: np.ndarray, feature_names: list[str]
) -> list[dict]:
    """Mean |SHAP value| per feature across X — spec section 11's global
    "feature importance ... most important features overall", computed
    the standard, model-agnostic way SHAP is normally summarized."""
    shap_values = _shap_values_for_positive_class(explainer, X)
    mean_abs = np.abs(shap_values).mean(axis=0)
    ranked = sorted(zip(feature_names, mean_abs), key=lambda pair: pair[1], reverse=True)
    return [
        {"feature": name, "label": FEATURE_LABELS.get(name, name), "mean_abs_shap": float(val)}
        for name, val in ranked
    ]


def shap_summary(explainer, X: np.ndarray, feature_names: list[str]) -> dict:
    """Per-feature SHAP value distributions — the data a frontend SHAP
    summary/beeswarm plot (Phase 10) renders from directly, rather than
    needing to recompute anything client-side."""
    shap_values = _shap_values_for_positive_class(explainer, X)
    return {
        name: {
            "mean_abs_shap": float(np.abs(shap_values[:, i]).mean()),
            "mean_shap": float(shap_values[:, i].mean()),
            "values": shap_values[:, i].tolist(),
        }
        for i, name in enumerate(feature_names)
    }


def save_explainer_artifacts(
    dataset: pd.DataFrame, output_dir: Path, background_sample_size: int = 30
) -> None:
    """Saves what explainability needs beyond the model itself: per-feature
    reference medians for the High/Low framing, and a small background
    sample (raw, unscaled feature values) so Phase 9 can build a
    LinearExplainer at inference time without holding the full training
    set in memory. Deliberately not saving the SHAP explainer object
    directly — it's cheap to rebuild from the model + this sample, and
    pickling explainer internals ties the saved file to one SHAP version
    in a way a small JSON doesn't.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    medians = compute_reference_medians(dataset)
    (output_dir / "reference_medians.json").write_text(json.dumps(medians, indent=2))

    available_columns = [c for c in FEATURE_COLUMNS if c in dataset.columns]
    sample = dataset[available_columns].fillna(0).sample(
        n=min(background_sample_size, len(dataset)), random_state=42
    )
    sample.to_json(output_dir / "background_sample.json", orient="records")


def format_explanation(path: str, probability: float, factors: list[ContributingFactor]) -> str:
    """Human-readable rendering matching spec section 11's example
    format — used by scripts/predict.py (Phase 9) and in tests, not
    meant to be the API's actual response shape (that's Pydantic
    schemas, Phase 9)."""
    lines = [f"{path}", f"Predicted bug risk: {probability:.0%} ({risk_label(probability)})", "", "Top contributing factors:"]
    for f in factors:
        sign = "+" if f.shap_value >= 0 else ""
        lines.append(f"  {f.label:<40s} {sign}{f.shap_value:.2f}")
    return "\n".join(lines)
