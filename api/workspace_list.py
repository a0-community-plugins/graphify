from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import decorate_workspace
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceList(ApiHandler):
    def _list_workspaces(self) -> list[dict]:
        return default_store().list_workspaces()

    async def process(self, input, request):
        return {
            "ok": True,
            "workspaces": [decorate_workspace(workspace) for workspace in self._list_workspaces()],
        }
