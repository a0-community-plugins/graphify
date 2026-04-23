"""Agent-facing recall over the live conversation graph."""

from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.conversation_graph import (
    get_graph,
    resolve_session_id,
)


_DEFAULT_KINDS = ("user_message", "agent_message", "tool_call", "tool_result")


def _fmt_node(node: dict) -> str:
    kind = node.get("kind", "node")
    label = node.get("label") or node.get("id")
    text = node.get("text") or node.get("args") or ""
    if text and len(str(text)) > 220:
        text = str(text)[:219] + "…"
    if text:
        return f"- [{kind}] {label}\n    {text}"
    return f"- [{kind}] {label}"


class GraphifyRecall(Tool):
    """Recall past conversation/tool events from the live graph."""

    def _graph(self):
        return get_graph()

    async def execute(
        self,
        query: str = "",
        limit: int = 8,
        scope: str = "session",
        kinds: str = "",
        **kwargs,
    ):
        graph = self._graph()

        kind_filter: tuple[str, ...] | None
        if kinds:
            kind_filter = tuple(k.strip() for k in kinds.split(",") if k.strip())
        else:
            kind_filter = _DEFAULT_KINDS

        matches = graph.recall(query=query or "", limit=int(limit), kinds=kind_filter)

        if scope == "session" and self.agent is not None:
            session_id = resolve_session_id(self.agent)
            matches = [m for m in matches if m.get("session_id") == session_id] or matches

        if not matches:
            return Response(
                message=(
                    "No matching events in the graphify conversation graph."
                    if query
                    else "The conversation graph is empty so far."
                ),
                break_loop=False,
            )

        header = (
            f"Graphify memory — {len(matches)} match(es)"
            f" for query {query!r}:" if query
            else f"Graphify memory — {len(matches)} recent event(s):"
        )
        body = "\n".join(_fmt_node(m) for m in matches)
        return Response(message=f"{header}\n{body}", break_loop=False)
