#!/bin/sh
# Idempotent setup-then-serve: generates the demo repo and trains a model
# if they don't already exist (in a mounted volume, or fresh in the
# image), then starts the API. This is what lets a single-container
# platform (Render, Fly.io, etc — anything without Compose's "init
# service that must finish first" concept) reach a working demo with
# nothing beyond "deploy this container." It's also wired as this image's
# default entrypoint for docker-compose's `backend` service, where it's a
# harmless, idempotent safety net on top of the explicit `init` service —
# if init somehow didn't run, backend's own startup self-heals instead of
# serving against a missing model.
set -e

if [ ! -f /app/backend/models/model.joblib ]; then
  echo "No trained model found — running one-time setup (demo repo + training)..."
  python /app/scripts/create_demo_data.py
  python /app/scripts/train.py
else
  echo "Trained model already present — skipping setup."
fi

# No command passed (Render, or any single-container platform) -> serve
# the API. A command WAS passed (docker-compose's `init` and `mlflow-ui`
# services both override `command:`) -> run that instead, same as a plain
# CMD would, since ENTRYPOINT doesn't get replaced by `command:` the way
# CMD does — it receives it as arguments instead.
if [ "$#" -eq 0 ]; then
  cd /app/backend
  exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
else
  exec "$@"
fi
