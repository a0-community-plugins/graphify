import json
import uuid
from pathlib import Path

from usr.plugins.graphify.helpers.paths import validate_source_path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_STORE_PATH = PLUGIN_ROOT / ".graphify" / "workspaces.json"
PLUGIN_OUTPUT_ROOT = PLUGIN_ROOT / ".graphify" / "workspaces"


def default_store() -> "WorkspaceStore":
    return WorkspaceStore(PLUGIN_STORE_PATH, PLUGIN_OUTPUT_ROOT)


class WorkspaceStore:
    def __init__(self, store_path: str | Path, output_root: str | Path):
        self.store_path = Path(store_path)
        self.output_root = Path(output_root)
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.output_root.mkdir(parents=True, exist_ok=True)

    def _read(self) -> dict:
        if not self.store_path.exists():
            return {"active_workspace_id": "", "workspaces": []}
        return json.loads(self.store_path.read_text())

    def _write(self, data: dict) -> None:
        self.store_path.write_text(json.dumps(data, indent=2))

    def create_workspace(self, name: str, source_path: str | Path) -> dict:
        source = validate_source_path(source_path)
        data = self._read()
        workspace_id = uuid.uuid4().hex[:12]
        output_path = self.output_root / workspace_id
        output_path.mkdir(parents=True, exist_ok=True)
        record = {
            "id": workspace_id,
            "name": name,
            "source_path": str(source),
            "output_path": str(output_path.resolve()),
            "status": "idle",
            "build_progress": {
                "phase": "idle",
                "message": "",
                "total_files": 0,
                "processed_files": 0,
                "started_at": "",
                "updated_at": "",
                "duration_seconds": 0.0,
            },
            "last_build_at": "",
            "last_success_at": "",
            "modalities": [],
            "artifacts": {},
            "last_error": {},
        }
        data["workspaces"].append(record)
        data["active_workspace_id"] = workspace_id
        self._write(data)
        return record

    def list_workspaces(self) -> list[dict]:
        return self._read()["workspaces"]

    def select_workspace(self, workspace_id: str) -> dict:
        data = self._read()
        for workspace in data["workspaces"]:
            if workspace["id"] == workspace_id:
                data["active_workspace_id"] = workspace_id
                self._write(data)
                return workspace
        raise ValueError(f"Unknown workspace id: {workspace_id}")

    def get_active_workspace(self) -> dict | None:
        data = self._read()
        active_id = data.get("active_workspace_id", "")
        if not active_id:
            return None
        for workspace in data["workspaces"]:
            if workspace["id"] == active_id:
                return workspace
        return None

    def delete_workspace(self, workspace_id: str, purge_artifacts: bool = True) -> dict:
        """Remove a workspace record. Optionally delete its output directory.

        Returns the removed record. Raises ``ValueError`` if the id is unknown.
        """

        import shutil

        data = self._read()
        removed: dict | None = None
        remaining: list[dict] = []
        for workspace in data["workspaces"]:
            if workspace["id"] == workspace_id and removed is None:
                removed = workspace
                continue
            remaining.append(workspace)

        if removed is None:
            raise ValueError(f"Unknown workspace id: {workspace_id}")

        data["workspaces"] = remaining
        if data.get("active_workspace_id") == workspace_id:
            data["active_workspace_id"] = remaining[0]["id"] if remaining else ""
        self._write(data)

        if purge_artifacts:
            output_path = removed.get("output_path")
            if output_path:
                output_dir = Path(output_path)
                try:
                    if output_dir.exists() and output_dir.is_dir():
                        shutil.rmtree(output_dir)
                except OSError:
                    pass

        return removed

    def update_workspace(self, record: dict) -> dict:
        """Persist ``record`` back to the store by id. Raise if unknown."""

        data = self._read()
        for index, workspace in enumerate(data["workspaces"]):
            if workspace["id"] == record["id"]:
                data["workspaces"][index] = record
                self._write(data)
                return record
        raise ValueError(f"Unknown workspace id: {record.get('id')!r}")
