import { createStore } from "/js/AlpineStore.js";
import * as API from "/js/api.js";
import { createGraphViz } from "/usr/plugins/graphify/webui/graphify-graph-viz.js";

const POLL_INTERVAL_MS = 3000;

const STATE = {
  tabs: [
    { id: "live", label: "Live", icon: "sensors" },
    { id: "workspaces", label: "Projects", icon: "inventory_2" },
    { id: "search", label: "Search", icon: "search" },
    { id: "report", label: "Report", icon: "description" },
    { id: "graph", label: "Graph", icon: "schema" },
  ],
  activeTab: "live",

  conversationStats: {
    nodes: 0,
    edges: 0,
    events: 0,
    sessions: 0,
    node_kinds: {},
    edge_kinds: {},
  },
  conversationEvents: [],

  graphNodes: [],
  graphEdges: [],
  graphTruncated: false,
  graphSelectedId: "",
  graphLaneOrder: ["session", "user_message", "tool_call", "tool_result", "agent_message"],
  _graphPositions: {},
  _graphVersion: 0,

  // --- Graph filter state ---
  graphFilters: {
    workspaceId: "__all__",    // workspace_id or "__all__" / "__none__"
    sessionId: "__all__",       // session_id or "__all__"
    kinds: {                    // multi-select toggles; all on by default
      session: true,
      user_message: true,
      agent_message: true,
      tool_call: true,
      tool_result: true,
      memory_reference: true,
    },
    toolName: "__all__",        // tool_name or "__all__"
    text: "",                   // substring over label/text/args
    timeWindow: "all",          // "5m" | "15m" | "1h" | "all"
  },
  graphFiltersOpen: true,

  workspaces: [],
  activeId: "",
  activeWorkspace: null,
  activeStatus: "",
  activeStats: { nodes: 0, edges: 0, density: 0, node_kinds: {}, edge_kinds: {} },
  isWatching: false,

  capabilities: { base: false, enriched: false, media: false },
  report: "",
  reportState: "idle",
  reportMessage: "",
  query: "",
  results: [],
  searchState: "idle",
  searchMessage: "Run a query to explore graph nodes.",
  searchWorkspaceId: "",

  newName: "",
  newPath: "",
  pathSuggestions: [],

  pickerOpen: false,
  pickerPath: "/a0",
  pickerParent: "",
  pickerEntries: [],
  pickerError: "",
  pickerFilter: "",
  pickerEdit: false,

  get pickerCrumbs() {
    const path = this.pickerPath || "/";
    if (path === "/") return [{ label: "/", path: "/" }];
    const segments = path.split("/").filter(Boolean);
    const crumbs = [{ label: "/", path: "/" }];
    let acc = "";
    for (const seg of segments) {
      acc += "/" + seg;
      crumbs.push({ label: seg, path: acc });
    }
    return crumbs;
  },

  get pickerFilteredEntries() {
    const needle = (this.pickerFilter || "").toLowerCase();
    if (!needle) return this.pickerEntries;
    return this.pickerEntries.filter((entry) =>
      entry.name.toLowerCase().includes(needle)
    );
  },

  errorMessage: "",

  _opened: false,
  _pollTimer: null,

  get canCreate() {
    return Boolean(this.newName && this.newPath);
  },

  async onOpen() {
    if (this._opened) return;
    this._opened = true;
    await Promise.all([
      this.refresh(),
      this.loadSuggestions(),
      this.refreshConversation(true),
    ]);
    this._startPolling();
  },

  cleanup() {
    this._opened = false;
    this.errorMessage = "";
    this._stopPolling();
  },

  _startPolling() {
    this._stopPolling();
    this._pollTimer = setInterval(() => {
      if (!this._opened) return;
      this.refresh(true).catch(() => {});
      this.refreshConversation(true).catch(() => {});
      if (this.activeTab === "graph") {
        this.refreshGraph(true).catch(() => {});
      }
    }, POLL_INTERVAL_MS);
  },

  async refreshConversation(silent = false) {
    try {
      const result = await call("conversation_stats", { recent_limit: 40 });
      if (result.ok) {
        this.conversationStats = result.stats || this.conversationStats;
        this.conversationEvents = result.recent_events || [];
      }
    } catch (err) {
      if (!silent) this.errorMessage = err.message || String(err);
    }
    if (this.activeTab === "graph") {
      await this.refreshGraph(true).catch(() => {});
    }
  },

  async refreshGraph(silent = false) {
    try {
      const result = await call("conversation_snapshot", { node_limit: 300 });
      if (result.ok) {
        const prevIds = new Set(this.graphNodes.map((n) => n.id));
        this.graphNodes = result.nodes || [];
        this.graphEdges = result.edges || [];
        this.graphTruncated = Boolean(result.truncated);
        const newIds = new Set(this.graphNodes.map((n) => n.id));
        const added = [...newIds].filter((id) => !prevIds.has(id));
        // drop stale positions
        for (const id of Object.keys(this._graphPositions)) {
          if (!newIds.has(id)) delete this._graphPositions[id];
        }
        this._simulateLayout(added);
        this._graphVersion++;
        this._pushGraph();
      }
    } catch (err) {
      if (!silent) this.errorMessage = err.message || String(err);
    }
  },

  _simulateLayout(addedIds = []) {
    const nodes = this.graphNodes;
    const edges = this.graphEdges;
    if (!nodes.length) return;

    const W = 820;
    const H = 460;
    const isFirstRun = Object.keys(this._graphPositions).length === 0;

    // No new nodes and layout already computed: leave positions alone so the
    // graph stays stable across polling. Poll still refreshes node/edge data.
    if (!isFirstRun && !addedIds.length) return;

    // seed positions: keep existing, randomize new
    for (const node of nodes) {
      if (this._graphPositions[node.id]) continue;
      // cluster seeds by kind so initial layout isn't chaos
      const laneSeed = this.graphLaneOrder.indexOf(node.kind);
      const seedX = W / 2 + (Math.random() - 0.5) * 120;
      const seedY = (isFirstRun && laneSeed >= 0)
        ? 60 + laneSeed * ((H - 120) / Math.max(1, this.graphLaneOrder.length - 1)) + (Math.random() - 0.5) * 40
        : H / 2 + (Math.random() - 0.5) * 120;
      this._graphPositions[node.id] = { x: seedX, y: seedY, vx: 0, vy: 0 };
    }

    const pos = this._graphPositions;

    // tuning
    const linkDistance = 90;
    const linkStrength = 0.06;
    const repulsion = 2800;
    const centerStrength = 0.012;
    const damping = 0.82;
    const iterations = isFirstRun ? 400 : 180;

    for (let step = 0; step < iterations; step++) {
      // repulsion (O(n^2) — fine for <=300 nodes)
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const a = pos[nodes[i].id];
          const b = pos[nodes[j].id];
          let dx = b.x - a.x;
          let dy = b.y - a.y;
          let d2 = dx * dx + dy * dy;
          if (d2 < 0.01) {
            dx = Math.random() - 0.5;
            dy = Math.random() - 0.5;
            d2 = dx * dx + dy * dy + 0.01;
          }
          const d = Math.sqrt(d2);
          const force = repulsion / d2;
          const fx = (force * dx) / d;
          const fy = (force * dy) / d;
          a.vx -= fx;
          a.vy -= fy;
          b.vx += fx;
          b.vy += fy;
        }
      }

      // springs along edges
      for (const edge of edges) {
        const a = pos[edge.source];
        const b = pos[edge.target];
        if (!a || !b) continue;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const d = Math.sqrt(dx * dx + dy * dy) + 0.01;
        const force = (d - linkDistance) * linkStrength;
        const fx = (force * dx) / d;
        const fy = (force * dy) / d;
        a.vx += fx;
        a.vy += fy;
        b.vx -= fx;
        b.vy -= fy;
      }

      // center gravity + integrate
      for (const node of nodes) {
        const p = pos[node.id];
        p.vx += (W / 2 - p.x) * centerStrength;
        p.vy += (H / 2 - p.y) * centerStrength;
        p.vx *= damping;
        p.vy *= damping;
        p.x += p.vx;
        p.y += p.vy;
        // clamp to canvas with margin
        const m = 25;
        if (p.x < m) { p.x = m; p.vx *= -0.4; }
        if (p.x > W - m) { p.x = W - m; p.vx *= -0.4; }
        if (p.y < m) { p.y = m; p.vy *= -0.4; }
        if (p.y > H - m) { p.y = H - m; p.vy *= -0.4; }
      }
    }
  },

  relayoutGraph() {
    this._graphPositions = {};
    this._simulateLayout();
    this._graphVersion++;
    this._pushGraph();
  },

  selectGraphNode(id) {
    this.graphSelectedId = this.graphSelectedId === id ? "" : id;
    this._viz?.setSelected(this.graphSelectedId);
  },

  get graphLanes() {
    return this.graphLaneOrder.map((kind) => ({
      kind,
      label: kind.replace("_", " "),
    }));
  },

  // ---- filter derivations ----
  get graphWorkspaceOptions() {
    // collate workspace_id/name from nodes + from known workspaces, dedupe
    const seen = new Map();
    for (const node of this.graphNodes) {
      const id = node.workspace_id;
      if (!id) continue;
      if (!seen.has(id)) {
        seen.set(id, node.workspace_name || id);
      }
    }
    for (const ws of this.workspaces || []) {
      if (!seen.has(ws.id)) seen.set(ws.id, ws.name || ws.id);
    }
    return [...seen.entries()].map(([id, name]) => ({ id, name }));
  },

  get graphHasUntaggedNodes() {
    return this.graphNodes.some((n) => !n.workspace_id);
  },

  get graphSessionOptions() {
    const seen = new Map();
    for (const node of this.graphNodes) {
      const sid = node.session_id;
      if (!sid || seen.has(sid)) continue;
      // prefer the session node's label, fall back to sid
      if (node.kind === "session") {
        seen.set(sid, node.label || sid);
      } else if (!seen.has(sid)) {
        seen.set(sid, sid);
      }
    }
    // second pass: upgrade labels when we find a session node
    for (const node of this.graphNodes) {
      if (node.kind === "session" && node.session_id) {
        seen.set(node.session_id, node.label || node.session_id);
      }
    }
    return [...seen.entries()].map(([id, label]) => ({ id, label }));
  },

  get graphToolOptions() {
    const set = new Set();
    for (const node of this.graphNodes) {
      if (node.kind === "tool_call" && node.tool_name) set.add(node.tool_name);
    }
    return [...set].sort();
  },

  _graphTimeCutoff() {
    const windows = { "5m": 300, "15m": 900, "1h": 3600 };
    const span = windows[this.graphFilters.timeWindow];
    if (!span) return 0;
    return Date.now() / 1000 - span;
  },

  _nodeMatchesFilters(node) {
    const f = this.graphFilters;
    if (!f.kinds[node.kind]) return false;

    if (f.workspaceId === "__none__") {
      if (node.workspace_id) return false;
    } else if (f.workspaceId !== "__all__") {
      if (node.workspace_id !== f.workspaceId) return false;
    }

    if (f.sessionId !== "__all__") {
      if (node.session_id !== f.sessionId) return false;
    }

    if (f.toolName !== "__all__") {
      if ((node.kind === "tool_call" || node.kind === "tool_result")
          && node.tool_name !== f.toolName) {
        return false;
      }
      // non-tool nodes pass the tool filter so a session isn't hidden when
      // narrowing by tool — only tool_* nodes are gated.
    }

    const cutoff = this._graphTimeCutoff();
    if (cutoff && (node.created_at || 0) < cutoff) return false;

    const needle = (f.text || "").trim().toLowerCase();
    if (needle) {
      const hay = [
        node.label || "",
        node.text || "",
        node.tool_name || "",
        typeof node.args === "string" ? node.args : JSON.stringify(node.args || ""),
      ].join(" ").toLowerCase();
      if (!hay.includes(needle)) return false;
    }
    return true;
  },

  get graphFilteredNodes() {
    return this.graphNodes.filter((n) => this._nodeMatchesFilters(n));
  },

  get graphFilteredEdges() {
    const keep = new Set(this.graphFilteredNodes.map((n) => n.id));
    return this.graphEdges.filter((e) => keep.has(e.source) && keep.has(e.target));
  },

  get graphFilterCounts() {
    return {
      total: this.graphNodes.length,
      visible: this.graphFilteredNodes.length,
    };
  },

  get graphFiltersActive() {
    const f = this.graphFilters;
    if (f.workspaceId !== "__all__") return true;
    if (f.sessionId !== "__all__") return true;
    if (f.toolName !== "__all__") return true;
    if (f.timeWindow !== "all") return true;
    if ((f.text || "").trim()) return true;
    if (Object.values(f.kinds).some((v) => !v)) return true;
    return false;
  },

  setGraphKind(kind, enabled) {
    this.graphFilters.kinds[kind] = Boolean(enabled);
    this._pushGraph();
  },

  toggleGraphKind(kind) {
    this.graphFilters.kinds[kind] = !this.graphFilters.kinds[kind];
    this._pushGraph();
  },

  onGraphFilterChange() {
    // called by x-model listeners after a value changes
    this._pushGraph();
  },

  resetGraphFilters() {
    this.graphFilters = {
      workspaceId: "__all__",
      sessionId: "__all__",
      kinds: {
        session: true,
        user_message: true,
        agent_message: true,
        tool_call: true,
        tool_result: true,
        memory_reference: true,
      },
      toolName: "__all__",
      text: "",
      timeWindow: "all",
    };
    this._pushGraph();
  },

  _viz: null,

  mountGraph(container) {
    if (!container) return;
    if (this._viz) return; // already mounted
    this._viz = createGraphViz(container, this);
    this._pushGraph();
  },

  unmountGraph() {
    if (this._viz) {
      this._viz.destroy();
      this._viz = null;
    }
  },

  resetGraphView() {
    this._viz?.resetView();
  },

  _pushGraph() {
    if (!this._viz) return;
    this._viz.setData({
      nodes: this.graphFilteredNodes,
      edges: this.graphFilteredEdges,
      positions: this._graphPositions,
      selectedId: this.graphSelectedId,
    });
  },

  async resetConversation() {
    if (!window.confirm("Clear the live conversation graph?\n\nAll captured sessions, nodes, edges and the event log on disk will be removed. Source files are not touched.")) {
      return;
    }
    try {
      await call("conversation_reset");
      await this.refreshConversation(true);
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  _stopPolling() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  },

  async loadSuggestions() {
    try {
      const result = await call("path_suggestions");
      this.pathSuggestions = result?.suggestions || [];
    } catch (err) {
      this.pathSuggestions = [];
    }
  },

  async refresh(silent = false) {
    if (!silent) this.errorMessage = "";
    try {
      const [list, status] = await Promise.all([
        call("workspace_list"),
        call("workspace_status"),
      ]);
      this.workspaces = list.workspaces || [];

      const ws = status.workspace;
      if (ws) {
        this.activeWorkspace = ws;
        this.activeId = ws.id;
        this.activeStatus = ws.display_status || ws.status || "idle";
        this.activeStats = normalizeStats(ws.stats);
        this.isWatching = Boolean(ws.watching);
        this.capabilities = normalizeCapabilities(ws.modalities);
        await this.loadReport();
        this._syncSearchStateFromWorkspace();
      } else {
        this.activeWorkspace = null;
        this.activeId = "";
        this.activeStatus = "";
        this.activeStats = normalizeStats();
        this.isWatching = false;
        this.capabilities = { base: false, enriched: false, media: false };
        this.report = "";
        this.reportState = "no_workspace";
        this.reportMessage = "Select or create a workspace first.";
        this.results = [];
        this.searchState = "no_workspace";
        this.searchMessage = "Select or create a workspace first.";
        this.searchWorkspaceId = "";
      }
    } catch (err) {
      if (!silent) this.errorMessage = err.message || String(err);
    }
  },

  async deleteWorkspace(id, name) {
    if (!id) return;
    const label = name || id;
    if (!window.confirm(`Delete graph workspace "${label}"?\n\nThis removes the workspace record and its generated artifacts (graph.json, GRAPH_REPORT.md). Source files are not touched.`)) {
      return;
    }
    this.errorMessage = "";
    try {
      const result = await call("workspace_delete", { workspace_id: id });
      if (!result.ok) throw new Error(result.error || "delete failed");
      await this.refresh();
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  async selectWorkspace(id) {
    if (!id) return;
    try {
      await call("workspace_select", { workspace_id: id });
      await this.refresh();
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  async createWorkspace() {
    if (!this.canCreate) return;
    this.errorMessage = "";
    try {
      const result = await call("workspace_create", {
        name: this.newName,
        source_path: this.newPath,
      });
      if (!result.ok) throw new Error(result.error || "create failed");
      this.newName = "";
      this.newPath = "";
      await this.refresh();
      return result.workspace;
    } catch (err) {
      this.errorMessage = err.message || String(err);
      return null;
    }
  },

  async createAndBuild() {
    const workspace = await this.createWorkspace();
    if (!workspace) return;
    await this.buildActive();
    await this.startWatch();
  },

  async buildActive() {
    if (!this.activeId) return;
    this.errorMessage = "";
    try {
      const result = await call("workspace_build", { workspace_id: this.activeId });
      await this.refresh();
      if (!result.ok) {
        this.errorMessage = result.error || "build failed";
      }
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  async toggleWatch() {
    if (!this.activeId) return;
    if (this.isWatching) {
      await this.stopWatch();
    } else {
      await this.startWatch();
    }
  },

  async startWatch() {
    if (!this.activeId) return;
    try {
      const result = await call("watch_start", { workspace_id: this.activeId });
      if (!result.ok) throw new Error(result.error || "watch start failed");
      this.isWatching = true;
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  async stopWatch() {
    if (!this.activeId) return;
    try {
      await call("watch_stop", { workspace_id: this.activeId });
      this.isWatching = false;
    } catch (err) {
      this.errorMessage = err.message || String(err);
    }
  },

  async loadReport() {
    try {
      const result = await call("report");
      if (result.ok) {
        this.report = result.report || "";
        this.reportState = "ready";
        this.reportMessage = staleWorkspaceMessage(result.workspace_health);
        return;
      }
      this.report = "";
      this.reportState = result.reason || "empty";
      this.reportMessage = result.error || "Build the active workspace to generate a report.";
    } catch (err) {
      this.report = "";
      this.reportState = "error";
      this.reportMessage = err.message || String(err);
    }
  },

  async runQuery() {
    if (!this.query) return;
    this.errorMessage = "";
    try {
      const result = await call("graph_query", { query: this.query, limit: 25 });
      if (!result.ok) {
        this.results = [];
        this.searchState = result.reason || "error";
        this.searchMessage = result.error || "query failed";
        this.searchWorkspaceId = this.activeId || "";
        return;
      }
      this.results = result.results || [];
      this.searchState = this.results.length ? "results" : "empty";
      this.searchMessage = staleWorkspaceMessage(result.workspace_health) || result.message || "";
      this.searchWorkspaceId = this.activeId || "";
    } catch (err) {
      this.results = [];
      this.searchState = "error";
      this.searchMessage = err.message || String(err);
      this.searchWorkspaceId = this.activeId || "";
    }
  },

  _syncSearchStateFromWorkspace() {
    const health = this.activeWorkspace?.health;
    if (!this.activeWorkspace) {
      this.searchState = "no_workspace";
      this.searchMessage = "Select or create a workspace first.";
      this.searchWorkspaceId = "";
      return;
    }
    const sameWorkspace = this.searchWorkspaceId === this.activeWorkspace.id;
    const preserveQueryState = sameWorkspace && (this.searchState === "results" || this.searchState === "empty");
    if (!health?.graph_available) {
      this.results = [];
      this.searchState = health?.state || "unbuilt";
      this.searchMessage = searchPrereqMessage(health);
      this.searchWorkspaceId = "";
      return;
    }
    if (preserveQueryState) {
      this.searchMessage = staleWorkspaceMessage(health) || this.searchMessage;
      return;
    }
    this.results = [];
    this.searchState = "idle";
    this.searchMessage = staleWorkspaceMessage(health) || "Run a query to explore graph nodes.";
    if (!sameWorkspace) this.searchWorkspaceId = "";
  },

  // ---- Folder picker ----
  async openPicker() {
    this.pickerOpen = true;
    this.pickerError = "";
    this.pickerFilter = "";
    this.pickerEdit = false;
    const start = this.newPath || "/a0";
    await this.pickerGo(start);
  },

  closePicker() {
    this.pickerOpen = false;
    this.pickerError = "";
    this.pickerEdit = false;
  },

  async pickerGo(path) {
    this.pickerError = "";
    this.pickerFilter = "";
    try {
      const result = await call("browse", { path });
      if (!result.ok) {
        this.pickerError = result.error || "unable to open folder";
        this.pickerEntries = [];
        return;
      }
      this.pickerPath = result.path;
      this.pickerParent = result.parent;
      this.pickerEntries = result.entries || [];
    } catch (err) {
      this.pickerError = err.message || String(err);
      this.pickerEntries = [];
    }
  },

  pickerGoUp() {
    if (this.pickerParent) this.pickerGo(this.pickerParent);
  },

  pickerSelect() {
    if (!this.pickerPath) return;
    this.newPath = this.pickerPath;
    this.closePicker();
  },

  pickerSelectEntry(entry) {
    if (!entry || entry.type !== "dir") return;
    this.newPath = entry.path;
    this.closePicker();
  },
};

function normalizeCapabilities(modalities) {
  const active = new Set(modalities || []);
  return {
    base: active.has("base") || (modalities || []).length === 0,
    enriched: active.has("enriched"),
    media: active.has("media"),
  };
}

function normalizeStats(stats = {}) {
  return {
    nodes: 0,
    edges: 0,
    density: 0,
    node_kinds: {},
    edge_kinds: {},
    ...stats,
  };
}

function searchPrereqMessage(health) {
  const state = health?.state || "unbuilt";
  if (state === "building") {
    return health?.message || "Workspace build is in progress.";
  }
  if (state === "build_failed") {
    return health?.message || "The last build failed. Rebuild the workspace before searching.";
  }
  if (state === "artifacts_missing") {
    return health?.message || "Search artifacts are missing. Rebuild the workspace.";
  }
  if (state === "source_missing" || state === "source_invalid") {
    return health?.message || "The workspace source path is no longer valid.";
  }
  return "Build the active workspace before searching.";
}

function staleWorkspaceMessage(health) {
  if (!health || health.state === "ready") return "";
  if (health.graph_available || health.report_available) {
    return `Using the last successful build. ${health.message}`;
  }
  return "";
}

async function call(handler, payload = {}) {
  return API.callJsonApi(`/plugins/graphify/${handler}`, payload);
}

export const store = createStore("graphifyDashboardStore", STATE);
