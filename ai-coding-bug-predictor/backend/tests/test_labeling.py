"""Tests for app.ml.labeling.

Same pattern as test_git_analysis.py: build a tiny real git repo per test
rather than mocking git away.
"""
from datetime import datetime, timedelta, timezone

import pytest
from git import Actor, Repo

from app.ml.labeling import build_training_examples


@pytest.fixture
def repo(tmp_path):
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    return Repo.init(repo_path)


def _commit(repo, file_name, content, message, author="Alice", email="alice@example.com", days_ago=0):
    file_path = f"{repo.working_tree_dir}/{file_name}"
    with open(file_path, "a") as f:
        f.write(content)
    repo.index.add([file_name])
    when = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S%z")
    actor = Actor(author, email)
    return repo.index.commit(message, author=actor, committer=actor, author_date=when, commit_date=when)


def test_excludes_each_files_most_recent_commit(repo):
    """Only 2 commits on this file -> exactly 1 training example, since
    the newest commit has no forward-looking window left."""
    _commit(repo, "app.py", "v1\n", "initial commit", days_ago=100)
    _commit(repo, "app.py", "v2\n", "add feature", days_ago=50)

    table = build_training_examples(str(repo.working_tree_dir))
    oldest_commit_sha = list(repo.iter_commits(paths="app.py"))[-1].hexsha  # iter_commits is newest-first

    assert len(table) == 1
    assert table.iloc[0]["snapshot_commit"] == oldest_commit_sha


def test_labels_positive_when_bugfix_falls_within_horizon(repo):
    _commit(repo, "app.py", "v1\n", "initial commit", days_ago=100)
    _commit(repo, "app.py", "v2\n", "fix: handle edge case", days_ago=50)  # inside a 90d horizon of commit 1
    _commit(repo, "app.py", "v3\n", "add more", days_ago=10)

    table = build_training_examples(str(repo.working_tree_dir), horizon_days=90)
    oldest_commit_sha = list(repo.iter_commits(paths="app.py"))[-1].hexsha
    snapshot_row = table[table["snapshot_commit"] == oldest_commit_sha].iloc[0]

    assert snapshot_row["label"] == 1  # the day-50 fix falls inside day-100's 90-day window


def test_file_with_single_commit_contributes_no_examples(repo):
    _commit(repo, "lonely.py", "x\n", "only commit", days_ago=5)

    table = build_training_examples(str(repo.working_tree_dir))

    assert "lonely.py" not in table["path"].tolist()


def test_feature_columns_match_feature_engineering_schema(repo):
    """The training table's feature columns should be exactly what Phase 5
    produces, plus the three labeling columns — not a re-derived list that
    could silently drift out of sync."""
    from dataclasses import fields
    from app.services.feature_engineering import FileFeatures

    _commit(repo, "a.py", "x\n", "c1", days_ago=20)
    _commit(repo, "a.py", "y\n", "c2", days_ago=5)

    table = build_training_examples(str(repo.working_tree_dir))
    expected = {f.name for f in fields(FileFeatures)} | {"label", "snapshot_commit", "snapshot_date"}

    assert set(table.columns) == expected
