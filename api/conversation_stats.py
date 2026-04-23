from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.conversation_graph import get_graph


class ConversationStats(ApiHandler):
    def _graph(self):
        return get_graph()

    async def process(self, input, request):
        graph = self._graph()
        limit = int((input or {}).get("recent_limit", 30) or 30)
        snapshot = graph.snapshot(event_limit=limit)
        return {
            "ok": True,
            "stats": snapshot["stats"],
            "recent_events": snapshot["recent_events"],
            "sessions": snapshot["sessions"],
        }
