# Docker

Everything needed for `docker compose up` from the project root — see
the root README for the full walkthrough. Quick reference:

- `backend.Dockerfile` — used by three services (`init`, `backend`,
  `mlflow-ui`) with different commands, not three separate images.
  Build context is the *project root*, not `backend/`, so it can also
  COPY `scripts/`.
- `frontend.Dockerfile` — multi-stage: Node to build the static bundle,
  nginx to serve it.
- `nginx.conf` — serves the built frontend and proxies `/api/*` to the
  backend container, mirroring what Vite's dev-server proxy does
  locally. Also handles SPA routing (`try_files ... /index.html`) so a
  direct load of a React Router path doesn't 404.

Compose services set their own environment variables (see
`docker-compose.yml`) — `.env` at the project root is for running the
backend directly with `uvicorn`, not for Compose.

## Verification note

There's no Docker daemon in the environment this was built in, so
**none of this has actually built or run**. What was checked: the
compose file parses as valid YAML, and every path referenced
(`/app/backend/models`, `/app/demo_repo`, `/app/mlflow_data/mlflow.db`)
was cross-checked by hand against what `app/config.py`'s
`Path(__file__).resolve().parent.parent.parent`-based path computation
actually resolves to given this Dockerfile's COPY layout — but that's
reasoning, not execution. This is the least-verified phase of the whole
project. Please run `docker compose up --build` and report back what
breaks.
