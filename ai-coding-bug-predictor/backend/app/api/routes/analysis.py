"""Analysis status, file listing, and heatmap endpoints (spec sections
13, 14, 16)."""
from fastapi import APIRouter, HTTPException, Query, status

from app.schemas.analysis import AnalysisFilesOut, AnalysisStatusOut, FileSummaryOut, HeatmapNodeOut
from app.services.analysis_store import AnalysisRecord, get_analysis_store
from app.services.heatmap_builder import HeatmapNode, build_heatmap

router = APIRouter(prefix="/analysis", tags=["analysis"])

SORTABLE_FIELDS = {"bug_probability", "path", "loc", "churn", "commit_count"}


def _get_record_or_404(analysis_id: str) -> AnalysisRecord:
    record = get_analysis_store().get(analysis_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No analysis with id {analysis_id!r}.")
    return record


@router.get("/{analysis_id}", response_model=AnalysisStatusOut)
def get_analysis_status(analysis_id: str) -> AnalysisStatusOut:
    record = _get_record_or_404(analysis_id)
    return AnalysisStatusOut(
        id=record.id,
        status=record.status,
        source_type=record.source_type,
        source_ref=record.source_ref,
        error_message=record.error_message,
        created_at=record.created_at,
        completed_at=record.completed_at,
        files_analyzed=len(record.files),
        overall_risk=record.overall_risk,
        risk_counts=record.risk_counts if record.files else None,
    )


@router.get("/{analysis_id}/files", response_model=AnalysisFilesOut)
def list_analysis_files(
    analysis_id: str,
    sort_by: str = Query("bug_probability", description=f"One of {sorted(SORTABLE_FIELDS)}"),
    descending: bool = True,
    risk_label: str | None = Query(None, pattern="^(LOW|MEDIUM|HIGH)$"),
) -> AnalysisFilesOut:
    if sort_by not in SORTABLE_FIELDS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"sort_by must be one of {sorted(SORTABLE_FIELDS)}.")

    record = _get_record_or_404(analysis_id)
    files = [f for f in record.files if risk_label is None or f.risk_label == risk_label]

    def sort_key(f):
        if sort_by == "path":
            return f.path
        if sort_by == "bug_probability":
            return f.bug_probability
        return f.features.get(sort_by, 0)

    files = sorted(files, key=sort_key, reverse=descending)
    summaries = [
        FileSummaryOut(
            id=f.id, path=f.path, extension=f.extension, size_bytes=f.size_bytes,
            risk_label=f.risk_label, bug_probability=f.bug_probability,
            cyclomatic_complexity=f.features.get("cyclomatic_complexity", 0),
            loc=f.features.get("loc", 0), churn=f.features.get("churn", 0),
            commit_count=f.features.get("commit_count", 0),
            unique_authors=f.features.get("unique_authors", 0),
        )
        for f in files
    ]
    return AnalysisFilesOut(total=len(summaries), files=summaries)


def _to_schema(node: HeatmapNode) -> HeatmapNodeOut:
    return HeatmapNodeOut(
        name=node.name, path=node.path, is_file=node.is_file,
        file_id=node.file_id, risk_label=node.risk_label,
        children=[_to_schema(c) for c in node.children],
    )


@router.get("/{analysis_id}/heatmap", response_model=HeatmapNodeOut)
def get_analysis_heatmap(analysis_id: str) -> HeatmapNodeOut:
    record = _get_record_or_404(analysis_id)
    tree = build_heatmap([(f.path, f.id, f.risk_label) for f in record.files])
    return _to_schema(tree)
