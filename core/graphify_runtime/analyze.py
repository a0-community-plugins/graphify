"""Graph analysis and summary statistics."""

from __future__ import annotations

from collections import Counter


def summarize_graph(graph) -> dict:
    """Return a compact stats snapshot for a graph.

    Exposes node/edge counts plus a crude density metric so the dashboard and
    agent tools can surface workspace shape without serializing the full
    graph.
    """

    node_count = graph.number_of_nodes()
    edge_count = graph.number_of_edges()
    if node_count < 2:
        density = 0.0
    else:
        density = (2 * edge_count) / (node_count * (node_count - 1))

    node_kinds = Counter()
    for _, data in graph.nodes(data=True):
        node_kinds[str(data.get("kind", "node"))] += 1

    edge_kinds = Counter()
    for _, _, data in graph.edges(data=True):
        edge_kinds[str(data.get("kind") or data.get("relationship") or "related")] += 1

    return {
        "nodes": node_count,
        "edges": edge_count,
        "density": round(density, 4),
        "node_kinds": dict(sorted(node_kinds.items())),
        "edge_kinds": dict(sorted(edge_kinds.items())),
    }
