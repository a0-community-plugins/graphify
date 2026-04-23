from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceSelect(ApiHandler):
    def _select(self, workspace_id: str) -> dict:
        return default_store().select_workspace(workspace_id)

    async def process(self, input, request):
        workspace_id = (input or {}).get("workspace_id", "").strip()
        if not workspace_id:
            return {"ok": False, "error": "workspace_id is required"}
        try:
            workspace = self._select(workspace_id)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        return {"ok": True, "workspace": workspace}
