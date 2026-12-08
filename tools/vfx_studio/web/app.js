// Main controller for War3 VFX & Hero Model WebGL2 Studio (Phase 1 Asset/Hero + Phase 2 Live-Lua Skill Replay).
import { MdxModelRuntime, SceneInstance, mat4LookAt, mat4Mul, mat4Perspective } from "/mdx_scene.js";
import { WebGLVfxRenderer } from "/webgl_renderer.js";

const el = (id) => document.getElementById(id);

const state = {
  mode: "asset", // "asset" | "skill"
  catalog: [],
  filter: "all",
  search: "",
  selectedPath: null,
  currentPayload: null,
  currentMtime: 0,
  instances: [],
  playing: true,
  speed: 1.0,
  loop: true,
  simulateAddAlpha: false,
  ground: "slate",
  camPreset: "combat",
  orbit: { yaw: -Math.PI * 0.62, pitch: (56 * Math.PI) / 180, dist: 520, target: [0, 0, 50] },
  opts: {
    showGrid: true,
    showRuler: false,
    showAtch: false,
    showClid: false,
    showBones: false,
    showWireframe: false,
    backfaceDebug: false,
  },
  bustToken: String(Date.now()),
  // Phase 2 Live-Lua Skill Replay state
  skillCatalog: [],
  skillHero: "H009",
  skillSlot: "r",
  replayData: null,
  replayTimeSec: 0,
  runtimeCache: new Map(), // relPath -> MdxModelRuntime | null
  replayPool: new Map(),   // key ("caster" | "fx:<id>") -> SceneInstance
  replayFrame: null,
  lastReplayIdx: -1,
};

let renderer = null;
let overlayCtx = null;

function makeUnitMat4(x, y, z, facingDeg) {
  const r = ((facingDeg || 0) * Math.PI) / 180;
  const c = Math.cos(r), s = Math.sin(r);
  return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, x || 0, y || 0, z || 0, 1]);
}

function buildCamera(canvas) {
  const aspect = Math.max(0.2, canvas.clientWidth / Math.max(1, canvas.clientHeight));
  const inst = state.instances[0];
  const cams = (state.mode === "asset" && inst) ? (inst.runtime.data.cameras || []) : [];

  if (state.mode === "asset" && state.camPreset === "cams" && cams.length > 0) {
    const c = cams[0];
    const eye = c.position;
    const target = c.target;
    const view = mat4LookAt(eye, target, [0, 0, 1]);
    const proj = mat4Perspective(c.fov || 0.785, aspect, Math.max(0.5, c.nearClip || 4), Math.max(500, c.farClip || 2000));
    const vp = mat4Mul(new Float32Array(16), proj, view);
    return _cameraVectors(eye, target, vp, proj, view);
  }

  const { yaw, pitch, dist, target } = state.orbit;
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const eye = [
    target[0] + dist * cp * Math.cos(yaw),
    target[1] + dist * cp * Math.sin(yaw),
    target[2] + dist * sp,
  ];
  const view = mat4LookAt(eye, target, [0, 0, 1]);
  const proj = mat4Perspective((34 * Math.PI) / 180, aspect, 4.0, 9500.0);
  const vp = mat4Mul(new Float32Array(16), proj, view);
  return _cameraVectors(eye, target, vp, proj, view);
}

function _cameraVectors(eye, target, vp, proj, view) {
  let fx = target[0] - eye[0], fy = target[1] - eye[1], fz = target[2] - eye[2];
  const fl = Math.hypot(fx, fy, fz) || 1;
  fx /= fl; fy /= fl; fz /= fl;
  let rx = fy * 1 - fz * 0, ry = fz * 0 - fx * 1, rz = 0;
  let rl = Math.hypot(rx, ry, rz);
  if (rl < 1e-4) { rx = 1; ry = 0; rz = 0; rl = 1; }
  rx /= rl; ry /= rl;
  const ux = ry * fz - rz * fy;
  const uy = rz * fx - rx * fz;
  const uz = rx * fy - ry * fx;
  return { eye, target, vp, proj, view, fwd: [fx, fy, fz], right: [rx, ry, rz], up: [ux, uy, uz] };
}

function fitCameraToModel(model, preset = null) {
  if (preset) state.camPreset = preset;
  const st = model.stats;
  const cx = (st.geomMin[0] + st.geomMax[0]) * 0.5;
  const cy = (st.geomMin[1] + st.geomMax[1]) * 0.5;
  const cz = (st.geomMin[2] + st.geomMax[2]) * 0.5;
  const span = Math.max(90, st.xSpan || 0, st.ySpan || 0, st.zSpan || 0);
  const dist = Math.max(240, span * 2.25);
  state.orbit.target = [cx, cy, cz];
  state.orbit.dist = dist;
  applyOrbitPresetAngles();
  syncCamButtons();
}

function fitCameraToArena(tx, ty, preset = "combat") {
  state.camPreset = preset;
  const distSpan = Math.max(460, Math.hypot(tx, ty) * 1.45);
  state.orbit.target = [tx * 0.48, ty * 0.48, 45];
  state.orbit.dist = distSpan * 1.75;
  applyOrbitPresetAngles();
  syncCamButtons();
}

function applyOrbitPresetAngles() {
  if (state.camPreset === "front") {
    state.orbit.yaw = 0; state.orbit.pitch = 0.08;
  } else if (state.camPreset === "side") {
    state.orbit.yaw = -Math.PI * 0.5; state.orbit.pitch = 0.08;
  } else if (state.camPreset === "back") {
    state.orbit.yaw = Math.PI * 0.92; state.orbit.pitch = 0.14;
  } else if (state.camPreset === "top") {
    state.orbit.yaw = -Math.PI * 0.5; state.orbit.pitch = 1.46;
  } else if (state.camPreset === "combat") {
    state.orbit.yaw = -Math.PI * 0.58; state.orbit.pitch = (52 * Math.PI) / 180;
  }
}

function syncCamButtons() {
  document.querySelectorAll("#cameraBar .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.cam === state.camPreset);
  });
  const isCams = state.mode === "asset" && state.camPreset === "cams";
  el("portraitGuide").classList.toggle("hidden", !isCams);
}

function renderCatalog() {
  const listEl = el("assetList");
  const q = state.search.trim().toLowerCase();
  const filtered = state.catalog.filter((it) => {
    if (state.filter === "fm3" && !it.hasFilterMode3) return false;
    if (state.filter !== "all" && state.filter !== "fm3" && it.assetType !== state.filter) return false;
    if (q && !it.path.toLowerCase().includes(q) && !it.name.toLowerCase().includes(q)) return false;
    return true;
  });

  const groups = new Map();
  for (const it of filtered) {
    if (!groups.has(it.folder)) groups.set(it.folder, []);
    groups.get(it.folder).push(it);
  }

  listEl.innerHTML = "";
  for (const [folder, items] of groups.entries()) {
    const hdr = document.createElement("div");
    hdr.className = "folder-hdr";
    hdr.textContent = `${folder} (${items.length})`;
    listEl.appendChild(hdr);

    for (const it of items) {
      const row = document.createElement("div");
      row.className = "asset-item" + (it.path === state.selectedPath ? " selected" : "");
      const badges = [];
      if (it.assetType === "hero") badges.push(`<span class="tag hero">HERO</span>`);
      else if (it.assetType === "portrait") badges.push(`<span class="tag portrait">3D头像</span>`);
      else if (it.assetType === "prop") badges.push(`<span class="tag prop">PROP</span>`);
      if (it.hasFilterMode3) badges.push(`<span class="tag fm3">FM3</span>`);
      if (it.errors > 0) badges.push(`<span class="tag err">${it.errors}E</span>`);
      else if (it.warnings === 0) badges.push(`<span class="tag ok">OK</span>`);

      row.innerHTML = `<span class="asset-name" title="${it.path}">${it.name}</span><span class="asset-badges">${badges.join("")}</span>`;
      row.addEventListener("click", () => loadModel(it.path));
      listEl.appendChild(row);
    }
  }
}

function renderSkillCatalog() {
  const box = el("skillCatalogList");
  box.innerHTML = "";
  for (const h of state.skillCatalog) {
    const grp = document.createElement("div");
    grp.className = "hero-skill-group";
    const modelTag = h.modelPath ? `<span class="tag hero">3D英雄</span>` : `<span class="tag prop">参照体</span>`;
    grp.innerHTML = `<div class="hero-skill-hd"><span>${h.heroId} · ${h.name}</span>${modelTag}</div>`;
    const grid = document.createElement("div");
    grid.className = "skill-slot-grid";
    for (const sl of h.slots || []) {
      const btn = document.createElement("button");
      const active = h.heroId === state.skillHero && sl.slot === state.skillSlot;
      btn.className = "skill-slot-btn" + (active ? " active" : "");
      btn.textContent = `${sl.slot.toUpperCase()} · ${sl.name}`;
      btn.onclick = () => runSkillReplay(h.heroId, sl.slot);
      grid.appendChild(btn);
    }
    grp.appendChild(grid);
    box.appendChild(grp);
  }
}

function renderInspector(payload) {
  const m = payload.model;
  const audit = payload.audit;
  const st = m.stats;

  el("hudModelTitle").textContent = `${m.sourcePath}  [${m.assetType.toUpperCase()}]`;
  el("hudHint").textContent = "左键旋转 · 右键/Shift拖动平移 · 滚轮缩放 · Space 播放/暂停 · B 切换 DX9/AddAlpha";

  const jumpBar = el("pairedJumpBar");
  jumpBar.innerHTML = "";
  if (payload.pairedPortrait) {
    const btn = document.createElement("button");
    btn.textContent = `查看配对 3D 头像 (${payload.pairedPortrait.split("/").pop()}) →`;
    btn.onclick = () => loadModel(payload.pairedPortrait, true);
    jumpBar.appendChild(btn);
    jumpBar.classList.remove("hidden");
  } else if (payload.pairedHero) {
    const btn = document.createElement("button");
    btn.textContent = `← 返回英雄主模型 (${payload.pairedHero.split("/").pop()})`;
    btn.onclick = () => loadModel(payload.pairedHero, false);
    jumpBar.appendChild(btn);
    jumpBar.classList.remove("hidden");
  } else {
    jumpBar.classList.add("hidden");
  }

  const cells = [
    ["三角面", st.triangles],
    ["顶点数", st.vertices],
    ["文件体积", `${(st.fileSize / 1024).toFixed(1)}KB`],
    ["网格/骨骼", `${st.geosets}/${st.bones}`],
    ["粒子/丝带", `${st.emitters}/${st.ribbons}`],
    ["序列/挂点", `${m.seqs.length}/${st.attachments}`],
    ["X跨度(+X)", `${st.xSpan}u`],
    ["Y跨度", `${st.ySpan}u`],
    ["Z高度", `${st.zSpan}u`],
  ];
  el("statsGrid").innerHTML = cells
    .map(([k, v]) => `<div class="stat-cell"><div class="stat-k">${k}</div><div class="stat-v">${v}</div></div>`)
    .join("");

  renderAuditBox(audit, "MDX800 结构、DX9 混合模式、贴图与预算均符合实机规范。");

  const ml = el("materialList");
  const texs = m.textures || [];
  ml.innerHTML = (m.materials || [])
    .map((mat) =>
      (mat.layers || [])
        .map((lyr) => {
          const tObj = texs[lyr.textureId];
          const tName = tObj ? (tObj.path || `Replaceable#${tObj.replaceableId}`) : `TEX[${lyr.textureId}]`;
          const fmCls = `fm${lyr.filterMode}`;
          const txTag = lyr.tvertexAnimId >= 0 ? ` · TXAN#${lyr.tvertexAnimId}` : "";
          return `<div class="mat-item">
            <div class="mat-row">
              <strong>MTLS[${mat.id}].L${lyr.index}</strong>
              <span class="fm-pill ${fmCls}">${lyr.filterMode}:${lyr.filterModeName}</span>
            </div>
            <div class="mat-sub">${(lyr.shadingNames || []).join(", ") || "Shaded"}${txTag}</div>
            <div class="mat-sub">${tName}</div>
          </div>`;
        })
        .join("")
    )
    .join("");

  const tg = el("textureGrid");
  const ta = audit.textureAnalytics || {};
  tg.innerHTML = texs
    .map((t) => {
      const info = ta[String(t.id)] || {};
      const short = t.path ? t.path.split(/[\\/]/).pop() : `Repl#${t.replaceableId}`;
      const src = `/api/texture?path=${encodeURIComponent(t.path || "")}&repl=${t.replaceableId || 0}&v=${encodeURIComponent(state.bustToken)}`;
      return `<div class="tex-card" title="${t.path || short}">
        <img class="tex-thumb" src="${src}" alt="${short}" />
        <div class="tex-name">${short}</div>
        <div class="tex-meta">${info.width || "?"}×${info.height || "?"} · L${info.meanLuma ?? "-"}</div>
      </div>`;
    })
    .join("");

  const hm = [];
  if (m.attachments.length) {
    hm.push(`<div><strong>ATCH (${m.attachments.length})</strong>: ${m.attachments.map((a) => `<span class="meta-chip">${a.name}</span>`).join("")}</div>`);
  }
  if (m.collisions.length) {
    hm.push(`<div><strong>CLID (${m.collisions.length})</strong>: ${m.collisions.map((c) => `<span class="meta-chip">${c.shapeName} r=${Math.round(c.radius || 0)}</span>`).join("")}</div>`);
  }
  if (m.cameras.length) {
    hm.push(`<div><strong>CAMS (${m.cameras.length})</strong>: ${m.cameras.map((c) => `<span class="meta-chip">${c.name} FOV=${c.fovDeg.toFixed(1)}°</span>`).join("")}</div>`);
  }
  if (!hm.length) hm.push(`<span style="color:var(--muted)">纯特效模型（无 ATCH / CLID / CAMS）</span>`);
  el("heroMetaBody").innerHTML = hm.join("");
}

function renderAuditBox(audit, okText) {
  const ab = el("auditSummaryBadge");
  ab.textContent = `${audit.errors} 错 / ${audit.warnings} 警`;
  ab.className = "badge " + (audit.errors > 0 ? "err" : (audit.warnings > 0 ? "warn" : "ok"));
  const al = el("auditList");
  if (!audit.issues || !audit.issues.length) {
    al.innerHTML = `<div class="audit-item info"><div class="audit-code">全部通过</div><div class="audit-msg">${okText}</div></div>`;
  } else {
    al.innerHTML = audit.issues
      .map(
        (it) => `<div class="audit-item ${it.severity}">
          <div class="audit-code"><span>${it.code}</span><span>${it.target}</span></div>
          <div class="audit-msg">${it.message}</div>
          ${it.suggestion ? `<div class="audit-sug">建议：${it.suggestion}</div>` : ""}
        </div>`
      )
      .join("");
  }
}

function renderSkillInspector(rec) {
  const au = rec.audit || { errors: 0, warnings: 0, issues: [], beamMetrics: {} };
  const tel = rec.telemetry || {};
  const bm = au.beamMetrics || {};
  el("hudModelTitle").textContent = `[技能回放] ${rec.heroId}:${rec.slot.toUpperCase()} ${rec.skillName} (${rec.terrainMode}/${rec.dummyMode})`;
  el("hudHint").textContent = "左键旋转 · Alt+左键点地面重选360°目标 · 滚轮缩放 · Space 播放/暂停 · B 切换 DX9/AddAlpha";
  el("pairedJumpBar").classList.add("hidden");

  const cells = [
    ["总特效", `${tel.totalEffectsCreated || 0}/${tel.totalEffectsDestroyed || 0}`],
    ["句柄泄露", (tel.leakedEffects || []).length],
    ["录制帧数", (rec.frames || []).length],
    ["3D光束采样", bm.samples || 0],
    ["光束最大误差", bm.samples ? `${bm.maxTipErr}u` : "-"],
    ["去重丢弃", (tel.dedupCollisions || []).length],
    ["目标 X", Math.round(rec.target.x)],
    ["目标 Y", Math.round(rec.target.y)],
    ["目标 Z(地形)", rec.target.z],
  ];
  el("statsGrid").innerHTML = cells
    .map(([k, v]) => `<div class="stat-cell"><div class="stat-k">${k}</div><div class="stat-v">${v}</div></div>`)
    .join("");

  renderAuditBox(au, "0 句柄泄露、3D 变换矩阵与落点精确、ANcl 动画保活与冷却安全全部达标。");

  // List unique custom MDX models referenced by this skill (clickable to inspect in Asset Mode!)
  const ml = el("materialList");
  ml.innerHTML = (rec.modelsUsed || [])
    .map((mp) => {
      const short = mp.split("/").pop();
      const loaded = state.runtimeCache.get(mp);
      const badge = loaded ? `<span class="fm-pill fm4">自定义MDX</span>` : `<span class="fm-pill fm2">原版MPQ</span>`;
      return `<div class="fx-jump-row" data-jump-mdx="${mp}" title="点击切到资产模式检查此 MDX">
        <span>${short}</span>${badge}
      </div>`;
    })
    .join("");
  ml.querySelectorAll(".fx-jump-row").forEach((row) => {
    row.onclick = () => {
      const mp = row.dataset.jumpMdx;
      if (state.runtimeCache.get(mp)) {
        switchMode("asset");
        loadModel(mp);
      }
    };
  });

  el("textureGrid").innerHTML = `<div style="grid-column:1/-1;color:var(--muted);font-size:11px">点击上方任意自定义 MDX 可跳转资产检查模式查看其材质与贴图。</div>`;
  const anims = (tel.animEvents || []).slice(0, 8).map((a) => `<span class="meta-chip">${a.t}s ${a.anim}</span>`).join("");
  el("heroMetaBody").innerHTML = `<div><strong>施法动画事件 (${(tel.animEvents || []).length})</strong><br/>${anims || "无"}</div>` +
    `<div style="margin-top:4px"><strong>音效触发</strong>: ${(tel.sfxEvents || []).length} 次</div>`;
}

async function ensureRuntime(relPath) {
  if (!relPath) return null;
  if (state.runtimeCache.has(relPath)) return state.runtimeCache.get(relPath);
  try {
    const r = await fetch(`/api/model?path=${encodeURIComponent(relPath)}`);
    if (!r.ok) {
      state.runtimeCache.set(relPath, null);
      return null;
    }
    const payload = await r.json();
    const rt = new MdxModelRuntime(payload.model);
    state.runtimeCache.set(relPath, rt);
    return rt;
  } catch (_) {
    state.runtimeCache.set(relPath, null);
    return null;
  }
}

function selectAnimOnInstance(inst, animName) {
  const seqs = inst.runtime.data.seqs || [];
  if (!seqs.length) return;
  const want = (animName || "").toLowerCase();
  let idx = seqs.findIndex((s) => s.name.toLowerCase() === want);
  if (idx < 0 && want) idx = seqs.findIndex((s) => s.name.toLowerCase().startsWith(want));
  if (idx < 0) idx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("stand"));
  if (idx < 0) idx = 0;
  if (inst.seqIndex !== idx) inst.selectSequence(idx, false);
}

function syncReplayInstances(dtSec, playing) {
  const rec = state.replayData;
  if (!rec || !rec.frames || !rec.frames.length) {
    state.instances = [];
    state.replayFrame = null;
    return;
  }
  const dur = Math.max(0.05, rec.duration || 3.0);
  if (playing && dtSec > 0) {
    state.replayTimeSec += dtSec;
    if (state.replayTimeSec > dur) {
      if (state.loop) {
        state.replayTimeSec = state.replayTimeSec % dur;
        state.replayPool.clear();
      } else {
        state.replayTimeSec = dur;
      }
    }
  }
  const dtFrame = rec.dt || 0.05;
  const idx = Math.max(0, Math.min(rec.frames.length - 1, Math.floor(state.replayTimeSec / dtFrame + 0.5)));
  const fr = rec.frames[idx];
  state.replayFrame = fr;
  const scrubJump = state.lastReplayIdx >= 0 && Math.abs(idx - state.lastReplayIdx) > 3;
  state.lastReplayIdx = idx;

  const activeKeys = new Set();
  const out = [];

  // 1. Caster & any custom-model units
  for (const u of fr.units || []) {
    const rt = state.runtimeCache.get(u.modelPath);
    if (!rt) continue;
    const key = `u:${u.id}`;
    activeKeys.add(key);
    let inst = state.replayPool.get(key);
    if (!inst) {
      inst = new SceneInstance(rt);
      inst.loop = true;
      state.replayPool.set(key, inst);
    }
    inst.worldMatrix = makeUnitMat4(u.x, u.y, u.z, u.facingDeg);
    selectAnimOnInstance(inst, u.anim);
    inst.step(playing ? dtSec : 0, playing);
    out.push(inst);
  }

  // 2. Active custom VFX models
  for (const e of fr.effects || []) {
    const rt = state.runtimeCache.get(e.modelPath);
    if (!rt) continue;
    const key = `fx:${e.id}`;
    activeKeys.add(key);
    let inst = state.replayPool.get(key);
    if (!inst) {
      inst = new SceneInstance(rt);
      inst.loop = true;
      const seqs = rt.data.seqs || [];
      const bIdx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("birth"));
      const sIdx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("stand"));
      inst.selectSequence(bIdx >= 0 ? bIdx : (sIdx >= 0 ? sIdx : 0), true);
      state.replayPool.set(key, inst);
    }
    if (e.mat4 && e.mat4.length === 16) {
      inst.worldMatrix = new Float32Array(e.mat4);
    }
    // Transition Birth -> Stand naturally by ageSec
    const seqs = rt.data.seqs || [];
    const bIdx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("birth"));
    const sIdx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("stand"));
    if (bIdx >= 0 && sIdx >= 0 && e.ageSec * 1000 > (seqs[bIdx].duration || 180) && inst.seqIndex === bIdx) {
      inst.selectSequence(sIdx, false);
    }
    if (scrubJump || !playing) {
      const seq = inst.currentSeq();
      const tMs = seq.start + ((e.ageSec * 1000) % Math.max(1, seq.duration || 1000));
      inst.seekTo(tMs);
    } else {
      inst.step(dtSec, true);
    }
    out.push(inst);
  }

  // Prune ended FX instances from pool
  for (const k of Array.from(state.replayPool.keys())) {
    if (!activeKeys.has(k)) state.replayPool.delete(k);
  }
  state.instances = out;
}

async function runSkillReplay(heroId, slot, preserveCam = false) {
  state.skillHero = heroId;
  state.skillSlot = slot;
  renderSkillCatalog();
  el("hudModelTitle").textContent = `正在运行真 Lua 录制 ${heroId}:${slot.toUpperCase()} ...`;

  const tx = Number(el("inpTargetX").value) || 480;
  const ty = Number(el("inpTargetY").value) || 220;
  const terrain = el("selTerrain").value || "slope";
  const dummy = el("selDummy").value || "pack";

  const url = `/api/replay/run?hero=${encodeURIComponent(heroId)}&slot=${encodeURIComponent(slot)}&tx=${tx}&ty=${ty}&terrain=${encodeURIComponent(terrain)}&dummy=${encodeURIComponent(dummy)}`;
  const resp = await fetch(url);
  if (!resp.ok) {
    el("hudModelTitle").textContent = `录制失败 (${resp.status})`;
    return;
  }
  const rec = await resp.json();
  // Preload all custom MDX models referenced in recording
  await Promise.all((rec.modelsUsed || []).map((mp) => ensureRuntime(mp)));

  state.replayData = rec;
  state.replayTimeSec = 0;
  state.lastReplayIdx = -1;
  state.replayPool.clear();
  state.playing = true;
  el("btnPlay").textContent = "⏸ 暂停";

  // Populate seqSelect with replay summary label
  const sel = el("seqSelect");
  sel.innerHTML = `<option value="0">${rec.heroId}:${rec.slot.toUpperCase()} ${rec.skillName} (${rec.duration}s)</option>`;

  if (!preserveCam) fitCameraToArena(tx, ty, "combat");
  renderSkillInspector(rec);
  syncReplayInstances(0, false);
}

function switchMode(newMode) {
  if (state.mode === newMode) return;
  state.mode = newMode;
  document.querySelectorAll("#modeBar .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === newMode);
  });
  el("assetSidebarPane").classList.toggle("hidden", newMode !== "asset");
  el("skillSidebarPane").classList.toggle("hidden", newMode !== "skill");
  el("btnCamPortrait").disabled = newMode === "skill" || !((state.currentPayload && state.currentPayload.model.cameras || []).length > 0);
  syncCamButtons();

  if (newMode === "skill") {
    if (!state.skillCatalog.length) {
      fetch("/api/replay/skills")
        .then((r) => r.json())
        .then((d) => {
          state.skillCatalog = d.heroes || [];
          renderSkillCatalog();
          runSkillReplay(state.skillHero, state.skillSlot);
        });
    } else if (!state.replayData) {
      runSkillReplay(state.skillHero, state.skillSlot);
    } else {
      renderSkillInspector(state.replayData);
      fitCameraToArena(state.replayData.target.x, state.replayData.target.y, "combat");
    }
  } else if (state.currentPayload) {
    loadModel(state.currentPayload.model.sourcePath, false, false);
  }
}

function populateSequences(model) {
  const sel = el("seqSelect");
  sel.innerHTML = "";
  const seqs = model.seqs || [];
  let defaultIdx = 0;
  const standIdx = seqs.findIndex((s) => s.name.toLowerCase() === "stand" || s.name.toLowerCase().startsWith("stand"));
  const portIdx = seqs.findIndex((s) => s.name.toLowerCase().startsWith("portrait"));
  if (model.assetType === "portrait" && portIdx >= 0) defaultIdx = portIdx;
  else if (standIdx >= 0 && seqs[standIdx].duration >= 120) defaultIdx = standIdx;

  seqs.forEach((sq, i) => {
    const opt = document.createElement("option");
    opt.value = String(i);
    opt.textContent = `${sq.name} (${sq.duration}ms)`;
    sel.appendChild(opt);
  });
  sel.value = String(defaultIdx);
  return defaultIdx;
}

async function loadModel(relPath, forceCams = false, preserveCamera = false) {
  const resp = await fetch(`/api/model?path=${encodeURIComponent(relPath)}`);
  if (!resp.ok) return;
  const payload = await resp.json();
  state.selectedPath = payload.model.sourcePath;
  state.currentPayload = payload;
  state.currentMtime = payload.mtime;
  state.bustToken = String(Date.now());

  const rt = new MdxModelRuntime(payload.model);
  state.runtimeCache.set(payload.model.sourcePath, rt);
  const inst = new SceneInstance(rt);
  const seqIdx = populateSequences(payload.model);
  inst.loop = state.loop;
  inst.selectSequence(seqIdx, true);
  state.instances = [inst];

  const hasCams = (payload.model.cameras || []).length > 0;
  el("btnCamPortrait").disabled = !hasCams;

  if (!preserveCamera) {
    const isHero = payload.model.assetType === "hero";
    const isPort = payload.model.assetType === "portrait";
    state.opts.showAtch = isHero;
    state.opts.showClid = isHero;
    state.opts.showRuler = isHero;
    el("chkAtch").checked = state.opts.showAtch;
    el("chkClid").checked = state.opts.showClid;
    el("chkRuler").checked = state.opts.showRuler;

    if ((forceCams || isPort) && hasCams) {
      fitCameraToModel(payload.model, "cams");
    } else {
      fitCameraToModel(payload.model, "combat");
    }
  }

  renderCatalog();
  renderInspector(payload);
}

function draw2DOverlay(camera) {
  const canvas = el("overlayCanvas");
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(1, Math.floor(canvas.clientWidth * dpr));
  const h = Math.max(1, Math.floor(canvas.clientHeight * dpr));
  if (canvas.width !== w || canvas.height !== h) {
    canvas.width = w;
    canvas.height = h;
  }
  overlayCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
  overlayCtx.clearRect(0, 0, canvas.clientWidth, canvas.clientHeight);

  const cw = canvas.clientWidth, ch = canvas.clientHeight;
  const project = (pt) => {
    const m = camera.vp;
    const x = m[0] * pt[0] + m[4] * pt[1] + m[8] * pt[2] + m[12];
    const y = m[1] * pt[0] + m[5] * pt[1] + m[9] * pt[2] + m[13];
    const wClip = m[3] * pt[0] + m[7] * pt[1] + m[11] * pt[2] + m[15];
    if (wClip <= 0.01) return null;
    return [(x / wClip * 0.5 + 0.5) * cw, (0.5 - y / wClip * 0.5) * ch];
  };

  overlayCtx.font = "600 11px ui-monospace, Menlo, monospace";

  if (state.mode === "skill" && state.replayFrame) {
    const fr = state.replayFrame;
    for (const u of fr.units || []) {
      const p = project([u.x, u.y, u.z + (u.role === "caster" ? 128 : 92)]);
      if (!p) continue;
      const lbl = u.role === "caster"
        ? `${u.heroId} [${u.anim}] Z+${Math.round(u.flyHeight || 0)}`
        : `靶子 (tz=${Math.round(u.terrainZ || 0)})`;
      overlayCtx.fillStyle = "rgba(12,16,24,0.75)";
      const tw = overlayCtx.measureText(lbl).width;
      overlayCtx.fillRect(p[0] - tw / 2 - 4, p[1] - 11, tw + 8, 15);
      overlayCtx.fillStyle = u.role === "caster" ? "#6ee7b7" : "#fca5a5";
      overlayCtx.fillText(lbl, p[0] - tw / 2, p[1]);
    }
    for (const al of fr.aimLines || []) {
      const p = project(al.tip);
      if (!p) continue;
      const lbl = `光束落点 err=${al.err}u`;
      overlayCtx.fillStyle = "rgba(8,26,38,0.85)";
      const tw = overlayCtx.measureText(lbl).width;
      overlayCtx.fillRect(p[0] + 8, p[1] - 11, tw + 8, 15);
      overlayCtx.fillStyle = "#38bdf8";
      overlayCtx.fillText(lbl, p[0] + 12, p[1]);
    }
    for (const tt of fr.floatTexts || []) {
      const p = project([tt.x, tt.y, tt.z]);
      if (!p) continue;
      const clean = String(tt.text || "").replace(/\|c[0-9a-fA-F]{8}|\|r/g, "");
      overlayCtx.fillStyle = "#ffe082";
      overlayCtx.fillText(clean, p[0] - 20, p[1]);
    }
    return;
  }

  if (state.opts.showGrid && state.camPreset !== "cams") {
    for (const mark of [200, 400, 600, 760]) {
      const p = project([mark, 20, 2]);
      if (p) {
        overlayCtx.fillStyle = "rgba(255,210,102,0.85)";
        overlayCtx.fillText(`+${mark}`, p[0] - 12, p[1]);
      }
    }
  }

  if (state.opts.showRuler && state.camPreset !== "cams") {
    const p = project([68, -20, 94]);
    if (p) {
      overlayCtx.fillStyle = "#ffe082";
      overlayCtx.fillText("90u 标准英雄高", p[0] + 6, p[1]);
    }
  }

  if (state.opts.showAtch && state.instances.length) {
    const inst = state.instances[0];
    for (const at of inst.runtime.data.attachments || []) {
      const m = inst.nodeMatrices.get(at.objectId) || inst.worldMatrix;
      const pv = at.pivot || [0, 0, 0];
      const wp = [
        m[0] * pv[0] + m[4] * pv[1] + m[8] * pv[2] + m[12],
        m[1] * pv[0] + m[5] * pv[1] + m[9] * pv[2] + m[13],
        m[2] * pv[0] + m[6] * pv[1] + m[10] * pv[2] + m[14],
      ];
      const p = project(wp);
      if (!p) continue;
      const txt = `${at.name.replace(" Ref", "")} (z=${Math.round(wp[2])})`;
      const tw = overlayCtx.measureText(txt).width;
      overlayCtx.fillStyle = "rgba(12,16,24,0.78)";
      overlayCtx.fillRect(p[0] + 6, p[1] - 11, tw + 8, 15);
      overlayCtx.fillStyle = "#ff9ad5";
      overlayCtx.fillText(txt, p[0] + 10, p[1]);
    }
  }
}

function raycastGroundZ0(canvas, clientX, clientY, camera) {
  const rect = canvas.getBoundingClientRect();
  const nx = ((clientX - rect.left) / rect.width) * 2 - 1;
  const ny = 1 - ((clientY - rect.top) / rect.height) * 2;
  const tanHalf = Math.tan(((34 * Math.PI) / 180) * 0.5);
  const aspect = rect.width / Math.max(1, rect.height);
  const dx = camera.fwd[0] + camera.right[0] * nx * tanHalf * aspect + camera.up[0] * ny * tanHalf;
  const dy = camera.fwd[1] + camera.right[1] * nx * tanHalf * aspect + camera.up[1] * ny * tanHalf;
  const dz = camera.fwd[2] + camera.right[2] * nx * tanHalf * aspect + camera.up[2] * ny * tanHalf;
  if (Math.abs(dz) < 1e-4) return null;
  const t = -camera.eye[2] / dz;
  if (t <= 0) return null;
  return [camera.eye[0] + dx * t, camera.eye[1] + dy * t];
}

function wireControls() {
  el("modeBar").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".seg-btn");
    if (btn) switchMode(btn.dataset.mode);
  });

  el("btnRecordSkill").addEventListener("click", () => {
    runSkillReplay(state.skillHero, state.skillSlot, true);
  });
  el("selTerrain").addEventListener("change", () => runSkillReplay(state.skillHero, state.skillSlot, true));
  el("selDummy").addEventListener("change", () => runSkillReplay(state.skillHero, state.skillSlot, true));

  el("filterTabs").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".ftab");
    if (!btn) return;
    state.filter = btn.dataset.filter;
    document.querySelectorAll(".ftab").forEach((b) => b.classList.toggle("active", b === btn));
    renderCatalog();
  });

  el("searchInput").addEventListener("input", (ev) => {
    state.search = ev.target.value;
    renderCatalog();
  });

  const toggleAb = () => {
    state.simulateAddAlpha = !state.simulateAddAlpha;
    const btn = el("btnAbMode");
    btn.className = "pill-btn " + (state.simulateAddAlpha ? "dx9-sim" : "dx9-true");
    btn.textContent = state.simulateAddAlpha ? "模拟模式 (FM3→AddAlpha4)" : "DX9 真实混合 (FM3=暗化)";
    el("abBanner").classList.toggle("hidden", !state.simulateAddAlpha);
  };
  el("btnAbMode").addEventListener("click", toggleAb);

  el("cameraBar").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".seg-btn");
    if (!btn || btn.disabled) return;
    if (state.mode === "skill" && state.replayData) {
      fitCameraToArena(state.replayData.target.x, state.replayData.target.y, btn.dataset.cam);
    } else if (state.currentPayload) {
      fitCameraToModel(state.currentPayload.model, btn.dataset.cam);
    }
  });

  el("groundBar").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".seg-btn");
    if (!btn) return;
    state.ground = btn.dataset.ground;
    document.querySelectorAll("#groundBar .seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
  });

  const bindChk = (id, key) => {
    el(id).addEventListener("change", (ev) => { state.opts[key] = ev.target.checked; });
  };
  bindChk("chkGrid", "showGrid");
  bindChk("chkRuler", "showRuler");
  bindChk("chkAtch", "showAtch");
  bindChk("chkClid", "showClid");
  bindChk("chkBones", "showBones");
  bindChk("chkWire", "showWireframe");
  bindChk("chkBackface", "backfaceDebug");

  el("seqSelect").addEventListener("change", (ev) => {
    if (state.mode === "asset") {
      const inst = state.instances[0];
      if (inst) inst.selectSequence(Number(ev.target.value), true);
    }
  });
  const togglePlay = () => {
    state.playing = !state.playing;
    el("btnPlay").textContent = state.playing ? "⏸ 暂停" : "▶ 播放";
  };
  el("btnPlay").addEventListener("click", togglePlay);
  el("btnStepBack").addEventListener("click", () => {
    state.playing = false;
    el("btnPlay").textContent = "▶ 播放";
    if (state.mode === "skill" && state.replayData) {
      state.replayTimeSec = Math.max(0, state.replayTimeSec - 0.05);
      syncReplayInstances(0, false);
    } else if (state.instances[0]) {
      state.instances[0].seekTo(state.instances[0].timeMs - 20);
    }
  });
  el("btnStepFwd").addEventListener("click", () => {
    state.playing = false;
    el("btnPlay").textContent = "▶ 播放";
    if (state.mode === "skill" && state.replayData) {
      state.replayTimeSec = Math.min(state.replayData.duration, state.replayTimeSec + 0.05);
      syncReplayInstances(0, false);
    } else if (state.instances[0]) {
      state.instances[0].seekTo(state.instances[0].timeMs + 20);
    }
  });
  el("timeSlider").addEventListener("input", (ev) => {
    state.playing = false;
    el("btnPlay").textContent = "▶ 播放";
    const frac = Number(ev.target.value) / 1000;
    if (state.mode === "skill" && state.replayData) {
      state.replayTimeSec = frac * state.replayData.duration;
      syncReplayInstances(0, false);
    } else if (state.instances[0]) {
      const seq = state.instances[0].currentSeq();
      state.instances[0].seekTo(seq.start + frac * Math.max(1, seq.end - seq.start));
    }
  });
  el("speedSelect").addEventListener("change", (ev) => { state.speed = Number(ev.target.value); });
  el("chkLoop").addEventListener("change", (ev) => {
    state.loop = ev.target.checked;
    for (const i of state.instances) i.loop = state.loop;
  });
  el("btnResetCam").addEventListener("click", () => {
    if (state.mode === "skill" && state.replayData) fitCameraToArena(state.replayData.target.x, state.replayData.target.y, "combat");
    else if (state.currentPayload) fitCameraToModel(state.currentPayload.model, state.camPreset);
  });

  const glCanvas = el("glCanvas");
  let dragMode = null;
  let lastX = 0, lastY = 0;
  glCanvas.addEventListener("contextmenu", (e) => e.preventDefault());
  glCanvas.addEventListener("mousedown", (e) => {
    if (state.mode === "skill" && e.altKey && e.button === 0) {
      const cam = buildCamera(glCanvas);
      const hit = raycastGroundZ0(glCanvas, e.clientX, e.clientY, cam);
      if (hit) {
        el("inpTargetX").value = String(Math.round(Math.max(-900, Math.min(900, hit[0]))));
        el("inpTargetY").value = String(Math.round(Math.max(-900, Math.min(900, hit[1]))));
        runSkillReplay(state.skillHero, state.skillSlot, true);
      }
      return;
    }
    if (state.camPreset === "cams") {
      state.camPreset = "orbit";
      syncCamButtons();
    }
    dragMode = (e.button === 2 || e.shiftKey) ? "pan" : "orbit";
    lastX = e.clientX;
    lastY = e.clientY;
  });
  window.addEventListener("mouseup", () => { dragMode = null; });
  window.addEventListener("mousemove", (e) => {
    if (!dragMode) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    if (dragMode === "orbit") {
      state.orbit.yaw -= dx * 0.008;
      state.orbit.pitch = Math.max(-1.45, Math.min(1.52, state.orbit.pitch + dy * 0.008));
    } else {
      const scale = state.orbit.dist * 0.0014;
      const sy = Math.sin(state.orbit.yaw), cy = Math.cos(state.orbit.yaw);
      state.orbit.target[0] += (sy * dx) * scale;
      state.orbit.target[1] += (-cy * dx) * scale;
      state.orbit.target[2] += dy * scale;
    }
  });
  glCanvas.addEventListener("wheel", (e) => {
    e.preventDefault();
    if (state.mode === "asset" && state.camPreset === "cams") return;
    const factor = e.deltaY > 0 ? 1.12 : 0.89;
    state.orbit.dist = Math.max(40, Math.min(4800, state.orbit.dist * factor));
  }, { passive: false });

  window.addEventListener("keydown", (e) => {
    if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "SELECT")) return;
    if (e.code === "Space") { e.preventDefault(); togglePlay(); }
    else if (e.key === "b" || e.key === "B") toggleAb();
    else if (e.key === "[") el("btnStepBack").click();
    else if (e.key === "]") el("btnStepFwd").click();
    else if (e.key >= "1" && e.key <= "6") {
      const presets = ["combat", "front", "side", "back", "top", "cams"];
      const p = presets[Number(e.key) - 1];
      if (p === "cams" && (state.mode === "skill" || el("btnCamPortrait").disabled)) return;
      if (state.mode === "skill" && state.replayData) fitCameraToArena(state.replayData.target.x, state.replayData.target.y, p);
      else if (state.currentPayload) fitCameraToModel(state.currentPayload.model, p);
    }
  });
}

async function pollHotReload() {
  if (state.mode !== "asset" || !state.selectedPath) return;
  try {
    const r = await fetch(`/api/mtime?path=${encodeURIComponent(state.selectedPath)}`);
    if (!r.ok) return;
    const j = await r.json();
    if (state.currentMtime > 0 && j.stamp > state.currentMtime + 0.01) {
      const hb = el("hotBadge");
      hb.textContent = "检测到更新 · 重载中";
      hb.classList.add("reloading");
      await loadModel(state.selectedPath, false, true);
      setTimeout(() => {
        hb.textContent = "热重载就绪";
        hb.classList.remove("reloading");
      }, 900);
    }
  } catch (_) {}
}

async function boot() {
  renderer = new WebGLVfxRenderer(el("glCanvas"));
  overlayCtx = el("overlayCanvas").getContext("2d");
  wireControls();

  const resp = await fetch("/api/models");
  const data = await resp.json();
  state.catalog = data.models || [];
  const c = data.counts || {};
  el("cntAll").textContent = c.all || 0;
  el("cntVfx").textContent = c.vfx || 0;
  el("cntHero").textContent = c.hero || 0;
  el("cntPortrait").textContent = c.portrait || 0;
  el("cntProp").textContent = c.prop || 0;
  el("cntFm3").textContent = c.fm3 || 0;
  renderCatalog();

  const initial = state.catalog.find((m) => m.path.includes("AstralBeamRay.mdx")) || state.catalog[0];
  if (initial) await loadModel(initial.path);

  setInterval(pollHotReload, 1200);

  let lastTs = performance.now();
  let fpsAccum = 0, fpsFrames = 0;

  const tick = (now) => {
    const dt = Math.min(0.08, (now - lastTs) / 1000);
    lastTs = now;
    fpsAccum += dt; fpsFrames++;
    if (fpsAccum >= 0.5) {
      el("fpsLabel").textContent = `${Math.round(fpsFrames / fpsAccum)} FPS`;
      fpsAccum = 0; fpsFrames = 0;
    }

    if (state.mode === "skill") {
      syncReplayInstances(dt * state.speed, state.playing);
      if (state.replayData) {
        const dur = Math.max(0.05, state.replayData.duration || 3.0);
        el("timeSlider").value = String(Math.round(Math.min(1, state.replayTimeSec / dur) * 1000));
        el("timeReadout").textContent = `${state.replayTimeSec.toFixed(2)} / ${dur.toFixed(2)} s`;
      }
    } else {
      for (const inst of state.instances) {
        inst.step(dt * state.speed, state.playing);
      }
      const inst = state.instances[0];
      if (inst) {
        const seq = inst.currentSeq();
        const dur = Math.max(1, seq.end - seq.start);
        const frac = Math.max(0, Math.min(1, (inst.timeMs - seq.start) / dur));
        el("timeSlider").value = String(Math.round(frac * 1000));
        el("timeReadout").textContent = `${Math.round(inst.timeMs - seq.start)} / ${dur} ms`;
      }
    }

    const cam = buildCamera(el("glCanvas"));
    renderer.renderScene(state.instances, cam, {
      ...state.opts,
      ground: state.ground,
      simulateAddAlpha: state.simulateAddAlpha,
      hideGround: state.mode === "asset" && state.camPreset === "cams",
      bustToken: state.bustToken,
      replayFrame: state.mode === "skill" ? state.replayFrame : null,
      replayTarget: state.mode === "skill" && state.replayData ? state.replayData.target : null,
    });
    draw2DOverlay(cam);

    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

boot().catch((err) => {
  console.error(err);
  el("hudModelTitle").textContent = `初始化失败: ${err.message}`;
});
