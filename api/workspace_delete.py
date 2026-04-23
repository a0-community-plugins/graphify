from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.watcher import get_registry
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceDelete(ApiHandler):
    def _store(self):
        return default_store()

    def _registry(self):
        return get_registry()

    async def process(self, input, request):
        workspace_id = (input or {}).get("workspace_id", "").strip()
        if not workspace_id:
            return {"ok": False, "error": "workspace_id is required"}

        purge = bool((input or {}).get("purge_artifacts", True))

        self._registry().stop(workspace_id)

        try:
            removed = self._store().delete_workspace(workspace_id, purge_artifacts=purge)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

        return {
            "ok": True,
            "workspace_id": workspace_id,
            "name": removed.get("name", ""),
            "purged": purge,
        }
