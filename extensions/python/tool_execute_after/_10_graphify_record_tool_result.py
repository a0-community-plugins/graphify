"""Record tool responses once they return."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_active_workspace,
    resolve_agent_name,
    resolve_session_id,
)


class GraphifyRecordToolResult(Extension):
    async def execute(self, response=None, tool_name: str = "", **kwargs):
        if not self.agent or not tool_name:
            return

        result_text = ""
        if response is not None:
            result_text = getattr(response, "message", "") or ""

        ws_id, ws_name = resolve_active_workspace()
        get_graph().record_tool_result(
            session_id=resolve_session_id(self.agent),
            tool_name=str(tool_name),
            result_text=result_text,
            agent_name=resolve_agent_name(self.agent),
            workspace_id=ws_id,
            workspace_name=ws_name,
        )
