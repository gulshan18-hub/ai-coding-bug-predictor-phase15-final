"""Tests for app.core.security — the ZIP-slip and URL-validation logic
runs on pure stdlib and needs no network beyond DNS (validate_github_url
resolves the real hostname); safe_clone_repository isn't covered here
since it needs GitPython, consistent with git_analysis.py's tests."""
import zipfile

import pytest

from app.core.security import (
    InvalidRepositoryURLError,
    UnsafeZipError,
    safe_extract_zip,
    validate_github_url,
)


def test_valid_github_url_passes():
    validate_github_url("https://github.com/psf/requests")


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://github.com/psf/requests",  # not https
        "https://evil.example.com/psf/requests",  # not on the host allowlist
        "https://user:pass@github.com/psf/requests",  # embedded credentials
        "ftp://github.com/psf/requests",  # wrong scheme entirely
    ],
)
def test_invalid_urls_are_rejected(bad_url):
    with pytest.raises(InvalidRepositoryURLError):
        validate_github_url(bad_url)


def test_well_formed_zip_extracts_normally(tmp_path):
    zip_path = tmp_path / "good.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("src/app.py", "x = 1\n")
        zf.writestr("README.md", "hello\n")

    dest = tmp_path / "extracted"
    dest.mkdir()
    safe_extract_zip(zip_path, dest)

    assert (dest / "src" / "app.py").read_text() == "x = 1\n"


def test_zip_slip_entry_is_rejected_and_nothing_is_written(tmp_path):
    zip_path = tmp_path / "evil.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("../../etc/evil_payload", "malicious\n")

    dest = tmp_path / "extracted"
    dest.mkdir()

    with pytest.raises(UnsafeZipError):
        safe_extract_zip(zip_path, dest)

    assert not (tmp_path / "etc" / "evil_payload").exists()
