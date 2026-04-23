from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.core.graphify_runtime.query import shortest_path_labels
from usr.plugins.graphify.helpers.runtime import load_workspace_graph, require_workspace_artifact
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyFindPath(Tool):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    def _load_graph(self, workspace: dict):
        return load_workspace_graph(workspace)

    async def execute(self, source: str = "", target: str = "", **kwargs):
        if not source or not target:
            return Response(
                message="source and target labels are both required.",
                break_loop=False,
            )

        workspace = self._active_workspace()
        if workspace is None:
            return Response(
                message="No active graph workspace. Build or select one first.",
                break_loop=False,
            )

        try:
            _, _, error = require_workspace_artifact(workspace, "graph_json", "path finding")
            if error:
                return Response(message=error["error"], break_loop=False)
            graph = self._load_graph(workspace)
            path = shortest_path_labels(graph, source, target)
        except (FileNotFoundError, KeyError, ValueError) as exc:
            return Response(message=str(exc), break_loop=False)

        return Response(
            message=f"Shortest path ({len(path)} hops): " + " -> ".join(path),
            break_loop=False,
        )
