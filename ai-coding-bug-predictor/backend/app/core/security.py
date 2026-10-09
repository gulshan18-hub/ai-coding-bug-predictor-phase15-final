"""Security guards for arbitrary user-supplied ZIPs and repository URLs
(spec section 22).

Scope, deliberately narrow: this module only guards the *ingestion* step
— the one place attacker-controlled bytes and attacker-controlled URLs
get touched directly. Nothing here executes anything from an analyzed
repository; static analysis (Phase 3) only ever parses text with `ast`,
and git analysis (Phase 4) only ever reads commit metadata and file
content via GitPython, never runs a checked-out repo's code.

`safe_clone_repository` imports GitPython locally rather than at module
level. That's not the usual style — it's because this file was written
without GitPython installed (no network to fetch it), and a top-level
import would have blocked testing the zip-slip and SSRF logic below
entirely. In a real deployment this makes no difference either way.
"""
import ipaddress
import socket
import zipfile
from pathlib import Path
from urllib.parse import urlparse

ALLOWED_URL_SCHEMES = {"https"}
ALLOWED_GIT_HOSTS = {"github.com", "gitlab.com", "bitbucket.org"}


class InvalidRepositoryURLError(Exception):
    """Raised when a GitHub/GitLab/etc URL fails validation."""


class UnsafeZipError(Exception):
    """Raised when a zip entry would extract outside the target directory."""


def validate_github_url(url: str) -> None:
    """Raises InvalidRepositoryURLError unless `url` is safe to clone.

    Three checks, in order: HTTPS only (no `file://`, no `git://`, no
    unauthenticated `http://`); host on an explicit allowlist (not "any
    host the user types"); and — the actual SSRF guard — every IP that
    hostname resolves to must be a public address. The allowlist alone
    isn't enough: DNS rebinding means "github.com" could theoretically be
    made to resolve to an internal address at request time, so the
    resolved IPs get checked too, not just the hostname string.
    """
    parsed = urlparse(url)
    if parsed.scheme not in ALLOWED_URL_SCHEMES:
        raise InvalidRepositoryURLError(f"Only {sorted(ALLOWED_URL_SCHEMES)} URLs are accepted.")
    if not parsed.hostname or parsed.hostname.lower() not in ALLOWED_GIT_HOSTS:
        raise InvalidRepositoryURLError(f"Host must be one of {sorted(ALLOWED_GIT_HOSTS)}.")
    if parsed.username or parsed.password:
        raise InvalidRepositoryURLError("Credentials embedded in the URL are not accepted.")

    try:
        resolved = socket.getaddrinfo(parsed.hostname, None)
    except socket.gaierror as exc:
        raise InvalidRepositoryURLError(f"Could not resolve host {parsed.hostname!r}: {exc}") from exc

    for _family, _type, _proto, _canonname, sockaddr in resolved:
        ip = ipaddress.ip_address(sockaddr[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise InvalidRepositoryURLError(
                f"{parsed.hostname!r} resolves to {ip}, which is not a public address — refusing to clone."
            )


def safe_clone_repository(url: str, dest_dir: Path, timeout_seconds: int) -> None:
    """Full clone (not shallow — git-history features need it, see Phase
    1's note on why `--depth` would silently gut them), bounded by a
    timeout, via GitPython's API rather than a shell string, so a crafted
    URL has no command-injection surface.
    """
    from git import Repo  # local import — see module docstring

    Repo.clone_from(url, dest_dir, kill_after_timeout=timeout_seconds)


def safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    """Extracts `zip_path` into `dest_dir`, rejecting the archive entirely
    if any entry's resolved path would land outside `dest_dir` — a
    zip-slip guard. Validates every member *before* extracting any of
    them, so a malicious archive doesn't get partially extracted first.
    """
    dest_real = Path(dest_dir).resolve()
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            member_real = (dest_real / member.filename).resolve()
            if member_real != dest_real and dest_real not in member_real.parents:
                raise UnsafeZipError(f"Zip entry escapes the extraction directory: {member.filename!r}")
        zf.extractall(dest_real)
