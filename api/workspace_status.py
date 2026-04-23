from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import decorate_workspace
from usr.plugins.graphify.helpers.watcher import get_registry
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceStatus(ApiHandler):
    def _store(self):
        return default_store()

    def _registry(self):
        return get_registry()

    def _decorate(self, workspace: dict | None) -> dict | None:
        if workspace is None:
            return None
        return decorate_workspace(
            workspace,
            watching=self._registry().is_running(workspace["id"]),
        )

    async def process(self, input, request):
        workspace_id = (input or {}).get("workspace_id", "").strip()
        store = self._store()

        if workspace_id:
            for workspace in store.list_workspaces():
                if workspace["id"] == workspace_id:
                    return {"ok": True, "workspace": self._decorate(workspace)}
            return {"ok": False, "error": f"unknown workspace id: {workspace_id!r}"}

        workspace = store.get_active_workspace()
        return {"ok": True, "workspace": self._decorate(workspace)}
