from __future__ import annotations

from helpers.api import ApiHandler
from usr.plugins.graphify.helpers.runtime import build_workspace_graph, detect_capabilities
from usr.plugins.graphify.helpers.builds import get_registry
from usr.plugins.graphify.helpers.workspaces import default_store


class WorkspaceBuild(ApiHandler):
    def _store(self):
        return default_store()

    def _registry(self):
        return get_registry()

    def _build(self, workspace: dict, progress_callback) -> dict:
        return build_workspace_graph(
            workspace,
            detect_capabilities(),
            progress_callback=progress_callback,
        )

    async def process(self, input, request):
        workspace_id = (input or {}).get("workspace_id", "").strip()
        store = self._store()

        try:
            workspace = store.select_workspace(workspace_id) if workspace_id else store.get_active_workspace()
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        if workspace is None:
            return {"ok": False, "error": "no active workspace to build"}

        registry = self._registry()
        if registry.is_running(workspace["id"]):
            return {
                "ok": True,
                "started": False,
                "build_state": "running",
                "workspace": workspace,
            }

        workspace["status"] = "detecting"
        workspace["last_error"] = {}
        workspace["build_progress"] = {
            **(workspace.get("build_progress") or {}),
            "phase": "detecting",
            "message": "Scanning source tree...",
            "processed_files": 0,
            "total_files": 0,
        }
        store.update_workspace(workspace)

        try:
            result = registry.start(
                workspace,
                self._build,
                store.update_workspace,
            )
        except Exception as exc:
            workspace["status"] = "detect_failed"
            workspace["last_error"] = {"phase": "detect_failed", "message": str(exc)}
            store.update_workspace(workspace)
            return {
                "ok": False,
                "error": str(exc),
                "status": workspace.get("status"),
                "last_error": workspace.get("last_error", {}),
            }

        return {
            "ok": True,
            "started": result["started"],
            "build_state": result["build_state"],
            "workspace": result["workspace"],
        }
