/* War3 Live-Lua UI Studio Frontend (zero build / vanilla ES6) */
(() => {
  const WAR3_W = 0.80;
  const WAR3_H = 0.60;

  const ALIGN_CSS = {
    0:  { justify: "flex-start", align: "flex-start", textAlign: "left" },
    16: { justify: "center",     align: "flex-start", textAlign: "center" },
    32: { justify: "flex-end",   align: "flex-start", textAlign: "right" },
    2:  { justify: "flex-start", align: "center",     textAlign: "left" },
    18: { justify: "center",     align: "center",     textAlign: "center" },
    34: { justify: "flex-end",   align: "center",     textAlign: "right" },
    4:  { justify: "flex-start", align: "flex-end",   textAlign: "left" },
    20: { justify: "center",     align: "flex-end",   textAlign: "center" },
    36: { justify: "flex-end",   align: "flex-end",   textAlign: "right" },
  };

  const state = {
    snapshot: null,
    mode: "interact", // "interact" | "edit"
    aspect: "4:3",
    showNative: true,
    showGrid: false,
    showAudit: true,
    selectedId: null,
    hoveredClickId: null,
    drag: null,
  };

  const $ = (id) => document.getElementById(id);
  const el = {
    modeSwitch: $("modeSwitch"),
    heroSelect: $("heroSelect"),
    aspectSelect: $("aspectSelect"),
    btnToggleNative: $("btnToggleNative"),
    btnToggleGrid: $("btnToggleGrid"),
    btnToggleAudit: $("btnToggleAudit"),
    bgFileInput: $("bgFileInput"),
    bgOpacity: $("bgOpacity"),
    btnClearBg: $("btnClearBg"),
    bgUnderlay: $("bgUnderlay"),
    btnTick: $("btnTick"),
    btnReload: $("btnReload"),
    btnExportPng: $("btnExportPng"),
    sceneList: $("sceneList"),
    treeSearch: $("treeSearch"),
    treeOnlyVis: $("treeOnlyVis"),
    frameTree: $("frameTree"),
    auditList: $("auditList"),
    auditCountBadge: $("auditCountBadge"),
    viewport: $("viewport"),
    uiSpace: $("uiSpace"),
    gridLayer: $("gridLayer"),
    nativeLayer: $("nativeLayer"),
    framesLayer: $("framesLayer"),
    auditLayer: $("auditLayer"),
    snapLayer: $("snapLayer"),
    editLayer: $("editLayer"),
    statusCoord: $("statusCoord"),
    statusMeta: $("statusMeta"),
    statusCounts: $("statusCounts"),
    statusErrors: $("statusErrors"),
    inspectorEmpty: $("inspectorEmpty"),
    inspectorBody: $("inspectorBody"),
    inspName: $("inspName"),
    inspTag: $("inspTag"),
    inspSource: $("inspSource"),
    inspBind: $("inspBind"),
    inX: $("inX"),
    inY: $("inY"),
    inW: $("inW"),
    inH: $("inH"),
    inAlpha: $("inAlpha"),
    inFont: $("inFont"),
    inVisible: $("inVisible"),
    btnCenterX: $("btnCenterX"),
    btnCenterY: $("btnCenterY"),
    btnSelectParent: $("btnSelectParent"),
    inspTexSection: $("inspTexSection"),
    inspTexImg: $("inspTexImg"),
    inspTexPath: $("inspTexPath"),
    inTexSelect: $("inTexSelect"),
    inspTextSection: $("inspTextSection"),
    inTextEdit: $("inTextEdit"),
    inAlignSelect: $("inAlignSelect"),
    btnSaveCfg: $("btnSaveCfg"),
    btnSaveAllLayouts: $("btnSaveAllLayouts"),
    btnCopyLua: $("btnCopyLua"),
    btnExportPreset: $("btnExportPreset"),
    presetFileInput: $("presetFileInput"),
    btnRevertFrame: $("btnRevertFrame"),
    btnClearAllOverrides: $("btnClearAllOverrides"),
    cfgFullCustomHud: $("cfgFullCustomHud"),
    ohEnabled: $("ohEnabled"),
    ohShowName: $("ohShowName"),
    ohShowMp: $("ohShowMp"),
    ohShowShield: $("ohShowShield"),
    ohShowResist: $("ohShowResist"),
    ohHideNative: $("ohHideNative"),
    ohW: $("ohW"),
    ohH: $("ohH"),
    ohHpH: $("ohHpH"),
    ohMpH: $("ohMpH"),
    ohZOffset: $("ohZOffset"),
    ohScreenOy: $("ohScreenOy"),
    themeColorsGrid: $("themeColorsGrid"),
    themeFontsGrid: $("themeFontsGrid"),
    btnSaveTheme: $("btnSaveTheme"),
    toast: $("toast"),
  };

  let toastTimer = null;
  function showToast(msg, isErr = false) {
    el.toast.textContent = msg;
    el.toast.className = "toast show" + (isErr ? " err" : "");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.toast.className = "toast"; }, 2400);
  }

  async function api(url, body = null) {
    const opts = body !== null
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
      : { method: "GET" };
    const res = await fetch(url, opts);
    const data = await res.json();
    if (!res.ok || data.ok === false) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    return data;
  }

  function frameById(id) {
    if (!state.snapshot || id == null) return null;
    return state.snapshot.frames.find((f) => f.id === id) || null;
  }

  function bindingFor(name) {
    return (state.snapshot && state.snapshot.bindings && state.snapshot.bindings[name]) || null;
  }

  // Promote UiKit composite children (_fill, _hit, _btn) to their logical container in Edit Mode
  function resolveLogicalTarget(frame, altHeld) {
    if (!frame || altHeld) return frame;
    if (frame.parentId && frame.parentId > 0) {
      const parent = frameById(frame.parentId);
      if (parent && (
        frame.name === `${parent.name}_fill` ||
        frame.name === `${parent.name}_hit` ||
        frame.name === `${parent.name}_btn`
      )) {
        return parent;
      }
    }
    return frame;
  }

  function renderWar3RichText(raw) {
    const frag = document.createDocumentFragment();
    if (!raw) return frag;
    const parts = raw.split(/(\|cff[0-9a-fA-F]{6}|\|r|\|n|\n)/gi);
    const stack = ["#f5f2eb"];
    for (const part of parts) {
      if (!part) continue;
      const low = part.toLowerCase();
      if (low.startsWith("|cff") && part.length === 10) {
        stack.push("#" + part.slice(4, 10));
      } else if (low === "|r") {
        if (stack.length > 1) stack.pop();
      } else if (low === "|n" || part === "\n") {
        frag.appendChild(document.createElement("br"));
      } else {
        const span = document.createElement("span");
        span.style.color = stack[stack.length - 1];
        span.textContent = part;
        frag.appendChild(span);
      }
    }
    return frag;
  }

  function applyRectStyle(node, r) {
    node.style.left = `${(r.x / WAR3_W) * 100}%`;
    node.style.top = `${(1 - (r.y + r.h) / WAR3_H) * 100}%`;
    node.style.width = `${(r.w / WAR3_W) * 100}%`;
    node.style.height = `${(r.h / WAR3_H) * 100}%`;
  }

  function renderGrid() {
    el.gridLayer.style.display = state.showGrid ? "block" : "none";
    if (!state.showGrid || el.gridLayer.childElementCount > 0) return;
    for (let x = 0.05; x < WAR3_W; x += 0.05) {
      const line = document.createElement("div");
      const major = Math.abs(x - 0.40) < 0.001 || Math.abs(x * 10 - Math.round(x * 10)) < 0.01;
      line.className = "grid-line-v" + (major ? " major" : "");
      line.style.left = `${(x / WAR3_W) * 100}%`;
      el.gridLayer.appendChild(line);
      if (major) {
        const lbl = document.createElement("span");
        lbl.className = "grid-lbl";
        lbl.style.left = `${(x / WAR3_W) * 100}%`;
        lbl.style.top = "2px";
        lbl.textContent = x.toFixed(2);
        el.gridLayer.appendChild(lbl);
      }
    }
    for (let y = 0.05; y < WAR3_H; y += 0.05) {
      const line = document.createElement("div");
      const major = Math.abs(y - 0.30) < 0.001 || Math.abs(y * 10 - Math.round(y * 10)) < 0.01;
      line.className = "grid-line-h" + (major ? " major" : "");
      line.style.top = `${(1 - y / WAR3_H) * 100}%`;
      el.gridLayer.appendChild(line);
      if (major) {
        const lbl = document.createElement("span");
        lbl.className = "grid-lbl";
        lbl.style.left = "2px";
        lbl.style.top = `${(1 - y / WAR3_H) * 100}%`;
        lbl.textContent = y.toFixed(2);
        el.gridLayer.appendChild(lbl);
      }
    }
  }

  function renderNativeHud() {
    el.nativeLayer.innerHTML = "";
    el.nativeLayer.style.display = state.showNative ? "block" : "none";
    if (!state.showNative || !state.snapshot) return;

    const nativeHidden = Boolean(state.snapshot.meta && state.snapshot.meta.nativeInterfaceHidden);
    if (!nativeHidden) {
      const consoleBar = document.createElement("div");
      consoleBar.className = "native-console-bar";
      el.nativeLayer.appendChild(consoleBar);
    }

    const labels = {
      top_bar: "原生资源条 (y=0.576)",
      minimap: "原生小地图",
      unit_detail: "原生信息槽",
      portrait: "原生3D头像",
      inventory: "原生6格背包",
      command_bar: "原生12格技能栏",
    };

    for (const nf of state.snapshot.nativeFrames || []) {
      if (!nf.visible) continue;
      const kind = nf.kind || nf.id;
      const box = document.createElement("div");

      if (kind === "inventory_slot" || kind === "command_slot") {
        box.className = "native-slot";
        applyRectStyle(box, nf.rect);
        if (nf.icon) {
          const img = document.createElement("img");
          img.className = "w3-backdrop";
          img.draggable = false;
          img.src = `/api/tex?path=${encodeURIComponent(nf.icon)}`;
          box.appendChild(img);
        }
        if (nf.hotkey) {
          const hk = document.createElement("span");
          hk.className = "native-hotkey";
          hk.textContent = nf.hotkey;
          box.appendChild(hk);
        }
        el.nativeLayer.appendChild(box);
        continue;
      }

      if (nf.id === "minimap" && nativeHidden) {
        box.className = "native-minimap-live";
        applyRectStyle(box, nf.rect);
        el.nativeLayer.appendChild(box);
        continue;
      }

      box.className = "native-box";
      applyRectStyle(box, nf.rect);
      box.textContent = labels[nf.id] || nf.name;

      if (nf.id === "inventory" || nf.id === "command_bar") {
        const grid = document.createElement("div");
        grid.className = "native-grid";
        const cols = nf.id === "inventory" ? 2 : 4;
        const rows = 3;
        grid.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
        grid.style.gridTemplateRows = `repeat(${rows}, 1fr)`;
        const keys = nf.id === "inventory"
          ? ["7", "8", "4", "5", "1", "2"]
          : ["Q", "W", "E", "R", "A", "S", "D", "F", "Z", "X", "C", "V"];
        for (let i = 0; i < cols * rows; i++) {
          const cell = document.createElement("div");
          cell.className = "native-cell";
          cell.textContent = keys[i];
          grid.appendChild(cell);
        }
        box.appendChild(grid);
      }
      el.nativeLayer.appendChild(box);
    }

    // Draw subtle hero markers beneath bound overhead HP bars
    for (const f of state.snapshot.frames || []) {
      if (!f.effectiveVisible || !f.boundToUnit) continue;
      const marker = document.createElement("div");
      marker.className = "bound-hero-marker";
      const cx = f.rect.x + f.rect.w * 0.5;
      const cy = f.rect.y - 0.022;
      applyRectStyle(marker, { x: cx - 0.024, y: cy - 0.012, w: 0.048, h: 0.024 });
      el.nativeLayer.appendChild(marker);
    }
  }

  function renderFrames() {
    const snap = state.snapshot;
    el.framesLayer.innerHTML = "";
    el.framesLayer.classList.toggle("edit-mode", state.mode === "edit");
    if (!snap) return;

    const spaceH = el.uiSpace.clientHeight || 600;

    for (const f of snap.frames) {
      if (!f.effectiveVisible || f.effectiveAlpha <= 0) continue;
      if (f.rect.w <= 0 || f.rect.h <= 0) continue;

      const node = document.createElement("div");
      node.className = "w3-frame";
      node.dataset.fid = String(f.id);
      applyRectStyle(node, f.rect);
      node.style.opacity = String(f.effectiveAlpha / 255);
      node.style.zIndex = f.layer === "lower" ? "1" : "5";

      if (f.tag === "BACKDROP" && f.texture) {
        const img = document.createElement("img");
        img.className = "w3-backdrop";
        img.draggable = false;
        img.src = `/api/tex?path=${encodeURIComponent(f.texture)}`;
        node.appendChild(img);
      } else if (f.tag === "TEXT" && f.text) {
        const cfg = ALIGN_CSS[f.align ?? 2] || ALIGN_CSS[2];
        const wrap = document.createElement("div");
        wrap.className = "w3-text";
        if (f.font === "resource\\ui\\spire_serif.ttf") wrap.style.fontFamily = '"Spire Serif", serif';
        wrap.style.justifyContent = cfg.justify;
        wrap.style.alignItems = cfg.align;
        wrap.style.textAlign = cfg.textAlign;
        const px = Math.max(9, ((f.fontSize || 0.0115) / WAR3_H) * spaceH * 0.86);
        wrap.style.fontSize = `${px.toFixed(1)}px`;
        const inner = document.createElement("div");
        inner.className = "w3-text-inner";
        inner.appendChild(renderWar3RichText(f.text));
        wrap.appendChild(inner);
        node.appendChild(wrap);
      }

      if (state.mode === "interact" && (f.hasClick || f.hasHover)) {
        node.classList.add("w3-clickable");
        node.addEventListener("click", async (ev) => {
          ev.stopPropagation();
          try {
            const next = await api("/api/click", { frameId: f.id });
            applySnapshot(next);
          } catch (e) { showToast(e.message, true); }
        });
        if (f.hasHover) {
          node.addEventListener("mouseenter", async () => {
            if (state.hoveredClickId === f.id) return;
            state.hoveredClickId = f.id;
            try {
              const next = await api("/api/hover", { frameId: f.id });
              applySnapshot(next);
            } catch (_) {}
          });
          node.addEventListener("mouseleave", async () => {
            if (state.hoveredClickId !== f.id) return;
            state.hoveredClickId = null;
            try {
              const next = await api("/api/hover", { frameId: null });
              applySnapshot(next);
            } catch (_) {}
          });
        }
      } else if (state.mode === "edit") {
        node.addEventListener("mousedown", (ev) => {
          if (ev.button !== 0) return;
          ev.stopPropagation();
          const target = resolveLogicalTarget(f, ev.altKey);
          selectFrame(target.id);
          startDrag(ev, target, "move");
        });
      }

      el.framesLayer.appendChild(node);
    }
  }

  function renderAuditOverlay() {
    el.auditLayer.innerHTML = "";
    el.auditLayer.style.display = state.showAudit ? "block" : "none";
    if (!state.showAudit || !state.snapshot) return;
    for (const iss of state.snapshot.audit || []) {
      const f = frameById(iss.frameId);
      if (!f || !f.effectiveVisible) continue;
      const box = document.createElement("div");
      box.className = "audit-box" + (iss.severity === "error" ? " error" : "");
      applyRectStyle(box, f.rect);
      const tag = document.createElement("span");
      tag.textContent = iss.code;
      box.appendChild(tag);
      el.auditLayer.appendChild(box);
    }
  }

  function renderEditOverlay() {
    el.editLayer.innerHTML = "";
    if (state.mode !== "edit" || state.selectedId == null) return;
    const f = frameById(state.selectedId);
    if (!f) return;

    const sel = document.createElement("div");
    sel.className = "sel-box";
    applyRectStyle(sel, f.rect);

    const lbl = document.createElement("div");
    lbl.className = "sel-label";
    lbl.textContent = `${f.name} (${f.rect.x.toFixed(3)}, ${f.rect.y.toFixed(3)} · ${f.rect.w.toFixed(3)}×${f.rect.h.toFixed(3)})`;
    sel.appendChild(lbl);

    sel.addEventListener("mousedown", (ev) => {
      if (ev.target.classList.contains("resize-handle")) return;
      ev.stopPropagation();
      startDrag(ev, f, "move");
    });

    for (const dir of ["nw", "n", "ne", "e", "se", "s", "sw", "w"]) {
      const h = document.createElement("div");
      h.className = `resize-handle ${dir}`;
      h.addEventListener("mousedown", (ev) => {
        ev.stopPropagation();
        startDrag(ev, f, dir);
      });
      sel.appendChild(h);
    }

    el.editLayer.appendChild(sel);
  }

  function collectSnapTargets(excludeId) {
    const xs = [0, 0.40, 0.80];
    const ys = [0, 0.30, 0.60];
    if (!state.snapshot) return { xs, ys };
    for (const nf of state.snapshot.nativeFrames || []) {
      if (!nf.visible) continue;
      xs.push(nf.rect.x, nf.rect.x + nf.rect.w);
      ys.push(nf.rect.y, nf.rect.y + nf.rect.h);
    }
    for (const f of state.snapshot.frames) {
      if (!f.effectiveVisible || f.id === excludeId || f.name === "ui_pool_scrim") continue;
      if (f.parentId === 0) {
        xs.push(f.rect.x, f.rect.x + f.rect.w * 0.5, f.rect.x + f.rect.w);
        ys.push(f.rect.y, f.rect.y + f.rect.h * 0.5, f.rect.y + f.rect.h);
      }
    }
    return { xs, ys };
  }

  function showSnapLines(snapXs, snapYs) {
    el.snapLayer.innerHTML = "";
    for (const x of snapXs) {
      const line = document.createElement("div");
      line.className = "snap-line-v";
      line.style.left = `${(x / WAR3_W) * 100}%`;
      el.snapLayer.appendChild(line);
    }
    for (const y of snapYs) {
      const line = document.createElement("div");
      line.className = "snap-line-h";
      line.style.top = `${(1 - y / WAR3_H) * 100}%`;
      el.snapLayer.appendChild(line);
    }
  }

  function startDrag(ev, frame, kind) {
    const spaceRect = el.uiSpace.getBoundingClientRect();
    state.drag = {
      frame,
      kind,
      startClientX: ev.clientX,
      startClientY: ev.clientY,
      orig: { ...frame.rect },
      spaceRect,
      targets: collectSnapTargets(frame.id),
      lastSent: 0,
      pendingRect: { ...frame.rect },
    };
  }

  window.addEventListener("mousemove", (ev) => {
    const sr = el.uiSpace.getBoundingClientRect();
    if (sr.width > 0 && sr.height > 0) {
      const wx = ((ev.clientX - sr.left) / sr.width) * WAR3_W;
      const wy = (1 - (ev.clientY - sr.top) / sr.height) * WAR3_H;
      if (wx >= 0 && wx <= WAR3_W && wy >= 0 && wy <= WAR3_H) {
        el.statusCoord.textContent = `War3: (${wx.toFixed(3)}, ${wy.toFixed(3)})`;
      }
    }

    const d = state.drag;
    if (!d) return;

    const dx = ((ev.clientX - d.startClientX) / d.spaceRect.width) * WAR3_W;
    const dy = -((ev.clientY - d.startClientY) / d.spaceRect.height) * WAR3_H;
    let { x, y, w, h } = d.orig;

    const SNAP_TOL = ev.shiftKey ? 0 : 0.0045;
    const activeSnapX = [];
    const activeSnapY = [];

    if (d.kind === "move") {
      x += dx;
      y += dy;
      if (SNAP_TOL > 0) {
        // Snap left / center / right
        for (const tx of d.targets.xs) {
          if (Math.abs(x - tx) < SNAP_TOL) { x = tx; activeSnapX.push(tx); break; }
          if (Math.abs(x + w * 0.5 - tx) < SNAP_TOL) { x = tx - w * 0.5; activeSnapX.push(tx); break; }
          if (Math.abs(x + w - tx) < SNAP_TOL) { x = tx - w; activeSnapX.push(tx); break; }
        }
        for (const ty of d.targets.ys) {
          if (Math.abs(y - ty) < SNAP_TOL) { y = ty; activeSnapY.push(ty); break; }
          if (Math.abs(y + h * 0.5 - ty) < SNAP_TOL) { y = ty - h * 0.5; activeSnapY.push(ty); break; }
          if (Math.abs(y + h - ty) < SNAP_TOL) { y = ty - h; activeSnapY.push(ty); break; }
        }
      }
    } else {
      const minSize = 0.008;
      if (d.kind.includes("e")) w = Math.max(minSize, d.orig.w + dx);
      if (d.kind.includes("w")) {
        const nw = Math.max(minSize, d.orig.w - dx);
        x = d.orig.x + (d.orig.w - nw);
        w = nw;
      }
      if (d.kind.includes("n")) h = Math.max(minSize, d.orig.h + dy);
      if (d.kind.includes("s")) {
        const nh = Math.max(minSize, d.orig.h - dy);
        y = d.orig.y + (d.orig.h - nh);
        h = nh;
      }
    }

    d.pendingRect = {
      x: Number(x.toFixed(4)),
      y: Number(y.toFixed(4)),
      w: Number(w.toFixed(4)),
      h: Number(h.toFixed(4)),
    };
    showSnapLines(activeSnapX, activeSnapY);

    // Live optimistic box update
    const selBox = el.editLayer.querySelector(".sel-box");
    if (selBox) {
      applyRectStyle(selBox, d.pendingRect);
      const lbl = selBox.querySelector(".sel-label");
      if (lbl) {
        lbl.textContent = `${d.frame.name} (${d.pendingRect.x.toFixed(3)}, ${d.pendingRect.y.toFixed(3)} · ${d.pendingRect.w.toFixed(3)}×${d.pendingRect.h.toFixed(3)})`;
      }
    }

    const now = performance.now();
    if (now - d.lastSent > 70) {
      d.lastSent = now;
      pushOverride(d.frame.name, d.pendingRect);
    }
  });

  window.addEventListener("mouseup", () => {
    const d = state.drag;
    if (!d) return;
    state.drag = null;
    showSnapLines([], []);
    pushOverride(d.frame.name, d.pendingRect);
  });

  async function pushOverride(name, patch) {
    try {
      const snap = await api("/api/override", { name, ...patch });
      applySnapshot(snap);
    } catch (e) {
      showToast(e.message, true);
    }
  }

  function renderScenes() {
    const snap = state.snapshot;
    if (!snap || !snap.meta.scenes) return;
    const cur = snap.meta.scene;
    el.sceneList.innerHTML = "";
    for (const sc of snap.meta.scenes) {
      const card = document.createElement("div");
      card.className = "scene-card" + (sc.id === cur ? " active" : "");
      card.innerHTML = `
        <div class="sc-title"><span>${sc.label}</span><span class="sc-id">${sc.id}</span></div>
        <div class="sc-desc">${sc.desc}</div>
      `;
      card.addEventListener("click", () => switchScene(sc.id));
      el.sceneList.appendChild(card);
    }

    // Sync hero select once
    if (el.heroSelect.options.length === 0 && snap.meta.heroes) {
      for (const h of snap.meta.heroes) {
        const opt = document.createElement("option");
        opt.value = h.id;
        opt.textContent = `${h.name} (${h.id})`;
        el.heroSelect.appendChild(opt);
      }
    }
    if (snap.meta.heroId) {
      el.heroSelect.value = snap.meta.heroId;
    }
  }

  function renderFrameTree() {
    const snap = state.snapshot;
    if (!snap) return;
    const q = el.treeSearch.value.trim().toLowerCase();
    const onlyVis = el.treeOnlyVis.checked;

    const depthById = new Map();
    depthById.set(0, -1);
    for (const f of snap.frames) {
      depthById.set(f.id, (depthById.get(f.parentId) ?? 0) + 1);
    }

    el.frameTree.innerHTML = "";
    const frag = document.createDocumentFragment();
    for (const f of snap.frames) {
      if (onlyVis && !f.effectiveVisible) continue;
      if (q && !f.name.toLowerCase().includes(q) && !(f.text || "").toLowerCase().includes(q)) continue;

      const row = document.createElement("div");
      row.className = "tree-row" +
        (f.id === state.selectedId ? " selected" : "") +
        (!f.effectiveVisible ? " hidden-node" : "");
      const depth = Math.min(6, depthById.get(f.id) || 0);
      row.style.paddingLeft = `${6 + depth * 11}px`;

      const tag = document.createElement("span");
      tag.className = `tree-tag ${f.tag}`;
      tag.textContent = f.tag === "BACKDROP" ? "BG" : (f.tag === "TEXT" ? "TXT" : "BTN");
      row.appendChild(tag);

      if (bindingFor(f.name)) {
        const dot = document.createElement("span");
        dot.className = "tree-bind-dot";
        dot.title = "已绑定 ui_layout_cfg.lua";
        row.appendChild(dot);
      }
      if (f.overridden) {
        const dot = document.createElement("span");
        dot.className = "tree-ov-dot";
        dot.title = "存在临时覆盖";
        row.appendChild(dot);
      }

      const nameSpan = document.createElement("span");
      nameSpan.textContent = f.name;
      row.appendChild(nameSpan);

      row.addEventListener("click", () => {
        if (state.mode !== "edit") setMode("edit");
        selectFrame(f.id);
      });
      frag.appendChild(row);
    }
    el.frameTree.appendChild(frag);
  }

  function renderAuditList() {
    const issues = (state.snapshot && state.snapshot.audit) || [];
    const errCnt = issues.filter((i) => i.severity === "error").length;
    el.auditCountBadge.textContent = String(issues.length);
    el.auditCountBadge.className = "count-badge" + (errCnt > 0 ? " has-err" : (issues.length > 0 ? " has-warn" : ""));

    el.auditList.innerHTML = "";
    if (issues.length === 0) {
      el.auditList.innerHTML = `<div class="empty-hint">当前场景 0 条布局体检告警。</div>`;
      return;
    }
    for (const iss of issues) {
      const card = document.createElement("div");
      card.className = "audit-item" + (iss.severity === "error" ? " error" : "");
      card.innerHTML = `
        <div class="audit-code">${iss.code} · ${iss.frameName}</div>
        <div class="audit-msg">${iss.message}</div>
        <div class="audit-src">${iss.sourceTag || ""}</div>
      `;
      card.addEventListener("click", () => {
        if (state.mode !== "edit") setMode("edit");
        selectFrame(iss.frameId);
      });
      el.auditList.appendChild(card);
    }
  }

  function renderInspector() {
    const f = frameById(state.selectedId);
    if (!f) {
      el.inspectorEmpty.style.display = "block";
      el.inspectorBody.style.display = "none";
      return;
    }
    el.inspectorEmpty.style.display = "none";
    el.inspectorBody.style.display = "flex";

    el.inspName.textContent = f.name;
    el.inspTag.textContent = f.tag;
    el.inspSource.textContent = `源码: ${f.sourceTag || "未知"}`;

    const bind = bindingFor(f.name);
    if (bind) {
      el.inspBind.className = "insp-bind bound";
      el.inspBind.textContent = `已绑定配置: ${bind.label}（可直接保存写回）`;
      el.btnSaveCfg.disabled = false;
    } else {
      el.inspBind.className = "insp-bind";
      el.inspBind.textContent = "内联 Lua 定位（支持实时预览 & 复制补丁）";
      el.btnSaveCfg.disabled = true;
    }

    el.inX.value = f.rect.x.toFixed(4);
    el.inY.value = f.rect.y.toFixed(4);
    el.inW.value = f.rect.w.toFixed(4);
    el.inH.value = f.rect.h.toFixed(4);
    el.inAlpha.value = String(f.alpha ?? 255);
    el.inFont.value = f.fontSize != null ? Number(f.fontSize).toFixed(4) : "";
    el.inFont.disabled = f.tag !== "TEXT";
    el.inVisible.checked = f.visible !== false;

    if (f.tag === "BACKDROP") {
      el.inspTexSection.style.display = "block";
      if (f.texture) {
        el.inspTexImg.src = `/api/tex?path=${encodeURIComponent(f.texture)}`;
        el.inspTexPath.textContent = f.texture;
      } else {
        el.inspTexImg.src = "";
        el.inspTexPath.textContent = "(无贴图)";
      }
      if (el.inTexSelect) {
        el.inTexSelect.value = f.texture || "";
      }
    } else {
      el.inspTexSection.style.display = "none";
    }

    if (f.tag === "TEXT") {
      el.inspTextSection.style.display = "block";
      el.inTextEdit.value = f.text || "";
      el.inAlignSelect.value = String(f.align ?? 2);
    } else {
      el.inspTextSection.style.display = "none";
    }

    el.btnRevertFrame.disabled = !f.overridden;
    el.btnSelectParent.disabled = !(f.parentId && f.parentId > 0);
  }

  function renderStatusBar() {
    const snap = state.snapshot;
    if (!snap) return;
    const m = snap.meta || {};
    const vis = snap.frames.filter((f) => f.effectiveVisible).length;
    el.statusMeta.textContent = `场景: ${m.scene} | 层数: ${m.floor}F | 阶段: ${m.phase}`;
    el.statusCounts.textContent = `可见帧: ${vis} / ${snap.frames.length}`;
    const errCount = (m.luaErrors || []).length;
    el.statusErrors.textContent = `Lua 报错: ${errCount}`;
    el.statusErrors.className = errCount > 0 ? "status-err" : "status-ok";
    if (errCount > 0) el.statusErrors.title = m.luaErrors.join("\n");

    el.btnReload.classList.toggle("stale-pulse", Boolean(snap.stale));
  }

  function applySnapshot(snap) {
    state.snapshot = snap;
    if (state.selectedId != null && !frameById(state.selectedId)) {
      state.selectedId = null;
    }
    renderScenes();
    renderNativeHud();
    renderFrames();
    renderAuditOverlay();
    renderEditOverlay();
    renderFrameTree();
    renderAuditList();
    renderInspector();
    renderStatusBar();
  }

  function selectFrame(fid) {
    state.selectedId = fid;
    renderEditOverlay();
    renderFrameTree();
    renderInspector();
  }

  function setMode(mode) {
    state.mode = mode;
    for (const btn of el.modeSwitch.querySelectorAll("button")) {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    }
    renderFrames();
    renderEditOverlay();
  }

  async function switchScene(sceneId) {
    try {
      const snap = await api("/api/scene", {
        scene: sceneId,
        heroId: el.heroSelect.value || undefined,
      });
      state.selectedId = null;
      applySnapshot(snap);
    } catch (e) { showToast(e.message, true); }
  }

  // Event wiring
  el.modeSwitch.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-mode]");
    if (btn) setMode(btn.dataset.mode);
  });

  el.heroSelect.addEventListener("change", () => {
    if (state.snapshot) switchScene(state.snapshot.meta.scene);
  });

  el.aspectSelect.addEventListener("change", () => {
    state.aspect = el.aspectSelect.value;
    el.viewport.className = `viewport aspect-${state.aspect.replace(":", "-")}`;
    requestAnimationFrame(() => renderFrames());
  });

  el.btnToggleNative.addEventListener("click", () => {
    state.showNative = !state.showNative;
    el.btnToggleNative.classList.toggle("active", state.showNative);
    renderNativeHud();
  });

  el.btnToggleGrid.addEventListener("click", () => {
    state.showGrid = !state.showGrid;
    el.btnToggleGrid.classList.toggle("active", state.showGrid);
    renderGrid();
  });

  el.btnToggleAudit.addEventListener("click", () => {
    state.showAudit = !state.showAudit;
    el.btnToggleAudit.classList.toggle("active", state.showAudit);
    renderAuditOverlay();
  });

  el.bgFileInput.addEventListener("change", (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      el.bgUnderlay.src = String(reader.result || "");
      el.bgUnderlay.style.display = "block";
      el.bgUnderlay.style.opacity = String(Number(el.bgOpacity.value) / 100);
      el.btnClearBg.style.display = "inline-block";
    };
    reader.readAsDataURL(file);
  });

  el.bgOpacity.addEventListener("input", () => {
    el.bgUnderlay.style.opacity = String(Number(el.bgOpacity.value) / 100);
  });

  el.btnClearBg.addEventListener("click", () => {
    el.bgUnderlay.src = "";
    el.bgUnderlay.style.display = "none";
    el.btnClearBg.style.display = "none";
    el.bgFileInput.value = "";
  });

  el.btnTick.addEventListener("click", async () => {
    try { applySnapshot(await api("/api/tick", { dt: 1.0 })); }
    catch (e) { showToast(e.message, true); }
  });

  el.btnReload.addEventListener("click", async () => {
    try {
      applySnapshot(await api("/api/reload", { keepOverrides: false }));
      showToast("已热重载 Lua 代码");
    } catch (e) { showToast(e.message, true); }
  });

  el.btnExportPng.addEventListener("click", () => {
    const q = new URLSearchParams({
      aspect: state.aspect,
      nativeHud: state.showNative ? "1" : "0",
      debugAudit: state.showAudit ? "1" : "0",
    });
    window.open(`/api/export_png?${q.toString()}`, "_blank");
  });

  // Left sidebar tabs
  document.querySelectorAll(".pane-tabs button").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".pane-tabs button").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  el.treeSearch.addEventListener("input", renderFrameTree);
  el.treeOnlyVis.addEventListener("change", renderFrameTree);

  // Inspector inputs
  const onInspNumberChange = () => {
    const f = frameById(state.selectedId);
    if (!f) return;
    const patch = {
      x: parseFloat(el.inX.value),
      y: parseFloat(el.inY.value),
      w: parseFloat(el.inW.value),
      h: parseFloat(el.inH.value),
      alpha: parseInt(el.inAlpha.value, 10),
    };
    if (f.tag === "TEXT" && el.inFont.value) {
      patch.fontSize = parseFloat(el.inFont.value);
    }
    pushOverride(f.name, patch);
  };
  [el.inX, el.inY, el.inW, el.inH, el.inAlpha, el.inFont].forEach((inp) => {
    inp.addEventListener("change", onInspNumberChange);
  });

  el.btnCenterX.addEventListener("click", () => {
    const f = frameById(state.selectedId);
    if (f) pushOverride(f.name, { x: Number((0.40 - f.rect.w * 0.5).toFixed(4)), y: f.rect.y, w: f.rect.w, h: f.rect.h });
  });
  el.btnCenterY.addEventListener("click", () => {
    const f = frameById(state.selectedId);
    if (f) pushOverride(f.name, { x: f.rect.x, y: Number((0.30 - f.rect.h * 0.5).toFixed(4)), w: f.rect.w, h: f.rect.h });
  });
  el.btnSelectParent.addEventListener("click", () => {
    const f = frameById(state.selectedId);
    if (f && f.parentId > 0) selectFrame(f.parentId);
  });

  el.btnSaveCfg.addEventListener("click", async () => {
    const f = frameById(state.selectedId);
    if (!f) return;
    try {
      const res = await api("/api/save_layout", { frameName: f.name, rect: f.rect });
      applySnapshot(res.snapshot);
      showToast(`已保存写入 ${res.label}`);
    } catch (e) { showToast(e.message, true); }
  });

  el.btnCopyLua.addEventListener("click", async () => {
    const f = frameById(state.selectedId);
    if (!f) return;
    try {
      const res = await api("/api/snippet", { frame: f, rect: f.rect });
      await navigator.clipboard.writeText(res.snippet);
      showToast("已复制 Lua 定位补丁到剪贴板");
    } catch (e) { showToast(e.message, true); }
  });

  el.btnRevertFrame.addEventListener("click", async () => {
    const f = frameById(state.selectedId);
    if (!f) return;
    try {
      applySnapshot(await api("/api/clear_override", { name: f.name }));
      showToast(`已撤销 ${f.name} 的修改`);
    } catch (e) { showToast(e.message, true); }
  });

  el.btnClearAllOverrides.addEventListener("click", async () => {
    try {
      applySnapshot(await api("/api/clear_override", { all: true }));
      showToast("已清空全部临时覆盖");
    } catch (e) { showToast(e.message, true); }
  });

  // Keyboard shortcuts
  window.addEventListener("keydown", (ev) => {
    if (ev.target && ["INPUT", "SELECT", "TEXTAREA"].includes(ev.target.tagName)) return;
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "s") {
      ev.preventDefault();
      if (!el.btnSaveCfg.disabled) el.btnSaveCfg.click();
      return;
    }
    if (ev.key.toLowerCase() === "e") {
      setMode(state.mode === "edit" ? "interact" : "edit");
      return;
    }
    if (ev.key.toLowerCase() === "g") {
      el.btnToggleGrid.click();
      return;
    }
    if (ev.key.toLowerCase() === "r") {
      el.btnReload.click();
      return;
    }
    if (state.mode === "edit" && state.selectedId != null) {
      const f = frameById(state.selectedId);
      if (!f) return;
      const step = ev.shiftKey ? 0.01 : 0.001;
      if (ev.key === "ArrowLeft")  { ev.preventDefault(); pushOverride(f.name, { x: Number((f.rect.x - step).toFixed(4)), y: f.rect.y, w: f.rect.w, h: f.rect.h }); }
      if (ev.key === "ArrowRight") { ev.preventDefault(); pushOverride(f.name, { x: Number((f.rect.x + step).toFixed(4)), y: f.rect.y, w: f.rect.w, h: f.rect.h }); }
      if (ev.key === "ArrowUp")    { ev.preventDefault(); pushOverride(f.name, { x: f.rect.x, y: Number((f.rect.y + step).toFixed(4)), w: f.rect.w, h: f.rect.h }); }
      if (ev.key === "ArrowDown")  { ev.preventDefault(); pushOverride(f.name, { x: f.rect.x, y: Number((f.rect.y - step).toFixed(4)), w: f.rect.w, h: f.rect.h }); }
    }
  });

  // Re-scale text sizes on window resize
  window.addEventListener("resize", () => {
    if (state.snapshot) renderFrames();
  });

  el.inVisible.addEventListener("change", () => {
    const f = frameById(state.selectedId);
    if (f) pushOverride(f.name, { visible: el.inVisible.checked });
  });
  el.inTexSelect.addEventListener("change", () => {
    const f = frameById(state.selectedId);
    if (f && el.inTexSelect.value) pushOverride(f.name, { texture: el.inTexSelect.value });
  });
  el.inTextEdit.addEventListener("change", () => {
    const f = frameById(state.selectedId);
    if (f && f.tag === "TEXT") pushOverride(f.name, { text: el.inTextEdit.value });
  });
  el.inAlignSelect.addEventListener("change", () => {
    const f = frameById(state.selectedId);
    if (f && f.tag === "TEXT") pushOverride(f.name, { align: parseInt(el.inAlignSelect.value, 10) });
  });

  el.btnSaveAllLayouts.addEventListener("click", async () => {
    if (!state.snapshot) return;
    const ov = state.snapshot.overrides || {};
    const items = [];
    for (const fname of Object.keys(ov)) {
      if (!bindingFor(fname)) continue;
      const f = state.snapshot.frames.find((x) => x.name === fname);
      if (f) items.push({ frameName: fname, rect: f.rect });
    }
    if (items.length === 0) {
      showToast("没有待保存的已绑定控件修改");
      return;
    }
    try {
      const res = await api("/api/save_all_layouts", { items });
      applySnapshot(res.snapshot);
      showToast(`已批量写入 ${res.count} 项配置`);
    } catch (e) { showToast(e.message, true); }
  });

  el.btnExportPreset.addEventListener("click", () => {
    const data = {
      overrides: (state.snapshot && state.snapshot.overrides) || {},
      theme: collectThemeForm(),
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "astral_ui_preset.json";
    a.click();
    URL.revokeObjectURL(a.href);
  });

  el.presetFileInput.addEventListener("change", async (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      if (parsed.overrides && typeof parsed.overrides === "object") {
        for (const [name, patch] of Object.entries(parsed.overrides)) {
          await api("/api/override", { name, ...patch });
        }
      }
      if (parsed.theme) {
        const res = await api("/api/save_theme", parsed.theme);
        if (res.customCfg) populateThemeForm(res.customCfg);
        applySnapshot(res.snapshot);
      } else {
        applySnapshot(await api("/api/state"));
      }
      showToast("已导入自定义预设");
    } catch (e) { showToast("预设导入失败: " + e.message, true); }
    ev.target.value = "";
  });

  const COLOR_LABELS = {
    panelBg: "面板底色",
    cardBg: "卡片底色",
    borderGold: "主描边金",
    textMain: "主文字色",
    textSub: "次文字色",
    gold: "增益金",
    ok: "正向绿",
    cyan: "冰青色",
    danger: "警示红",
  };
  const FONT_LABELS = {
    title: "标题",
    heading: "小标题",
    body: "正文",
    sub: "次要文",
    badge: "徽章",
  };

  function populateThemeForm(cfg) {
    if (!cfg) return;
    el.cfgFullCustomHud.checked = cfg.fullCustomHud !== false;
    const oh = cfg.overheadBar || {};
    el.ohEnabled.checked = oh.enabled !== false;
    el.ohShowName.checked = oh.showName !== false;
    el.ohShowMp.checked = oh.showMp !== false;
    el.ohShowShield.checked = oh.showShield !== false;
    el.ohShowResist.checked = oh.showResist !== false;
    el.ohHideNative.checked = oh.hideNativeBar !== false;
    el.ohW.value = Number(oh.w ?? 0.084).toFixed(3);
    el.ohH.value = Number(oh.h ?? 0.036).toFixed(3);
    el.ohHpH.value = Number(oh.hpH ?? 0.011).toFixed(3);
    el.ohMpH.value = Number(oh.mpH ?? 0.005).toFixed(3);
    el.ohZOffset.value = String(oh.zOffset ?? 185);
    el.ohScreenOy.value = Number(oh.screenOy ?? 0.016).toFixed(3);

    el.themeColorsGrid.innerHTML = "";
    const colors = cfg.colors || {};
    for (const [k, lbl] of Object.entries(COLOR_LABELS)) {
      if (!colors[k]) continue;
      const wrap = document.createElement("label");
      wrap.innerHTML = `<span>${lbl}</span><input type="color" data-ckey="${k}" value="#${colors[k]}" />`;
      el.themeColorsGrid.appendChild(wrap);
    }

    el.themeFontsGrid.innerHTML = "";
    const fonts = cfg.fonts || {};
    for (const [k, lbl] of Object.entries(FONT_LABELS)) {
      if (fonts[k] == null) continue;
      const wrap = document.createElement("label");
      wrap.innerHTML = `<span>${lbl}</span><input type="number" step="0.0004" data-fkey="${k}" value="${Number(fonts[k]).toFixed(4)}" />`;
      el.themeFontsGrid.appendChild(wrap);
    }
  }

  function collectThemeForm() {
    const colors = {};
    for (const inp of el.themeColorsGrid.querySelectorAll("input[data-ckey]")) {
      colors[inp.dataset.ckey] = inp.value.replace("#", "").toUpperCase();
    }
    const fonts = {};
    for (const inp of el.themeFontsGrid.querySelectorAll("input[data-fkey]")) {
      fonts[inp.dataset.fkey] = parseFloat(inp.value);
    }
    return {
      fullCustomHud: el.cfgFullCustomHud.checked,
      overheadBar: {
        enabled: el.ohEnabled.checked,
        showName: el.ohShowName.checked,
        showMp: el.ohShowMp.checked,
        showShield: el.ohShowShield.checked,
        showResist: el.ohShowResist.checked,
        hideNativeBar: el.ohHideNative.checked,
        w: parseFloat(el.ohW.value),
        h: parseFloat(el.ohH.value),
        hpH: parseFloat(el.ohHpH.value),
        mpH: parseFloat(el.ohMpH.value),
        zOffset: parseInt(el.ohZOffset.value, 10),
        screenOy: parseFloat(el.ohScreenOy.value),
      },
      colors,
      fonts,
    };
  }

  el.btnSaveTheme.addEventListener("click", async () => {
    try {
      const res = await api("/api/save_theme", collectThemeForm());
      if (res.customCfg) populateThemeForm(res.customCfg);
      applySnapshot(res.snapshot);
      showToast("主题配色、字号与头顶血条配置已写回 ui_layout_cfg.lua");
    } catch (e) { showToast(e.message, true); }
  });

  // Poll stale Lua files gently
  setInterval(async () => {
    try {
      const h = await api("/api/health");
      el.btnReload.classList.toggle("stale-pulse", Boolean(h.stale));
    } catch (_) {}
  }, 2500);

  // Boot
  (async () => {
    try {
      const [snap, texData, customCfg] = await Promise.all([
        api("/api/state"),
        api("/api/textures"),
        api("/api/custom_cfg"),
      ]);
      if (el.inTexSelect && texData && Array.isArray(texData.textures)) {
        const emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "— 选择替换贴图 —";
        el.inTexSelect.appendChild(emptyOpt);
        for (const t of texData.textures) {
          const opt = document.createElement("option");
          opt.value = t;
          opt.textContent = t;
          el.inTexSelect.appendChild(opt);
        }
      }
      if (customCfg) populateThemeForm(customCfg);
      applySnapshot(snap);
    } catch (e) {
      showToast("无法连接本地 UI Studio 服务: " + e.message, true);
    }
  })();
})();
