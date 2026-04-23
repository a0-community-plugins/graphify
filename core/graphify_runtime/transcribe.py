"""Audio and video transcription entry points."""

from __future__ import annotations

from pathlib import Path


class TranscriptionUnavailable(RuntimeError):
    """Raised when transcription is requested without the media capability."""


def transcribe_media(path: str | Path, capabilities: dict[str, bool]) -> str:
    """Transcribe audio/video content. Current runtime has no transcription
    backend installed, so it raises when a caller requests real transcription
    rather than silently returning an empty string.
    """

    if not capabilities.get("media"):
        raise TranscriptionUnavailable(
            f"media capability disabled; cannot transcribe {path}"
        )
    raise TranscriptionUnavailable(
        "no transcription backend bundled with the graphify plugin"
    )
