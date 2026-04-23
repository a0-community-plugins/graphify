"""Build orchestration, workspace health, and query helpers for Graphify."""

from __future__ import annotations

import ast
import datetime as dt
import importlib.util
import logging
import posixpath
import re
from pathlib import Path

from usr.plugins.graphify.core.graphify_runtime.analyze import summarize_graph
from usr.plugins.graphify.core.graphify_runtime.build import build_graph
from usr.plugins.graphify.core.graphify_runtime.detect import collect_files
from usr.plugins.graphify.core.graphify_runtime.export import export_graph_json
from usr.plugins.graphify.core.graphify_runtime.report import render_report
from usr.plugins.graphify.helpers.status import (
    PHASE_BUILDING,
    PHASE_DETECTING,
    PHASE_EXPORTING,
    PHASE_READY,
    phase_failure,
)

logger = logging.getLogger(__name__)

CAPABILITY_MODULES: dict[str, tuple[str, ...]] = {
    "enriched": ("pypdf", "PIL"),
    "media": ("whisper",),
}

JS_EXTENSIONS = {".js", ".jsx", ".ts", ".tsx"}
PYTHON_EXTENSIONS = {".py"}
MAX_SEMANTIC_FILE_BYTES = 256_000
PROGRESS_UPDATE_INTERVAL = 250

_IMPORT_RE = re.compile(
    r"""(?mx)
    ^\s*import\s+(?:type\s+)?(?:[\w*\s{},]+?\s+from\s+)?["']([^"']+)["']
    """
)
_EXPORT_FROM_RE = re.compile(
    r"""(?mx)
    ^\s*export\s+(?:type\s+)?[\w*\s{},]+\s+from\s+["']([^"']+)["']
    """
)
_REQUIRE_RE = re.compile(r"""require\(\s*["']([^"']+)["']\s*\)""")


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def detect_capabilities() -> dict[str, bool]:
    """Report which capability tiers the current runtime supports."""

    capabilities: dict[str, bool] = {"base": True}
    for tier, modules in CAPABILITY_MODULES.items():
        capabilities[tier] = all(_module_available(name) for name in modules)
    return capabilities


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _default_stats() -> dict:
    return {
        "nodes": 0,
        "edges": 0,
        "density": 0.0,
        "node_kinds": {},
        "edge_kinds": {},
    }


def _default_build_progress() -> dict:
    return {
        "phase": "idle",
        "message": "",
        "total_files": 0,
        "processed_files": 0,
        "started_at": "",
        "updated_at": "",
        "duration_seconds": 0.0,
    }


def _status_label(health_state: str, workspace: dict) -> str:
    labels = {
        "source_missing": "source missing",
        "source_invalid": "source invalid",
        "build_failed": "build failed",
        "building": workspace.get("status") or "building",
        "artifacts_missing": "artifacts missing",
        "unbuilt": "unbuilt",
        "ready": workspace.get("status") or PHASE_READY,
    }
    return labels.get(health_state, workspace.get("status") or "idle")


def describe_workspace_health(workspace: dict | None) -> dict:
    """Return a user-facing health summary for a workspace record."""

    if workspace is None:
        return {
            "state": "missing",
            "message": "No workspace selected.",
            "source_ok": False,
            "source_state": "missing",
            "graph_available": False,
            "report_available": False,
        }

    source_raw = str(workspace.get("source_path") or "").strip()
    source_state = "unknown"
    source_ok = True
    source_message = ""
    if source_raw:
        source_path = Path(source_raw).expanduser()
        if not source_path.exists():
            source_ok = False
            source_state = "missing"
            source_message = f"Source path does not exist: {source_path}"
        elif not source_path.is_dir():
            source_ok = False
            source_state = "not_directory"
            source_message = f"Source path is not a directory: {source_path}"
        else:
            source_state = "ok"

    artifacts = workspace.get("artifacts") or {}
    graph_path = artifacts.get("graph_json")
    report_path = artifacts.get("graph_report")
    graph_available = bool(graph_path and Path(graph_path).exists())
    report_available = bool(report_path and Path(report_path).exists())
    status = str(workspace.get("status") or "")
    last_error = workspace.get("last_error") or {}
    build_progress = {**_default_build_progress(), **(workspace.get("build_progress") or {})}

    if source_raw and not source_ok:
        state = "source_missing" if source_state == "missing" else "source_invalid"
        message = source_message
    elif status in {PHASE_DETECTING, PHASE_BUILDING, PHASE_EXPORTING}:
        state = "building"
        message = build_progress.get("message") or f"Workspace is {status}."
    elif status.endswith("_failed"):
        state = "build_failed"
        message = str(last_error.get("message") or "Last graph build failed.")
    elif not artifacts and not source_raw and status == PHASE_READY:
        state = "ready"
        message = "Workspace is ready."
    elif not artifacts:
        state = "unbuilt" if status in {"", "idle"} else "artifacts_missing"
        message = (
            "Workspace has not been built yet."
            if state == "unbuilt"
            else "Workspace artifacts are missing. Rebuild the workspace."
        )
    elif not graph_available or not report_available:
        state = "artifacts_missing"
        message = "Workspace artifacts are missing. Rebuild the workspace."
    else:
        state = "ready"
        message = "Workspace is ready."

    return {
        "state": state,
        "message": message,
        "source_ok": source_ok,
        "source_state": source_state,
        "graph_available": graph_available,
        "report_available": report_available,
        "build_progress": build_progress,
        "display_status": _status_label(state, workspace),
    }


def decorate_workspace(workspace: dict | None, watching: bool = False) -> dict | None:
    if workspace is None:
        return None
    decorated = dict(workspace)
    decorated["watching"] = bool(watching)
    decorated["stats"] = {**_default_stats(), **(workspace.get("stats") or {})}
    decorated["build_progress"] = {
        **_default_build_progress(),
        **(workspace.get("build_progress") or {}),
    }
    decorated["health"] = describe_workspace_health(workspace)
    decorated["display_status"] = decorated["health"]["display_status"]
    return decorated


def _artifact_error(workspace: dict, health: dict, artifact_name: str) -> dict:
    status = str(workspace.get("status") or "")
    artifacts = workspace.get("artifacts") or {}
    last_error = workspace.get("last_error") or {}

    if status in {PHASE_DETECTING, PHASE_BUILDING, PHASE_EXPORTING}:
        reason = "building"
        message = health.get("message") or f"Workspace build is still running. {artifact_name.capitalize()} are not ready yet."
    elif status.endswith("_failed"):
        reason = "build_failed"
        message = str(last_error.get("message") or f"{artifact_name} unavailable because the last build failed.")
    elif not artifacts:
        reason = "unbuilt" if status in {"", "idle"} else "artifacts_missing"
        message = (
            f"Build the active workspace to generate {artifact_name}."
            if reason == "unbuilt"
            else f"{artifact_name.capitalize()} artifacts are missing. Rebuild the workspace."
        )
    else:
        reason = "artifacts_missing"
        message = f"{artifact_name.capitalize()} artifacts are missing. Rebuild the workspace."

    return {
        "ok": False,
        "reason": reason,
        "error": message,
        "workspace_health": health,
    }


def require_workspace_artifact(workspace: dict, artifact_key: str, artifact_name: str) -> tuple[Path | None, dict, dict | None]:
    """Return an artifact path plus workspace health or an API-ready error payload."""

    health = describe_workspace_health(workspace)
    artifact_path = (workspace.get("artifacts") or {}).get(artifact_key)
    if artifact_path and Path(artifact_path).exists():
        return Path(artifact_path), health, None
    return None, health, _artifact_error(workspace, health, artifact_name)


def _module_name_for_python(relative_path: Path) -> str | None:
    if relative_path.suffix not in PYTHON_EXTENSIONS:
        return None
    if relative_path.name == "__init__.py":
        parts = list(relative_path.parent.parts)
    else:
        parts = list(relative_path.with_suffix("").parts)
    parts = [part for part in parts if part not in {"."}]
    return ".".join(parts) if parts else None


def _build_python_module_index(relative_files: list[Path]) -> dict[str, str]:
    index: dict[str, str] = {}
    for relative_path in relative_files:
        module_name = _module_name_for_python(relative_path)
        if module_name:
            index[module_name] = f"file:{relative_path.as_posix()}"
    return index


def _current_python_package(relative_path: Path) -> str:
    module_name = _module_name_for_python(relative_path) or ""
    if relative_path.name == "__init__.py":
        return module_name
    if "." not in module_name:
        return ""
    return module_name.rsplit(".", 1)[0]


def _resolve_python_target(module_index: dict[str, str], current_path: Path, module: str | None, alias_name: str | None, level: int) -> str | None:
    package = _current_python_package(current_path)
    base_parts = [part for part in package.split(".") if part]
    if level > 0:
        base_parts = base_parts[: max(0, len(base_parts) - (level - 1))]
    base = ".".join(base_parts)

    candidates: list[str] = []
    if module:
        if level > 0 and base:
            candidates.append(f"{base}.{module}")
        elif level > 0:
            candidates.append(module)
        else:
            candidates.append(module)
    elif level > 0 and base:
        candidates.append(base)

    if alias_name:
        alias_candidates: list[str] = []
        for candidate in list(candidates):
            alias_candidates.append(f"{candidate}.{alias_name}")
        if level > 0 and base:
            alias_candidates.append(f"{base}.{alias_name}")
        candidates = alias_candidates + candidates + [alias_name]

    seen: set[str] = set()
    for candidate in candidates:
        if not candidate or candidate in seen:
            continue
        seen.add(candidate)
        target_id = module_index.get(candidate)
        if target_id:
            return target_id
    return None


def _parse_python_edges(relative_path: Path, source_id: str, source_text: str, module_index: dict[str, str]) -> list[dict]:
    try:
        tree = ast.parse(source_text)
    except SyntaxError:
        return []

    edges: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                target_id = _resolve_python_target(module_index, relative_path, alias.name, None, 0)
                if target_id and target_id != source_id:
                    key = (source_id, target_id, "imports")
                    if key in seen:
                        continue
                    seen.add(key)
                    edges.append(
                        {
                            "source": source_id,
                            "target": target_id,
                            "kind": "imports",
                            "relationship": "imports",
                            "specifier": alias.name,
                        }
                    )
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                target_id = _resolve_python_target(
                    module_index,
                    relative_path,
                    node.module,
                    alias.name,
                    int(node.level or 0),
                )
                if target_id and target_id != source_id:
                    key = (source_id, target_id, "imports")
                    if key in seen:
                        continue
                    seen.add(key)
                    edges.append(
                        {
                            "source": source_id,
                            "target": target_id,
                            "kind": "imports",
                            "relationship": "imports",
                            "specifier": f"{'.' * int(node.level or 0)}{node.module or ''}",
                        }
                    )
    return edges


def _resolve_js_spec(relative_path: Path, spec: str, file_index: dict[str, str]) -> str | None:
    if not spec.startswith("."):
        return None

    base_text = posixpath.normpath((relative_path.parent / spec).as_posix())
    candidates = [base_text]
    if Path(base_text).suffix:
        pass
    else:
        for suffix in sorted(JS_EXTENSIONS):
            candidates.append(f"{base_text}{suffix}")
            candidates.append(f"{base_text}/index{suffix}")

    seen: set[str] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        target_id = file_index.get(candidate)
        if target_id:
            return target_id
    return None


def _parse_js_edges(relative_path: Path, source_id: str, source_text: str, file_index: dict[str, str]) -> list[dict]:
    edges: list[dict] = []
    seen: set[tuple[str, str, str]] = set()

    def _append(spec: str, kind: str) -> None:
        target_id = _resolve_js_spec(relative_path, spec, file_index)
        if not target_id or target_id == source_id:
            return
        key = (source_id, target_id, kind)
        if key in seen:
            return
        seen.add(key)
        edges.append(
            {
                "source": source_id,
                "target": target_id,
                "kind": kind,
                "relationship": kind,
                "specifier": spec,
            }
        )

    for spec in _IMPORT_RE.findall(source_text):
        _append(spec, "imports")
    for spec in _REQUIRE_RE.findall(source_text):
        _append(spec, "imports")
    for spec in _EXPORT_FROM_RE.findall(source_text):
        _append(spec, "references")

    return edges

def _build_graph_payload(
    source: Path,
    files: list[Path],
    progress_callback=None,
    workspace: dict | None = None,
) -> tuple[list[dict], list[dict]]:
    relative_files = [path.relative_to(source) for path in files]
    nodes: list[dict] = []
    edges: list[dict] = []
    directory_set = {Path(".")}
    for relative_path in relative_files:
        directory_set.add(relative_path.parent)
        directory_set.update(parent for parent in relative_path.parents if parent != Path("."))

    for directory in sorted(directory_set, key=lambda value: (len(value.parts), value.as_posix())):
        rel_path = directory.as_posix() if directory != Path(".") else "."
        absolute_path = source if directory == Path(".") else source / directory
        nodes.append(
            {
                "id": f"dir:{rel_path}",
                "label": source.name if directory == Path(".") else directory.name,
                "kind": "directory",
                "path": rel_path,
                "absolute_path": str(absolute_path),
            }
        )
        if directory != Path("."):
            parent = directory.parent if directory.parent != Path("") else Path(".")
            parent_rel = parent.as_posix() if parent != Path(".") else "."
            edges.append(
                {
                    "source": f"dir:{parent_rel}",
                    "target": f"dir:{rel_path}",
                    "kind": "contains",
                    "relationship": "contains",
                }
            )

    for relative_path, absolute_path in zip(relative_files, files):
        rel_text = relative_path.as_posix()
        node = {
            "id": f"file:{rel_text}",
            "label": absolute_path.name,
            "kind": "file",
            "path": rel_text,
            "absolute_path": str(absolute_path),
            "extension": absolute_path.suffix.lower(),
        }
        module_name = _module_name_for_python(relative_path)
        if module_name:
            node["module"] = module_name
        nodes.append(node)
        parent = relative_path.parent if relative_path.parent != Path("") else Path(".")
        parent_rel = parent.as_posix() if parent != Path(".") else "."
        edges.append(
            {
                "source": f"dir:{parent_rel}",
                "target": f"file:{rel_text}",
                "kind": "contains",
                "relationship": "contains",
            }
        )

    python_index = _build_python_module_index(relative_files)
    js_index = {
        relative_path.as_posix(): f"file:{relative_path.as_posix()}"
        for relative_path in relative_files
        if Path(relative_path).suffix.lower() in JS_EXTENSIONS
    }

    seen_edges = {(edge["source"], edge["target"], edge["kind"]) for edge in edges}
    last_progress_emit = 0
    for index, (relative_path, absolute_path) in enumerate(zip(relative_files, files), start=1):
        suffix = absolute_path.suffix.lower()
        if absolute_path.stat().st_size > MAX_SEMANTIC_FILE_BYTES:
            source_text = ""
        else:
            source_text = absolute_path.read_text(encoding="utf-8", errors="ignore")
        source_id = f"file:{relative_path.as_posix()}"
        semantic_edges: list[dict] = []
        if suffix in PYTHON_EXTENSIONS:
            semantic_edges = _parse_python_edges(relative_path, source_id, source_text, python_index)
        elif suffix in JS_EXTENSIONS:
            semantic_edges = _parse_js_edges(relative_path, source_id, source_text, js_index)

        for edge in semantic_edges:
            key = (edge["source"], edge["target"], edge["kind"])
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append(edge)

        if progress_callback and workspace is not None:
            if index - last_progress_emit >= PROGRESS_UPDATE_INTERVAL:
                last_progress_emit = index
                _emit_progress(
                    workspace,
                    PHASE_BUILDING,
                    progress_callback,
                    total_files=len(files),
                    processed_files=index,
                    message=f"Indexing {index:,} / {len(files):,} files...",
                )

    return nodes, edges


def _emit_progress(workspace: dict, phase: str, progress_callback=None, **updates) -> None:
    progress = {
        **_default_build_progress(),
        **(workspace.get("build_progress") or {}),
        **updates,
    }
    progress["phase"] = phase
    progress["updated_at"] = _now_iso()
    started_at = progress.get("started_at")
    if started_at:
        try:
            started = dt.datetime.fromisoformat(started_at)
            progress["duration_seconds"] = round(
                (dt.datetime.now(dt.timezone.utc) - started).total_seconds(),
                1,
            )
        except ValueError:
            progress["duration_seconds"] = 0.0
    workspace["build_progress"] = progress
    workspace["status"] = phase
    if progress_callback:
        progress_callback(workspace)


def load_workspace_graph(workspace: dict):
    """Reconstruct an in-memory graph from a workspace's ``graph.json`` artifact."""

    import json

    artifact = (workspace.get("artifacts") or {}).get("graph_json")
    if not artifact:
        raise FileNotFoundError(
            f"workspace {workspace.get('id')!r} has no graph.json artifact"
        )
    payload = json.loads(Path(artifact).read_text())
    return build_graph(payload.get("nodes", []), payload.get("edges", []))


def query_workspace_graph(workspace: dict, query: str, limit: int = 20) -> list[dict]:
    """Return graph nodes matching ``query`` across labels, ids, paths, and metadata."""

    graph = load_workspace_graph(workspace)
    needle = query.lower()
    results: list[dict] = []
    for node_id, data in graph.nodes(data=True):
        field_values = {
            "id": node_id,
            "label": str(data.get("label", "")),
            "path": str(data.get("path", "")),
            "module": str(data.get("module", "")),
            "kind": str(data.get("kind", "")),
            "absolute_path": str(data.get("absolute_path", "")),
        }
        matched_fields = [
            field
            for field, value in field_values.items()
            if value and needle in value.lower()
        ]
        if not matched_fields:
            continue
        results.append(
            {
                "id": node_id,
                "label": str(data.get("label", node_id)),
                "kind": data.get("kind", "node"),
                "path": data.get("path", ""),
                "module": data.get("module", ""),
                "description": data.get("module") or data.get("path") or node_id,
                "matched_fields": matched_fields,
            }
        )
        if len(results) >= max(1, int(limit)):
            break
    return results


def build_workspace_graph(workspace: dict, capabilities: dict[str, bool], progress_callback=None) -> dict:
    """Build the graph for ``workspace`` and persist artifacts on disk."""

    source = Path(workspace["source_path"])
    output = Path(workspace["output_path"])
    output.mkdir(parents=True, exist_ok=True)

    workspace["last_build_at"] = _now_iso()
    current_phase = PHASE_DETECTING
    workspace["build_progress"] = {
        **_default_build_progress(),
        "phase": current_phase,
        "message": "Scanning source tree...",
        "started_at": workspace["last_build_at"],
        "updated_at": workspace["last_build_at"],
    }
    _emit_progress(workspace, current_phase, progress_callback, message="Scanning source tree...")

    try:
        files = collect_files(source)
        _emit_progress(
            workspace,
            current_phase,
            progress_callback,
            total_files=len(files),
            processed_files=0,
            message=f"Discovered {len(files):,} supported files. Preparing graph...",
        )

        current_phase = PHASE_BUILDING
        _emit_progress(
            workspace,
            current_phase,
            progress_callback,
            total_files=len(files),
            processed_files=0,
            message=f"Indexing 0 / {len(files):,} files...",
        )
        nodes, edges = _build_graph_payload(
            source.resolve(),
            files,
            progress_callback=progress_callback,
            workspace=workspace,
        )
        graph = build_graph(nodes, edges)

        current_phase = PHASE_EXPORTING
        _emit_progress(
            workspace,
            current_phase,
            progress_callback,
            total_files=len(files),
            processed_files=len(files),
            message="Writing graph artifacts...",
        )
        graph_json = export_graph_json(nodes, edges, output / "graph.json")
        graph_report = output / "GRAPH_REPORT.md"
        graph_report.write_text(render_report(graph))

        workspace["status"] = PHASE_READY
        workspace["modalities"] = sorted(
            tier for tier, enabled in capabilities.items() if enabled
        )
        workspace["artifacts"] = {
            "graph_json": str(graph_json),
            "graph_report": str(graph_report),
        }
        workspace["stats"] = summarize_graph(graph)
        workspace["last_success_at"] = workspace["last_build_at"]
        workspace["last_error"] = {}
        workspace["build_progress"] = {
            **workspace.get("build_progress", {}),
            "phase": PHASE_READY,
            "message": (
                f"Build complete: {workspace['stats']['nodes']:,} nodes, "
                f"{workspace['stats']['edges']:,} edges."
            ),
            "total_files": len(files),
            "processed_files": len(files),
            "updated_at": _now_iso(),
        }
        if progress_callback:
            progress_callback(workspace)
    except Exception as exc:
        failure = phase_failure(current_phase)
        workspace["status"] = failure
        workspace["last_error"] = {"phase": failure, "message": str(exc)}
        workspace["build_progress"] = {
            **_default_build_progress(),
            **(workspace.get("build_progress") or {}),
            "phase": failure,
            "message": str(exc),
            "updated_at": _now_iso(),
        }
        if progress_callback:
            progress_callback(workspace)
        logger.exception(
            "graphify build failed",
            extra={"workspace_id": workspace.get("id"), "phase": failure},
        )
        raise

    return workspace
