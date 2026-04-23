from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import load_workspace_graph
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphNeighbors(ApiHandler):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    def _load_graph(self, workspace: dict):
        return load_workspace_graph(workspace)

    async def process(self, input, request):
        node = (input or {}).get("node", "").strip()
        if not node:
            return {"ok": False, "error": "node is required"}

        workspace = self._active_workspace()
        if workspace is None:
            return {"ok": False, "error": "no active workspace"}

        try:
            graph = self._load_graph(workspace)
        except FileNotFoundError as exc:
            return {"ok": False, "error": str(exc)}

        match_id: str | None = None
        for node_id, data in graph.nodes(data=True):
            if node_id == node or data.get("label") == node:
                match_id = node_id
                break
        if match_id is None:
            return {"ok": False, "error": f"no graph node matches {node!r}"}

        neighbors = [
            {
                "id": nb,
                "label": graph.nodes[nb].get("label", nb),
                "kind": graph.nodes[nb].get("kind", "node"),
            }
            for nb in graph.neighbors(match_id)
        ]
        return {
            "ok": True,
            "node": {
                "id": match_id,
                "label": graph.nodes[match_id].get("label", match_id),
                "kind": graph.nodes[match_id].get("kind", "node"),
            },
            "neighbors": neighbors,
        }
