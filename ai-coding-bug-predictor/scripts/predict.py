"""CLI entry point: predict bug risk for files in a repository using an
already-trained model, without needing the API server running. The
CLI counterpart to what Phase 9's POST /api/repository/* endpoints do
over HTTP — same PredictionService, same feature pipeline.

Usage:
    python scripts/predict.py [--repo PATH] [--file RELATIVE_PATH] [--top N]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.feature_engineering import build_feature_table  # noqa: E402
from app.services.prediction_service import ModelArtifactsMissing, get_prediction_service  # noqa: E402


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", type=Path, default=project_root / "demo_repo")
    parser.add_argument("--file", type=str, default=None, help="Restrict output to one file's relative path.")
    parser.add_argument("--top", type=int, default=10, help="Show the N highest-risk files (ignored with --file).")
    args = parser.parse_args()

    print(f"Analyzing {args.repo} ...")
    feature_table = build_feature_table(str(args.repo))
    if len(feature_table) == 0:
        raise SystemExit(f"No analyzable files found in {args.repo}.")

    try:
        service = get_prediction_service()
    except ModelArtifactsMissing as exc:
        raise SystemExit(str(exc)) from exc

    rows = feature_table.to_dict(orient="records")
    if args.file:
        rows = [r for r in rows if r["path"] == args.file]
        if not rows:
            raise SystemExit(f"No file matched path {args.file!r} in {args.repo}.")

    predictions = []
    for row in rows:
        prediction = service.predict_file(row)
        predictions.append({"path": row["path"], **prediction})
    predictions.sort(key=lambda p: p["bug_probability"], reverse=True)
    if not args.file:
        predictions = predictions[: args.top]

    for p in predictions:
        print(f"\n{p['path']}")
        print(f"  Predicted bug risk: {p['bug_probability']:.0%} ({p['risk_label']})")
        print("  Top contributing factors:")
        for factor in p["top_factors"][:5]:
            sign = "+" if factor["shap_value"] >= 0 else ""
            print(f"    {factor['label']:<40s} {sign}{factor['shap_value']:.2f}")


if __name__ == "__main__":
    main()
