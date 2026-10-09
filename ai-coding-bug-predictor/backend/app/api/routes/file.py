"""GET /api/file/{file_id} — spec section 12's code-level inspection.
Language throughout is "predicted bug risk", never "this file has a bug"
(spec section 12's explicit rule, applied at the response layer too)."""
from fastapi import APIRouter, HTTPException, status

from app.schemas.analysis import ContributingFactorOut, FileDetailOut
from app.services.analysis_store import get_analysis_store

router = APIRouter(prefix="/file", tags=["file"])


@router.get("/{file_id}", response_model=FileDetailOut)
def get_file_detail(file_id: str) -> FileDetailOut:
    found = get_analysis_store().get_file(file_id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"No file with id {file_id!r}.")
    _record, file_result = found

    return FileDetailOut(
        id=file_result.id,
        path=file_result.path,
        risk_label=file_result.risk_label,
        bug_probability=file_result.bug_probability,
        features=file_result.features,
        snippet=file_result.snippet,
        top_factors=[ContributingFactorOut(**f) for f in file_result.top_factors],
    )
