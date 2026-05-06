"""ASTRO file-exploration tools.

Four functions MiMo can call to navigate a codebase. Each takes a `root`
Path that scopes every operation to that folder (and refuses to escape it).
All functions return JSON-serializable values so they can be sent back to
MiMo as tool results.

Design rules:
- Bounded result sizes (search caps at 50 matches, read caps at 200 lines
  for long files when no slice is given).
- Read output is line-numbered so MiMo can cite locations.
- .gitignore is respected via pathspec.
- Binary files are skipped during search.
"""

from __future__ import annotations

import re
from pathlib import Path

import pathspec

MAX_SEARCH_RESULTS = 50
DEFAULT_READ_LINES = 200
LONG_FILE_THRESHOLD = 2000

# File extensions that look like text. Anything else is treated as binary
# during search and skipped to avoid garbage matches.
TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".scss", ".sass",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".md", ".rst", ".txt", ".csv", ".tsv",
    ".go", ".rs", ".java", ".kt", ".swift", ".c", ".h", ".cpp", ".hpp",
    ".cs", ".rb", ".php", ".sh", ".bash", ".zsh", ".ps1", ".bat",
    ".sql", ".graphql", ".proto",
    ".env", ".gitignore", ".dockerignore",
    ".lock", ".xml",
}


def _load_gitignore(root: Path) -> pathspec.PathSpec:
    """Build a PathSpec from the root's .gitignore (plus sensible defaults)."""
    patterns = [
        ".git/",
        ".venv/",
        "venv/",
        "node_modules/",
        "__pycache__/",
        ".pytest_cache/",
        ".mypy_cache/",
        ".ruff_cache/",
        "*.pyc",
        ".DS_Store",
    ]
    gitignore = root / ".gitignore"
    if gitignore.exists():
        try:
            patterns.extend(gitignore.read_text(encoding="utf-8").splitlines())
        except (UnicodeDecodeError, OSError):
            pass
    return pathspec.PathSpec.from_lines("gitwildmatch", patterns)


def _safe_resolve(root: Path, rel_path: str) -> Path:
    """Resolve rel_path under root, refusing paths that escape the sandbox."""
    root = root.resolve()
    target = (root / rel_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as e:
        raise ValueError(f"Path '{rel_path}' is outside the codebase root") from e
    return target


def _is_text_file(path: Path) -> bool:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    # Files with no extension (Makefile, Dockerfile, etc.) — peek at content.
    if path.suffix == "":
        try:
            chunk = path.read_bytes()[:1024]
            return b"\x00" not in chunk
        except OSError:
            return False
    return False


def list_files(root: Path, rel_path: str = ".") -> list[str]:
    """List entries directly under root/rel_path. Folders end with '/'."""
    target = _safe_resolve(root, rel_path)
    if not target.exists():
        raise FileNotFoundError(f"No such path: {rel_path}")
    if not target.is_dir():
        raise NotADirectoryError(f"Not a directory: {rel_path}")

    spec = _load_gitignore(root.resolve())
    root_resolved = root.resolve()

    entries: list[str] = []
    for child in sorted(target.iterdir()):
        rel = child.relative_to(root_resolved).as_posix()
        match_path = rel + "/" if child.is_dir() else rel
        if spec.match_file(match_path):
            continue
        entries.append(match_path)
    return entries


def find_files(root: Path, glob_pattern: str) -> list[str]:
    """Recursive glob (e.g. '**/*.py'). Skips .gitignored files."""
    root_resolved = root.resolve()
    spec = _load_gitignore(root_resolved)

    matches: list[str] = []
    for path in root_resolved.glob(glob_pattern):
        if not path.is_file():
            continue
        rel = path.relative_to(root_resolved).as_posix()
        if spec.match_file(rel):
            continue
        matches.append(rel)
    return sorted(matches)


def search_code(root: Path, pattern: str, file_glob: str = "**/*") -> list[dict]:
    """Regex-search file contents. Returns up to 50 matches."""
    try:
        regex = re.compile(pattern)
    except re.error as e:
        raise ValueError(f"Invalid regex '{pattern}': {e}") from e

    root_resolved = root.resolve()
    spec = _load_gitignore(root_resolved)

    results: list[dict] = []
    for path in root_resolved.glob(file_glob):
        if len(results) >= MAX_SEARCH_RESULTS:
            break
        if not path.is_file() or not _is_text_file(path):
            continue
        rel = path.relative_to(root_resolved).as_posix()
        if spec.match_file(rel):
            continue
        try:
            with path.open("r", encoding="utf-8", errors="replace") as f:
                for lineno, line in enumerate(f, start=1):
                    if regex.search(line):
                        results.append({
                            "path": rel,
                            "line": lineno,
                            "text": line.rstrip("\n")[:300],
                        })
                        if len(results) >= MAX_SEARCH_RESULTS:
                            break
        except OSError:
            continue
    return results


def read_file(
    root: Path,
    rel_path: str,
    start_line: int = 1,
    end_line: int | None = None,
) -> str:
    """Read a file (or slice) with line numbers prefixed (1-indexed)."""
    target = _safe_resolve(root, rel_path)
    if not target.exists():
        raise FileNotFoundError(f"No such file: {rel_path}")
    if not target.is_file():
        raise IsADirectoryError(f"Not a file: {rel_path}")

    try:
        with target.open("r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
    except OSError as e:
        raise OSError(f"Could not read '{rel_path}': {e}") from e

    total = len(lines)
    truncated_note = ""

    if end_line is None and total > LONG_FILE_THRESHOLD:
        end_line = start_line + DEFAULT_READ_LINES - 1
        truncated_note = (
            f"\n\n[... file has {total} lines total; showing lines "
            f"{start_line}-{end_line}. Call read_file again with explicit "
            f"start/end for more.]"
        )

    if end_line is None:
        end_line = total
    start_line = max(1, start_line)
    end_line = min(total, end_line)

    width = len(str(end_line))
    chosen = lines[start_line - 1:end_line]
    numbered = "".join(
        f"{str(start_line + i).rjust(width)}: {line}"
        for i, line in enumerate(chosen)
    )
    return numbered + truncated_note


if __name__ == "__main__":
    # Quick smoke test against this very project. Run with:
    #   .venv\Scripts\python.exe -m backend.tools
    here = Path(__file__).resolve().parent.parent

    print("=" * 60)
    print(f"Testing tools against: {here}")
    print("=" * 60)

    print("\n--- list_files('.') ---")
    for entry in list_files(here)[:20]:
        print(f"  {entry}")

    print("\n--- list_files('backend') ---")
    for entry in list_files(here, "backend"):
        print(f"  {entry}")

    print("\n--- find_files('**/*.py') ---")
    for entry in find_files(here, "**/*.py")[:20]:
        print(f"  {entry}")

    print("\n--- search_code('FastAPI', '**/*.py') ---")
    for hit in search_code(here, "FastAPI", "**/*.py"):
        print(f"  {hit['path']}:{hit['line']}  {hit['text']}")

    print("\n--- read_file('backend/server.py', 1, 15) ---")
    print(read_file(here, "backend/server.py", 1, 15))
