"""Workspace build phase identifiers."""

from __future__ import annotations

PHASE_IDLE = "idle"
PHASE_DETECTING = "detecting"
PHASE_EXTRACTING = "extracting"
PHASE_BUILDING = "building"
PHASE_CLUSTERING = "clustering"
PHASE_ANALYZING = "analyzing"
PHASE_EXPORTING = "exporting"
PHASE_READY = "ready"

PHASES: tuple[str, ...] = (
    PHASE_IDLE,
    PHASE_DETECTING,
    PHASE_EXTRACTING,
    PHASE_BUILDING,
    PHASE_CLUSTERING,
    PHASE_ANALYZING,
    PHASE_EXPORTING,
    PHASE_READY,
)

FAILURE_PHASES: tuple[str, ...] = (
    "detect_failed",
    "extract_failed",
    "transcribe_failed",
    "cluster_failed",
    "analyze_failed",
    "export_failed",
)


def phase_failure(phase: str) -> str:
    """Return the canonical failure label for a given active phase."""

    mapping = {
        PHASE_DETECTING: "detect_failed",
        PHASE_EXTRACTING: "extract_failed",
        PHASE_BUILDING: "extract_failed",
        PHASE_CLUSTERING: "cluster_failed",
        PHASE_ANALYZING: "analyze_failed",
        PHASE_EXPORTING: "export_failed",
    }
    return mapping.get(phase, "extract_failed")
