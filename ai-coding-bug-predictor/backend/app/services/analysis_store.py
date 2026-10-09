"""In-memory analysis state store.

Phase 11 swaps this for PostgreSQL-backed persistence behind the exact
same method signatures, so nothing in app/api/routes/ changes when that
happens — the routes call `analysis_store.create/get/update`, not SQL.
This is deliberately the *only* place that assumption is baked in.

Thread safety matters here even for a single-process dev server: FastAPI
runs BackgroundTasks in a threadpool, so a request thread can be reading
a record while a background thread is mid-update.
"""
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class AnalysisStatus(str, Enum):
    PENDING = "PENDING"
    INGESTING = "INGESTING"
    ANALYZING = "ANALYZING"
    PREDICTING = "PREDICTING"
    DONE = "DONE"
    FAILED = "FAILED"


@dataclass
class FileResult:
    id: str
    path: str
    extension: str
    size_bytes: int
    bug_probability: float
    risk_label: str
    top_factors: list
    features: dict
    snippet: str = ""


@dataclass
class AnalysisRecord:
    id: str
    source_type: str  # "upload" | "github" | "demo"
    source_ref: str
    status: AnalysisStatus = AnalysisStatus.PENDING
    error_message: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    files: list[FileResult] = field(default_factory=list)

    @property
    def overall_risk(self) -> str | None:
        if not self.files:
            return None
        labels = {f.risk_label for f in self.files}
        for level in ("HIGH", "MEDIUM", "LOW"):
            if level in labels:
                return level
        return None

    @property
    def risk_counts(self) -> dict[str, int]:
        counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for f in self.files:
            counts[f.risk_label] += 1
        return counts


class AnalysisStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._records: dict[str, AnalysisRecord] = {}

    def create(self, source_type: str, source_ref: str) -> AnalysisRecord:
        record = AnalysisRecord(id=str(uuid.uuid4()), source_type=source_type, source_ref=source_ref)
        with self._lock:
            self._records[record.id] = record
        return record

    def get(self, analysis_id: str) -> AnalysisRecord | None:
        with self._lock:
            return self._records.get(analysis_id)

    def update(self, analysis_id: str, **fields) -> None:
        with self._lock:
            record = self._records.get(analysis_id)
            if record is None:
                return
            for key, value in fields.items():
                setattr(record, key, value)

    def get_file(self, file_id: str) -> tuple[AnalysisRecord, FileResult] | None:
        """O(n) across all records — fine at in-memory/demo scale; Phase
        11's DB-backed version does an indexed lookup instead."""
        with self._lock:
            for record in self._records.values():
                for file_result in record.files:
                    if file_result.id == file_id:
                        return record, file_result
        return None


# Module-level singleton: fine for a single dev-server process. Phase 13's
# Docker Compose runs one backend worker for exactly this reason — a
# second worker would have its own, out-of-sync copy of this store, which
# is precisely the problem Phase 11's real database solves.
analysis_store = AnalysisStore()

_active_store: "AnalysisStore | object | None" = None


def get_analysis_store():
    """Returns a PostgreSQL-backed store if DATABASE_URL is configured,
    else the in-memory singleton above. This is the one place that
    decision lives — routes and the orchestrator call this rather than
    importing `analysis_store` directly, so nothing else needs to know
    or care which backend is active.
    """
    global _active_store
    if _active_store is None:
        from app.config import get_settings

        settings = get_settings()
        if settings.database_url:
            from app.database.session import create_session_factory
            from app.services.sql_analysis_store import SqlAnalysisStore

            _active_store = SqlAnalysisStore(create_session_factory())
        else:
            _active_store = analysis_store
    return _active_store


def reset_analysis_store_cache() -> None:
    """Test-only: forces the next get_analysis_store() call to re-decide
    which backend to use, instead of returning a cached instance."""
    global _active_store
    _active_store = None
