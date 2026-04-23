"""Inject graph-aware behaviour guidance into the system prompt."""

from __future__ import annotations

from helpers.extension import Extension

BEHAVIOUR_PROMPT = """## Graphify

When a graph workspace is ready, consult graph tools before answering
architecture or codebase-structure questions, before edits or refactors,
and before impact analysis. Prefer `graphify_query_graph`,
`graphify_find_path`, and `graphify_explain_node` over broad file search
when a valid graph is available.

If no graph workspace is ready, continue with normal file exploration and
do not block on graph tools.
"""


class GraphifyBehaviour(Extension):
    async def execute(self, system_prompt: list[str] = [], loop_data=None, **kwargs):
        if not self.agent:
            return
        if self.agent.get_data("_graphify_status") != "ready":
            return
        if BEHAVIOUR_PROMPT not in system_prompt:
            system_prompt.append(BEHAVIOUR_PROMPT)
