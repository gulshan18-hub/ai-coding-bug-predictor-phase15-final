"""Response schemas for GET /api/analysis/* and GET /api/file/*."""
from datetime import datetime

from pydantic import BaseModel

from app.services.analysis_store import AnalysisStatus


class ContributingFactorOut(BaseModel):
    feature: str
    label: str
    shap_value: float


class FileSummaryOut(BaseModel):
    """One row of the file table (spec section 13's columns: File, Risk,
    Probability, Complexity, LOC, Churn, Commits, Authors)."""

    id: str
    path: str
    extension: str
    size_bytes: int
    risk_label: str
    bug_probability: float
    cyclomatic_complexity: int
    loc: int
    churn: int
    commit_count: int
    unique_authors: int


class FileDetailOut(BaseModel):
    """Spec section 12: source metrics, git stats, prediction, and SHAP
    explanation for one file. Language is "predicted bug risk" throughout,
    never "this file contains a bug" — spec section 12's explicit rule."""

    id: str
    path: str
    risk_label: str
    bug_probability: float
    features: dict
    snippet: str
    top_factors: list[ContributingFactorOut]


class AnalysisStatusOut(BaseModel):
    id: str
    status: AnalysisStatus
    source_type: str
    source_ref: str
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    files_analyzed: int
    overall_risk: str | None = None
    risk_counts: dict[str, int] | None = None


class AnalysisFilesOut(BaseModel):
    total: int
    files: list[FileSummaryOut]


class HeatmapNodeOut(BaseModel):
    """A directory-tree node for spec section 14's risk heatmap. Leaf
    nodes carry a file_id + risk_label; directory nodes carry children
    and no risk_label of their own — the frontend rolls that up visually
    rather than the API inventing a directory-level score."""

    name: str
    path: str
    is_file: bool
    file_id: str | None = None
    risk_label: str | None = None
    children: list["HeatmapNodeOut"] = []


HeatmapNodeOut.model_rebuild()
