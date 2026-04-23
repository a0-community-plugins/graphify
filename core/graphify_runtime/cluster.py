"""Graph clustering primitives."""

from __future__ import annotations

try:
    import networkx as nx
except ModuleNotFoundError:  # pragma: no cover - exercised when networkx is absent
    nx = None


def connected_components(graph) -> list[list[str]]:
    """Return node groups for each connected component.

    Uses networkx when available; otherwise walks the graph's adjacency via a
    BFS per unseen node. Components are returned sorted by size (largest
    first) and node ids within each component are sorted lexicographically so
    output is deterministic.
    """

    if nx is not None and isinstance(graph, nx.Graph):
        components = [sorted(c) for c in nx.connected_components(graph)]
        components.sort(key=lambda c: (-len(c), c))
        return components

    adjacency = getattr(graph, "_adj", None)
    if adjacency is None:
        return []

    seen: set[str] = set()
    components: list[list[str]] = []
    for node in adjacency:
        if node in seen:
            continue
        queue = [node]
        component: list[str] = []
        while queue:
            current = queue.pop()
            if current in seen:
                continue
            seen.add(current)
            component.append(current)
            queue.extend(adjacency.get(current, set()))
        components.append(sorted(component))

    components.sort(key=lambda c: (-len(c), c))
    return components
