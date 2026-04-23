from __future__ import annotations

from usr.plugins.graphify.core.graphify_runtime.validate import validate_graph_inputs

try:
    import networkx as nx
except ModuleNotFoundError:  # pragma: no cover - exercised when networkx is absent
    nx = None


def _edge_key(source: str, target: str) -> tuple[str, str]:
    if source == target:
        return (source, target)
    return tuple(sorted((source, target)))  # type: ignore[return-value]


class _FallbackGraph:
    """Minimal undirected graph modeled after ``networkx.Graph``.

    Only the surface used by graphify is implemented. Edge storage is keyed by a
    normalized pair so ``add_edge(a, b)`` and ``add_edge(b, a)`` describe the
    same edge, matching ``networkx.Graph`` semantics.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, dict] = {}
        self._adj: dict[str, set[str]] = {}
        self._edges: dict[tuple[str, str], dict] = {}
        self._nodes_view = _FallbackNodesView(self)
        self._edges_view = _FallbackEdgesView(self)

    def add_node(self, node_id, **attrs) -> None:
        self._nodes[node_id] = {**self._nodes.get(node_id, {}), **attrs}
        self._adj.setdefault(node_id, set())

    def add_edge(self, source, target, **attrs) -> None:
        self.add_node(source)
        self.add_node(target)
        self._adj[source].add(target)
        self._adj[target].add(source)
        key = _edge_key(source, target)
        existing = self._edges.get(key, {})
        self._edges[key] = {**existing, **attrs}

    def has_edge(self, source, target) -> bool:
        return _edge_key(source, target) in self._edges

    def neighbors(self, node_id):
        return iter(self._adj.get(node_id, set()))

    def number_of_nodes(self) -> int:
        return len(self._nodes)

    def number_of_edges(self) -> int:
        return len(self._edges)

    def __contains__(self, node_id) -> bool:
        return node_id in self._nodes

    @property
    def nodes(self):
        return self._nodes_view

    @property
    def edges(self):
        return self._edges_view

    @property
    def adj(self):
        return self._adj


class _FallbackNodesView:
    def __init__(self, graph: _FallbackGraph) -> None:
        self._graph = graph

    def __call__(self, data: bool = False):
        if data:
            return list(self._graph._nodes.items())
        return list(self._graph._nodes)

    def __iter__(self):
        return iter(self._graph._nodes)

    def __len__(self) -> int:
        return len(self._graph._nodes)

    def __getitem__(self, node_id):
        return self._graph._nodes[node_id]


class _FallbackEdgesView:
    def __init__(self, graph: _FallbackGraph) -> None:
        self._graph = graph

    def __call__(self, data: bool = False):
        if data:
            return [(u, v, dict(attrs)) for (u, v), attrs in self._graph._edges.items()]
        return list(self._graph._edges.keys())

    def __iter__(self):
        return iter(self._graph._edges.keys())

    def __len__(self) -> int:
        return len(self._graph._edges)


def _new_graph():
    if nx is not None:
        return nx.Graph()
    return _FallbackGraph()


def build_graph(nodes: list[dict], edges: list[dict]):
    validate_graph_inputs(nodes, edges)
    graph = _new_graph()

    for node in nodes:
        node_id = node["id"]
        attrs = {key: value for key, value in node.items() if key != "id"}
        graph.add_node(node_id, **attrs)

    for edge in edges:
        edge_data = dict(edge)
        source = edge_data.pop("source")
        target = edge_data.pop("target")
        graph.add_edge(source, target, **edge_data)

    return graph
