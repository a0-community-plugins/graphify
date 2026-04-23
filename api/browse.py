from __future__ import annotations

from pathlib import Path

from helpers.api import ApiHandler


_HIDDEN_NAMES = {".git", ".venv", "__pycache__", "node_modules", ".DS_Store"}


class Browse(ApiHandler):
    def _list(self, path: str) -> dict:
        target = Path(path or "/").expanduser()
        try:
            target = target.resolve(strict=True)
        except (FileNotFoundError, RuntimeError, OSError):
            return {"ok": False, "error": f"path does not exist: {path}"}
        if not target.is_dir():
            return {"ok": False, "error": f"not a directory: {target}"}

        entries: list[dict] = []
        try:
            for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
                if item.name in _HIDDEN_NAMES:
                    continue
                try:
                    is_dir = item.is_dir()
                except OSError:
                    continue
                entries.append({
                    "name": item.name,
                    "path": str(item.resolve()),
                    "type": "dir" if is_dir else "file",
                })
        except PermissionError:
            return {"ok": False, "error": f"permission denied: {target}"}

        parent = str(target.parent) if target.parent != target else ""
        return {
            "ok": True,
            "path": str(target),
            "parent": parent,
            "entries": entries,
        }

    async def process(self, input, request):
        path = (input or {}).get("path", "/a0")
        return self._list(path)
