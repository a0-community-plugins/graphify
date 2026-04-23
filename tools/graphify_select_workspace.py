from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifySelectWorkspace(Tool):
    def _select(self, workspace_id: str) -> dict:
        return default_store().select_workspace(workspace_id)

    async def execute(self, workspace_id: str = "", **kwargs):
        if not workspace_id:
            return Response(
                message="workspace_id is required to select a graph workspace.",
                break_loop=False,
            )
        try:
            workspace = self._select(workspace_id)
        except ValueError as exc:
            return Response(message=str(exc), break_loop=False)
        return Response(
            message=(
                f"Selected graph workspace '{workspace['name']}' "
                f"[{workspace['id']}] (status: {workspace.get('status', 'idle')})."
            ),
            break_loop=False,
        )
