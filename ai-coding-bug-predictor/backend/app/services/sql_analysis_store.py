"""SQLAlchemy-backed analysis store — the Phase 11 swap for Phase 9's
in-memory AnalysisStore, behind the exact same method signatures
(create/get/update/get_file). Internally splits data across the seven
tables from spec section 17; externally, callers still get
AnalysisRecord/FileResult dataclass instances back, reconstructed from
the DB rows, so nothing in app/api/routes/ has to change.

Known limitation, stated rather than silently shipped: `create`'s
get-or-create on Repository has a race window between the SELECT and the
INSERT — two simultaneous requests analyzing the same brand-new repo
could both decide to create it. Harmless in practice (worst case, two
Repository rows for the same source instead of one; no data corruption),
and fixable later with a database-level upsert (`INSERT ... ON CONFLICT`)
once this is running against a real Postgres instance to verify the
exact syntax against — not done here since guessing at conflict-handling
SQL I can't test felt worse than naming the limitation plainly.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.models.orm import (
    CODE_METRIC_FIELDS,
    GIT_METRIC_FIELDS,
    Analysis,
    CodeMetric,
    File as FileRow,
    GitMetric,
    Prediction,
    Repository,
)
from app.services.analysis_store import AnalysisRecord, FileResult


class SqlAnalysisStore:
    def __init__(self, session_factory: sessionmaker):
        self._session_factory = session_factory

    def create(self, source_type: str, source_ref: str) -> AnalysisRecord:
        with self._session_factory() as session:
            repository = session.scalar(
                select(Repository).where(
                    Repository.source_type == source_type, Repository.source_ref == source_ref
                )
            )
            if repository is None:
                repository = Repository(source_type=source_type, source_ref=source_ref)
                session.add(repository)
                session.flush()

            analysis = Analysis(repository_id=repository.id)
            session.add(analysis)
            session.commit()
            session.refresh(analysis)

            return AnalysisRecord(
                id=analysis.id,
                source_type=source_type,
                source_ref=source_ref,
                status=analysis.status,
                created_at=analysis.created_at,
            )

    def get(self, analysis_id: str) -> AnalysisRecord | None:
        with self._session_factory() as session:
            analysis = session.scalar(
                select(Analysis)
                .where(Analysis.id == analysis_id)
                .options(
                    selectinload(Analysis.repository),
                    selectinload(Analysis.files).selectinload(FileRow.code_metric),
                    selectinload(Analysis.files).selectinload(FileRow.git_metric),
                    selectinload(Analysis.files).selectinload(FileRow.prediction),
                )
            )
            return self._to_record(analysis) if analysis else None

    def update(self, analysis_id: str, **fields) -> None:
        with self._session_factory() as session:
            analysis = session.get(Analysis, analysis_id)
            if analysis is None:
                return

            for simple_field in ("status", "error_message", "completed_at"):
                if simple_field in fields:
                    setattr(analysis, simple_field, fields[simple_field])

            if "files" in fields:
                for file_result in fields["files"]:
                    self._insert_file(session, analysis.id, file_result)

            session.commit()

    def get_file(self, file_id: str) -> tuple[AnalysisRecord, FileResult] | None:
        with self._session_factory() as session:
            file_row = session.scalar(
                select(FileRow)
                .where(FileRow.id == file_id)
                .options(
                    selectinload(FileRow.code_metric),
                    selectinload(FileRow.git_metric),
                    selectinload(FileRow.prediction),
                    selectinload(FileRow.analysis).selectinload(Analysis.repository),
                )
            )
            if file_row is None:
                return None
            record = self._to_record(file_row.analysis, load_files=False)
            return record, self._file_row_to_result(file_row)

    def _insert_file(self, session: Session, analysis_id: str, file_result: FileResult) -> None:
        file_row = FileRow(
            id=file_result.id,
            analysis_id=analysis_id,
            path=file_result.path,
            extension=file_result.extension,
            size_bytes=file_result.size_bytes,
            snippet=file_result.snippet,
        )
        session.add(file_row)

        features = file_result.features
        session.add(CodeMetric(
            file_id=file_row.id,
            **{k: features[k] for k in CODE_METRIC_FIELDS if k in features},
        ))
        session.add(GitMetric(
            file_id=file_row.id,
            **{k: features[k] for k in GIT_METRIC_FIELDS if k in features},
        ))
        session.add(Prediction(
            file_id=file_row.id,
            bug_probability=file_result.bug_probability,
            risk_label=file_result.risk_label,
            top_factors=file_result.top_factors,
        ))

    def _file_row_to_result(self, file_row: FileRow) -> FileResult:
        features: dict = {"path": file_row.path, "extension": file_row.extension, "size_bytes": file_row.size_bytes}
        if file_row.code_metric:
            features.update({k: getattr(file_row.code_metric, k) for k in CODE_METRIC_FIELDS})
        if file_row.git_metric:
            features.update({k: getattr(file_row.git_metric, k) for k in GIT_METRIC_FIELDS})

        prediction = file_row.prediction
        return FileResult(
            id=file_row.id,
            path=file_row.path,
            extension=file_row.extension,
            size_bytes=file_row.size_bytes,
            bug_probability=prediction.bug_probability if prediction else 0.0,
            risk_label=prediction.risk_label if prediction else "LOW",
            top_factors=prediction.top_factors if prediction else [],
            features=features,
            snippet=file_row.snippet,
        )

    def _to_record(self, analysis: Analysis, load_files: bool = True) -> AnalysisRecord:
        files = [self._file_row_to_result(f) for f in analysis.files] if load_files else []
        return AnalysisRecord(
            id=analysis.id,
            source_type=analysis.repository.source_type,
            source_ref=analysis.repository.source_ref,
            status=analysis.status,
            error_message=analysis.error_message,
            created_at=analysis.created_at,
            completed_at=analysis.completed_at,
            files=files,
        )
