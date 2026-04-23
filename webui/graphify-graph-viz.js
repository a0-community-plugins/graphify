// Imperative SVG renderer for the graphify conversation graph.
// Supports: wheel zoom around cursor, pan empty space, drag nodes,
// hover highlight, click-to-select, per-kind colors, node + edge labels.

const NS = "http://www.w3.org/2000/svg";

const NODE_KIND_COLORS = {
  session: "#94a3b8",
  user_message: "#10b981",
  agent_message: "#a78bfa",
  tool_call: "#fbbf24",
  tool_result: "#f97316",
};

const EDGE_KIND_COLORS = {
  belongs_to: "rgba(148,163,184,0.35)",
  triggered: "rgba(251,191,36,0.55)",
  returned: "rgba(249,115,22,0.55)",
  responded: "rgba(167,139,250,0.55)",
};

const DRAG_THRESHOLD = 4;

export class ConversationGraphViz {
  constructor(container, store) {
    this.container = container;
    this.store = store;
    this.viewBoxW = 820;
    this.viewBoxH = 460;
    this.scale = 1;
    this.tx = 0;
    this.ty = 0;

    this.nodes = [];
    this.edges = [];
    this.positions = {};
    this.selectedId = "";

    this.draggingId = null;
    this._dragOffset = { x: 0, y: 0 };
    this._dragMoved = false;
    this._dragStart = { x: 0, y: 0 };
    this._mouseDownId = null;

    this._panning = false;
    this._panStart = { x: 0, y: 0 };

    this._boundMove = this._onMouseMove.bind(this);
    this._boundUp = this._onMouseUp.bind(this);

    this._mount();
  }

  _mount() {
    this.svg = document.createElementNS(NS, "svg");
    this.svg.setAttribute("viewBox", `0 0 ${this.viewBoxW} ${this.viewBoxH}`);
    this.svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    this.svg.classList.add("g-graph-svg");
    this.svg.style.cursor = "grab";
    this.svg.style.userSelect = "none";
    this.svg.style.touchAction = "none";

    // Zoom/pan group
    this.root = document.createElementNS(NS, "g");
    this.root.classList.add("g-graph-root");
    this.svg.appendChild(this.root);

    this.edgeLayer = document.createElementNS(NS, "g");
    this.edgeLayer.classList.add("g-graph-edge-layer");
    this.nodeLayer = document.createElementNS(NS, "g");
    this.nodeLayer.classList.add("g-graph-node-layer");
    this.root.appendChild(this.edgeLayer);
    this.root.appendChild(this.nodeLayer);

    this.container.innerHTML = "";
    this.container.appendChild(this.svg);

    this.svg.addEventListener("wheel", this._onWheel.bind(this), { passive: false });
    this.svg.addEventListener("mousedown", this._onMouseDown.bind(this));
    window.addEventListener("mousemove", this._boundMove);
    window.addEventListener("mouseup", this._boundUp);
    this.svg.addEventListener("dblclick", this._onDblClick.bind(this));
  }

  destroy() {
    window.removeEventListener("mousemove", this._boundMove);
    window.removeEventListener("mouseup", this._boundUp);
    if (this.container && this.svg && this.container.contains(this.svg)) {
      this.container.removeChild(this.svg);
    }
  }

  resetView() {
    this.scale = 1;
    this.tx = 0;
    this.ty = 0;
    this._updateTransform();
  }

  _updateTransform() {
    this.root.setAttribute(
      "transform",
      `translate(${this.tx.toFixed(2)} ${this.ty.toFixed(2)}) scale(${this.scale.toFixed(3)})`
    );
  }

  _svgPoint(evt) {
    const pt = this.svg.createSVGPoint();
    pt.x = evt.clientX;
    pt.y = evt.clientY;
    const ctm = this.svg.getScreenCTM();
    if (!ctm) return { x: evt.clientX, y: evt.clientY };
    return pt.matrixTransform(ctm.inverse());
  }

  _pointInGraph(evt) {
    const p = this._svgPoint(evt);
    return {
      x: (p.x - this.tx) / this.scale,
      y: (p.y - this.ty) / this.scale,
    };
  }

  _onWheel(evt) {
    evt.preventDefault();
    const factor = evt.deltaY < 0 ? 1.12 : 1 / 1.12;
    const newScale = Math.min(5, Math.max(0.25, this.scale * factor));
    const p = this._svgPoint(evt);
    this.tx = p.x - (p.x - this.tx) * (newScale / this.scale);
    this.ty = p.y - (p.y - this.ty) * (newScale / this.scale);
    this.scale = newScale;
    this._updateTransform();
  }

  _onMouseDown(evt) {
    if (evt.button !== 0) return;
    const target = evt.target.closest("[data-node-id]");
    if (target) {
      const id = target.getAttribute("data-node-id");
      const pos = this.positions[id];
      if (!pos) return;
      this.draggingId = id;
      this._mouseDownId = id;
      this._dragMoved = false;
      const p = this._pointInGraph(evt);
      this._dragOffset = { x: p.x - pos.x, y: p.y - pos.y };
      this._dragStart = { x: evt.clientX, y: evt.clientY };
      this.svg.style.cursor = "grabbing";
      evt.preventDefault();
    } else {
      this._panning = true;
      this._panStart = { x: evt.clientX - this.tx, y: evt.clientY - this.ty };
      this.svg.style.cursor = "grabbing";
    }
  }

  _onMouseMove(evt) {
    if (this.draggingId) {
      const dx = evt.clientX - this._dragStart.x;
      const dy = evt.clientY - this._dragStart.y;
      if (!this._dragMoved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
      this._dragMoved = true;
      const p = this._pointInGraph(evt);
      const pos = this.positions[this.draggingId];
      if (!pos) return;
      pos.x = p.x - this._dragOffset.x;
      pos.y = p.y - this._dragOffset.y;
      this._renderPositions();
    } else if (this._panning) {
      this.tx = evt.clientX - this._panStart.x;
      this.ty = evt.clientY - this._panStart.y;
      this._updateTransform();
    }
  }

  _onMouseUp(evt) {
    if (this.draggingId && !this._dragMoved && this._mouseDownId) {
      // treat as click → select
      this.store.selectGraphNode(this._mouseDownId);
    }
    this.draggingId = null;
    this._mouseDownId = null;
    this._panning = false;
    this.svg.style.cursor = "grab";
  }

  _onDblClick() {
    this.resetView();
  }

  setData({ nodes, edges, positions, selectedId }) {
    this.nodes = nodes || [];
    this.edges = edges || [];
    this.positions = positions || {};
    this.selectedId = selectedId || "";
    this._render();
  }

  setSelected(id) {
    this.selectedId = id || "";
    this._applySelection();
  }

  _render() {
    this.edgeLayer.innerHTML = "";
    this.nodeLayer.innerHTML = "";

    // Edges
    for (const edge of this.edges) {
      const s = this.positions[edge.source];
      const t = this.positions[edge.target];
      if (!s || !t) continue;

      const path = document.createElementNS(NS, "path");
      path.setAttribute("fill", "none");
      const color = EDGE_KIND_COLORS[edge.kind] || "rgba(96,165,250,0.35)";
      path.setAttribute("stroke", color);
      path.setAttribute("stroke-width", "1.4");
      path.classList.add("g-edge");
      path.dataset.edgeId = edge.id;
      path.dataset.source = edge.source;
      path.dataset.target = edge.target;
      this.edgeLayer.appendChild(path);

      const label = document.createElementNS(NS, "text");
      label.classList.add("g-edge-label");
      label.setAttribute("fill", "rgba(148,163,184,0.75)");
      label.setAttribute("font-size", "8.5");
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("pointer-events", "none");
      label.dataset.edgeId = edge.id;
      label.textContent = edge.kind.replace("_", " ");
      this.edgeLayer.appendChild(label);
    }

    // Nodes
    for (const node of this.nodes) {
      const p = this.positions[node.id];
      if (!p) continue;

      const g = document.createElementNS(NS, "g");
      g.classList.add("g-node", "g-node-" + node.kind);
      g.dataset.nodeId = node.id;
      g.style.cursor = "pointer";

      const outer = document.createElementNS(NS, "circle");
      outer.setAttribute("r", "10");
      outer.setAttribute("fill", NODE_KIND_COLORS[node.kind] || "#60a5fa");
      outer.setAttribute("stroke", "rgba(148,163,184,0.55)");
      outer.setAttribute("stroke-width", "1.5");
      g.appendChild(outer);

      const inner = document.createElementNS(NS, "circle");
      inner.setAttribute("r", "3.5");
      inner.setAttribute("fill", "rgba(255,255,255,0.95)");
      inner.setAttribute("pointer-events", "none");
      g.appendChild(inner);

      const label = document.createElementNS(NS, "text");
      label.setAttribute("y", "24");
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("font-size", "9.5");
      label.setAttribute("fill", "rgba(226,232,240,0.9)");
      label.setAttribute("pointer-events", "none");
      label.classList.add("g-node-label");
      const raw = node.label || node.id;
      label.textContent = raw.length > 28 ? raw.slice(0, 27) + "…" : raw;
      g.appendChild(label);

      const title = document.createElementNS(NS, "title");
      const bits = [node.kind, node.label || "", node.text || node.args || "", node.id]
        .filter(Boolean)
        .join("\n");
      title.textContent = bits;
      g.appendChild(title);

      this.nodeLayer.appendChild(g);
    }

    this._renderPositions();
    this._applySelection();
  }

  _renderPositions() {
    for (const path of this.edgeLayer.querySelectorAll("path.g-edge")) {
      const s = this.positions[path.dataset.source];
      const t = this.positions[path.dataset.target];
      if (!s || !t) continue;
      const dx = t.x - s.x;
      const dy = t.y - s.y;
      const mx = (s.x + t.x) / 2;
      const my = (s.y + t.y) / 2;
      const nx = -dy;
      const ny = dx;
      const len = Math.sqrt(nx * nx + ny * ny) || 1;
      const bend = 18;
      const cx = mx + (nx / len) * bend;
      const cy = my + (ny / len) * bend;
      path.setAttribute(
        "d",
        `M ${s.x.toFixed(1)} ${s.y.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${t.x.toFixed(1)} ${t.y.toFixed(1)}`
      );
      path.dataset.lx = cx.toFixed(1);
      path.dataset.ly = cy.toFixed(1);
    }

    for (const label of this.edgeLayer.querySelectorAll("text.g-edge-label")) {
      const path = this.edgeLayer.querySelector(`path[data-edge-id="${label.dataset.edgeId}"]`);
      if (!path) continue;
      label.setAttribute("x", path.dataset.lx || "0");
      label.setAttribute("y", path.dataset.ly || "0");
    }

    for (const g of this.nodeLayer.querySelectorAll(".g-node")) {
      const p = this.positions[g.dataset.nodeId];
      if (!p) continue;
      g.setAttribute("transform", `translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})`);
    }
  }

  _applySelection() {
    for (const g of this.nodeLayer.querySelectorAll(".g-node")) {
      const outer = g.querySelector("circle");
      if (!outer) continue;
      const sel = g.dataset.nodeId === this.selectedId;
      outer.setAttribute("stroke", sel ? "#ffffff" : "rgba(148,163,184,0.55)");
      outer.setAttribute("stroke-width", sel ? "2.8" : "1.5");
      outer.setAttribute("r", sel ? "11" : "10");
    }
  }
}

export function createGraphViz(container, store) {
  return new ConversationGraphViz(container, store);
}
