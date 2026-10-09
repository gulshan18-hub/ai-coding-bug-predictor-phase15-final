"""CLI entry point: build a labeled dataset from a repository's git
history, train and compare the baseline models, save the winner, and log
the run to MLflow.

Usage:
    python scripts/train.py [--repo PATH] [--output PATH] [--horizon-days N] [--no-mlflow]

Defaults to the bundled demo repo. Point --repo at anything with more
history for a training run whose metrics are actually trustworthy — see
the warnings this prints for why the demo repo's own numbers aren't.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.config import get_settings  # noqa: E402
from app.ml.explainability import save_explainer_artifacts  # noqa: E402
from app.ml.labeling import build_training_examples  # noqa: E402
from app.ml.training import run_training_pipeline  # noqa: E402
from app.services.model_registry import record_model_version  # noqa: E402


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=project_root / "demo_repo")
    parser.add_argument("--output", type=Path, default=project_root / "backend" / "models")
    parser.add_argument("--horizon-days", type=int, default=90)
    parser.add_argument("--no-mlflow", action="store_true", help="Skip MLflow tracking/registration.")
    args = parser.parse_args()

    print(f"Building training examples from {args.repo} (label horizon: {args.horizon_days} days)...")
    dataset = build_training_examples(str(args.repo), horizon_days=args.horizon_days)
    print(f"{len(dataset)} training examples, {int(dataset['label'].sum()) if len(dataset) else 0} positive.\n")

    report, results = run_training_pipeline(dataset, args.output)
    save_explainer_artifacts(dataset, args.output)

    print("Candidate models (validation set):")
    for c in report.candidates:
        m = c["val_metrics"]
        print(f"  {c['name']:20s} PR-AUC={m['pr_auc']}  ROC-AUC={m['roc_auc']}  accuracy={m['accuracy']}")
    print(f"\nSelected: {report.selected_model}")
    print(f"Test-set metrics: {report.test_metrics}")

    if report.warnings:
        print("\n⚠ DATA SUFFICIENCY WARNINGS (spec section 27) — treat the numbers above as a pipeline check, not a real evaluation:")
        for w in report.warnings:
            print(f"  - {w}")

    mlflow_run_id = None
    if not args.no_mlflow:
        settings = get_settings()
        try:
            from app.ml.mlflow_tracking import log_training_run

            mlflow_run_id, registered_version = log_training_run(
                dataset_source=str(args.repo), report=report, results=results,
                tracking_uri=settings.mlflow_tracking_uri, experiment_name=settings.mlflow_experiment_name,
            )
            print(f"\nMLflow run: {mlflow_run_id}")
            if registered_version:
                print(f"Registered as {settings.mlflow_experiment_name} version {registered_version} (alias: production)")
        except Exception as exc:  # noqa: BLE001 — training already succeeded; don't lose that over tracking
            print(f"\n⚠ MLflow tracking failed ({exc}) — training artifacts were still saved to {args.output}")

    selected_metrics = next(c["val_metrics"] for c in report.candidates if c["name"] == report.selected_model)
    record_model_version(
        name=f"{report.selected_model}-{report.trained_at}",
        algorithm=report.selected_model,
        metrics={"val": selected_metrics, "test": report.test_metrics},
        artifact_path=str(args.output / "model.joblib"),
        mlflow_run_id=mlflow_run_id,
    )

    print(f"\nArtifacts saved to {args.output}")


if __name__ == "__main__":
    main()
