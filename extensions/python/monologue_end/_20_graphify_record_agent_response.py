"""Record the agent's final response for this monologue turn."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_active_workspace,
    resolve_agent_name,
    resolve_session_id,
)


def _last_agent_message(agent) -> str:
    if agent is None:
        return ""
    history = getattr(agent, "history", None)
    if history is None:
        return ""
    messages = getattr(history, "messages", None)
    if not isinstance(messages, list):
        return ""
    for entry in reversed(messages):
        role = (
            getattr(entry, "role", None)
            or (entry.get("role") if isinstance(entry, dict) else None)
        )
        if role in ("assistant", "agent", "ai"):
            content = (
                getattr(entry, "content", None)
                or (entry.get("content") if isinstance(entry, dict) else None)
            )
            if isinstance(content, str):
                return content
    return ""


class GraphifyRecordAgentResponse(Extension):
    async def execute(self, loop_data=None, **kwargs):
        if not self.agent:
            return
        text = _last_agent_message(self.agent)
        if not text:
            return
        ws_id, ws_name = resolve_active_workspace()
        get_graph().record_agent_message(
            session_id=resolve_session_id(self.agent),
            text=text,
            agent_name=resolve_agent_name(self.agent),
            workspace_id=ws_id,
            workspace_name=ws_name,
        )
