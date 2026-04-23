from __future__ import annotations

try:
    import networkx as nx
except ModuleNotFoundError:  # pragma: no cover - exercised in this workspace
    nx = None


def _label_to_node_id(graph: nx.Graph, label: str) -> str:
    for node_id, data in graph.nodes(data=True):
        if data.get("label") == label:
            return node_id
    raise KeyError(f"Unknown node label: {label}")


def shortest_path_labels(graph: nx.Graph, source_label: str, target_label: str) -> list[str]:
    source_id = _label_to_node_id(graph, source_label)
    target_id = _label_to_node_id(graph, target_label)
    if nx is not None:
        path = nx.shortest_path(graph, source_id, target_id)
    else:
        path = _shortest_path_fallback(graph, source_id, target_id)
    return [graph.nodes[node_id].get("label", node_id) for node_id in path]


def _shortest_path_fallback(graph, source_id: str, target_id: str) -> list[str]:
    adjacency = getattr(graph, "_adj", None)
    if adjacency is None:
        raise ModuleNotFoundError("networkx is unavailable and graph fallback is unsupported")

    if source_id == target_id:
        return [source_id]

    queue: list[tuple[str, list[str]]] = [(source_id, [source_id])]
    visited = {source_id}

    while queue:
        node_id, path = queue.pop(0)
        for neighbor in sorted(adjacency.get(node_id, set())):
            if neighbor in visited:
                continue
            next_path = path + [neighbor]
            if neighbor == target_id:
                return next_path
            visited.add(neighbor)
            queue.append((neighbor, next_path))

    raise ValueError(f"No path between {source_id!r} and {target_id!r}")
