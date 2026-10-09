"""Request/response schemas for POST /api/repository/*."""
from pydantic import BaseModel, HttpUrl

from app.services.analysis_store import AnalysisStatus


class AnalyzeGithubRequest(BaseModel):
    github_url: HttpUrl


class AnalysisCreatedResponse(BaseModel):
    analysis_id: str
    status: AnalysisStatus
