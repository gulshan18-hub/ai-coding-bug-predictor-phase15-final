"""Feature engineering: joins Phase 3's static metrics and Phase 4's git
metrics into one ML-ready row per file — the "Feature Engineering" box in
the Phase 1 architecture diagram.

Leakage note (spec section 8): the join itself doesn't introduce leakage —
that risk lives entirely in *what content and what `as_of` boundary* the
caller supplies. `build_feature_table` below always reads the file's
*current* on-disk content and defaults `as_of` to now, because it's meant
for inference on a freshly uploaded/cloned repo. Phase 6's historical
labeling needs metrics as of many past points in time instead, so it calls
`build_features_for_file` directly with metrics computed from a past
commit's content — it does not reuse this function's "now" assumption.
"""
import logging
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path

import pandas as pd
from git import InvalidGitRepositoryError, Repo

from app.services.git_analysis import GitMetrics, analyze_file_history
from app.services.repository_parser import DiscoveredFile, parse_repository
from app.services.static_analysis import CodeMetrics, analyze_file

logger = logging.getLogger(__name__)


@dataclass
class FileFeatures:
    """One row of the feature table — flat on purpose, so it drops into a
    pandas DataFrame (Phase 6/7) or a `predictions`/`code_metrics`/
    `git_metrics` DB write (Phase 11) without any reshaping."""

    # identity / file-level (spec 7D)
    path: str
    extension: str
    size_bytes: int

    # code complexity (spec 7A)
    loc: int
    sloc: int
    comment_loc: int
    blank_loc: int
    num_functions: int
    num_classes: int
    avg_function_length: float
    max_function_length: int
    max_nesting_depth: int
    num_imports: int
    num_dependencies: int
    num_exception_handlers: int
    todo_count: int
    cyclomatic_complexity: int
    max_function_complexity: int
    parse_error: str | None

    # git history + change (spec 7B + 7C)
    commit_count: int
    commits_30d: int
    commits_90d: int
    commits_180d: int
    unique_authors: int
    lines_added: int
    lines_deleted: int
    churn: int
    avg_change_size: float
    max_change_size: int
    bugfix_commit_count: int
    days_since_last_modified: int | None
    file_age_days: int | None


def build_features_for_file(
    discovered: DiscoveredFile, code_metrics: CodeMetrics, git_metrics: GitMetrics
) -> FileFeatures:
    """Pure merge — no filesystem or git access, so it's testable against
    hand-built CodeMetrics/GitMetrics without needing a real repo, and it's
    what Phase 6 calls directly for each historical snapshot."""
    return FileFeatures(
        path=discovered.relative_path,
        extension=discovered.extension,
        size_bytes=discovered.size_bytes,
        loc=code_metrics.loc,
        sloc=code_metrics.sloc,
        comment_loc=code_metrics.comment_loc,
        blank_loc=code_metrics.blank_loc,
        num_functions=code_metrics.num_functions,
        num_classes=code_metrics.num_classes,
        avg_function_length=code_metrics.avg_function_length,
        max_function_length=code_metrics.max_function_length,
        max_nesting_depth=code_metrics.max_nesting_depth,
        num_imports=code_metrics.num_imports,
        num_dependencies=code_metrics.num_dependencies,
        num_exception_handlers=code_metrics.num_exception_handlers,
        todo_count=code_metrics.todo_count,
        cyclomatic_complexity=code_metrics.cyclomatic_complexity,
        max_function_complexity=code_metrics.max_function_complexity,
        parse_error=code_metrics.parse_error,
        commit_count=git_metrics.commit_count,
        commits_30d=git_metrics.commits_30d,
        commits_90d=git_metrics.commits_90d,
        commits_180d=git_metrics.commits_180d,
        unique_authors=git_metrics.unique_authors,
        lines_added=git_metrics.lines_added,
        lines_deleted=git_metrics.lines_deleted,
        churn=git_metrics.churn,
        avg_change_size=git_metrics.avg_change_size,
        max_change_size=git_metrics.max_change_size,
        bugfix_commit_count=git_metrics.bugfix_commit_count,
        days_since_last_modified=git_metrics.days_since_last_modified,
        file_age_days=git_metrics.file_age_days,
    )


def build_feature_table(repo_dir: str, as_of: datetime | None = None) -> pd.DataFrame:
    """Walk `repo_dir`, analyze every discovered file, and return one row
    per file. This is the function Phase 9's analyze endpoint calls.

    If `repo_dir` has no `.git` (a ZIP upload without history, or someone
    just points this at a plain folder), git metrics come back zeroed
    rather than raising — this is the "cold start" case flagged back in
    Phase 1's challenges list, not a bug.
    """
    discovered_files = parse_repository(repo_dir)

    try:
        repo: Repo | None = Repo(repo_dir)
    except InvalidGitRepositoryError:
        repo = None
        logger.warning("No git history at %s — git-derived features will be zeroed.", repo_dir)

    rows: list[FileFeatures] = []
    for discovered in discovered_files:
        try:
            source = Path(discovered.absolute_path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            logger.warning("Skipping %s — could not read file: %s", discovered.relative_path, exc)
            continue

        code_metrics = analyze_file(discovered.relative_path, source)
        git_metrics = (
            analyze_file_history(repo, discovered.relative_path, as_of=as_of)
            if repo is not None
            else GitMetrics(path=discovered.relative_path)
        )
        rows.append(build_features_for_file(discovered, code_metrics, git_metrics))

    columns = [f.name for f in fields(FileFeatures)]
    if not rows:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame([asdict(r) for r in rows], columns=columns)
