from pathlib import Path


def validate_source_path(path: str | Path) -> Path:
    resolved = Path(path).expanduser().resolve()
    if not resolved.exists():
        raise ValueError(f"Source path does not exist: {resolved}")
    if not resolved.is_dir():
        raise ValueError(f"Source path is not a directory: {resolved}")
    return resolved
