# AI Coding Bug Predictor

Predicts which files in a repository are most likely to need a bug fix,
and explains why — using code complexity, git history, and churn, not
guesswork.

> **This system predicts bug risk. It does not prove that a bug exists.**
> Every score is a probability derived from historical patterns, phrased
> as "predicted risk" throughout the API, the UI, and this document —
> never as "this file contains a bug."

Built incrementally, phase by phase, over 15 phases. This README covers
the finished system; `TESTING_NOTES.md` covers what's actually been
verified to run versus written-but-unexecuted (more of the latter than
I'd like — see [Limitations](#limitations)).

## Table of contents

1. [Problem statement](#problem-statement)
2. [Why bug prediction matters](#why-bug-prediction-matters)
3. [Architecture](#architecture)
4. [Features](#features)
5. [Screenshots](#screenshots)
6. [Quick start (Docker)](#quick-start-docker)
7. [Manual installation](#manual-installation)
8. [Dataset methodology](#dataset-methodology)
9. [Feature engineering](#feature-engineering)
10. [ML methodology](#ml-methodology)
11. [Model comparison](#model-comparison)
12. [Explainability](#explainability)
13. [API documentation](#api-documentation)
14. [Testing](#testing)
15. [MLOps](#mlops)
16. [Deployment](#deployment)
17. [Limitations](#limitations)
18. [Future improvements](#future-improvements)

## Problem statement

Code review and QA time are finite. Given a repository with hundreds or
thousands of files, which ones are worth a closer look before the next
release? Line count and gut feel don't scale, and "the file that changed
most recently" misses files that are risky *because* they're barely
touched and poorly understood. This project turns the signals a team
already has — static complexity, commit history, who's touched a file
and how often, whether it's had bugs before — into a ranked, explained
risk score per file.

## Why bug prediction matters

This isn't a novel idea — it's a real, published subfield of software
engineering research (defect prediction), going back to work correlating
McCabe cyclomatic complexity and code churn with post-release defects.
The practical case for a team: reviewer attention is scarce, and a
ranked list ("these 11 files are statistically the ones that look like
your past bug-fix commits") is a better use of a 30-minute pre-release
review window than starting from the top of the file tree.

## Architecture

```mermaid
flowchart TD
    A["ZIP upload or GitHub URL"] --> B["Repository ingestion<br/>sandboxed extract/clone"]
    B --> C["Static analysis<br/>AST + Radon"]
    B --> D["Git analysis<br/>GitPython"]
    C --> E["Feature engineering"]
    D --> E
    E --> F["ML model<br/>LR / RF / XGBoost"]
    F --> G["Risk score"]
    F --> H["SHAP explanation"]
    G --> I["FastAPI"]
    H --> I
    I --> J[("PostgreSQL")]
    I --> K["React dashboard"]
```

An **Analysis Orchestrator** (`app/services/analysis_orchestrator.py`)
drives a state machine per run — `PENDING -> INGESTING -> ANALYZING ->
PREDICTING -> DONE/FAILED` — persisted so the frontend has something to
poll for the progress view. Component breakdown:

| Layer | Tech | Lives in |
|---|---|---|
| Ingestion + analysis services | Python, `ast`, Radon, GitPython | `backend/app/services/` |
| ML pipeline (labeling, training, explainability) | pandas, scikit-learn, XGBoost, SHAP | `backend/app/ml/` |
| API | FastAPI, Pydantic | `backend/app/api/` |
| Persistence | PostgreSQL, SQLAlchemy, Alembic | `backend/app/models/`, `backend/alembic/` |
| Experiment tracking | MLflow (SQLite-backed) | `backend/app/ml/mlflow_tracking.py` |
| Frontend | React, TypeScript, Vite, Tailwind, TanStack Query, Recharts | `frontend/src/` |
| Containers | Docker, Docker Compose | `docker/`, `docker-compose.yml` |

Two design decisions worth calling out because they shaped a lot of what
follows:

- **The analysis store is an interface, not just a class.** Phase 9
  built it in-memory; Phase 11 swapped in a PostgreSQL-backed
  implementation behind the identical four methods
  (`create`/`get`/`update`/`get_file`). Nothing in `app/api/routes/`
  changed when that happened.
- **Feature computation is snapshot-based, not "current state only."**
  Every git-derived feature takes an `as_of` timestamp and only looks
  backward from it. This is what makes Phase 6's historical labeling
  leakage-safe rather than leakage-prone — see
  [Dataset methodology](#dataset-methodology).

## Features

- Upload a ZIP, point at a public GitHub URL, or click "Analyze demo
  repository" — no setup required for the last one
- Per-file risk score (LOW / MEDIUM / HIGH, configurable thresholds)
  with a plain-language explanation of the top contributing factors
- Repository-level dashboard: risk distribution, a directory heatmap,
  a sortable/searchable file table
- Global model explainability: which features matter most, overall
- Model performance page: candidate comparison, confusion matrix,
  data-sufficiency warnings when a training run is too small to trust
- Everything containerized; `docker compose up` reaches a working demo
  with no manual steps

## Screenshots

No screenshots yet — nothing in this project has run in an actual
browser (see [Limitations](#limitations)). Placeholders, matching what
each page is built to show:

```
+-----------------------------------------------+
|  Dashboard -- inventory-tracker       [HIGH]   |
|  +--------+ +--------+ +--------+ +--------+   |
|  |Files: 6| |High: 1 | |Med: 1  | |Low: 4  |   |
|  +--------+ +--------+ +--------+ +--------+   |
|  Repository heatmap                            |
|   inventory/                                   |
|    |-- storage.py      [HIGH  91%]             |
|    |-- validators.py   [MED   54%]             |
|    |-- models.py       [LOW   12%]             |
|    +-- cli.py          [LOW    8%]             |
+-----------------------------------------------+
```

```
+-----------------------------------------------+
|  storage.py                        [HIGH  91%] |
|  Predicted bug risk -- likelihood based on     |
|  historical patterns, not a confirmed defect.  |
|                                                 |
|  Top contributing factors                      |
|  High cyclomatic complexity     xxxxxxx  +0.21 |
|  High code churn                xxxxx    +0.17 |
|  Many recent commits            xxx      +0.12 |
|  Multiple contributors          xx       +0.08 |
+-----------------------------------------------+
```

## Quick start (Docker)

```bash
docker compose up --build
```

Open `http://localhost:3000`, click "Analyze demo repository." The
`init` service generates the bundled demo repo and trains a model
automatically first — nothing manual. See
[Deployment](#deployment) and `docker/README.md` for what's actually
been verified about this.

- Frontend: `http://localhost:3000`
- API: `http://localhost:8000/api/health` (interactive docs at `/docs`)
- MLflow UI: `http://localhost:5000`
- Postgres: `localhost:5432` (`bugpredictor` / `bugpredictor` / `bugpredictor`)

## Manual installation

```bash
cd backend
cp ../.env.example .env
pip install -r requirements.txt

python ../scripts/create_demo_data.py
python ../scripts/train.py

# optional -- Postgres persistence instead of the in-memory store
alembic revision --autogenerate -m "initial schema"
alembic upgrade head

uvicorn app.main:app --reload
```

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173, proxies /api to :8000
```

```bash
cd backend && pytest
```

## Dataset methodology

No pre-existing labeled dataset — spec section 6 asked for a realistic
strategy, not fabricated labels. Labels are derived from the bundled
demo repository's own real commit history: a commit is heuristically
classified as a bug-fix if its message matches common patterns (a
`fix:`/`fix(scope):` conventional-commit prefix, or the words fix/bug/
defect/hotfix/patch/error/issue). Every file that commit touches becomes
a positive training example — for the snapshot in time *at that commit*,
not the file's current state.

**This is a heuristic, and it's noisy.** Word-boundary matching means
substrings like "prefix" or "fixture" don't false-positive, but real
false positives remain: "fix typo in README," "add bug report template,"
and "close stale issues" all match despite none indicating a functional
code defect. Documented, not solved — see `app/ml/labeling.py`.

**Leakage prevention** (spec section 8) is the property everything else
depends on. Every training example's *features* are computed only from
commits at or before its snapshot commit. Its *label* looks forward from
that same snapshot within a configurable horizon (default 90 days) —
deliberately crossing to the other side of the boundary, because
"will this need a fix soon" is inherently forward-looking. Verified with
a dedicated test (`test_as_of_snapshot_excludes_future_commits`) and
cross-checked against the demo repo's real git log timestamps by an
independent second implementation before shipping.

Train/validation/test are split chronologically — oldest commits to
train, newest to test — never shuffled, for the same reason.

**The honest caveat**: the bundled demo repository produces roughly ten
total training examples. See [Limitations](#limitations) — this is
enough to prove the pipeline runs correctly, not enough for a real
evaluation. Point `scripts/train.py --repo` at anything with substantial
history for numbers worth trusting.

## Feature engineering

29 features per file, spanning four categories from spec section 7:

- **Code complexity** (AST + Radon): LOC/SLOC/comment/blank lines,
  cyclomatic complexity, function/class counts, nesting depth, imports
  vs. unique dependencies, exception handlers, TODO/FIXME count
- **Git history**: commit count (total, 30/90/180-day windows), unique
  authors, lines added/deleted, churn, bug-fix commit count
- **Change**: average/max change size, days since last modified, file age
- **File**: extension, size

Full list and the reasoning for each in `app/ml/training.py`'s
`FEATURE_COLUMNS` and `app/services/feature_engineering.py`.

## ML methodology

Three baselines, as spec section 9 requires: Logistic Regression, Random
Forest, XGBoost. Class imbalance (bug-prone files are typically the
minority class) handled via `class_weight="balanced"` (LR/RF) and
`scale_pos_weight` (XGBoost) — computed from the training fold only,
never before the split. SMOTE was considered and deliberately not used
by default, per spec section 10's "do not blindly apply SMOTE" —
reweighting is simpler, doesn't synthesize feature vectors that never
existed, and threshold tuning remains available if weighting alone
underperforms on a larger dataset than the demo provides.

**Section 27's honesty requirement, implemented as code, not just
prose**: `check_dataset_sufficiency()` flags any split under a size
floor or missing a class, and `TrainingReport.reliable` propagates that
flag all the way to the Model Performance page, which leads with a
warning banner rather than a table of numbers that happen to look
precise.

## Model comparison

Selection metric is **PR-AUC, not accuracy** — spec section 9's "do not
rely on accuracy alone," applied: with an imbalanced minority positive
class, a model that always predicts "not risky" can post a deceptively
high accuracy. Full metrics (accuracy, precision, recall, F1, ROC-AUC,
PR-AUC, confusion matrix) for every candidate are in
`training_report.json` after running `scripts/train.py`, and on the
Model Performance page. Real numbers from the bundled demo repo aren't
reproduced here, because with ~10 examples they wouldn't mean what
they'd look like they mean — see [Limitations](#limitations) and the
in-app warning banner, which is exactly the point of building it as a
banner instead of a README table that goes stale.

## Explainability

SHAP throughout, per spec section 11. `TreeExplainer` for Random Forest
and XGBoost (exact, fast); `LinearExplainer` for the logistic baseline —
`app/ml/explainability.py`'s `build_explainer()` picks the right one for
whatever Phase 7 selected, since any of the three could win. Per-file
explanations rank factors by |SHAP value| and frame each as "High X" or
"Low X" against that feature's median across the training data. Global
feature importance is mean |SHAP value| across a saved background
sample, exposed at `GET /api/model/features`.

## API documentation

Interactive docs (Swagger UI) at `/docs` once the backend is running.
Summary:

| Endpoint | Purpose |
|---|---|
| `POST /api/repository/upload` | Analyze an uploaded ZIP |
| `POST /api/repository/analyze` | Analyze a public GitHub URL |
| `POST /api/repository/demo` | Analyze the bundled demo repository |
| `GET /api/analysis/{id}` | Status + summary (poll while pending) |
| `GET /api/analysis/{id}/files` | Sortable, filterable file list with risk scores |
| `GET /api/analysis/{id}/heatmap` | Directory-tree risk data |
| `GET /api/file/{file_id}` | Metrics, git stats, SHAP factors, source snippet |
| `GET /api/model/metrics` | Training report — candidates, selected model, reliability |
| `GET /api/model/features` | Global feature importance |
| `GET /api/health` | Liveness/readiness |

All error responses share one envelope: `{"error": {"code", "message"}}`.
`POST` endpoints that kick off analysis return `202 Accepted` with an
`analysis_id` immediately — cloning and analyzing a real repo can take
minutes, so nothing blocks on it.

## Testing

```bash
cd backend && pytest -v
```

Real repos, not mocks, throughout: `git_analysis.py` and `labeling.py`
tests build actual temporary git repositories with the CLI; the SQL
store's tests run against real (if temporary) SQLite; security tests run
a genuine zip-slip attack against `safe_extract_zip` and confirm nothing
escapes. See `TESTING_NOTES.md` for exactly what has and hasn't actually
executed — a meaningful amount of this project was written without the
dependencies available to run it, and that file says precisely where.

## MLOps

MLflow tracks every training run: dataset size/source, per-split sizes,
feature set, and per-candidate metrics as nested child runs, with the
selected model's artifact and test metrics on the parent run. Backed by
SQLite rather than a plain file store — MLflow's model registry
specifically needs a database backend, a real and easy-to-miss gotcha.
The selected model gets registered and aliased `production`. A
`ModelVersion` row is additionally persisted to Postgres when a database
is configured, so `model_versions.mlflow_run_id` links the two systems.
Run `mlflow ui --backend-store-uri sqlite:///backend/mlflow_data/mlflow.db`
(or the Docker Compose `mlflow-ui` service) to browse runs.

## Deployment

Docker Compose is the primary target; `render.yaml` is included for
Render as one example of a cloud deployment (spec section 1's "provide
deployment instructions for a suitable cloud platform"). Render doesn't
run `docker-compose.yml` directly — it needs the translated Blueprint
format this repo includes, and it has no equivalent to Compose's "init
service that must finish before anything else starts," so the one-time
setup (demo repo + training) is instead handled by every service's
container entrypoint (`docker/entrypoint.sh`), idempotently.

```
From the Render dashboard: New -> Blueprint -> connect this repo.
Render reads render.yaml and provisions everything automatically.
```

One thing that needs attention specific to Render (or any platform
without Compose-style DNS-by-name between services): the frontend can't
reach the backend via a bare service name the way it does inside
Compose's network, so `VITE_API_BASE_URL` is baked in at frontend build
time to the backend's real URL. `render.yaml` sets this; if you rename
`bugpredictor-api`, update it there too.

**Not yet verified against a real deployment** — see [Limitations](#limitations).

## Limitations

Said plainly, per spec section 27's instruction to report rather than
paper over:

- **The demo dataset is tiny.** ~10 training examples from the bundled
  repo. Enough to prove the pipeline runs; nowhere near enough for a
  trustworthy evaluation. `check_dataset_sufficiency()` flags this in
  the UI rather than hiding it — but the fix is pointing training at a
  real repository with real history, not this project's own code.
- **Label noise is inherent, not eliminated.** Commit-message heuristics
  will always have false positives and negatives — see
  [Dataset methodology](#dataset-methodology).
- **Python only.** Static complexity metrics need `ast`/Radon, which
  don't parse other languages. Non-Python files in an analyzed repo get
  git-derived features but no complexity features — a real, disclosed
  gap until multi-language support exists.
- **File-level, not function-level, granularity.** Richer function-level
  prediction needs tracking functions through renames across history,
  which Git only partially supports; flagged as a stretch goal in Phase
  1, not attempted.
- **Non-rename-aware git history.** A file's history before its most
  recent rename isn't attributed to its current path.
- **Large parts of this project have never actually executed.** The
  environment this was built in had almost none of the required
  dependencies installed and no network access to fetch them, no Docker
  daemon, and no browser. Where possible, logic was verified against
  real substitutes (SQLite for Postgres, the git CLI for GitPython, hand
  -translated schema DDL, real DNS resolution and a real malicious zip
  file for the security code) — but FastAPI's actual request handling,
  SQLAlchemy's actual ORM behavior, MLflow's actual API calls, and
  anything in `docker/` have only been reasoned about, never run.
  `TESTING_NOTES.md` has the full, honest breakdown by confidence level.
  Please run this for real before trusting it.

## Future improvements

From spec section 28, still open:

- JavaScript/TypeScript, Java, C/C++ support
- GitHub Actions integration — bug-risk comments directly on pull requests
- Historical risk tracking (the schema already supports one `Repository`
  having many `Analysis` runs over time — a trend chart is mostly a
  frontend page against data that already exists)
- Team-level analytics
- Code embeddings (CodeBERT) fused with the current static/git features,
  per spec section 29 — explicitly deferred until the classical pipeline
  above is validated against a real dataset, not the ten-example demo

## License

MIT — see `LICENSE`.
