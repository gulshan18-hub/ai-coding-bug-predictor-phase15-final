# Scripts

CLI entry points, run outside the API:

- `create_demo_data.py` — done, Phase 6. Generates `demo_repo/` (a real
  git repository with commit history) via the git CLI directly — no
  GitPython dependency for this one script, deliberately.
- `train.py` — done, Phase 7, extended in Phase 12. Builds the dataset,
  trains and compares LR/RF/XGBoost, saves the winner + a
  training_report.json with explicit data-sufficiency warnings, logs the
  run to MLflow, and registers the selected model.
- `evaluate.py` — done, Phase 7. Loads an already-saved model and scores
  it against a (possibly different) repository's labeled history, without
  retraining — for checking how a saved model generalizes.
- `predict.py` — done, Phase 12 (deferred from 8/9 until the explainer +
  registry pieces it depends on existed). CLI counterpart to the API's
  analyze endpoints — same PredictionService, no server required.
