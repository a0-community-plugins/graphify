"""Background build registry for graphify workspace builds."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


class BuildRegistry:
    """Process-wide registry that runs one build thread per workspace."""

    def __init__(self) -> None:
        self._threads: dict[str, threading.Thread] = {}
        self._lock = threading.Lock()

    def start(
        self,
        workspace: dict,
        build_fn: Callable[[dict, Callable[[dict], None]], dict],
        persist_fn: Callable[[dict], dict],
    ) -> dict:
        workspace_id = workspace["id"]
        with self._lock:
            existing = self._threads.get(workspace_id)
            if existing and existing.is_alive():
                return {
                    "started": False,
                    "workspace": dict(workspace),
                    "build_state": "running",
                }

            thread = threading.Thread(
                target=self._run_build,
                args=(workspace_id, workspace, build_fn, persist_fn),
                daemon=True,
                name=f"graphify-build-{workspace_id}",
            )
            self._threads[workspace_id] = thread
            thread.start()

        return {
            "started": True,
            "workspace": dict(workspace),
            "build_state": "running",
        }

    def _run_build(
        self,
        workspace_id: str,
        workspace: dict,
        build_fn: Callable[[dict, Callable[[dict], None]], dict],
        persist_fn: Callable[[dict], dict],
    ) -> None:
        def _persist(updated_workspace: dict) -> None:
            persist_fn(updated_workspace)

        try:
            updated = build_fn(workspace, _persist)
            persist_fn(updated)
        except Exception:
            logger.exception("graphify background build failed for %s", workspace_id)
            persist_fn(workspace)
        finally:
            with self._lock:
                existing = self._threads.get(workspace_id)
                if existing is threading.current_thread():
                    self._threads.pop(workspace_id, None)

    def is_running(self, workspace_id: str) -> bool:
        with self._lock:
            thread = self._threads.get(workspace_id)
            return bool(thread and thread.is_alive())


_registry = BuildRegistry()


def get_registry() -> BuildRegistry:
    return _registry
