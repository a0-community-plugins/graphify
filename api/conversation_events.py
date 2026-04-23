from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.conversation_graph import get_graph


class ConversationEvents(ApiHandler):
    def _graph(self):
        return get_graph()

    async def process(self, input, request):
        cursor = int((input or {}).get("cursor", 0) or 0)
        limit = int((input or {}).get("limit", 200) or 200)
        result = self._graph().events_since(cursor=cursor, limit=limit)
        return {"ok": True, **result}
