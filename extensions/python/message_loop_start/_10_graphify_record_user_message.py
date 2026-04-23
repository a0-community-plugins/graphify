"""Capture the user message that kicks off a message loop iteration."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_active_workspace,
    resolve_agent_name,
    resolve_session_id,
)


def _last_user_message(agent) -> str:
    if agent is None:
        return ""
    history = getattr(agent, "history", None)
    if history is None:
        return ""
    for attr in ("get_last_user_message", "last_user_message"):
        fn = getattr(history, attr, None)
        if callable(fn):
            try:
                result = fn()
                if isinstance(result, str):
                    return result
                text = getattr(result, "content", None)
                if isinstance(text, str):
                    return text
            except Exception:
                continue
    messages = getattr(history, "messages", None)
    if isinstance(messages, list):
        for entry in reversed(messages):
            role = getattr(entry, "role", None) or (entry.get("role") if isinstance(entry, dict) else None)
            if role in ("user", "human"):
                content = (
                    getattr(entry, "content", None)
                    or (entry.get("content") if isinstance(entry, dict) else None)
                )
                if isinstance(content, str):
                    return content
    return ""


class GraphifyRecordUserMessage(Extension):
    async def execute(self, loop_data=None, **kwargs):
        if not self.agent:
            return
        text = _last_user_message(self.agent) or "(user input)"
        ws_id, ws_name = resolve_active_workspace()
        get_graph().record_user_message(
            session_id=resolve_session_id(self.agent),
            text=text,
            agent_name=resolve_agent_name(self.agent),
            workspace_id=ws_id,
            workspace_name=ws_name,
        )
