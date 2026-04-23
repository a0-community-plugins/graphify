from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.watcher import get_registry


class WatchStop(ApiHandler):
    def _registry(self):
        return get_registry()

    async def process(self, input, request):
        workspace_id = (input or {}).get("workspace_id", "").strip()
        registry = self._registry()

        if not workspace_id:
            registry.stop_all()
            return {"ok": True, "stopped": "all"}

        stopped = registry.stop(workspace_id)
        return {"ok": True, "workspace_id": workspace_id, "was_running": stopped}
