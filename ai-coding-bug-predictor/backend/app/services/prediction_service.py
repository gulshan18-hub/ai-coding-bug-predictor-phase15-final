"""Loads trained model artifacts once and serves predict+explain for a
single file's features (spec sections 5, 11, 12).

A module-level cache (`get_prediction_service`) avoids re-reading the
model/scaler/explainer from disk on every request — the FastAPI lifespan
hook (app/main.py) warms this at startup so the first real request isn't
the one paying the load cost.
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.ml.explainability import build_explainer, explain_prediction, risk_label
from app.ml.training import FEATURE_COLUMNS


class ModelArtifactsMissing(Exception):
    """Raised when no trained model exists yet at the expected path —
    the honest response to "the demo works out of the box" when nobody
    has run scripts/train.py yet, rather than a confusing stack trace."""


class PredictionService:
    def __init__(self, model_dir: Path):
        model_dir = Path(model_dir)
        required = ["model.joblib", "scaler.joblib", "feature_names.json", "reference_medians.json"]
        missing = [name for name in required if not (model_dir / name).exists()]
        if missing:
            raise ModelArtifactsMissing(
                f"Missing model artifacts in {model_dir}: {missing}. Run `python scripts/train.py` first."
            )

        self.model = joblib.load(model_dir / "model.joblib")
        self.scaler = joblib.load(model_dir / "scaler.joblib")
        self.feature_names: list[str] = json.loads((model_dir / "feature_names.json").read_text())
        self.reference_medians: dict[str, float] = json.loads(
            (model_dir / "reference_medians.json").read_text()
        )

        background_path = model_dir / "background_sample.json"
        if background_path.exists():
            background_raw = pd.read_json(background_path)[self.feature_names].to_numpy(dtype=float)
        else:
            background_raw = np.zeros((1, len(self.feature_names)))
        self.background_scaled = self.scaler.transform(background_raw)
        self.explainer = build_explainer(self.model, background_X=self.background_scaled)

    def predict_file(self, features: dict) -> dict:
        """`features`: a dict containing at least the FEATURE_COLUMNS keys
        — typically `dataclasses.asdict(FileFeatures instance)`."""
        X_row = np.array(
            [[features.get(name) or 0 for name in self.feature_names]], dtype=float
        )
        X_scaled = self.scaler.transform(X_row)
        probability = float(self.model.predict_proba(X_scaled)[0, 1])
        factors = explain_prediction(
            self.explainer, X_scaled[0], self.feature_names, self.reference_medians
        )
        return {
            "bug_probability": probability,
            "risk_label": risk_label(probability),
            "top_factors": [
                {"feature": f.feature, "label": f.label, "shap_value": f.shap_value}
                for f in factors
            ],
        }


_cached_service: PredictionService | None = None


def get_prediction_service(model_dir: Path | None = None) -> PredictionService:
    """Returns the cached instance, building it on first call. Pass
    `model_dir` explicitly (tests do); routes call this with no argument
    and get the app's configured model directory."""
    global _cached_service
    if _cached_service is None:
        from app.config import get_settings
        _cached_service = PredictionService(model_dir or get_settings().model_dir)
    return _cached_service


def reset_prediction_service_cache() -> None:
    """Test-only: forces the next get_prediction_service() call to reload
    from disk instead of returning a stale cached instance."""
    global _cached_service
    _cached_service = None
