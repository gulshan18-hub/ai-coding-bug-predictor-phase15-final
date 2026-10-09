"""Tests for app.services.git_analysis.

Builds a tiny real git repository per test — no network, no fixtures to
keep in sync, and it exercises the actual git plumbing GitPython wraps
rather than mocking it away.
"""
from datetime import datetime, timedelta, timezone

import pytest
from git import Actor, Repo

from app.services.git_analysis import (
    analyze_file_history,
    analyze_repository_history,
    is_bugfix_commit,
)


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


def test_is_bugfix_commit_matches_common_patterns_and_word_boundaries():
    assert is_bugfix_commit("fix: null pointer in auth handler")
    assert is_bugfix_commit("Fixed a bug where users could not log in")
    assert is_bugfix_commit("hotfix for payment timeout")
    assert not is_bugfix_commit("add new dashboard widget")
    assert not is_bugfix_commit("refactor: extract validation helper")
    # word-boundary matching: substrings inside other words don't trip it
    assert not is_bugfix_commit("update prefix handling in URL parser")
    assert not is_bugfix_commit("add fixture data for tests")


def test_metrics_for_a_file_with_no_history_are_zeroed(repo):
    metrics = analyze_file_history(repo, "nonexistent.py")
    assert metrics.commit_count == 0
    assert metrics.unique_authors == 0
    assert metrics.days_since_last_modified is None


def test_counts_commits_authors_and_churn(repo):
    _commit(repo, "app.py", "line1\n", "initial commit", author="Alice", email="alice@example.com", days_ago=20)
    _commit(repo, "app.py", "line2\n", "add feature", author="Bob", email="bob@example.com", days_ago=10)
    _commit(repo, "app.py", "line3\n", "fix: handle empty input", author="Alice", email="alice@example.com", days_ago=1)

    metrics = analyze_file_history(repo, "app.py")

    assert metrics.commit_count == 3
    assert metrics.unique_authors == 2
    assert metrics.bugfix_commit_count == 1
    assert metrics.lines_added == 3
    assert metrics.lines_deleted == 0
    assert metrics.churn == 3


def test_as_of_snapshot_excludes_future_commits(repo):
    """The property Phase 1 promised: features only look backward from a
    snapshot time. This is what makes time-based labeling in Phase 6
    leakage-safe rather than leakage-prone."""
    _commit(repo, "app.py", "v1\n", "initial commit", days_ago=100)
    _commit(repo, "app.py", "v2\n", "fix: handle edge case", days_ago=50)
    snapshot = datetime.now(timezone.utc) - timedelta(days=40)
    _commit(repo, "app.py", "v3\n", "fix: another bug", days_ago=10)  # after the snapshot

    metrics = analyze_file_history(repo, "app.py", as_of=snapshot)

    assert metrics.commit_count == 2
    assert metrics.bugfix_commit_count == 1  # only the pre-snapshot fix counts


def test_analyze_repository_history_covers_multiple_files(repo):
    _commit(repo, "a.py", "x\n", "add a", days_ago=5)
    _commit(repo, "b.py", "y\n", "add b", days_ago=3)

    results = analyze_repository_history(repo, ["a.py", "b.py"])

    assert results["a.py"].commit_count == 1
    assert results["b.py"].commit_count == 1
