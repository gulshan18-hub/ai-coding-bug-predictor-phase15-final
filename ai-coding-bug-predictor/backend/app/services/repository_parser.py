"""Repository parser: safely enumerates analyzable source files in a
directory that already exists on local disk.

Extracting an uploaded ZIP or cloning a GitHub URL into that directory is
the ingestion endpoint's job (Phase 9). This module only answers "given a
folder, which files should static/git analysis look at" — and enforces the
size and path-traversal guards from spec section 22 while doing it.
"""
import os
from dataclasses import dataclass

from app.config import get_settings

IGNORED_DIRS = {
    ".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build",
    ".pytest_cache", ".mypy_cache", "site-packages", ".idea", ".vscode", ".tox",
}
ALLOWED_EXTENSIONS = {".py"}  # extended to .js/.ts/.java/etc. in later phases


@dataclass
class DiscoveredFile:
    relative_path: str
    absolute_path: str
    extension: str
    size_bytes: int


class RepositoryTooLargeError(Exception):
    """Raised when a repository exceeds the configured file-count limit."""


def parse_repository(root_dir: str) -> list[DiscoveredFile]:
    """Walk `root_dir` and return every analyzable file inside it.

    Security notes (spec section 22):
    - `os.walk(..., followlinks=False)` never descends into a symlinked
      directory, so a symlink planted inside an uploaded archive can't be
      used to walk outside `root_dir`.
    - Every discovered path is still resolved with `os.path.realpath` and
      re-checked against `root_dir` before being returned — an explicit
      second guard, which is what catches a symlinked *file* rather than
      directory (`followlinks` alone doesn't cover that case).
    - Files above `max_file_size_mb` are skipped, not analyzed.
    - The walk is capped at `max_repo_files` and raises rather than
      silently truncating, so an oversized repo fails loudly instead of
      producing a quietly incomplete analysis.
    """
    settings = get_settings()
    root_real = os.path.realpath(root_dir)
    max_file_bytes = settings.max_file_size_mb * 1024 * 1024
    discovered: list[DiscoveredFile] = []

    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        dirnames[:] = [
            d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")
        ]

        for filename in filenames:
            extension = os.path.splitext(filename)[1].lower()
            if extension not in ALLOWED_EXTENSIONS:
                continue

            absolute_path = os.path.realpath(os.path.join(dirpath, filename))
            if not absolute_path.startswith(root_real + os.sep):
                continue  # resolved outside root_dir — symlink escape attempt

            try:
                size_bytes = os.path.getsize(absolute_path)
            except OSError:
                continue

            if size_bytes > max_file_bytes:
                continue

            if len(discovered) >= settings.max_repo_files:
                raise RepositoryTooLargeError(
                    f"Repository exceeds the {settings.max_repo_files}-file analysis limit."
                )

            discovered.append(DiscoveredFile(
                relative_path=os.path.relpath(absolute_path, root_real),
                absolute_path=absolute_path,
                extension=extension,
                size_bytes=size_bytes,
            ))

    return discovered
