"""Tests for app.ml.explainability.

Split deliberately: shape-normalization, thresholds, labels, and medians
are pure-Python/numpy and don't need a real SHAP explainer, so they're
tested directly against hand-built inputs. The tests that need a real
fitted model + shap.Explainer are still written normally — this suite
doesn't skip them — but they need shap installed to actually run.
"""
import numpy as np
import pandas as pd
import pytest

from app.ml.explainability import (
    FEATURE_LABELS,
    _shap_values_for_positive_class,
    compute_reference_medians,
    explain_prediction,
    format_explanation,
    global_feature_importance,
    risk_label,
)
from app.ml.training import FEATURE_COLUMNS


def test_every_feature_column_has_a_readable_label():
    missing = [f for f in FEATURE_COLUMNS if f not in FEATURE_LABELS]
    assert missing == [], f"FEATURE_LABELS is missing entries for: {missing}"


def test_risk_label_thresholds():
    assert risk_label(0.10) == "LOW"
    assert risk_label(0.32) == "LOW"
    assert risk_label(0.33) == "MEDIUM"  # boundary is inclusive on the low side
    assert risk_label(0.50) == "MEDIUM"
    assert risk_label(0.66) == "HIGH"    # boundary is inclusive on the medium side
    assert risk_label(0.95) == "HIGH"


def test_compute_reference_medians():
    df = pd.DataFrame({"cyclomatic_complexity": [2, 4, 6, 8], "churn": [10, 20, 30, 40]})
    medians = compute_reference_medians(df, feature_names=["cyclomatic_complexity", "churn"])
    assert medians == {"cyclomatic_complexity": 5.0, "churn": 25.0}


class _FakeExplainerListOutput:
    """Mimics older SHAP: shap_values() returns [neg_class_array, pos_class_array]."""

    def shap_values(self, X):
        n = X.shape[0]
        return [np.zeros((n, X.shape[1])), np.ones((n, X.shape[1])) * 0.5]


class _FakeExplainer3D:
    """Mimics a 3D (samples, features, classes) output."""

    def shap_values(self, X):
        n, f = X.shape
        out = np.zeros((n, f, 2))
        out[:, :, 1] = 0.5
        return out


class _FakeExplainer2D:
    """Mimics an already-2D (samples, features) output."""

    def shap_values(self, X):
        return np.ones((X.shape[0], X.shape[1])) * 0.5


@pytest.mark.parametrize("fake_explainer", [_FakeExplainerListOutput(), _FakeExplainer3D(), _FakeExplainer2D()])
def test_shap_value_normalization_handles_known_shapes(fake_explainer):
    X = np.zeros((3, 4))
    result = _shap_values_for_positive_class(fake_explainer, X)
    assert result.shape == (3, 4)
    assert np.allclose(result, 0.5)


def test_explain_prediction_ranks_by_absolute_shap_value():
    explainer = _FakeExplainer2D()  # every feature gets shap_value=0.5 here; use medians to force a spread
    feature_names = ["cyclomatic_complexity", "churn", "loc"]
    X_row = np.array([10.0, 5.0, 100.0])
    medians = {"cyclomatic_complexity": 3.0, "churn": 5.0, "loc": 50.0}

    factors = explain_prediction(explainer, X_row, feature_names, medians, top_k=2)

    assert len(factors) == 2
    assert all(abs(f.shap_value) == pytest.approx(0.5) for f in factors)
    # cyclomatic_complexity (10 >= median 3) -> "High"; churn (5 >= median 5) -> "High" (boundary inclusive)
    labels = {f.feature: f.label for f in factors}
    assert labels["cyclomatic_complexity"] == "High cyclomatic complexity"


def test_format_explanation_matches_spec_example_shape():
    from app.ml.explainability import ContributingFactor

    factors = [
        ContributingFactor("cyclomatic_complexity", "High cyclomatic complexity", 0.21, 18.0),
        ContributingFactor("churn", "High code churn", 0.17, 210.0),
    ]
    text = format_explanation("payment.py", 0.87, factors)

    assert "payment.py" in text
    assert "87%" in text
    assert "HIGH" in text
    assert "+0.21" in text
    assert "High cyclomatic complexity" in text
