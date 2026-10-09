"""GET /api/model/metrics and /api/model/features (spec section 16)."""
import json

from fastapi import APIRouter, HTTPException, status

from app.config import get_settings
from app.ml.explainability import global_feature_importance
from app.services.prediction_service import ModelArtifactsMissing, get_prediction_service

router = APIRouter(prefix="/model", tags=["model"])


@router.get("/metrics")
def get_model_metrics() -> dict:
    """Returns Phase 7's training_report.json verbatim, including its
    `reliable`/`warnings` fields — a too-small training run is exactly as
    visible here as it is on the command line, not softened by only
    living in a log scripts/train.py printed once."""
    settings = get_settings()
    report_path = settings.model_dir / "training_report.json"
    if not report_path.exists():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "No trained model yet — run `python scripts/train.py` first.",
        )
    return json.loads(report_path.read_text())


@router.get("/features")
def get_model_features() -> dict:
    """Global feature importance (spec section 11's "most important
    features overall"), computed from the same background sample already
    loaded for per-file explanations — not cached at train time, so
    there's one less artifact that could drift out of sync with the
    actual deployed model."""
    try:
        service = get_prediction_service()
    except ModelArtifactsMissing as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc

    ranked = global_feature_importance(service.explainer, service.background_scaled, service.feature_names)
    return {"features": ranked}
