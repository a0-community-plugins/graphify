"""Plugin lifecycle hooks for graphify."""

from __future__ import annotations

import json
from pathlib import Path

from usr.plugins.graphify.helpers.dependencies import ensure_required
from usr.plugins.graphify.helpers.workspaces import (
    PLUGIN_OUTPUT_ROOT,
    PLUGIN_STORE_PATH,
)


def install() -> None:
    """Initialize plugin storage and ensure required Python dependencies.

    Creates the workspace registry and output root if either is missing.
    Attempts to pip-install required packages (networkx, watchdog); failures
    are non-fatal so the plugin can still load with a degraded fallback graph
    and no live watcher. Safe to re-run.
    """

    PLUGIN_STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLUGIN_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    if not PLUGIN_STORE_PATH.exists():
        PLUGIN_STORE_PATH.write_text(
            json.dumps({"active_workspace_id": "", "workspaces": []}, indent=2)
        )

    ok, still_missing = ensure_required(verbose=False)
    if ok:
        print("[Graphify] required dependencies ready")
    else:
        print(
            "[Graphify] warning: could not install "
            f"{', '.join(still_missing)}. "
            "Open the Plugins UI and click Execute on Graphify to retry, "
            "or pip install the packages manually."
        )

    print(
        "[Graphify] storage ready at "
        f"{Path(PLUGIN_STORE_PATH).parent}"
    )


def uninstall() -> None:
    """Leave user data in place; no destructive cleanup on uninstall."""

    print(
        "[Graphify] uninstall hook: workspace storage preserved at "
        f"{PLUGIN_STORE_PATH.parent}"
    )
