"""Git history analysis: per-file commit/churn metrics from spec section 7B.

Works against a local git repository already on disk (a clone or the demo
repo) — the actual cloning happens in the ingestion endpoint (Phase 9).
This module answers "given a repo and a file path, what does that file's
history look like as of a given moment."

That "as of a given moment" is the important part: every metric here is
computed only from commits at or before an `as_of` timestamp. Phase 6's
labeling depends on this — it's what keeps a training example from being
built out of commits that happened after the label it's predicting.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from git import Actor, Repo  # noqa: F401  (Actor re-exported for tests/callers)

_CONVENTIONAL_FIX_PREFIX = re.compile(r"^\s*fix(?:\(.+?\))?\s*:", re.IGNORECASE)
_BUGFIX_PATTERN = re.compile(
    r"\bfix(?:e[sd])?\b|\bbug\b|\bdefect\b|\bhotfix\b|\bpatch(?:e[sd])?\b|\berror\b|\bissue\b",
    re.IGNORECASE,
)


def is_bugfix_commit(message: str) -> bool:
    """Heuristic bug-fix-commit classifier (spec section 6).

    Word-boundary matched, so substrings like "prefix" or "fixture" do NOT
    trip it. Real false positives still exist, just different ones: "fix
    typo in README", "add bug report template", and "close stale issues"
    all match despite none of them indicating a functional code defect.
    This is inherent to commit-message heuristics — documented, not solved.
    """
    first_line = message.strip().splitlines()[0] if message.strip() else ""
    if _CONVENTIONAL_FIX_PREFIX.match(first_line):
        return True
    return bool(_BUGFIX_PATTERN.search(message))


@dataclass
class GitMetrics:
    """Per-file git history metrics — mirrors the `git_metrics` table from
    the Phase 1 schema."""

    path: str
    commit_count: int = 0
    commits_30d: int = 0
    commits_90d: int = 0
    commits_180d: int = 0
    unique_authors: int = 0
    lines_added: int = 0
    lines_deleted: int = 0
    churn: int = 0
    avg_change_size: float = 0.0
    max_change_size: int = 0
    bugfix_commit_count: int = 0
    days_since_last_modified: int | None = None
    file_age_days: int | None = None


def analyze_file_history(repo: Repo, file_path: str, as_of: datetime | None = None) -> GitMetrics:
    """Compute git history metrics for one file, as of `as_of` (default now).

    Only commits at or before `as_of` are counted. Note: this is a simple,
    non-rename-aware walk — a file's history before it was last renamed
    won't be attributed to its current path. That's a known limitation
    (same one flagged for function-level tracking in Phase 1), not
    something silently swept under the rug.
    """
    if as_of is None:
        as_of = datetime.now(timezone.utc)
    elif as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)

    authors: set[str] = set()
    change_sizes: list[int] = []
    lines_added = 0
    lines_deleted = 0
    bugfix_count = 0
    commits_30d = commits_90d = commits_180d = 0
    commit_count = 0
    newest_commit_dt: datetime | None = None
    oldest_commit_dt: datetime | None = None

    for commit in repo.iter_commits(paths=file_path):
        commit_dt = commit.committed_datetime
        if commit_dt > as_of:
            continue  # after the snapshot boundary — not visible yet

        commit_count += 1
        authors.add(commit.author.email or commit.author.name)

        file_stats = commit.stats.files.get(file_path)
        if file_stats:
            added = file_stats.get("insertions", 0)
            deleted = file_stats.get("deletions", 0)
            lines_added += added
            lines_deleted += deleted
            change_sizes.append(added + deleted)

        if is_bugfix_commit(commit.message):
            bugfix_count += 1

        age_days = (as_of - commit_dt).days
        if age_days <= 30:
            commits_30d += 1
        if age_days <= 90:
            commits_90d += 1
        if age_days <= 180:
            commits_180d += 1

        if newest_commit_dt is None or commit_dt > newest_commit_dt:
            newest_commit_dt = commit_dt
        if oldest_commit_dt is None or commit_dt < oldest_commit_dt:
            oldest_commit_dt = commit_dt

    return GitMetrics(
        path=file_path,
        commit_count=commit_count,
        commits_30d=commits_30d,
        commits_90d=commits_90d,
        commits_180d=commits_180d,
        unique_authors=len(authors),
        lines_added=lines_added,
        lines_deleted=lines_deleted,
        churn=lines_added + lines_deleted,
        avg_change_size=round(sum(change_sizes) / len(change_sizes), 1) if change_sizes else 0.0,
        max_change_size=max(change_sizes) if change_sizes else 0,
        bugfix_commit_count=bugfix_count,
        days_since_last_modified=(as_of - newest_commit_dt).days if newest_commit_dt else None,
        file_age_days=(as_of - oldest_commit_dt).days if oldest_commit_dt else None,
    )


def analyze_repository_history(
    repo: Repo, file_paths: list[str], as_of: datetime | None = None
) -> dict[str, GitMetrics]:
    """Convenience wrapper: git metrics for every path in `file_paths`,
    meant to be called with the output of `repository_parser.parse_repository`."""
    return {path: analyze_file_history(repo, path, as_of=as_of) for path in file_paths}
