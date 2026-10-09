# Testing notes

This whole project was built without a working Python or Node environment
— no network access to install packages, no Docker daemon, and only a
handful of dependencies happened to be pre-installed (pandas, scikit-learn,
joblib, python-dotenv). Every phase's response documented what was and
wasn't verified at the time; this file consolidates that into one place,
organized by how much confidence to place in each part, as a checklist
for whoever runs this for real first.

## Strongly verified (real execution, in this repo's own history)

- **Static analysis logic** (nesting-depth visitor, structural counts,
  TODO regex) — pure `ast`/`re`, run directly.
- **`is_bugfix_commit`** — pure regex, run directly against real commit
  messages including the word-boundary edge cases ("prefix", "fixture").
- **The demo repository** — actually generated via the git CLI, its
  commit history inspected with `git log`, and its application code
  actually executed (search, sort, validation, save/load round-trip).
- **`analysis_store.py`** (in-memory) — full CRUD, including a 50-thread
  concurrency test.
- **`heatmap_builder.py`** — full tree-construction logic.
- **`security.py`'s zip-slip and URL-validation logic** — a real
  malicious zip was rejected with nothing written outside the target
  directory; real DNS resolution confirmed the SSRF host/IP checks.
- **The relational schema** — translated to raw SQL and run against
  real sqlite3: full write path, the exact join `GET /api/file/{id}`
  runs, cascade deletes, foreign key rejection.
- **Cross-file consistency** (this phase) — the feature-column lists in
  `training.py`, `feature_engineering.py`, and the ORM models agree
  exactly; every Pydantic response schema matches its TypeScript
  interface field-for-field; all 57 cross-module imports in the backend
  resolve to real names; every third-party import has a
  `requirements.txt` entry.
- **Frontend types** — every `.ts`/`.tsx` file type-checked with `tsc`
  in strict mode (real bugs caught and fixed: an implicit-any polling
  callback, four implicit-any event/map callbacks, one missing
  `vite-env.d.ts`).

## Verified against a substitute, not the real thing

- **`git_analysis.py`** — GitPython itself never ran; the algorithm was
  cross-checked against real `git log` timestamps on the demo repo and
  matched exactly. Residual risk is purely "does GitPython's actual API
  behave as documented" (`iter_commits`, `commit.stats.files`, etc).
- **`sql_analysis_store.py`** — tested against SQLite, not Postgres.
  SQLAlchemy's ORM layer is largely dialect-agnostic, but this isn't a
  Postgres guarantee.
- **`mlflow_tracking.py`** — tests are written against a real, temporary
  SQLite-backed MLflow tracking URI, but MLflow itself was never
  installed in the sandbox this was built in, so those tests have never
  actually run.

## Not verified at all — please check these first

- **`radon`-dependent code** (`static_analysis.py`'s complexity/raw-LOC
  calls) — never installed.
- **FastAPI routes, `analysis_orchestrator.py`, `prediction_service.py`**
  — fastapi/sklearn/xgboost/shap/GitPython/radon were never
  simultaneously available, so none of the actual request-handling code
  has executed. `test_api_analysis_flow.py` exercises this end to end
  once the real stack is installed.
- **Everything in `docker/`** — no Docker daemon was available at any
  point. Compose YAML was validated for syntax and every path was
  hand-traced for consistency with `config.py`, but nothing has built or
  run.
- **The React app in a browser** — `npm install` couldn't reach the
  registry, so nothing has rendered.

## How to actually test this

```bash
cd backend
pip install -r requirements.txt
python ../scripts/create_demo_data.py
python ../scripts/train.py
pytest -v
uvicorn app.main:app --reload   # then exercise the API by hand or via the frontend

cd ../frontend
npm install
npm run dev

# once comfortable with the above:
docker compose up --build
```

If something breaks, the phase-by-phase notes above should narrow down
roughly where to look — most bugs are likely to be small (an off-by-one
in a SQLAlchemy relationship, an MLflow API call whose exact name drifted
in a version I didn't test against) rather than structural.
