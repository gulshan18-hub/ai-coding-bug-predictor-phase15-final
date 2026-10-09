"""FastAPI application entrypoint."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.config import get_settings
from app.core.logging import configure_logging, get_logger

settings = get_settings()
configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("%s starting in %s mode", settings.app_name, settings.environment)

    if settings.database_url:
        try:
            from app.database.session import create_session_factory
            create_session_factory()
            logger.info("Database connected and schema ensured at startup.")
        except Exception as exc:  # noqa: BLE001 — startup must not crash if the DB is unreachable
            logger.warning(
                "Could not connect to DATABASE_URL at startup (%s) — falling back to the "
                "in-memory analysis store for this process.", exc,
            )
    else:
        logger.info("DATABASE_URL not set — using the in-memory analysis store (not persisted).")

    try:
        from app.services.prediction_service import get_prediction_service
        get_prediction_service()
        logger.info("Trained model loaded at startup from %s", settings.model_dir)
    except Exception as exc:  # noqa: BLE001 — startup must not crash if no model exists yet
        logger.warning(
            "No trained model loaded at startup (%s) — /api/model/* and analysis "
            "endpoints will return 503 until `python scripts/train.py` has been run.",
            exc,
        )
    yield
    logger.info("%s shutting down", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description="Predicts which files in a repository are most likely to need a bug fix, and explains why.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def structured_http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Spec section 16's "structured error responses" — every error the
    API returns, not just the ones a route author remembered to format,
    goes out as {error: {code, message}} rather than FastAPI's bare
    {"detail": "..."} default."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.status_code, "message": exc.detail}},
    )


@app.exception_handler(RequestValidationError)
async def structured_validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": {"code": 422, "message": "Request validation failed.", "details": exc.errors()}},
    )


app.include_router(api_router, prefix=settings.api_prefix)


@app.get("/")
def root() -> dict:
    return {"message": f"{settings.app_name} API — see {settings.api_prefix}/health"}
