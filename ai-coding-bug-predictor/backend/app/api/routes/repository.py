"""Repository ingestion endpoints (spec sections 15, 16, 19): upload a
ZIP, point at a GitHub URL, or run the bundled demo. All three kick off
analysis as a background task and return 202 immediately — cloning and
analyzing a real repo can take minutes, and nothing here should block a
request thread for that long.
"""
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile, status

from app.config import get_settings
from app.core.security import InvalidRepositoryURLError, validate_github_url
from app.schemas.repository import AnalysisCreatedResponse, AnalyzeGithubRequest
from app.services.analysis_orchestrator import run_analysis
from app.services.analysis_store import get_analysis_store

router = APIRouter(prefix="/repository", tags=["repository"])


@router.post("/upload", response_model=AnalysisCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_repository(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only .zip uploads are accepted.")

    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    fd, tmp_path_str = tempfile.mkstemp(suffix=".zip")
    tmp_zip = Path(tmp_path_str)
    size = 0
    with open(fd, "wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                out.close()
                tmp_zip.unlink(missing_ok=True)
                raise HTTPException(
                    status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    f"Upload exceeds the {settings.max_upload_size_mb}MB limit.",
                )
            out.write(chunk)

    record = get_analysis_store().create(source_type="upload", source_ref=str(tmp_zip))
    background_tasks.add_task(
        run_analysis, record.id, "upload", str(tmp_zip), settings.clone_timeout_seconds
    )
    return AnalysisCreatedResponse(analysis_id=record.id, status=record.status)


@router.post("/analyze", response_model=AnalysisCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
async def analyze_github_repository(payload: AnalyzeGithubRequest, background_tasks: BackgroundTasks):
    settings = get_settings()
    try:
        validate_github_url(str(payload.github_url))
    except InvalidRepositoryURLError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc

    record = get_analysis_store().create(source_type="github", source_ref=str(payload.github_url))
    background_tasks.add_task(
        run_analysis, record.id, "github", str(payload.github_url), settings.clone_timeout_seconds
    )
    return AnalysisCreatedResponse(analysis_id=record.id, status=record.status)


@router.post("/demo", response_model=AnalysisCreatedResponse, status_code=status.HTTP_202_ACCEPTED)
async def analyze_demo_repository(background_tasks: BackgroundTasks):
    settings = get_settings()
    if not settings.demo_repo_path.exists():
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Demo repository hasn't been generated yet — run `python scripts/create_demo_data.py`.",
        )

    record = get_analysis_store().create(source_type="demo", source_ref=str(settings.demo_repo_path))
    background_tasks.add_task(
        run_analysis, record.id, "demo", str(settings.demo_repo_path), settings.clone_timeout_seconds
    )
    return AnalysisCreatedResponse(analysis_id=record.id, status=record.status)
