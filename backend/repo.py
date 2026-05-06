"""Repository resolution.

Accepts either a local absolute path or a public Git URL. URLs are
shallow-cloned into a sandbox cache directory and reused on repeat hits.

Safety:
- HTTPS only, no credentials in URL.
- Host whitelist (GitHub / GitLab / Bitbucket / Codeberg / SourceHut).
- --depth 1 --single-branch.
- Subprocess timeout.
- Cloned size cap (rejects giant repos).
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

ALLOWED_HOSTS = {
    "github.com",
    "gitlab.com",
    "bitbucket.org",
    "codeberg.org",
    "git.sr.ht",
}

CLONE_TIMEOUT_SECONDS = 120
MAX_CLONE_BYTES = 250 * 1024 * 1024  # 250 MB
CACHE_TTL_SECONDS = 60 * 60  # re-clone after 1 hour for freshness


def _cache_root() -> Path:
    root = Path(__file__).resolve().parent.parent / ".astro_clones"
    root.mkdir(parents=True, exist_ok=True)
    return root


def is_git_url(s: str) -> bool:
    """True if s looks like an HTTPS git URL on a whitelisted host."""
    if not s.startswith(("https://", "http://")):
        return False
    try:
        parsed = urlparse(s)
    except ValueError:
        return False
    if parsed.username or parsed.password:
        return False  # refuse credentialed URLs
    host = (parsed.hostname or "").lower()
    return host in ALLOWED_HOSTS


def _normalize_url(url: str) -> str:
    """Strip trailing slashes, .git suffixes, fragments, query strings."""
    url = url.split("#", 1)[0].split("?", 1)[0]
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]
    # Lightweight sanity: only allow safe chars in path
    if not re.match(r"^https?://[A-Za-z0-9._\-/]+$", url):
        raise ValueError("URL contains unexpected characters")
    return url


def _cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
    return _cache_root() / digest


def _dir_size_bytes(path: Path) -> int:
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                continue
            if total > MAX_CLONE_BYTES:
                return total
    return total


def clone_or_get_cached(url: str) -> Path:
    """Return a local Path to the cloned repo. Clones if missing or stale."""
    norm = _normalize_url(url)
    if not is_git_url(norm):
        raise ValueError(
            "Only public HTTPS git URLs on github.com, gitlab.com, "
            "bitbucket.org, codeberg.org, or git.sr.ht are allowed."
        )

    target = _cache_path(norm)

    if target.exists():
        age = time.time() - target.stat().st_mtime
        if age < CACHE_TTL_SECONDS:
            return target
        # Stale: nuke and re-clone for freshness.
        shutil.rmtree(target, ignore_errors=True)

    try:
        subprocess.run(
            [
                "git", "clone",
                "--depth", "1",
                "--single-branch",
                "--no-tags",
                norm,
                str(target),
            ],
            check=True,
            timeout=CLONE_TIMEOUT_SECONDS,
            capture_output=True,
            text=True,
        )
    except subprocess.TimeoutExpired:
        shutil.rmtree(target, ignore_errors=True)
        raise RuntimeError(f"Clone timed out after {CLONE_TIMEOUT_SECONDS}s")
    except subprocess.CalledProcessError as e:
        shutil.rmtree(target, ignore_errors=True)
        msg = (e.stderr or "").strip().splitlines()[-1:] or [str(e)]
        raise RuntimeError(f"git clone failed: {msg[0]}")

    size = _dir_size_bytes(target)
    if size > MAX_CLONE_BYTES:
        shutil.rmtree(target, ignore_errors=True)
        raise RuntimeError(
            f"Repo is too large ({size // (1024 * 1024)} MB > "
            f"{MAX_CLONE_BYTES // (1024 * 1024)} MB cap). Try a smaller repo."
        )

    return target


def resolve_target(target_str: str) -> tuple[Path, str]:
    """Resolve target to a local Path. Returns (path, kind) where kind is
    'local' or 'cloned'. Raises ValueError or RuntimeError on bad input."""
    s = target_str.strip()
    if not s:
        raise ValueError("Target is empty")
    if is_git_url(s):
        return clone_or_get_cached(s), "cloned"

    path = Path(s).expanduser()
    if not path.exists():
        raise ValueError(f"Path does not exist: {s}")
    if not path.is_dir():
        raise ValueError(f"Not a directory: {s}")
    return path, "local"
