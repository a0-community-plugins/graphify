from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.runtime import query_workspace_graph, require_workspace_artifact
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyQueryGraph(Tool):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    def _search(self, workspace: dict, query: str, limit: int) -> list[dict]:
        return query_workspace_graph(workspace, query, limit=limit)

    async def execute(self, query: str = "", limit: int = 10, **kwargs):
        if not query:
            return Response(message="query is required.", break_loop=False)

        workspace = self._active_workspace()
        if workspace is None:
            return Response(
                message="No active graph workspace. Build or select one first.",
                break_loop=False,
            )
        _, health, error = require_workspace_artifact(workspace, "graph_json", "search results")
        if error:
            return Response(message=error["error"], break_loop=False)

        matches = self._search(workspace, query, limit=limit)

        if not matches:
            return Response(
                message=f"No graph nodes matched {query!r}.",
                break_loop=False,
            )
        prefix = ""
        if health["state"] != "ready":
            prefix = f"Using the last successful build. {health['message']}\n"
        lines = [
            f"- {item['label']} [{item['kind']}] :: {item['path'] or item['id']}"
            for item in matches
        ]
        return Response(message=prefix + "\n".join(lines), break_loop=False)
