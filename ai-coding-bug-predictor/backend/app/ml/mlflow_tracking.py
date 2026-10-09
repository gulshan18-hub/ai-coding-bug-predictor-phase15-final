"""MLflow experiment tracking and model registry (spec section 20).

Kept separate from training.py so fit/evaluate/select stays usable
without MLflow installed — only scripts/train.py imports this module.

Tracking URI is SQLite-backed (see app.config), not the plain file-based
`file:./mlruns` most quickstarts default to: MLflow's model registry
specifically needs a database backend store. A file-based URI logs
params/metrics fine but `mlflow.register_model()` doesn't work against
it — an easy trap to fall into and a deliberate choice to avoid here.

One parent run per training invocation, with per-candidate metrics
logged as nested child runs so the three baselines are comparable
side-by-side in the MLflow UI. The selected model's artifact and test
metrics live on the *parent* run, since that's what gets registered.
"""
import logging
from pathlib import Path

import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient

from app.ml.training import TrainingReport, TrainingResult

logger = logging.getLogger(__name__)

REGISTRY_ALIAS = "production"


def _ensure_sqlite_dir_exists(tracking_uri: str) -> None:
    """SQLite won't create missing parent directories, and a fresh Docker
    volume mount starts empty — this is the difference between working
    and 'unable to open database file' on a clean `docker compose up`."""
    if tracking_uri.startswith("sqlite:///"):
        db_path = Path(tracking_uri.removeprefix("sqlite:///"))
        db_path.parent.mkdir(parents=True, exist_ok=True)


def _log_metrics(metrics: dict, prefix: str) -> None:
    for key, value in metrics.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            mlflow.log_metric(f"{prefix}{key}", value)


def log_training_run(
    dataset_source: str,
    report: TrainingReport,
    results: list[TrainingResult],
    tracking_uri: str,
    experiment_name: str,
) -> tuple[str, str | None]:
    """Logs the comparison — spec section 20's params, training metrics,
    dataset version, feature set, and model version — and registers the
    selected model. Returns (parent_run_id, registered_version_or_None);
    registration failure doesn't take down tracking, which already
    succeeded by that point.
    """
    mlflow.set_tracking_uri(tracking_uri)
    _ensure_sqlite_dir_exists(tracking_uri)
    mlflow.set_experiment(experiment_name)

    with mlflow.start_run(run_name=f"train-{report.trained_at}") as parent_run:
        mlflow.log_param("dataset_source", dataset_source)
        mlflow.log_param("dataset_size", report.dataset_size)
        mlflow.log_param("train_size", report.train_size)
        mlflow.log_param("val_size", report.val_size)
        mlflow.log_param("test_size", report.test_size)
        mlflow.log_param("feature_count", len(report.feature_names))
        mlflow.log_param("selected_model", report.selected_model)
        mlflow.log_param("reliable", report.reliable)
        mlflow.set_tag("feature_set", ",".join(report.feature_names))
        if report.warnings:
            mlflow.set_tag("data_sufficiency_warnings", " | ".join(report.warnings))

        selected_result = next(r for r in results if r.model_name == report.selected_model)

        for result in results:
            with mlflow.start_run(run_name=result.model_name, nested=True):
                mlflow.log_param("algorithm", result.model_name)
                _log_metrics(result.val_metrics, prefix="val_")

        mlflow.sklearn.log_model(selected_result.model, artifact_path="model")
        if report.test_metrics:
            _log_metrics(report.test_metrics, prefix="test_")

        run_id = parent_run.info.run_id
        model_uri = f"runs:/{run_id}/model"

    registered_version = None
    try:
        registered = mlflow.register_model(model_uri, experiment_name)
        client = MlflowClient()
        client.set_registered_model_alias(experiment_name, REGISTRY_ALIAS, registered.version)
        registered_version = registered.version
    except Exception as exc:  # noqa: BLE001 — registration failing shouldn't hide a successful tracking run
        logger.warning("Model registration failed (%s) — tracking itself still succeeded.", exc)

    return run_id, registered_version
