"""SQLAlchemy ORM models (spec section 17).

One file rather than one-per-entity: these seven tables reference each
other constantly, and SQLAlchemy's relationship() resolution across
separate modules has import-order pitfalls that are genuinely hard to
catch without running the code — which isn't possible in the sandbox
this was written in (see this phase's verification notes: SQLAlchemy
itself isn't installed here). Keeping definition order explicit in one
file removes that whole class of risk, at the cost of a longer file.

Deliberately NOT storing aggregate columns like overall_risk or
high/medium/low counts on Analysis — spec section 17 doesn't ask for
them, and they're trivially derivable from the files relationship. A
computed property that can never drift out of sync beats a stored column
that can (AnalysisRecord.overall_risk, reconstructed by
sql_analysis_store.py, provides exactly this).

repositories 1—N analyses; analyses 1—N files; files 1—1 with each of
code_metrics/git_metrics/predictions; model_versions 1—N analyses (one
model version scores a whole run). A Repository is looked-up-or-created
by (source_type, source_ref) rather than created fresh per analysis, so
re-analyzing the same repo later (spec section 28's historical risk
tracking) has somewhere to attach to.
"""
import uuid
from dataclasses import fields as dataclass_fields
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.services.analysis_store import AnalysisStatus
from app.services.git_analysis import GitMetrics
from app.services.static_analysis import CodeMetrics

# Derived from the dataclasses themselves rather than hand-copied, so a
# field added to CodeMetrics/GitMetrics in Phase 3/4 can't silently fail
# to reach the database — it shows up here automatically.
CODE_METRIC_FIELDS = [f.name for f in dataclass_fields(CodeMetrics) if f.name not in ("path", "functions")]
GIT_METRIC_FIELDS = [f.name for f in dataclass_fields(GitMetrics) if f.name != "path"]


def _new_id() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    source_type: Mapped[str] = mapped_column(String(20))  # "upload" | "github" | "demo"
    source_ref: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    analyses: Mapped[list["Analysis"]] = relationship(
        back_populates="repository", cascade="all, delete-orphan"
    )


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    name: Mapped[str] = mapped_column(String(100))
    algorithm: Mapped[str] = mapped_column(String(50))
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    mlflow_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    artifact_path: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=False)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    analyses: Mapped[list["Analysis"]] = relationship(back_populates="model_version")


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    repository_id: Mapped[str] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"))
    model_version_id: Mapped[str | None] = mapped_column(
        ForeignKey("model_versions.id"), nullable=True
    )
    status: Mapped[AnalysisStatus] = mapped_column(
        SAEnum(AnalysisStatus), default=AnalysisStatus.PENDING
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    repository: Mapped["Repository"] = relationship(back_populates="analyses")
    model_version: Mapped["ModelVersion | None"] = relationship(back_populates="analyses")
    files: Mapped[list["File"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class File(Base):
    __tablename__ = "files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"))
    path: Mapped[str] = mapped_column(Text)
    extension: Mapped[str] = mapped_column(String(20))
    size_bytes: Mapped[int] = mapped_column(Integer)
    snippet: Mapped[str] = mapped_column(Text, default="")

    analysis: Mapped["Analysis"] = relationship(back_populates="files")
    code_metric: Mapped["CodeMetric | None"] = relationship(
        back_populates="file", uselist=False, cascade="all, delete-orphan"
    )
    git_metric: Mapped["GitMetric | None"] = relationship(
        back_populates="file", uselist=False, cascade="all, delete-orphan"
    )
    prediction: Mapped["Prediction | None"] = relationship(
        back_populates="file", uselist=False, cascade="all, delete-orphan"
    )


class CodeMetric(Base):
    __tablename__ = "code_metrics"

    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), primary_key=True)
    loc: Mapped[int] = mapped_column(Integer, default=0)
    sloc: Mapped[int] = mapped_column(Integer, default=0)
    comment_loc: Mapped[int] = mapped_column(Integer, default=0)
    blank_loc: Mapped[int] = mapped_column(Integer, default=0)
    num_functions: Mapped[int] = mapped_column(Integer, default=0)
    num_classes: Mapped[int] = mapped_column(Integer, default=0)
    avg_function_length: Mapped[float] = mapped_column(Float, default=0.0)
    max_function_length: Mapped[int] = mapped_column(Integer, default=0)
    max_nesting_depth: Mapped[int] = mapped_column(Integer, default=0)
    num_imports: Mapped[int] = mapped_column(Integer, default=0)
    num_dependencies: Mapped[int] = mapped_column(Integer, default=0)
    num_exception_handlers: Mapped[int] = mapped_column(Integer, default=0)
    todo_count: Mapped[int] = mapped_column(Integer, default=0)
    cyclomatic_complexity: Mapped[int] = mapped_column(Integer, default=0)
    max_function_complexity: Mapped[int] = mapped_column(Integer, default=0)
    parse_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    file: Mapped["File"] = relationship(back_populates="code_metric")


class GitMetric(Base):
    __tablename__ = "git_metrics"

    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), primary_key=True)
    commit_count: Mapped[int] = mapped_column(Integer, default=0)
    commits_30d: Mapped[int] = mapped_column(Integer, default=0)
    commits_90d: Mapped[int] = mapped_column(Integer, default=0)
    commits_180d: Mapped[int] = mapped_column(Integer, default=0)
    unique_authors: Mapped[int] = mapped_column(Integer, default=0)
    lines_added: Mapped[int] = mapped_column(Integer, default=0)
    lines_deleted: Mapped[int] = mapped_column(Integer, default=0)
    churn: Mapped[int] = mapped_column(Integer, default=0)
    avg_change_size: Mapped[float] = mapped_column(Float, default=0.0)
    max_change_size: Mapped[int] = mapped_column(Integer, default=0)
    bugfix_commit_count: Mapped[int] = mapped_column(Integer, default=0)
    days_since_last_modified: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    file: Mapped["File"] = relationship(back_populates="git_metric")


class Prediction(Base):
    __tablename__ = "predictions"

    file_id: Mapped[str] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), primary_key=True)
    bug_probability: Mapped[float] = mapped_column(Float)
    risk_label: Mapped[str] = mapped_column(String(10))
    top_factors: Mapped[list] = mapped_column(JSON, default=list)

    file: Mapped["File"] = relationship(back_populates="prediction")
