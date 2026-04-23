"""In-memory conversation graph — captures live agent events.

This is a pivot away from static folder indexing. Every agent lifecycle
event (user message, tool call, tool result, agent response) becomes a
node, and causal relationships become edges. The dashboard polls the
snapshot so the user sees the graph grow in near real time.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Deque, Iterable

from usr.plugins.graphify.helpers.workspaces import PLUGIN_ROOT

logger = logging.getLogger(__name__)

CONVERSATION_DIR = PLUGIN_ROOT / ".graphify" / "conversation"
EVENTS_FILE = CONVERSATION_DIR / "events.jsonl"
MAX_EVENTS = 5000


NODE_KINDS = {
    "session",
    "user_message",
    "agent_message",
    "tool_call",
    "tool_result",
    "memory_reference",
}

EDGE_KINDS = {
    "belongs_to",
    "triggered",
    "returned",
    "responded",
}


def _short_id(prefix: str) -> str:
    return f"{prefix}:{uuid.uuid4().hex[:12]}"


def _truncate(text: Any, limit: int = 240) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        try:
            text = json.dumps(text, ensure_ascii=False, default=str)
        except Exception:
            text = str(text)
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


class ConversationGraph:
    """Thread-safe growing graph of agent lifecycle events."""

    def __init__(self, events_file: Path = EVENTS_FILE, max_events: int = MAX_EVENTS, restore: bool = True):
        self.events_file = Path(events_file)
        self.max_events = max_events
        self._nodes: dict[str, dict] = {}
        self._edges: list[dict] = []
        self._events: Deque[dict] = deque(maxlen=max_events)
        self._session_nodes: dict[str, str] = {}
        self._pending_tool_calls: dict[str, str] = {}  # tool_name → call node id
        self._pending_user_msgs: dict[str, str] = {}  # session_id → user_msg node id
        self._lock = threading.RLock()
        self._persist = True
        self.events_file.parent.mkdir(parents=True, exist_ok=True)
        if restore:
            self._restore_from_file()

    def _restore_from_file(self) -> None:
        if not self.events_file.exists():
            return
        try:
            lines = self.events_file.read_text(encoding="utf-8").splitlines()
        except OSError:
            logger.exception("graphify: could not read conversation events file")
            return

        self._persist = False
        try:
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                payload = event.get("payload") or {}
                event_type = event.get("type")
                if event_type == "node_added" and "id" in payload:
                    node_id = payload["id"]
                    if node_id in self._nodes:
                        continue
                    self._nodes[node_id] = payload
                    kind = payload.get("kind")
                    session_id = payload.get("session_id")
                    if kind == "session" and session_id:
                        self._session_nodes[session_id] = node_id
                    self._events.append(event)
                elif event_type == "edge_added" and payload.get("source"):
                    self._edges.append(payload)
                    self._events.append(event)
        finally:
            self._persist = True

    # ----- public event API -------------------------------------------------

    def ensure_session(
        self,
        session_id: str,
        agent_name: str = "agent",
        workspace_id: str | None = None,
        workspace_name: str | None = None,
    ) -> str:
        with self._lock:
            node_id = self._session_nodes.get(session_id)
            if node_id:
                node = self._nodes.get(node_id)
                if node and workspace_id and not node.get("workspace_id"):
                    node["workspace_id"] = workspace_id
                    if workspace_name:
                        node["workspace_name"] = workspace_name
                return node_id
            node_id = _short_id("session")
            self._session_nodes[session_id] = node_id
            attrs: dict[str, Any] = {
                "kind": "session",
                "label": agent_name,
                "session_id": session_id,
            }
            if workspace_id:
                attrs["workspace_id"] = workspace_id
            if workspace_name:
                attrs["workspace_name"] = workspace_name
            self._add_node(node_id, **attrs)
            return node_id

    def _node_attrs_with_workspace(
        self,
        session_id: str,
        workspace_id: str | None,
        workspace_name: str | None,
    ) -> dict[str, Any]:
        attrs: dict[str, Any] = {"session_id": session_id}
        session_node_id = self._session_nodes.get(session_id)
        if session_node_id:
            session_node = self._nodes.get(session_node_id) or {}
            workspace_id = workspace_id or session_node.get("workspace_id")
            workspace_name = workspace_name or session_node.get("workspace_name")
        if workspace_id:
            attrs["workspace_id"] = workspace_id
        if workspace_name:
            attrs["workspace_name"] = workspace_name
        return attrs

    def record_user_message(
        self,
        session_id: str,
        text: str,
        agent_name: str = "agent",
        workspace_id: str | None = None,
        workspace_name: str | None = None,
    ) -> str:
        with self._lock:
            session_node = self.ensure_session(session_id, agent_name, workspace_id, workspace_name)
            node_id = _short_id("user")
            attrs = self._node_attrs_with_workspace(session_id, workspace_id, workspace_name)
            self._add_node(
                node_id,
                kind="user_message",
                label=_truncate(text, 80) or "(empty message)",
                text=_truncate(text),
                **attrs,
            )
            self._add_edge(node_id, session_node, kind="belongs_to")
            self._pending_user_msgs[session_id] = node_id
            return node_id

    def record_agent_message(
        self,
        session_id: str,
        text: str,
        agent_name: str = "agent",
        workspace_id: str | None = None,
        workspace_name: str | None = None,
    ) -> str:
        with self._lock:
            session_node = self.ensure_session(session_id, agent_name, workspace_id, workspace_name)
            node_id = _short_id("agent")
            attrs = self._node_attrs_with_workspace(session_id, workspace_id, workspace_name)
            self._add_node(
                node_id,
                kind="agent_message",
                label=_truncate(text, 80) or "(empty response)",
                text=_truncate(text),
                **attrs,
            )
            self._add_edge(node_id, session_node, kind="belongs_to")
            user_node = self._pending_user_msgs.pop(session_id, None)
            if user_node:
                self._add_edge(user_node, node_id, kind="responded")
            return node_id

    def record_tool_call(
        self,
        session_id: str,
        tool_name: str,
        tool_args: dict | None,
        agent_name: str = "agent",
        workspace_id: str | None = None,
        workspace_name: str | None = None,
    ) -> str:
        with self._lock:
            session_node = self.ensure_session(session_id, agent_name, workspace_id, workspace_name)
            node_id = _short_id("tool")
            attrs = self._node_attrs_with_workspace(session_id, workspace_id, workspace_name)
            self._add_node(
                node_id,
                kind="tool_call",
                label=tool_name,
                tool_name=tool_name,
                args=_truncate(tool_args or {}, 400),
                **attrs,
            )
            self._add_edge(node_id, session_node, kind="belongs_to")
            user_node = self._pending_user_msgs.get(session_id)
            if user_node:
                self._add_edge(user_node, node_id, kind="triggered")
            self._pending_tool_calls[f"{session_id}:{tool_name}"] = node_id
            return node_id

    def record_tool_result(
        self,
        session_id: str,
        tool_name: str,
        result_text: str,
        agent_name: str = "agent",
        workspace_id: str | None = None,
        workspace_name: str | None = None,
    ) -> str:
        with self._lock:
            session_node = self.ensure_session(session_id, agent_name, workspace_id, workspace_name)
            node_id = _short_id("result")
            attrs = self._node_attrs_with_workspace(session_id, workspace_id, workspace_name)
            self._add_node(
                node_id,
                kind="tool_result",
                label=f"{tool_name} → result",
                tool_name=tool_name,
                text=_truncate(result_text, 400),
                **attrs,
            )
            self._add_edge(node_id, session_node, kind="belongs_to")
            call_id = self._pending_tool_calls.pop(f"{session_id}:{tool_name}", None)
            if call_id:
                self._add_edge(call_id, node_id, kind="returned")
            return node_id

    # ----- memory recall ----------------------------------------------------

    def recall(self, query: str, limit: int = 10, kinds: Iterable[str] | None = None) -> list[dict]:
        """Return the most recent nodes whose label/text/args match ``query``.

        Case-insensitive substring match. Kinds filter narrows the search to
        specific node types (e.g. only ``user_message`` and ``agent_message``).
        """

        needle = (query or "").strip().lower()
        allow = set(kinds) if kinds else None
        with self._lock:
            candidates = []
            for node in self._nodes.values():
                if allow and node.get("kind") not in allow:
                    continue
                haystack_parts = [
                    str(node.get("label", "")),
                    str(node.get("text", "")),
                    str(node.get("tool_name", "")),
                ]
                args = node.get("args")
                if args:
                    haystack_parts.append(str(args))
                haystack = " ".join(haystack_parts).lower()
                if not needle or needle in haystack:
                    candidates.append(node)
            candidates.sort(key=lambda n: n.get("created_at", 0), reverse=True)
            return candidates[:limit]

    def session_summary(self, session_id: str | None = None, limit: int = 30) -> dict:
        """Compact summary of the most recent session activity."""

        with self._lock:
            if session_id is None:
                session_id = next(iter(self._session_nodes), None)
            nodes = [
                node
                for node in self._nodes.values()
                if node.get("session_id") == session_id
            ]
            nodes.sort(key=lambda n: n.get("created_at", 0), reverse=True)
            return {
                "session_id": session_id,
                "total": len(nodes),
                "recent": nodes[:limit],
            }

    # ----- snapshots --------------------------------------------------------

    def snapshot(self, event_limit: int = 50) -> dict:
        with self._lock:
            nodes = list(self._nodes.values())
            edges = list(self._edges)
            recent = list(self._events)[-event_limit:]
            return {
                "nodes": nodes,
                "edges": edges,
                "recent_events": recent,
                "stats": self._stats_locked(),
                "sessions": list(self._session_nodes.keys()),
            }

    def stats(self) -> dict:
        with self._lock:
            return self._stats_locked()

    def events_since(self, cursor: int = 0, limit: int = 200) -> dict:
        with self._lock:
            total = sum(1 for _ in self._events)
            if cursor < 0:
                cursor = 0
            slice_ = list(self._events)[cursor : cursor + limit]
            return {
                "events": slice_,
                "cursor": cursor + len(slice_),
                "total": total,
            }

    def reset(self) -> None:
        with self._lock:
            self._nodes.clear()
            self._edges.clear()
            self._events.clear()
            self._session_nodes.clear()
            self._pending_tool_calls.clear()
            self._pending_user_msgs.clear()
        try:
            if self.events_file.exists():
                self.events_file.unlink()
        except OSError:
            logger.exception("failed to remove conversation events file")

    # ----- internals --------------------------------------------------------

    def _add_node(self, node_id: str, **attrs) -> None:
        node = {"id": node_id, "created_at": time.time(), **attrs}
        self._nodes[node_id] = node
        self._record_event("node_added", node)

    def _add_edge(self, source: str, target: str, kind: str, **attrs) -> None:
        edge = {
            "id": _short_id("edge"),
            "source": source,
            "target": target,
            "kind": kind,
            "created_at": time.time(),
            **attrs,
        }
        self._edges.append(edge)
        self._record_event("edge_added", edge)

    def _record_event(self, event_type: str, payload: dict) -> None:
        event = {"type": event_type, "at": time.time(), "payload": payload}
        self._events.append(event)
        if self._persist:
            try:
                with self.events_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event, default=str) + "\n")
            except OSError:
                logger.exception("failed to persist conversation event")

    def _stats_locked(self) -> dict:
        kind_counts: dict[str, int] = {}
        for node in self._nodes.values():
            kind_counts[node["kind"]] = kind_counts.get(node["kind"], 0) + 1
        edge_counts: dict[str, int] = {}
        for edge in self._edges:
            edge_counts[edge["kind"]] = edge_counts.get(edge["kind"], 0) + 1
        return {
            "nodes": len(self._nodes),
            "edges": len(self._edges),
            "events": len(self._events),
            "sessions": len(self._session_nodes),
            "node_kinds": kind_counts,
            "edge_kinds": edge_counts,
        }


_graph = ConversationGraph()


def get_graph() -> ConversationGraph:
    return _graph


# ----- convenience helpers for extensions -----------------------------------


def resolve_session_id(agent) -> str:
    """Best-effort: derive a stable session id from an Agent Zero agent."""

    if agent is None:
        return "no-agent"
    for attr in ("context", "agent_context"):
        ctx = getattr(agent, attr, None)
        if ctx is None:
            continue
        for name in ("id", "chat_id", "session_id"):
            value = getattr(ctx, name, None)
            if value:
                return str(value)
    return getattr(agent, "agent_name", "agent") or "agent"


def resolve_agent_name(agent) -> str:
    if agent is None:
        return "agent"
    return getattr(agent, "agent_name", "agent") or "agent"


def resolve_active_workspace() -> tuple[str | None, str | None]:
    """Best-effort: return (workspace_id, workspace_name) for the currently
    active Graphify workspace, or (None, None) if unavailable."""

    try:
        from usr.plugins.graphify.helpers.workspaces import default_store

        ws = default_store().get_active_workspace()
    except Exception:
        return None, None
    if not ws:
        return None, None
    return ws.get("id") or None, ws.get("name") or None


def iter_recent_events(limit: int = 50) -> Iterable[dict]:
    return list(_graph.events_since(cursor=max(0, len(_graph._events) - limit)).get("events", []))
