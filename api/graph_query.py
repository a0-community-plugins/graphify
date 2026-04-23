from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import query_workspace_graph, require_workspace_artifact
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphQuery(ApiHandler):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    def _search(self, workspace: dict, query: str, limit: int) -> list[dict]:
        return query_workspace_graph(workspace, query, limit=limit)

    async def process(self, input, request):
        query = (input or {}).get("query", "").strip()
        limit = int((input or {}).get("limit", 20) or 20)
        if not query:
            return {"ok": False, "error": "query is required"}

        workspace = self._active_workspace()
        if workspace is None:
            return {"ok": False, "reason": "no_workspace", "error": "no active workspace"}

        _, health, error = require_workspace_artifact(
            workspace,
            "graph_json",
            "search results",
        )
        if error:
            return error

        results = self._search(workspace, query, limit=max(1, limit))

        return {
            "ok": True,
            "query": query,
            "results": results,
            "message": (
                f"Found {len(results)} matching graph nodes."
                if results
                else "No graph nodes matched this query."
            ),
            "workspace_health": health,
        }
