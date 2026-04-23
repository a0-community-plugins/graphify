from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceCreate(ApiHandler):
    def _create(self, name: str, source_path: str) -> dict:
        return default_store().create_workspace(name=name, source_path=source_path)

    async def process(self, input, request):
        name = (input or {}).get("name", "").strip()
        source_path = (input or {}).get("source_path", "").strip()
        if not name:
            return {"ok": False, "error": "name is required"}
        if not source_path:
            return {"ok": False, "error": "source_path is required"}

        try:
            workspace = self._create(name=name, source_path=source_path)
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}

        return {"ok": True, "workspace": workspace}
