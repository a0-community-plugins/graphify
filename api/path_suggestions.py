from __future__ import annotations

from pathlib import Path

from helpers.api import ApiHandler


_CANDIDATES: list[tuple[str, str, str]] = [
    ("/a0", "Agent Zero project", "deployed_code"),
    ("/root", "Container home", "home"),
    ("/root/projects", "Container projects", "folder_special"),
    ("/data", "Mounted /data volume", "database"),
    ("/workspace", "Mounted /workspace volume", "work"),
    ("/host", "Mounted /host volume", "dns"),
]


def _read_mounts() -> list[str]:
    try:
        text = Path("/proc/mounts").read_text()
    except (FileNotFoundError, OSError):
        return []
    roots: list[str] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        mountpoint = parts[1]
        fstype = parts[2]
        if fstype in {"proc", "sysfs", "tmpfs", "devpts", "cgroup", "cgroup2", "mqueue", "overlay", "shm"}:
            continue
        if mountpoint in {"/", "/etc/hostname", "/etc/hosts", "/etc/resolv.conf"}:
            continue
        roots.append(mountpoint)
    return roots


class PathSuggestions(ApiHandler):
    def _suggest(self) -> list[dict]:
        suggestions: list[dict] = []
        seen: set[str] = set()

        for path, label, icon in _CANDIDATES:
            p = Path(path)
            if not p.exists() or not p.is_dir():
                continue
            if path in seen:
                continue
            seen.add(path)
            suggestions.append({"path": path, "label": label, "icon": icon})

        for mount in _read_mounts():
            if mount in seen:
                continue
            p = Path(mount)
            if not p.is_dir():
                continue
            seen.add(mount)
            suggestions.append({"path": mount, "label": f"Mounted {mount}", "icon": "storage"})

        return suggestions

    async def process(self, input, request):
        return {"ok": True, "suggestions": self._suggest()}
