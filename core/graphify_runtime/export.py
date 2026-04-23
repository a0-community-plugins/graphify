"""Graph export helpers."""

from __future__ import annotations

import json
from pathlib import Path


def export_graph_json(nodes: list[dict], edges: list[dict], path: str | Path) -> Path:
    """Write ``nodes`` and ``edges`` as a JSON artifact and return the path."""

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"nodes": nodes, "edges": edges}, indent=2))
    return target
