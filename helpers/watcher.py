"""Per-workspace filesystem watcher with debounced rebuilds."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    _WATCHDOG_AVAILABLE = True
except ImportError:  # pragma: no cover - watchdog is a runtime dependency
    FileSystemEventHandler = object  # type: ignore
    Observer = None  # type: ignore
    _WATCHDOG_AVAILABLE = False

logger = logging.getLogger(__name__)


def is_available() -> bool:
    return _WATCHDOG_AVAILABLE


class _DebouncedHandler(FileSystemEventHandler):  # type: ignore[misc]
    def __init__(self, callback: Callable[[], None], delay: float = 2.0):
        super().__init__()
        self._callback = callback
        self._delay = delay
        self._timer: threading.Timer | None = None
        self._lock = threading.Lock()

    def _schedule(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(self._delay, self._fire)
            self._timer.daemon = True
            self._timer.start()

    def _fire(self) -> None:
        try:
            self._callback()
        except Exception:
            logger.exception("graphify watcher callback failed")

    def cancel(self) -> None:
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None

    def on_any_event(self, event):  # type: ignore[override]
        if getattr(event, "is_directory", False):
            return
        src = getattr(event, "src_path", "") or ""
        if "__pycache__" in src or src.endswith(".pyc"):
            return
        self._schedule()


class WorkspaceWatcher:
    """Lightweight filesystem watcher for a single graphify workspace."""

    def __init__(self, workspace_id: str, source_path: str | Path, rebuild: Callable[[], None], delay: float = 2.0):
        self.workspace_id = workspace_id
        self.source_path = str(Path(source_path).resolve())
        self._rebuild = rebuild
        self._delay = delay
        self._observer: Observer | None = None  # type: ignore
        self._handler: _DebouncedHandler | None = None

    def start(self) -> bool:
        if not _WATCHDOG_AVAILABLE or Observer is None:
            return False
        if self._observer is not None:
            return True
        if not Path(self.source_path).is_dir():
            return False

        handler = _DebouncedHandler(self._rebuild, delay=self._delay)
        observer = Observer()
        observer.schedule(handler, self.source_path, recursive=True)
        observer.daemon = True
        observer.start()
        self._observer = observer
        self._handler = handler
        return True

    def stop(self) -> None:
        if self._handler is not None:
            self._handler.cancel()
            self._handler = None
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=5)
            except Exception:
                logger.exception("graphify observer stop failed")
            self._observer = None

    @property
    def running(self) -> bool:
        return self._observer is not None


class WatcherRegistry:
    """Process-wide registry keeping watchers alive across API requests."""

    def __init__(self) -> None:
        self._watchers: dict[str, WorkspaceWatcher] = {}
        self._lock = threading.Lock()

    def start(self, workspace_id: str, source_path: str | Path, rebuild: Callable[[], None]) -> bool:
        with self._lock:
            existing = self._watchers.get(workspace_id)
            if existing and existing.running:
                return True
            watcher = WorkspaceWatcher(workspace_id, source_path, rebuild)
            if not watcher.start():
                return False
            self._watchers[workspace_id] = watcher
            return True

    def stop(self, workspace_id: str) -> bool:
        with self._lock:
            watcher = self._watchers.pop(workspace_id, None)
        if watcher is None:
            return False
        watcher.stop()
        return True

    def stop_all(self) -> None:
        with self._lock:
            watchers = list(self._watchers.values())
            self._watchers.clear()
        for watcher in watchers:
            watcher.stop()

    def is_running(self, workspace_id: str) -> bool:
        with self._lock:
            watcher = self._watchers.get(workspace_id)
            return watcher is not None and watcher.running

    def active_ids(self) -> list[str]:
        with self._lock:
            return [wid for wid, watcher in self._watchers.items() if watcher.running]


_registry = WatcherRegistry()


def get_registry() -> WatcherRegistry:
    return _registry
