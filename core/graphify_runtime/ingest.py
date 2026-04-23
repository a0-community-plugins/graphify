"""Multimodal file ingestion entry points."""

from __future__ import annotations

from pathlib import Path


MEDIA_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".mp3", ".wav", ".mp4", ".mov"}


def collect_media_files(root: str | Path, capabilities: dict[str, bool]) -> list[Path]:
    """Return candidate multimodal files when enriched/media capabilities exist.

    Returns an empty list when no enriched or media capability is available so
    the graph build can fall back to the base (code + docs) pipeline without
    raising.
    """

    if not (capabilities.get("enriched") or capabilities.get("media")):
        return []

    root_path = Path(root).resolve()
    return sorted(
        path
        for path in root_path.rglob("*")
        if path.is_file() and path.suffix.lower() in MEDIA_EXTENSIONS
    )
