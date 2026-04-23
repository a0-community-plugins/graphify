import os
from pathlib import Path

from usr.plugins.graphify.helpers.paths import validate_source_path

CODE_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java"}
DOC_EXTENSIONS = {".md", ".txt", ".rst"}
SUPPORTED_EXTENSIONS = CODE_EXTENSIONS | DOC_EXTENSIONS
DEFAULT_IGNORED_NAMES = {
    ".git",
    ".hg",
    ".svn",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    "target",
    "coverage",
    ".coverage",
}


def _read_ignore_names(root: Path) -> set[str]:
    ignore_file = root / ".graphifyignore"
    if not ignore_file.exists():
        return set()
    return {
        line.strip()
        for line in ignore_file.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }


def collect_files(root: str | Path) -> list[Path]:
    root_path = validate_source_path(root)
    ignore_names = DEFAULT_IGNORED_NAMES | _read_ignore_names(root_path)
    files: list[Path] = []

    for current_root, dirnames, filenames in os.walk(root_path):
        dirnames[:] = sorted(
            name for name in dirnames
            if name not in ignore_names
        )
        current_path = Path(current_root)
        for filename in sorted(filenames):
            if filename in ignore_names:
                continue
            path = current_path / filename
            if path.suffix.lower() in SUPPORTED_EXTENSIONS:
                files.append(path)

    return files
