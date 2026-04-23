from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import require_workspace_artifact
from usr.plugins.graphify.helpers.workspaces import default_store


class Report(ApiHandler):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    async def process(self, input, request):
        workspace = self._active_workspace()
        if workspace is None:
            return {"ok": False, "reason": "no_workspace", "error": "no active workspace"}

        report_path, health, error = require_workspace_artifact(
            workspace,
            "graph_report",
            "a graph report",
        )
        if error:
            return error

        return {
            "ok": True,
            "workspace_id": workspace["id"],
            "report": report_path.read_text(),
            "workspace_health": health,
        }
