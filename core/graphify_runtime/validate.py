"""Validation helpers for the graphify runtime."""

from __future__ import annotations

from typing import Iterable


class GraphInputError(ValueError):
    """Raised when graph node or edge inputs are malformed."""


def validate_graph_inputs(nodes: Iterable[dict], edges: Iterable[dict]) -> None:
    """Validate node and edge input dicts before graph construction.

    Enforces:
      - nodes/edges are sequences of dicts
      - every node has a non-empty string ``id``
      - node ids are unique
      - every edge has ``source`` and ``target`` that reference declared node ids
    """

    node_list = list(nodes)
    edge_list = list(edges)

    seen_ids: set[str] = set()
    for index, node in enumerate(node_list):
        if not isinstance(node, dict):
            raise GraphInputError(f"node at index {index} must be a dict, got {type(node).__name__}")
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id:
            raise GraphInputError(f"node at index {index} has invalid id: {node_id!r}")
        if node_id in seen_ids:
            raise GraphInputError(f"duplicate node id: {node_id!r}")
        seen_ids.add(node_id)

    for index, edge in enumerate(edge_list):
        if not isinstance(edge, dict):
            raise GraphInputError(f"edge at index {index} must be a dict, got {type(edge).__name__}")
        source = edge.get("source")
        target = edge.get("target")
        if not isinstance(source, str) or not source:
            raise GraphInputError(f"edge at index {index} has invalid source: {source!r}")
        if not isinstance(target, str) or not target:
            raise GraphInputError(f"edge at index {index} has invalid target: {target!r}")
        if source not in seen_ids:
            raise GraphInputError(f"edge at index {index} references unknown source node: {source!r}")
        if target not in seen_ids:
            raise GraphInputError(f"edge at index {index} references unknown target node: {target!r}")
