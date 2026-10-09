"""Coordinates one analysis end to end — the "Analysis Orchestrator" from
the Phase 1 architecture: ingest -> feature engineering -> predict +
explain -> store results -> clean up.

Runs inside a FastAPI BackgroundTask, which means two things this module
takes seriously: (1) a background task's exceptions are silently
swallowed by the framework rather than surfaced anywhere, so every
exception here is caught and written onto the record instead of left to
vanish; (2) the temp workspace is always cleaned up via `finally`, success
or failure, per spec section 22.
"""
import logging
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.security import safe_clone_repository, safe_extract_zip
from app.services.analysis_store import AnalysisStatus, FileResult, get_analysis_store
from app.services.feature_engineering import build_feature_table
from app.services.prediction_service import get_prediction_service

logger = logging.getLogger(__name__)

MAX_SNIPPET_LINES = 500


def run_analysis(analysis_id: str, source_type: str, source_ref: str, clone_timeout_seconds: int) -> None:
    workspace = Path(tempfile.mkdtemp(prefix="bugpredictor_"))
    try:
        get_analysis_store().update(analysis_id, status=AnalysisStatus.INGESTING)

        if source_type == "upload":
            safe_extract_zip(Path(source_ref), workspace)
        elif source_type == "github":
            safe_clone_repository(source_ref, workspace, timeout_seconds=clone_timeout_seconds)
        elif source_type == "demo":
            shutil.copytree(source_ref, workspace, dirs_exist_ok=True)
        else:
            raise ValueError(f"Unknown source_type: {source_type!r}")

        get_analysis_store().update(analysis_id, status=AnalysisStatus.ANALYZING)
        feature_table = build_feature_table(str(workspace))

        get_analysis_store().update(analysis_id, status=AnalysisStatus.PREDICTING)
        prediction_service = get_prediction_service()

        results: list[FileResult] = []
        for _, row in feature_table.iterrows():
            features = row.to_dict()
            prediction = prediction_service.predict_file(features)

            snippet = ""
            try:
                lines = (workspace / features["path"]).read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines()
                snippet = "\n".join(lines[:MAX_SNIPPET_LINES])
            except OSError:
                logger.warning("Could not read %s for snippet capture", features["path"])

            results.append(FileResult(
                id=str(uuid4()),
                path=features["path"],
                extension=features["extension"],
                size_bytes=int(features["size_bytes"]),
                bug_probability=prediction["bug_probability"],
                risk_label=prediction["risk_label"],
                top_factors=prediction["top_factors"],
                features=features,
                snippet=snippet,
            ))

        get_analysis_store().update(
            analysis_id, status=AnalysisStatus.DONE, files=results,
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:  # noqa: BLE001 — deliberate: see module docstring
        logger.exception("Analysis %s failed", analysis_id)
        get_analysis_store().update(analysis_id, status=AnalysisStatus.FAILED, error_message=str(exc))
    finally:
        shutil.rmtree(workspace, ignore_errors=True)
