"""Record tool invocations as they start."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_active_workspace,
    resolve_agent_name,
    resolve_session_id,
)


class GraphifyRecordToolCall(Extension):
    async def execute(self, tool_args=None, tool_name: str = "", **kwargs):
        if not self.agent or not tool_name:
            return
        ws_id, ws_name = resolve_active_workspace()
        get_graph().record_tool_call(
            session_id=resolve_session_id(self.agent),
            tool_name=str(tool_name),
            tool_args=dict(tool_args or {}),
            agent_name=resolve_agent_name(self.agent),
            workspace_id=ws_id,
            workspace_name=ws_name,
        )
