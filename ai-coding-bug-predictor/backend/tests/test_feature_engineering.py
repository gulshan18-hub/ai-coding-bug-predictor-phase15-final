"""Tests for app.services.feature_engineering.

build_features_for_file is pure (no filesystem/git), so it's tested
directly against hand-built CodeMetrics/GitMetrics. build_feature_table
needs a real directory (and optionally a real repo), exercised with
tmp_path the same way the Phase 3/4 test suites do.
"""
from app.services.feature_engineering import build_feature_table, build_features_for_file
from app.services.git_analysis import GitMetrics
from app.services.repository_parser import DiscoveredFile
from app.services.static_analysis import CodeMetrics


def test_build_features_for_file_merges_both_sources():
    discovered = DiscoveredFile(
        relative_path="app.py", absolute_path="/repo/app.py", extension=".py", size_bytes=512,
    )
    code_metrics = CodeMetrics(
        path="app.py", loc=40, sloc=30, num_functions=3, cyclomatic_complexity=9,
    )
    git_metrics = GitMetrics(
        path="app.py", commit_count=12, unique_authors=3, churn=210, bugfix_commit_count=4,
    )

    features = build_features_for_file(discovered, code_metrics, git_metrics)

    # file-level
    assert features.path == "app.py"
    assert features.size_bytes == 512
    # from static analysis
    assert features.loc == 40
    assert features.num_functions == 3
    assert features.cyclomatic_complexity == 9
    # from git analysis
    assert features.commit_count == 12
    assert features.unique_authors == 3
    assert features.churn == 210
    assert features.bugfix_commit_count == 4


def test_build_feature_table_on_plain_directory_zeroes_git_fields(tmp_path):
    """No .git here — the "ZIP upload with no history" cold-start case."""
    (tmp_path / "app.py").write_text("def f():\n    return 1\n")

    table = build_feature_table(str(tmp_path))

    assert len(table) == 1
    row = table.iloc[0]
    assert row["path"] == "app.py"
    assert row["num_functions"] == 1
    assert row["commit_count"] == 0
    assert row["unique_authors"] == 0


def test_build_feature_table_on_empty_directory_returns_empty_frame(tmp_path):
    table = build_feature_table(str(tmp_path))
    assert len(table) == 0
    assert "cyclomatic_complexity" in table.columns
