"""CLI entry point: load an already-saved model and score it against a
repository's labeled history, without retraining.

Distinct from train.py: train.py always fits a fresh model. This is for
asking "how does the model I already saved perform against this repo" —
useful for checking generalization to a repo other than the one it was
trained on, without paying the training cost again.

Usage:
    python scripts/evaluate.py --model-dir PATH --repo PATH [--horizon-days N]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

import joblib  # noqa: E402

from app.ml.labeling import build_training_examples  # noqa: E402
from app.ml.training import FEATURE_COLUMNS, evaluate_model  # noqa: E402


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model-dir", type=Path, default=project_root / "backend" / "models")
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--horizon-days", type=int, default=90)
    args = parser.parse_args()

    model = joblib.load(args.model_dir / "model.joblib")
    scaler = joblib.load(args.model_dir / "scaler.joblib")
    saved_features = json.loads((args.model_dir / "feature_names.json").read_text())
    if saved_features != FEATURE_COLUMNS:
        raise SystemExit(
            "Saved model's feature list doesn't match the current FEATURE_COLUMNS — "
            "it was trained against a different feature schema. Retrain with train.py."
        )

    print(f"Building labeled examples from {args.repo} ...")
    dataset = build_training_examples(str(args.repo), horizon_days=args.horizon_days)
    print(f"{len(dataset)} examples, {int(dataset['label'].sum()) if len(dataset) else 0} positive.")

    if len(dataset) == 0:
        raise SystemExit("No examples produced — nothing to evaluate against.")

    X = scaler.transform(dataset[FEATURE_COLUMNS].fillna(0).to_numpy(dtype=float))
    y = dataset["label"].to_numpy(dtype=int)
    metrics = evaluate_model(model, X, y)

    print(json.dumps(metrics, indent=2))
    if len(dataset) < 10 or dataset["label"].nunique() < 2:
        print(
            "\n⚠ This evaluation set is small and/or single-class — treat these "
            "numbers the same way train.py's own warnings ask you to."
        )


if __name__ == "__main__":
    main()
