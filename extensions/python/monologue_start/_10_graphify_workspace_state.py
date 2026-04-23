"""Load graphify workspace state into the agent at monologue start."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyWorkspaceState(Extension):
    def _active_workspace(self):
        return default_store().get_active_workspace()

    async def execute(self, **kwargs):
        if not self.agent:
            return
        try:
            workspace = self._active_workspace()
        except Exception:
            self.agent.set_data("_graphify_status", "unavailable")
            return

        if workspace is None:
            self.agent.set_data("_graphify_status", "none")
            self.agent.set_data("_graphify_workspace_id", "")
            return

        self.agent.set_data("_graphify_status", workspace.get("status", "idle"))
        self.agent.set_data("_graphify_workspace_id", workspace.get("id", ""))
        self.agent.set_data("_graphify_workspace_name", workspace.get("name", ""))
        self.agent.set_data("_graphify_stats", workspace.get("stats", {}))
