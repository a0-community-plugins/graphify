from __future__ import annotations

import logging

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import build_workspace_graph, detect_capabilities
from usr.plugins.graphify.helpers.watcher import get_registry, is_available
from usr.plugins.graphify.helpers.workspaces import default_store

logger = logging.getLogger(__name__)


def _rebuild_workspace(workspace_id: str) -> None:
    store = default_store()
    try:
        workspace = store.select_workspace(workspace_id)
    except ValueError:
        logger.warning("graphify watcher: workspace %s disappeared", workspace_id)
        return
    try:
        updated = build_workspace_graph(workspace, detect_capabilities())
        store.update_workspace(updated)
    except Exception:
        logger.exception("graphify watcher rebuild failed for %s", workspace_id)
        store.update_workspace(workspace)


class WatchStart(ApiHandler):
    def _registry(self):
        return get_registry()

    def _store(self):
        return default_store()

    async def process(self, input, request):
        if not is_available():
            return {"ok": False, "error": "watchdog is not installed in this runtime"}

        workspace_id = (input or {}).get("workspace_id", "").strip()
        store = self._store()
        try:
            workspace = store.select_workspace(workspace_id) if workspace_id else store.get_active_workspace()
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if workspace is None:
            return {"ok": False, "error": "no active workspace to watch"}

        ws_id = workspace["id"]
        started = self._registry().start(
            ws_id,
            workspace["source_path"],
            lambda: _rebuild_workspace(ws_id),
        )
        if not started:
            return {"ok": False, "error": "watcher could not start for this source path"}

        return {"ok": True, "workspace_id": ws_id, "watching": True}
