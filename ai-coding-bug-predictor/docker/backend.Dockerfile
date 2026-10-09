# Build context is the project root (not backend/), so this image can
# also hold scripts/ — the init service runs create_demo_data.py and
# train.py from the same image as the API server, just with a different
# command, rather than maintaining a second image for one-off setup.
FROM python:3.12-slim

# git: needed for real (GitPython-based) git history analysis, and for
# create_demo_data.py's own git-CLI-based repo generation.
# curl: used by the healthcheck in docker-compose.yml.
RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY scripts/ scripts/
COPY docker/entrypoint.sh entrypoint.sh
RUN chmod +x entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
