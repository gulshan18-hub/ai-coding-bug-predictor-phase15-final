"""Dataset generation and labeling (spec section 6).

Turns one repository's commit history into a labeled training table: for
each file, walk its own commit history and build one training example per
historical commit that touched it, using that commit as a snapshot point.

This is a heuristic, not ground truth. Label noise from imperfect
commit-message classification (`git_analysis.is_bugfix_commit`) is
expected and documented, not hidden — see spec section 6 and section 27.

Leakage boundary (spec section 8), stated plainly because it's the one
property everything else depends on: each example's *features* are
computed as of its snapshot commit — nothing after it, enforced by
`analyze_file_history`'s `as_of` parameter (Phase 4). Its *label* looks
forward from that same snapshot within `horizon_days`, deliberately
crossing to the other side of the boundary, because "will this file need
a fix soon" is inherently a forward-looking question. Swap that around —
label from the past, features from the future — and every downstream
metric becomes meaningless no matter how good the model looks.

Why this lives in app/ml/ rather than app/services/: everything in
services/ is called by both this offline pipeline and the live API
(Phase 9) — parsing a repo, reading a file's current complexity, git
metrics as of "now". This module is different: it's only ever needed for
training, walking history that a live inference request has no reason to
touch. (Originally planned as a separate top-level ml/ directory per
Phase 1 — moved under backend/app/ so it can import app.services directly
without fragile multi-root path setup. ml/README.md at the project root
explains this for anyone who read the Phase 1 proposal first.)
"""
import logging
from dataclasses import asdict, fields
from datetime import timedelta

import pandas as pd
from git import Repo

from app.services.feature_engineering import FileFeatures, build_features_for_file
from app.services.git_analysis import analyze_file_history, is_bugfix_commit
from app.services.repository_parser import parse_repository
from app.services.static_analysis import analyze_file

logger = logging.getLogger(__name__)

DEFAULT_LABEL_HORIZON_DAYS = 90

TRAINING_COLUMNS = [f.name for f in fields(FileFeatures)] + ["label", "snapshot_commit", "snapshot_date"]


def _file_content_at_commit(repo: Repo, commit, file_path: str) -> str | None:
    """A file's content as it existed at a specific commit, or None if it
    can't be read there (didn't exist yet, was binary, etc.)."""
    try:
        return repo.git.show(f"{commit.hexsha}:{file_path}")
    except Exception:
        return None


def _label_for_snapshot(repo: Repo, file_path: str, snapshot, horizon_days: int) -> int:
    """1 if a bug-fix commit touches `file_path` within
    (snapshot, snapshot + horizon_days], else 0."""
    horizon_end = snapshot + timedelta(days=horizon_days)
    for commit in repo.iter_commits(paths=file_path):
        commit_dt = commit.committed_datetime
        if snapshot < commit_dt <= horizon_end and is_bugfix_commit(commit.message):
            return 1
    return 0


def build_training_examples(
    repo_dir: str, horizon_days: int = DEFAULT_LABEL_HORIZON_DAYS
) -> pd.DataFrame:
    """Build a labeled training table from one repository's history.

    One row per (file, historical commit that touched it) — except each
    file's single most recent commit, which has no room left for a
    forward-looking label and is excluded rather than mislabeled 0. (A
    more rigorous version would also exclude any snapshot whose horizon
    window extends past "now", since those labels are right-censored —
    not implemented here, noted as a limitation rather than ignored.)

    O(commits^2) per file: fine at demo-repo scale, not meant for repos
    with thousands of commits per file without the sort-once-and-slide-a-
    window optimization a production version would need.
    """
    repo = Repo(repo_dir)
    discovered_files = parse_repository(repo_dir)

    rows: list[dict] = []
    files_with_no_forward_room = 0

    for discovered in discovered_files:
        commits = list(repo.iter_commits(paths=discovered.relative_path))
        commits.sort(key=lambda c: c.committed_datetime)  # oldest first

        if commits:
            files_with_no_forward_room += 1  # the excluded most-recent commit, below

        for commit in commits[:-1]:
            snapshot = commit.committed_datetime
            content = _file_content_at_commit(repo, commit, discovered.relative_path)
            if content is None:
                continue

            code_metrics = analyze_file(discovered.relative_path, content)
            git_metrics = analyze_file_history(repo, discovered.relative_path, as_of=snapshot)
            features = build_features_for_file(discovered, code_metrics, git_metrics)

            row = asdict(features)
            row["label"] = _label_for_snapshot(repo, discovered.relative_path, snapshot, horizon_days)
            row["snapshot_commit"] = commit.hexsha
            row["snapshot_date"] = snapshot
            rows.append(row)

    if files_with_no_forward_room:
        logger.info(
            "%d file(s) had their most recent commit excluded (no room left "
            "in the %d-day label horizon).", files_with_no_forward_room, horizon_days,
        )

    if not rows:
        return pd.DataFrame(columns=TRAINING_COLUMNS)
    return pd.DataFrame(rows, columns=TRAINING_COLUMNS)
