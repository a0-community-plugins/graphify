"""Inject a compact graphify context snippet into message loop prompts."""

from __future__ import annotations

from helpers.extension import Extension


class GraphifyContext(Extension):
    async def execute(self, loop_data=None, **kwargs):
        if not self.agent:
            return
        if self.agent.get_data("_graphify_status") != "ready":
            return
        if loop_data is None or not hasattr(loop_data, "extras_persistent"):
            return

        stats = self.agent.get_data("_graphify_stats") or {}
        name = self.agent.get_data("_graphify_workspace_name") or "active"
        loop_data.extras_persistent["graphify_context"] = (
            f"Graph workspace '{name}' is ready — "
            f"{stats.get('nodes', 0)} nodes, {stats.get('edges', 0)} edges. "
            "Use graphify tools for structure-aware queries."
        )
