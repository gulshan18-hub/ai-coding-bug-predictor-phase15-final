"""Tests for app.services.repository_parser.

Uses pytest's tmp_path fixture to build small throwaway directory trees —
no need for a real repository until the demo dataset lands in Phase 6.
"""
import os

import pytest

from app.services.repository_parser import RepositoryTooLargeError, parse_repository


def _write(root, relative_path, content=""):
    full_path = root / relative_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(content)
    return full_path


def test_discovers_python_files_and_ignores_junk_dirs(tmp_path):
    _write(tmp_path, "src/app.py", "x = 1\n")
    _write(tmp_path, "src/README.md", "not python\n")
    _write(tmp_path, "__pycache__/app.cpython-312.pyc", "binary-ish\n")
    _write(tmp_path, ".git/HEAD", "ref: refs/heads/main\n")

    discovered = parse_repository(str(tmp_path))
    relative_paths = {f.relative_path for f in discovered}

    assert relative_paths == {os.path.join("src", "app.py")}


def test_empty_directory_returns_empty_list(tmp_path):
    assert parse_repository(str(tmp_path)) == []


def test_file_over_size_limit_is_skipped(tmp_path, monkeypatch):
    from app.config import get_settings
    get_settings.cache_clear()
    monkeypatch.setenv("MAX_FILE_SIZE_MB", "0")  # any non-empty file now exceeds the limit
    _write(tmp_path, "big.py", "x = 1\n")

    discovered = parse_repository(str(tmp_path))

    assert discovered == []
    get_settings.cache_clear()


def test_repository_over_file_count_limit_raises(tmp_path, monkeypatch):
    from app.config import get_settings
    get_settings.cache_clear()
    monkeypatch.setenv("MAX_REPO_FILES", "2")
    for i in range(5):
        _write(tmp_path, f"module_{i}.py", "x = 1\n")

    with pytest.raises(RepositoryTooLargeError):
        parse_repository(str(tmp_path))
    get_settings.cache_clear()


def test_symlinked_file_escaping_root_is_excluded(tmp_path, tmp_path_factory):
    outside_dir = tmp_path_factory.mktemp("outside")
    outside_file = outside_dir / "secret.py"
    outside_file.write_text("SECRET = 1\n")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    link = repo_root / "linked.py"
    try:
        link.symlink_to(outside_file)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not supported in this environment")

    discovered = parse_repository(str(repo_root))
    assert discovered == []
