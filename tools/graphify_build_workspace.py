from __future__ import annotations

from pathlib import Path

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.runtime import build_workspace_graph, detect_capabilities
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyBuildWorkspace(Tool):
    def _store(self):
        return default_store()

    def _build(self, workspace: dict) -> dict:
        return build_workspace_graph(workspace, detect_capabilities())

    async def execute(self, path: str = "", name: str = "", workspace_id: str = "", **kwargs):
        store = self._store()

        if workspace_id:
            try:
                workspace = store.select_workspace(workspace_id)
            except ValueError as exc:
                return Response(message=str(exc), break_loop=False)
        else:
            if not path:
                return Response(
                    message="path is required when workspace_id is not provided.",
                    break_loop=False,
                )
            label = name or Path(path).name or path
            try:
                workspace = store.create_workspace(label, path)
            except ValueError as exc:
                return Response(message=str(exc), break_loop=False)

        try:
            updated = self._build(workspace)
            store.update_workspace(updated)
        except Exception as exc:
            store.update_workspace(workspace)
            return Response(
                message=f"Graph build failed at phase {workspace.get('status')}: {exc}",
                break_loop=False,
            )

        stats = updated.get("stats", {})
        return Response(
            message=(
                f"Graph ready for workspace '{updated['name']}' [{updated['id']}] — "
                f"{stats.get('nodes', 0)} nodes, {stats.get('edges', 0)} edges."
            ),
            break_loop=False,
        )
