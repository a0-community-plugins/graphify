from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.runtime import load_workspace_graph
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyExplainNode(Tool):
    def _active_workspace(self) -> dict | None:
        return default_store().get_active_workspace()

    def _load_graph(self, workspace: dict):
        return load_workspace_graph(workspace)

    async def execute(self, node: str = "", neighbor_limit: int = 10, **kwargs):
        if not node:
            return Response(
                message="node (id or label) is required.",
                break_loop=False,
            )

        workspace = self._active_workspace()
        if workspace is None:
            return Response(
                message="No active graph workspace. Build or select one first.",
                break_loop=False,
            )

        try:
            graph = self._load_graph(workspace)
        except FileNotFoundError as exc:
            return Response(message=str(exc), break_loop=False)

        match_id: str | None = None
        for node_id, data in graph.nodes(data=True):
            if node_id == node or data.get("label") == node:
                match_id = node_id
                break
        if match_id is None:
            return Response(
                message=f"No graph node matches {node!r}.",
                break_loop=False,
            )

        attrs = graph.nodes[match_id]
        neighbors = list(graph.neighbors(match_id)) if hasattr(graph, "neighbors") else []
        neighbor_labels = [
            graph.nodes[nb].get("label", nb) for nb in neighbors[: max(1, int(neighbor_limit))]
        ]
        summary_lines = [
            f"Node: {attrs.get('label', match_id)} [{match_id}]",
            f"Kind: {attrs.get('kind', 'unknown')}",
        ]
        if neighbor_labels:
            summary_lines.append("Neighbors: " + ", ".join(neighbor_labels))
        else:
            summary_lines.append("Neighbors: (none)")
        return Response(message="\n".join(summary_lines), break_loop=False)
