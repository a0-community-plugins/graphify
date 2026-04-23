from __future__ import annotations

from helpers.tool import Response, Tool
from usr.plugins.graphify.helpers.workspaces import default_store


class GraphifyListWorkspaces(Tool):
    def _list_workspaces(self) -> list[dict]:
        return default_store().list_workspaces()

    async def execute(self, **kwargs):
        workspaces = self._list_workspaces()
        if not workspaces:
            return Response(message="No graph workspaces found.", break_loop=False)

        lines = [
            f"- {item['name']} ({item.get('status', 'idle')}) [{item['id']}]"
            for item in workspaces
        ]
        return Response(message="\n".join(lines), break_loop=False)
