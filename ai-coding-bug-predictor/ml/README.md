# ML pipeline

**Correction from the Phase 1 proposal:** this was originally planned as
the home for the offline ML pipeline. In Phase 6 that moved to
`backend/app/ml/` instead, so it can import `app.services` (repository
parsing, static analysis, git analysis, feature engineering) directly
rather than needing a second Python path root wired up just for
cross-package imports. This directory is kept as a pointer rather than
deleted, since the original proposal is still sitting in the conversation
history above.

Actual layout, arrives across Phases 6-8:

- `backend/app/ml/labeling.py` — Phase 6, bug-fix-commit-history labeling
- `backend/app/ml/training.py` — Phase 7, model comparison (LR / RF / XGBoost)
- `backend/app/ml/evaluation.py` — Phase 7, metrics + time-based validation
- `backend/app/ml/explainability.py` — Phase 8, SHAP

`scripts/train.py` / `scripts/evaluate.py` (Phase 7) are the CLI entry
points that call into these.
