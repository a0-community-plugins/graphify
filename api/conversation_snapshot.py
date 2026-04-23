from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.conversation_graph import get_graph


_MAX_NODES = 500


class ConversationSnapshot(ApiHandler):
    def _graph(self):
        return get_graph()

    async def process(self, input, request):
        node_limit = int((input or {}).get("node_limit", _MAX_NODES) or _MAX_NODES)
        node_limit = max(1, min(node_limit, _MAX_NODES))

        snap = self._graph().snapshot(event_limit=0)
        nodes = snap["nodes"]
        edges = snap["edges"]

        if len(nodes) > node_limit:
            nodes_sorted = sorted(nodes, key=lambda n: n.get("created_at", 0), reverse=True)
            nodes = nodes_sorted[:node_limit]
            kept = {n["id"] for n in nodes}
            edges = [e for e in edges if e["source"] in kept and e["target"] in kept]

        return {
            "ok": True,
            "nodes": nodes,
            "edges": edges,
            "stats": snap["stats"],
            "truncated": snap["stats"]["nodes"] > len(nodes),
        }
