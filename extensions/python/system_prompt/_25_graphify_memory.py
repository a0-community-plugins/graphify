"""Advertise the graphify conversation memory to the agent each turn."""

from __future__ import annotations

from helpers.extension import Extension
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_session_id,
)


MEMORY_PROMPT_TEMPLATE = """## Graphify Memory

A live conversation graph of this session is available. It records every
user message, tool call, tool result and agent response as they happen.
Use it as a durable memory whenever you need to reference prior steps
instead of guessing.

Snapshot of the current session: {nodes} node(s) captured across
{kinds}.

Call the `graphify_recall` tool to query this memory. Examples:
- `graphify_recall` with `query` = a keyword, topic, tool name, or path
- Add `kinds` = "user_message,agent_message" to filter
- Add `scope` = "all" to search beyond the current session

Prefer graphify_recall over re-reading long histories when you need to
remember what was said, which tools ran, or what a tool returned.
"""


class GraphifyMemory(Extension):
    async def execute(self, system_prompt: list[str] = [], loop_data=None, **kwargs):
        if not self.agent:
            return
        graph = get_graph()
        try:
            session_id = resolve_session_id(self.agent)
            summary = graph.session_summary(session_id=session_id)
        except Exception:
            return

        total = summary.get("total", 0)
        stats = graph.stats()
        if total == 0 and stats.get("nodes", 0) == 0:
            return

        kinds = stats.get("node_kinds", {})
        kinds_text = ", ".join(f"{count} {kind}" for kind, count in kinds.items()) or "no events yet"

        prompt = MEMORY_PROMPT_TEMPLATE.format(
            nodes=total or stats.get("nodes", 0),
            kinds=kinds_text,
        )
        if prompt not in system_prompt:
            system_prompt.append(prompt)
