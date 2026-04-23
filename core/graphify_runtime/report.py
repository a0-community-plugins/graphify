try:
    import networkx as nx
except ModuleNotFoundError:  # pragma: no cover - exercised in this workspace
    nx = None

from usr.plugins.graphify.core.graphify_runtime.analyze import summarize_graph


def render_report(graph) -> str:
    stats = summarize_graph(graph)
    node_lines = "\n".join(
        f"- {kind}: {count}" for kind, count in stats["node_kinds"].items()
    ) or "- none"
    edge_lines = "\n".join(
        f"- {kind}: {count}" for kind, count in stats["edge_kinds"].items()
    ) or "- none"
    return (
        "Graph report\n"
        f"Nodes: {stats['nodes']}\n"
        f"Edges: {stats['edges']}\n"
        f"Density: {stats['density']}\n"
        "Node kinds:\n"
        f"{node_lines}\n"
        "Edge kinds:\n"
        f"{edge_lines}\n"
    )
