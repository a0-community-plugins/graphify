"""Security helpers for the graphify runtime."""

from __future__ import annotations

from pathlib import Path


def is_safe_path(path: str | Path, allowed_root: str | Path) -> bool:
    """Return True only when ``path`` resolves inside ``allowed_root``.

    Resolves symlinks on both sides so attackers cannot escape ``allowed_root``
    with ``..`` segments or a symlink planted inside it. The allowed root must
    exist; a missing root is treated as unsafe rather than silently accepting
    anything.
    """

    try:
        resolved_root = Path(allowed_root).expanduser().resolve(strict=True)
    except (FileNotFoundError, RuntimeError, OSError):
        return False

    try:
        resolved_path = Path(path).expanduser().resolve()
    except (RuntimeError, OSError):
        return False

    if resolved_path == resolved_root:
        return True

    try:
        resolved_path.relative_to(resolved_root)
    except ValueError:
        return False
    return True
