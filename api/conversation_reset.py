from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.conversation_graph import get_graph


class ConversationReset(ApiHandler):
    def _graph(self):
        return get_graph()

    async def process(self, input, request):
        self._graph().reset()
        return {"ok": True}
