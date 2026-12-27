// Main controller for War3 VFX & Hero Model WebGL2 Studio (Phase 1 Asset/Hero + Phase 2 Live-Lua Skill Replay).
import { MdxModelRuntime, SceneInstance, mat4LookAt, mat4Mul, mat4Perspective } from "/mdx_scene.js";
import { playEffect, releaseFrames } from "/replay_clock.js";
import { WebGLVfxRenderer } from "/webgl_renderer.js";

import { escapeText, renderList, setCounts, sourceLabel, textureLabel } from "/catalog.js";
import { drawHitLocations, setupFitting } from "/fitting.js";
import { areaOutlines, fitMatrix, terrainIntersection } from "/fit_replay.js";

const el = (id) => document.getElementById(id);

const state = {
  mode: "asset", // "asset" | "skill"
  catalog: [],
  counts: {},
  full: false,
  catalogRequest: 0,
  modelRequest: 0,
  recordRequest: 0,
  filter: "all",
  d7SubFilter: "all",
  d7Limit: 250,
  search: "",
  selectedPath: null,
  currentPayload: null,
  currentRevision: "",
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
let fitting = null;

function makeUnitMat4(x, y, z, facingDeg, scale = 1) {
  const r = ((facingDeg || 0) * Math.PI) / 180;
  const c = Math.cos(r)*scale, s = Math.sin(r)*scale;
  return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, scale, 0, x || 0, y || 0, z || 0, 1]);
}

function lerp(a, b, t) {
  return a + (b - a) * t;
}

function lerpAngleDeg(a, b, t) {
  const d = ((((b - a) % 360) + 540) % 360) - 180;
  return a + d * t;
}

function buildKkweMat4(x, y, z, yawDeg, pitchDeg, sx, sy, sz, size) {
  const yr = ((yawDeg || 0) * Math.PI) / 180;
  const pr = ((pitchDeg || 0) * Math.PI) / 180;
  const cy = Math.cos(yr), syA = Math.sin(yr);
  const cp = Math.cos(pr), sp = Math.sin(pr);
  const s = size ?? 1.0;
  const ux = (sx ?? 1.0) * s;
  const uy = (sy ?? 1.0) * s;
  const uz = (sz ?? 1.0) * s;
  return new Float32Array([
    cy * cp * ux, syA * cp * ux, -sp * ux, 0,
    -syA * uy,    cy * uy,        0,       0,
    cy * sp * uz, syA * sp * uz,  cp * uz, 0,
    x || 0,       y || 0,         z || 0,  1,
  ]);
}

function mat3ToQuat(m) {
  const sx = Math.hypot(m[0], m[1], m[2]) || 1;
  const sy = Math.hypot(m[4], m[5], m[6]) || 1;
  const sz = Math.hypot(m[8], m[9], m[10]) || 1;
  const m00 = m[0] / sx, m10 = m[1] / sx, m20 = m[2] / sx;
  const m01 = m[4] / sy, m11 = m[5] / sy, m21 = m[6] / sy;
  const m02 = m[8] / sz, m12 = m[9] / sz, m22 = m[10] / sz;
  const tr = m00 + m11 + m22;
  let qx, qy, qz, qw;
  if (tr > 0) {
    const s = Math.sqrt(tr + 1.0) * 2;
    qw = 0.25 * s;
    qx = (m21 - m12) / s;
    qy = (m02 - m20) / s;
    qz = (m10 - m01) / s;
  } else if (m00 > m11 && m00 > m22) {
    const s = Math.sqrt(1.0 + m00 - m11 - m22) * 2;
    qw = (m21 - m12) / s;
    qx = 0.25 * s;
    qy = (m01 + m10) / s;
    qz = (m02 + m20) / s;
  } else if (m11 > m22) {
    const s = Math.sqrt(1.0 + m11 - m00 - m22) * 2;
    qw = (m02 - m20) / s;
    qx = (m01 + m10) / s;
    qy = 0.25 * s;
    qz = (m12 + m21) / s;
  } else {
    const s = Math.sqrt(1.0 + m22 - m00 - m11) * 2;
    qw = (m10 - m01) / s;
    qx = (m02 + m20) / s;
    qy = (m12 + m21) / s;
    qz = 0.25 * s;
  }
  return { q: [qx, qy, qz, qw], scl: [sx, sy, sz] };
}

function interpMat4(m0, m1, t) {
  if (!m0 || m0.length !== 16) return new Float32Array(m1);
  if (!m1 || m1.length !== 16 || t <= 0.0001) return new Float32Array(m0);
  if (t >= 0.9999) return new Float32Array(m1);

  const d0 = mat3ToQuat(m0);
  const d1 = mat3ToQuat(m1);
  let [x0, y0, z0, w0] = d0.q;
  let [x1, y1, z1, w1] = d1.q;
  let dot = x0 * x1 + y0 * y1 + z0 * z1 + w0 * w1;
  if (dot < 0) { dot = -dot; x1 = -x1; y1 = -y1; z1 = -z1; w1 = -w1; }
  let qx, qy, qz, qw;
  if (dot > 0.9995) {
    qx = lerp(x0, x1, t); qy = lerp(y0, y1, t); qz = lerp(z0, z1, t); qw = lerp(w0, w1, t);
    const n = Math.hypot(qx, qy, qz, qw) || 1;
    qx /= n; qy /= n; qz /= n; qw /= n;
  } else {
    const th = Math.acos(Math.max(-1, Math.min(1, dot)));
    const st = Math.sin(th) || 1;
    const s0 = Math.sin((1 - t) * th) / st;
    const s1 = Math.sin(th * t) / st;
    qx = x0 * s0 + x1 * s1; qy = y0 * s0 + y1 * s1; qz = z0 * s0 + z1 * s1; qw = w0 * s0 + w1 * s1;
  }
  const sx = lerp(d0.scl[0], d1.scl[0], t);
  const sy = lerp(d0.scl[1], d1.scl[1], t);
  const sz = lerp(d0.scl[2], d1.scl[2], t);
  const xx = qx * qx, yy = qy * qy, zz = qz * qz;
  const xy = qx * qy, xz = qx * qz, yz = qy * qz;
  const wx = qw * qx, wy = qw * qy, wz = qw * qz;
  return new Float32Array([
    (1 - 2 * (yy + zz)) * sx, (2 * (xy + wz)) * sx,     (2 * (xz - wy)) * sx,     0,
    (2 * (xy - wz)) * sy,     (1 - 2 * (xx + zz)) * sy, (2 * (yz + wx)) * sy,     0,
    (2 * (xz + wy)) * sz,     (2 * (yz - wx)) * sz,     (1 - 2 * (xx + yy)) * sz, 0,
    lerp(m0[12], m1[12], t),  lerp(m0[13], m1[13], t),  lerp(m0[14], m1[14], t),  1,
  ]);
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
  const rec = state.replayData;
  if (rec?.heroId === "ARENA") {
    state.orbit.target = [0, 0, rec.slot === "meteor" ? 116 : 72];
    state.orbit.dist = rec.cameraDistance * (preset === "arena" ? 1 : .91);
    syncCamButtons();
    return;
  }
  if (preset === "arena" && rec?.cameraDistance) {
    state.orbit.dist = rec.cameraDistance;
    syncCamButtons();
    return;
  }
  const points = (rec?.telemetry.castAreas || []).flatMap(a => areaOutlines(rec.heroId, a)).flat();
  if (rec?.heroId === "H001") {
    // Include the raised blade, open wings and broken rim in the close-up.
    for (const a of rec.telemetry.castAreas) {
      const radius = a.radius || 0;
      for (let i = 0; i < 16; i++) {
        const angle = i * Math.PI / 8;
        points.push([a.x + radius*Math.cos(angle), a.y + radius*Math.sin(angle), 15]);
      }
      if (a.slot === "r") {
        points.push([a.x, a.y, 560], [a.x-360, a.y, 475], [a.x+360, a.y, 475]);
      } else {
        points.push([a.x, a.y, 255]);
      }
    }
  }
  if (rec?.heroId === "H009" && rec.slot === "r") {
    // Frame the entire caster-centred nova and all recorded sweep endpoints.
    for (let i = 0; i < 24; i++) {
      const a = i * Math.PI / 12;
      points.push([460 * Math.cos(a), 460 * Math.sin(a), 48]);
    }
    points.push([0, 0, 390]);
    for (const frame of rec.frames) {
      const impact = frame.effects.find(fx => fx.modelPath.endsWith("AstralBeamImpact.mdx"));
      if (impact) points.push([impact.x, impact.y, impact.z]);
    }
  }
  if (points.length) {
    // Fit the recorded hit areas, including the ends of crosses and long corridors.
    // No information from trial models is used here, so A/B always shares one camera.
    points.push([0, 0], [0, 0, 135]);
    const center = axis => {
      const values = points.map(p => p[axis]);
      return (Math.min(...values) + Math.max(...values)) / 2;
    };
    const ox = center(0), oy = center(1);
    state.orbit.target = [ox, oy, 35];
    const canvas = el("glCanvas");
    const cam = buildCamera(canvas);
    const aspect = Math.max(0.2, canvas.clientWidth / Math.max(1, canvas.clientHeight));
    const tangent = Math.tan(17 * Math.PI / 180);
    let dist = 760;
    for (const [x, y, z = 0] of points) {
      const dot = v => (x-ox)*v[0] + (y-oy)*v[1] + (z-35)*v[2];
      const extent = Math.max(Math.abs(dot(cam.right)) / aspect, Math.abs(dot(cam.up)));
      dist = Math.max(dist, 1.17 * extent / tangent - dot(cam.fwd));
    }
    state.orbit.dist = dist;
  }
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
  } else if (state.camPreset === "arena") {
    state.orbit.yaw = -Math.PI / 2; state.orbit.pitch = 56 * Math.PI / 180;
  } else if (state.camPreset === "combat") {
    state.orbit.yaw = -Math.PI * 0.58; state.orbit.pitch = (56 * Math.PI) / 180;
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
  setCounts(state, state.counts);
  renderList(state, loadModel);
}

async function refreshCatalog(full) {
  const request = ++state.catalogRequest;
  el("catalogStatus").textContent = "正在读取模型…";
  try {
    const response = await fetch("/api/models" + (full ? "?full=1" : ""));
    if (!response.ok) throw new Error("目录读取失败");
    const data = await response.json();
    if (request !== state.catalogRequest) return;
    state.catalog = data.models;
    state.counts = data.counts;
    state.full = full;
    el("fullCatalog").checked = full;
    if (!full && state.filter === "cvfx") el("cntAll").parentElement.click();
    renderCatalog();
  } catch (err) {
    el("catalogStatus").textContent = err.message;
    el("fullCatalog").checked = state.full;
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

  const catItem = state.catalog.find((it) => it.path === m.sourcePath) || {source: m.assetSource};
  const srcPrefix = sourceLabel(catItem) + " · ";
  const titleLabel = catItem.name || m.sourcePath;
  el("sourceLabel").textContent = srcPrefix + titleLabel;
  el("sourceInfo").textContent = [
    m.sourcePath, ...(catItem.aliases || []),
    catItem.originalPath && catItem.source === "vault" ? "原路径 " + catItem.originalPath : "",
    "SHA-256 " + m.sha256,
  ].filter(Boolean).join("\n");
  el("fitSelection").disabled = m.assetType === "portrait";
  el("hudModelTitle").textContent = `${titleLabel}  [${srcPrefix}${m.assetType.toUpperCase()}]`;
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
            <div class="mat-sub">${escapeText(tName)}</div>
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
      const tSrc = t.source || m.assetSource || "";
      const srcParam = tSrc ? `&source=${encodeURIComponent(tSrc)}` : "";
      const src = `/api/texture?path=${encodeURIComponent(t.path || "")}&repl=${t.replaceableId || 0}&v=${encodeURIComponent(state.bustToken)}${srcParam}`;
      const status = textureLabel[info.status] || "待检查";
      return `<div class="tex-card" title="${escapeText([t.path || short, status, info.detail, info.sha256].filter(Boolean).join("\n"))}">
        <img class="tex-thumb" src="${src}" alt="${escapeText(short)}" />
        <div class="tex-name">${escapeText(short)}</div>
        <div class="tex-meta">${info.width || "?"}×${info.height || "?"} · L${info.meanLuma ?? "-"}</div>
        <div class="tex-meta ${info.isReal ? "" : "tex-alert"}">${status}</div>
      </div>`;
    })
    .join("");

  const hm = [];
  if (m.attachments.length) {
    hm.push(`<div><strong>ATCH (${m.attachments.length})</strong>: ${m.attachments.map((a) => `<span class="meta-chip">${escapeText(a.name)}</span>`).join("")}</div>`);
  }
  if (m.collisions.length) {
    hm.push(`<div><strong>CLID (${m.collisions.length})</strong>: ${m.collisions.map((c) => `<span class="meta-chip">${c.shapeName} r=${Math.round(c.radius || 0)}</span>`).join("")}</div>`);
  }
  if (m.cameras.length) {
    hm.push(`<div><strong>CAMS (${m.cameras.length})</strong>: ${m.cameras.map((c) => `<span class="meta-chip">${escapeText(c.name)} FOV=${c.fovDeg.toFixed(1)}°</span>`).join("")}</div>`);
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
          <div class="audit-code"><span>${it.code}</span><span>${escapeText(it.target)}</span></div>
          <div class="audit-msg">${escapeText(it.message)}</div>
          ${it.suggestion ? `<div class="audit-sug">建议：${escapeText(it.suggestion)}</div>` : ""}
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

  const arena = rec.heroId === "ARENA";
  if (arena) {
    el("hudModelTitle").textContent = "场地演练　" + rec.skillName;
    el("hudHint").textContent = "预设走位与击杀 · 地图 Lua 驱动 · 左键旋转 · 滚轮缩放 · 空格暂停";
  }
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

  renderAuditBox(au, arena ? "隔离演练结束后无残留特效。玩家路线和击杀由脚本预设。" : "0 句柄泄露、3D 变换矩阵与落点精确、ANcl 动画保活与冷却安全全部达标。");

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

function rememberRuntime(relPath, runtime) {
  state.runtimeCache.delete(relPath);
  state.runtimeCache.set(relPath, runtime);
  // Warm switchable layers before their first visible frame (eyes, expression
  // atlases and animated armaments). Reuse the renderer's request token.
  if (renderer) {
    const textures = runtime.data.textures || [];
    const ids = new Set();
    for (const mat of runtime.data.materials || []) {
      for (const layer of mat.layers || []) {
        for (const key of layer.kmtf?.keys || []) ids.add(key.v);
      }
    }
    for (const id of ids) {
      if (textures[id]) renderer.ensureTexture(textures[id], state.bustToken);
    }
  }
  const originals = [...state.runtimeCache.keys()].filter(p => /^(vault|d7rsc)\//.test(p));
  if (originals.length > 8) state.runtimeCache.delete(originals[0]);
}

async function ensureRuntime(relPath) {
  if (!relPath) return null;
  if (state.runtimeCache.has(relPath)) {
    const rt = state.runtimeCache.get(relPath);
    rememberRuntime(relPath, rt);
    return rt;
  }
  if (/^(abilities|units|doodads)\//i.test(relPath) &&
      !state.catalog.some(m => m.path === relPath)) return null;
  try {
    const r = await fetch(`/api/model?path=${encodeURIComponent(relPath)}`);
    if (!r.ok) {
      return null;
    }
    const payload = await r.json();
    const rt = new MdxModelRuntime(payload.model);
    rememberRuntime(relPath, rt);
    return rt;
  } catch (_) {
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
  const dtFrame = rec.dt || 0.025;
  const maxIdx = rec.frames.length - 1;
  const fPos = Math.max(0, Math.min(maxIdx, state.replayTimeSec / dtFrame));
  const i0 = Math.min(maxIdx, Math.floor(fPos));
  const i1 = Math.min(maxIdx, i0 + 1);
  const alpha = Math.max(0, Math.min(1, fPos - i0));
  const f0 = rec.frames[i0];
  const f1 = rec.frames[i1];
  const scrubJump = state.lastReplayIdx >= 0 && Math.abs(i0 - state.lastReplayIdx) > 3;
  state.lastReplayIdx = i0;

  const f1Units = new Map((f1.units || []).map((u) => [u.id, u]));
  const f1Effects = new Map((f1.effects || []).map((e) => [e.id, e]));
  const f1Texts = new Map((f1.floatTexts || []).map((t) => [t.id, t]));

  const interpUnits = [];
  const interpEffects = [];
  const interpAimLines = [];
  const interpTexts = [];

  const activeKeys = new Set();
  const out = [];
  let caster = null;

  // 1. Caster & any custom-model units (sub-frame 60fps interpolated)
  for (const u0 of f0.units || []) {
    const u1 = f1Units.get(u0.id) || u0;
    const ux = lerp(u0.x, u1.x, alpha);
    const uy = lerp(u0.y, u1.y, alpha);
    const uz = lerp(u0.z, u1.z, alpha);
    const uFly = lerp(u0.flyHeight || 0, u1.flyHeight || 0, alpha);
    const uTerZ = lerp(u0.terrainZ || 0, u1.terrainZ || 0, alpha);
    const uFace = lerpAngleDeg(u0.facingDeg || 0, u1.facingDeg || 0, alpha);
    interpUnits.push({ ...u0, x: ux, y: uy, z: uz, flyHeight: uFly, terrainZ: uTerZ, facingDeg: uFace });

    const spider = u0.role === "dummy" && !u0.modelPath && el("spiderTargets").checked;
    const rt = state.runtimeCache.get(spider ? "wave/units/Webling.mdx" : u0.modelPath);
    if (!rt) continue;
    const key = `u:${u0.id}`;
    activeKeys.add(key);
    let inst = state.replayPool.get(key);
    if (!inst) {
      inst = new SceneInstance(rt);
      inst.loop = true;
      state.replayPool.set(key, inst);
    }
    const facing = spider ? Math.atan2(-uy, -ux) * 180 / Math.PI : uFace;
    inst.worldMatrix = makeUnitMat4(ux, uy, uz, facing, spider ? .42 : u0.modelScale);
    selectAnimOnInstance(inst, u0.anim);
    // Repeated ANcl keep-alives and a mid-cast change both reset the unit clock.
    const seq = inst.currentSeq();
    if (Number.isFinite(u0.animAgeSec) && seq) {
      const age = (u0.animAgeSec + alpha * dtFrame) * 1000;
      const duration = Math.max(1, seq.end - seq.start);
      const t = seq.start + (seq.nonLooping ? Math.min(age, duration) : age % duration);
      if (scrubJump || Math.abs(inst.timeMs - t) > 65) {
        inst.seekTo(t);
      } else {
        inst.timeMs = playing ? t - dtSec * 1000 : t;
        inst.step(playing ? dtSec : 0, playing);
      }
    } else {
      inst.step(playing ? dtSec : 0, playing);
    }
    if (u0.role === "caster") caster = inst;
    out.push(inst);
  }

  // 2. Active custom VFX models (sub-frame 60fps interpolated)
  const released = state.releaseFrames?.get(i0);
  const visible = released ? (f0.effects || []).concat(released) : (f0.effects || []);
  for (const e0 of visible) {
    const fading = e0.releaseStart != null;
    if (fading && state.replayTimeSec >= e0.releaseEnd) continue;
    const e1 = fading ? e0 : (f1Effects.get(e0.id) || e0);
    const ex = lerp(e0.x, e1.x, alpha);
    const ey = lerp(e0.y, e1.y, alpha);
    const ez = lerp(e0.z, e1.z, alpha);
    const eAge = lerp(e0.ageSec || 0, e1 === e0 ? (e0.ageSec || 0) + dtFrame : (e1.ageSec || 0), alpha);

    let worldMat;
    if (e0.yawDeg != null && e1.yawDeg != null && (e0.pitchDeg != null || e0.scaleX != null)) {
      const yaw = lerpAngleDeg(e0.yawDeg, e1.yawDeg, alpha);
      const pitch = lerp(e0.pitchDeg ?? 0, e1.pitchDeg ?? 0, alpha);
      const sx = lerp(e0.scaleX ?? 1, e1.scaleX ?? 1, alpha);
      const sy = lerp(e0.scaleY ?? 1, e1.scaleY ?? 1, alpha);
      const sz = lerp(e0.scaleZ ?? 1, e1.scaleZ ?? 1, alpha);
      const size = lerp(e0.size ?? 1, e1.size ?? 1, alpha);
      worldMat = buildKkweMat4(ex, ey, ez, yaw, pitch, sx, sy, sz, size);
    } else if (e0.mat4 && e0.mat4.length === 16) {
      worldMat = interpMat4(e0.mat4, e1.mat4, alpha);
    }
    if (e0.preview) worldMat = fitMatrix(worldMat, e0.preview, caster, rec.target);
    if (!fading) interpEffects.push({ ...e0, x: worldMat?.[12] ?? ex, y: worldMat?.[13] ?? ey,
      z: worldMat?.[14] ?? ez, mat4: worldMat || e0.mat4, ageSec: eAge });

    const rt = state.runtimeCache.get(e0.modelPath);
    if (!rt) continue;
    const key = `fx:${e0.id}`;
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
    if (worldMat) inst.worldMatrix = worldMat;
    const releaseSec = fading ? (state.replayTimeSec - e0.releaseStart) * e0.speed : null;
    playEffect(inst, eAge * (e0.speed ?? 1), playing, scrubJump, releaseSec);
    out.push(inst);
  }

  // 3. Interpolate aimLines & floatTexts so 2D overlay & debug lines never stutter
  const al0List = f0.aimLines || [];
  const al1List = f1.aimLines || [];
  for (let ai = 0; ai < al0List.length; ai++) {
    const a0 = al0List[ai];
    const a1 = al1List[ai] || a0;
    interpAimLines.push({
      ...a0,
      origin: [lerp(a0.origin[0], a1.origin[0], alpha), lerp(a0.origin[1], a1.origin[1], alpha), lerp(a0.origin[2], a1.origin[2], alpha)],
      tip: [lerp(a0.tip[0], a1.tip[0], alpha), lerp(a0.tip[1], a1.tip[1], alpha), lerp(a0.tip[2], a1.tip[2], alpha)],
    });
  }
  for (const t0 of f0.floatTexts || []) {
    const t1 = f1Texts.get(t0.id) || t0;
    interpTexts.push({ ...t0, x: lerp(t0.x, t1.x, alpha), y: lerp(t0.y, t1.y, alpha), z: lerp(t0.z, t1.z, alpha) });
  }
  state.replayFrame = {
    ...f0,
    t: lerp(f0.t || 0, f1.t || 0, alpha),
    units: interpUnits,
    effects: interpEffects,
    aimLines: interpAimLines,
    floatTexts: interpTexts,
  };

  // Prune ended FX instances from pool
  for (const k of Array.from(state.replayPool.keys())) {
    if (!activeKeys.has(k)) state.replayPool.delete(k);
  }
  state.instances = out;
}

async function runSkillReplay(heroId, slot, preserveCam = false, example = false) {
  const request = ++state.recordRequest;
  const arena = heroId === "ARENA";
  if (!arena) state.lastHeroSkill = [heroId, slot];
  el("arenaCase").value = arena ? slot : "";
  for (const id of ["inpTargetX","inpTargetY","selDummy","spiderTargets"]) el(id).disabled = arena;
  state.skillHero = heroId;
  el("dragonStart").disabled = heroId !== "H005";
  state.skillSlot = slot;
  renderSkillCatalog();
  el("hudModelTitle").textContent = `正在运行真 Lua 录制 ${heroId}:${slot.toUpperCase()} ...`;

  const tx = Number(el("inpTargetX").value || 480);
  const ty = Number(el("inpTargetY").value || 220);
  const terrain = el("selTerrain").value || "slope";
  const dummy = el("selDummy").value || "pack";

  const dragon = heroId === "H005" && el("dragonStart").checked;
  const url = `/api/replay/run?dragon=${dragon ? 1 : 0}&hero=${encodeURIComponent(heroId)}&slot=${encodeURIComponent(slot)}&tx=${tx}&ty=${ty}&terrain=${encodeURIComponent(terrain)}&dummy=${encodeURIComponent(dummy)}`;
  const resp = await fetch(url);
  if (request !== state.recordRequest || state.mode !== "skill") return;
  if (!resp.ok) {
    el("hudModelTitle").textContent = `录制失败 (${resp.status})`;
    return;
  }
  const rec = await resp.json();
  // Preload all custom MDX models referenced in recording
  await Promise.all((rec.modelsUsed || []).map((mp) => ensureRuntime(mp)));
  if (el("spiderTargets").checked) await ensureRuntime("wave/units/Webling.mdx");
  if (request !== state.recordRequest || state.mode !== "skill") return;

  state.releaseFrames = releaseFrames(rec, state.runtimeCache);
  state.replayData = rec;
  state.replayTimeSec = 0;
  state.lastReplayIdx = -1;
  state.replayPool.clear();
  state.playing = true;
  el("btnPlay").textContent = "⏸ 暂停";

  // Populate seqSelect with replay summary label
  const sel = el("seqSelect");
  sel.innerHTML = `<option value="0">${rec.heroId}:${rec.slot.toUpperCase()} ${rec.skillName} (${rec.duration}s)</option>`;

  if (!preserveCam) fitCameraToArena(tx, ty, state.camPreset === "arena" ? "arena" : "combat");
  document.querySelector('[data-cam="arena"]').textContent = `战场 ${rec.cameraDistance}`;
  renderSkillInspector(rec);
  await fitting.bind(rec, example);
}

function switchMode(newMode) {
  if (state.mode === newMode) return;
  state.mode = newMode;
  document.querySelector('[data-cam="arena"]').hidden = newMode !== "skill";
  document.querySelectorAll("#modeBar .seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === newMode);
  });
  el("assetSidebarPane").classList.toggle("hidden", newMode !== "asset");
  el("skillSidebarPane").classList.toggle("hidden", newMode !== "skill");
  el("sourceCard").classList.toggle("hidden", newMode !== "asset");
  el("fitCard").classList.toggle("hidden", newMode !== "skill");
  el("eventStrip").classList.toggle("hidden", newMode !== "skill");
  el("hotBadge").classList.toggle("hidden", newMode === "skill");
  el("fitSelection").closest(".sidebar-right").scrollTop = 0;
  state.modelRequest++;
  state.recordRequest++;
  el("btnCamPortrait").disabled = newMode === "skill" || !((state.currentPayload && state.currentPayload.model.cameras || []).length > 0);
  syncCamButtons();

  if (newMode === "skill") {
    if (!state.skillCatalog.length) {
      fetch("/api/replay/skills")
        .then((r) => r.json())
        .then((d) => {
          state.skillCatalog = d.heroes || [];
          renderSkillCatalog();
          if (state.mode === "skill") runSkillReplay(state.skillHero, state.skillSlot);
        });
    } else if (!state.replayData) {
      runSkillReplay(state.skillHero, state.skillSlot);
    } else {
      renderSkillInspector(state.replayData);
      el("seqSelect").replaceChildren(new Option(state.replayData.skillName, "0"));
      fitCameraToArena(state.replayData.target.x, state.replayData.target.y, "combat");
      fitting.display();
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
  const request = ++state.modelRequest;
  if (!preserveCamera) el("hudModelTitle").textContent = "正在解析 " + relPath;
  const resp = await fetch(`/api/model?path=${encodeURIComponent(relPath)}`);
  const payload = await resp.json();
  if (request !== state.modelRequest || state.mode !== "asset") return;
  const item = state.catalog.find(m => m.path === relPath);
  if (!resp.ok) {
    el("hudModelTitle").textContent = payload.error || "模型加载失败";
    if (item) Object.assign(item, {errors: 1, parseError: payload.error});
    renderCatalog();
    return;
  }
  if (item) Object.assign(item, {errors: payload.audit.errors, warnings: payload.audit.warnings,
    sha256: payload.model.sha256, parseError: null});
  state.selectedPath = payload.model.sourcePath;
  state.currentPayload = payload;
  state.currentRevision = payload.revision;
  state.bustToken = String(Date.now());

  const rt = new MdxModelRuntime(payload.model);
  rememberRuntime(payload.model.sourcePath, rt);
  const inst = new SceneInstance(rt);
  const old = preserveCamera && state.instances[0];
  const seqIdx = populateSequences(payload.model);
  inst.loop = state.loop;
  if (old && payload.model.seqs[old.seqIndex]?.name === old.currentSeq().name) {
    inst.selectSequence(old.seqIndex, true);
    inst.seekTo(old.timeMs);
    el("seqSelect").value = String(old.seqIndex);
  } else {
    inst.selectSequence(seqIdx, true);
  }
  state.instances = [inst];

  const hasCams = (payload.model.cameras || []).length > 0;
  el("btnCamPortrait").disabled = !hasCams;

  if (!preserveCamera) {
    const isHero = ["hero","boss_unit"].includes(payload.model.assetType);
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
    if (el("cleanScene").checked) return;
    const fr = state.replayFrame;
    drawHitLocations(overlayCtx, project, state.replayData, fr);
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

function raycastGround(canvas, clientX, clientY, camera) {
  const rect = canvas.getBoundingClientRect();
  const nx = ((clientX - rect.left) / rect.width) * 2 - 1;
  const ny = 1 - ((clientY - rect.top) / rect.height) * 2;
  const tanHalf = Math.tan(((34 * Math.PI) / 180) * 0.5);
  const aspect = rect.width / Math.max(1, rect.height);
  const dx = camera.fwd[0] + camera.right[0] * nx * tanHalf * aspect + camera.up[0] * ny * tanHalf;
  const dy = camera.fwd[1] + camera.right[1] * nx * tanHalf * aspect + camera.up[1] * ny * tanHalf;
  const dz = camera.fwd[2] + camera.right[2] * nx * tanHalf * aspect + camera.up[2] * ny * tanHalf;
  return terrainIntersection(state.replayData?.terrainMode, camera.eye, [dx, dy, dz]);
}

function wireControls() {
  el("modeBar").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".seg-btn");
    if (btn) switchMode(btn.dataset.mode);
  });

  el("arenaCase").addEventListener("change", () => {
    const scenario = el("arenaCase").value;
    if (scenario) runSkillReplay("ARENA", scenario);
    else runSkillReplay(...(state.lastHeroSkill || ["H009", "r"]));
  });
  el("btnRecordSkill").addEventListener("click", () => {
    runSkillReplay(state.skillHero, state.skillSlot, true);
  });
  el("selTerrain").addEventListener("change", () => runSkillReplay(state.skillHero, state.skillSlot, true));
  el("spiderTargets").addEventListener("change", async () => {
    if (el("spiderTargets").checked) await ensureRuntime("wave/units/Webling.mdx");
    state.replayPool.clear();
  });
  el("dragonStart").addEventListener("change", () => runSkillReplay(state.skillHero, state.skillSlot, true));
  el("selDummy").addEventListener("change", () => runSkillReplay(state.skillHero, state.skillSlot, true));

  el("fullCatalog").onchange = (ev) => {
    state.d7Limit = 250;
    refreshCatalog(ev.target.checked);
  };
  const filters = el("catalogFilters");
  filters.onsubmit = (ev) => ev.preventDefault();
  filters.oninput = () => {
    state.d7Limit = 250;
    renderCatalog();
  };
  filters.onreset = () => {
    state.search = el("searchInput").value = "";
    setTimeout(() => el("cntAll").parentElement.click(), 0);
  };
  el("filterTabs").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".ftab");
    if (!btn) return;
    state.filter = btn.dataset.filter;
    state.d7SubFilter = "all";
    document.querySelectorAll(".d7-subtab").forEach((b) => b.classList.toggle("active", b.dataset.d7 === "all"));
    state.d7Limit = 250;
    document.querySelectorAll(".ftab").forEach((b) => b.classList.toggle("active", b === btn));
    renderCatalog();
  });

  if (el("d7SubTabs")) {
    el("d7SubTabs").addEventListener("click", (ev) => {
      const btn = ev.target.closest(".d7-subtab");
      if (!btn) return;
      state.d7SubFilter = btn.dataset.d7;
      state.d7Limit = 250;
      document.querySelectorAll(".d7-subtab").forEach((b) => b.classList.toggle("active", b === btn));
      renderCatalog();
    });
  }

  el("searchInput").addEventListener("input", (ev) => {
    state.search = ev.target.value;
    state.d7Limit = 250;
    renderCatalog();
  });

  const toggleAb = () => {
    state.simulateAddAlpha = !state.simulateAddAlpha;
    const btn = el("btnAbMode");
    btn.className = "pill-btn " + (state.simulateAddAlpha ? "dx9-sim" : "dx9-true");
    btn.textContent = state.simulateAddAlpha ? "模拟模式 (FM3→AddAlpha4)" : "原材质 · BLP 缩级";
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
      state.replayTimeSec = Math.max(0, state.replayTimeSec - 0.02);
      syncReplayInstances(0, false);
    } else if (state.instances[0]) {
      state.instances[0].seekTo(state.instances[0].timeMs - 20);
    }
  });
  el("btnStepFwd").addEventListener("click", () => {
    state.playing = false;
    el("btnPlay").textContent = "▶ 播放";
    if (state.mode === "skill" && state.replayData) {
      state.replayTimeSec = Math.min(state.replayData.duration, state.replayTimeSec + 0.02);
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
      if (state.skillHero === "ARENA") return;
      const hit = raycastGround(glCanvas, e.clientX, e.clientY, cam);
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
    if (e.target?.matches("input, select, textarea")) return;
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
    if (state.mode === "asset" && j.path === state.selectedPath && state.currentRevision !== j.revision) {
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
  fitting = setupFitting(state, {
    ensureRuntime, sync: syncReplayInstances, refreshCatalog, runReplay: runSkillReplay, switchMode, syncCamButtons,
  });
  wireControls();

  await refreshCatalog(false);
  const initial = state.catalog.find((m) => m.source !== "d7rsc" && m.path.includes("AstralBeamRay.mdx"))
    || state.catalog.find((m) => m.source !== "d7rsc")
    || state.catalog[0];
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
    const clean = state.mode === "skill" && el("cleanScene").checked;
    renderer.renderScene(state.instances, cam, {
      ...state.opts,
      ...(clean ? {showAtch:false, showClid:false, showBones:false, showRuler:false, showGrid:false} : {}),
      ground: state.ground,
      meshView: el("meshView").value,
      terrainMode: state.mode === "skill" ? state.replayData?.terrainMode : "flat",
      simulateAddAlpha: state.simulateAddAlpha,
      hideGround: state.mode === "asset" && state.camPreset === "cams",
      bustToken: state.bustToken,
      replayFrame: state.mode === "skill" && !clean ? state.replayFrame : null,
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
