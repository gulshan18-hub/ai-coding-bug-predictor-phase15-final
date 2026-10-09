"""Application configuration, loaded from environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Central configuration for the AI Coding Bug Predictor backend.

    Values come from environment variables, or a .env file in local
    development. Nothing here should ever hold a real secret directly —
    see .env.example for what this expects.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App metadata ---
    app_name: str = "AI Coding Bug Predictor"
    environment: str = "development"  # development | staging | production
    debug: bool = True

    # --- API ---
    api_prefix: str = "/api"
    cors_origins: list[str] = ["http://localhost:5173"]

    # --- Database (wired up in Phase 11) ---
    database_url: str | None = None

    # --- Repository analysis limits (used starting Phase 3) ---
    max_upload_size_mb: int = 200
    max_file_size_mb: int = 5
    max_repo_files: int = 5000
    clone_timeout_seconds: int = 120

    # --- Risk classification thresholds (used starting Phase 8) ---
    risk_threshold_low: float = 0.33
    risk_threshold_medium: float = 0.66

    # --- Paths (used starting Phase 9) ---
    demo_repo_path: Path = _PROJECT_ROOT / "demo_repo"
    model_dir: Path = _PROJECT_ROOT / "backend" / "models"

    # --- MLflow (used starting Phase 12) ---
    # SQLite-backed, not plain file-based: the model registry specifically
    # requires a database backend store — file:// tracking URIs support
    # metrics/params logging but not registration, a real MLflow gotcha.
    # Nested in its own directory (not loose at the project root) so it has
    # a clean, single-purpose target for a Docker volume mount in Phase 13.
    mlflow_tracking_uri: str = f"sqlite:///{_PROJECT_ROOT / 'mlflow_data' / 'mlflow.db'}"
    mlflow_experiment_name: str = "bug-risk-prediction"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env vars are parsed once."""
    return Settings()
