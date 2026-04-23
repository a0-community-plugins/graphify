"""Shared dependency install + capability reporting for graphify."""

from __future__ import annotations

import importlib.util
import logging
import subprocess
import sys
from typing import Iterable

logger = logging.getLogger(__name__)


# Required packages — graphify cannot run its core features without these.
# Keys are (import_name, pip_name) pairs.
REQUIRED_PACKAGES: tuple[tuple[str, str], ...] = (
    ("networkx", "networkx>=3.0"),
    ("watchdog", "watchdog>=3.0"),
)

# Optional packages that unlock capability tiers.
OPTIONAL_PACKAGES: tuple[tuple[str, str, str], ...] = (
    # (import_name, pip_name, capability_tier_label)
    ("pypdf", "pypdf", "enriched (PDF ingest)"),
    ("PIL", "Pillow", "enriched (image ingest)"),
    ("whisper", "openai-whisper", "media (audio/video transcription)"),
)


def module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def pip_install(packages: Iterable[str], quiet: bool = True, timeout: int = 240) -> tuple[bool, str]:
    """Install ``packages`` via the current interpreter's pip.

    Returns ``(ok, output)``. ``output`` is combined stdout/stderr when pip
    fails, or a short success marker otherwise.
    """

    packages = list(packages)
    if not packages:
        return True, "no packages to install"

    cmd = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-warn-script-location",
    ]
    if quiet:
        cmd.append("-q")
    cmd.extend(packages)

    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"pip install timed out after {timeout}s"
    except FileNotFoundError as exc:
        return False, f"pip not found: {exc}"

    if proc.returncode != 0:
        return False, (proc.stdout or "").strip() or "pip install failed"
    return True, (proc.stdout or "").strip() or "ok"


def ensure_required(verbose: bool = False) -> tuple[bool, list[str]]:
    """Make sure required packages are importable. Returns ``(ok, missing_after)``.

    Attempts one pip-install pass for anything missing. Returns the list of
    packages that are still missing after the install attempt.
    """

    missing: list[tuple[str, str]] = [
        (imp, pip) for imp, pip in REQUIRED_PACKAGES if not module_available(imp)
    ]

    if not missing:
        if verbose:
            print("[Graphify] required dependencies already present")
        return True, []

    pip_names = [pip for _, pip in missing]
    if verbose:
        print(f"[Graphify] installing required packages: {', '.join(pip_names)}")

    ok, output = pip_install(pip_names, quiet=not verbose)
    if not ok and verbose:
        print(f"[Graphify] pip install failed:\n{output[:800]}")

    still_missing = [imp for imp, _ in missing if not module_available(imp)]
    return (not still_missing), still_missing


def report_optional(verbose: bool = True) -> dict[str, bool]:
    """Report which optional packages are present without installing them."""

    report: dict[str, bool] = {}
    for imp, pip_name, label in OPTIONAL_PACKAGES:
        available = module_available(imp)
        report[imp] = available
        if verbose:
            marker = "✓" if available else "·"
            status = "present" if available else f"absent (install: pip install {pip_name})"
            print(f"  {marker} {label}: {status}")
    return report
