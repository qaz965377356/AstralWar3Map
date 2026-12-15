import { sampleScalar } from "./mdx_scene.js";
import { areaOutlines, fitReplay, terrainHeight, trackWindow } from "./fit_replay.js";
import { matchesAsset, sourceLabel } from "./catalog.js";
import { notesFor } from "./skill_notes.js";

const el = id => document.getElementById(id);
const nameOf = path => path.split("/").pop();
const keyOf = rec => rec.heroId + ":" + rec.slot;
const storageKey = rec => "vfx-studio:fit:v1:" + keyOf(rec);
const fields = ["reference", "adaptation", "pending", "license", "version"];
const notes = key => el("fit" + key[0].toUpperCase() + key.slice(1));
const casterPath = rec => rec.frames[0].units.find(u => u.role === "caster")?.modelPath || "";
const option = (label, value) => new Option(label, String(value));
const status = (message, error = false) => {
  el("fitStatus").classList.toggle("error", error);
  el("fitStatus").textContent = message;
};

function numeric(id, low, high) {
  const val = el(id).valueAsNumber;
  if (!Number.isFinite(val) || val < low || val > high) {
    throw new Error(el(id).parentElement.firstChild.textContent + " 应在 " + low + " 至 " + high + " 之间");
  }
  return val;
}

// First visible material according to the same GEOA / MTLS cutoff as the renderer.
// Particle-only effects fall back to the recorded emission time.
function firstMaterialMs(rt) {
  if (!rt) return null;
  const seqs = rt.data.seqs;
  const seq = seqs.find(s => /^birth/i.test(s.name)) || seqs.find(s => /^stand/i.test(s.name)) || seqs[0];
  if (!seq || !rt.geosets.length) return null;
  for (let t = seq.start; t <= Math.min(seq.end, seq.start + 3000); t += 10) {
    const sample = (track, fallback) => sampleScalar(track, t, fallback ?? 1, rt.data.globalSeqs, seq.start, seq.end);
    for (const geo of rt.geosets) {
      const ga = rt.geoaByGid.get(geo.id);
      const alpha = ga ? sample(ga.kgao, ga.alpha) : 1;
      if ((rt.data.materials[geo.materialId]?.layers || []).some(l => alpha * sample(l.kmta, l.alpha) > 0.004)) {
        return t - seq.start;
      }
    }
  }
  return null;
}

function eventStrip(rec, path, state, sync) {
  const events = (rec.telemetry.animEvents || []).filter(a => a.role === "caster")
    .map(a => ({ t: a.t, label: a.anim, cls: "anim" }));
  for (const a of rec.telemetry.castAreas || []) {
    if (a.phase === "lock" || a.phase === "impact") {
      events.push({ t: a.time, cls: "area", label: a.slot.toUpperCase() + (a.phase === "lock" ? " 锁定" : " 判定") });
    }
  }
  const damage = new Map();
  for (const hit of rec.telemetry.hitEvents || []) {
    const ms = Math.round(hit.time * 1000);
    const sum = damage.get(ms) || { count: 0, amount: 0 };
    sum.count++;
    sum.amount += hit.amount;
    damage.set(ms, sum);
  }
  for (const [ms, sum] of damage) {
    events.push({ t: ms / 1000, label: sum.count + " 命中 · " + Number(sum.amount.toFixed(2)), cls: "hit" });
  }
  const start = rec.frames.find(f => f.effects.some(e => e.modelPath === path));
  if (start) {
    const ms = firstMaterialMs(state.runtimeCache.get(path));
    events.push({ t: start.t + (ms || 0) / 1000, label: ms == null ? "特效触发" : "材质起亮", cls: "fx" });
  }
  const title = document.createElement("span");
  title.textContent = "Lua · " + (rec.telemetry.hitEvents || []).length + " 次命中";
  const buttons = events.sort((a, b) => a.t - b.t).map(ev => {
    const b = document.createElement("button");
    b.className = "tl-btn " + ev.cls;
    b.textContent = Math.round(ev.t * 1000) + " ms " + ev.label;
    b.onclick = () => {
      state.playing = false;
      el("btnPlay").textContent = "▶ 播放";
      state.replayTimeSec = Math.min(rec.duration, ev.t);
      sync(0, false);
    };
    return b;
  });
  el("eventStrip").replaceChildren(title, ...buttons);
}

export function setupFitting(state, { ensureRuntime, sync, refreshCatalog, runReplay, switchMode, syncCamButtons }) {
  let base = null, chosen = null, variant = null, pending = null;
  let generation = 0;
  const drafts = new Map();
  const currentNotes = () => Object.fromEntries(fields.map(f => [f, notes(f).value]));
  function loadNotes(rec) {
    const key = keyOf(rec);
    let values = drafts.get(key);
    if (!values) {
      let saved;
      try { saved = JSON.parse(localStorage.getItem(storageKey(rec))); } catch { /* private browsing */ }
      values = notesFor(rec, saved);
    }
    for (const f of fields) notes(f).value = values[f];
    el("fitNotesKey").textContent = key.toUpperCase();
  }
  const pick = id => el(id).value;
  const originalTrack = rec => {
    const paths = [...new Set(rec.frames.flatMap(f => f.effects.map(e => e.modelPath)))];
    const rangerTracks = {ea: /KestrelPierce/, e: /WindCrease|RangerGaleTrap/,
      w: /KestrelRime/, r: /KestrelSunfall/};
    const track = rangerTracks[rec.slot] || /RangerWindLance|RangerPierceBeam/;
    const preferred = rec.heroId === "H007" ? paths.find(p => track.test(p)) : null;
    return [paths, preferred || paths.find(p => state.runtimeCache.get(p)) || paths[0] || ""];
  };

  function fillLibrary(body = pick("fitBody"), effect = pick("fitFx")) {
    const q = pick("fitQuery");
    const options = state.catalog.filter(m => m.format === "MDX" && !m.parseError && matchesAsset(m, q));
    for (const [id, selected, hero] of [["fitBody", body, true], ["fitFx", effect, false]]) {
      const rows = options.filter(m => hero ? m.assetType === "hero" : ["vfx", "prop"].includes(m.assetType));
      const limited = rows.slice(0, 180);
      const current = state.catalog.find(m => m.path === selected);
      if (current && !limited.includes(current)) limited.unshift(current);
      const label = (hero ? "本体 · 跟随 Lua" : "特效 · 原轨道") + " (" + rows.length + ")";
      const opts = limited.map(m => option(sourceLabel(m) + " · " + m.name + " · " + m.sha256.slice(0, 6), m.path));
      el(id).replaceChildren(option(label, ""), ...opts);
      el(id).value = current ? selected : "";
    }
    el("fitLoadFull").textContent = state.full ? "已载入完整库" : "加载全部 MDX";
    el("fitLoadFull").disabled = state.full;
  }

  function sockets(model, anim = "", anchor = "") {
    const seqs = model?.seqs || [];
    el("fitAnim").replaceChildren(option("跟随 Lua", ""), ...seqs.map(s => option(s.name, s.name)));
    el("fitAnim").value = seqs.some(s => s.name === anim) ? anim : "";
    const atch = (model?.attachments || []).map(a => option(a.name, "atch:" + a.objectId));
    el("fitAnchor").replaceChildren(option("原特效位置", "event"), option("施法者", "caster"),
      option("目标点", "target"), ...atch);
    el("fitAnchor").value = [...el("fitAnchor").options].some(o => o.value === anchor)
      ? anchor : (pick("fitTrack") ? "event" : "caster");
  }

  function windowForTrack() {
    const [start, end] = trackWindow(base, pick("fitTrack"));
    el("fitStart").value = start;
    el("fitEnd").value = Math.min(end, Math.round(base.duration * 1000));
    if (!pick("fitTrack") && pick("fitAnchor") === "event") el("fitAnchor").value = "caster";
  }

  function settings() {
    const end = Math.round(base.duration * 1000);
    const startMs = numeric("fitStart", 0, end);
    const endMs = numeric("fitEnd", 0, end);
    if (endMs <= startMs) throw new Error("终点必须晚于起点");
    return {
      body: pick("fitBody"), effect: pick("fitFx"), track: pick("fitTrack"),
      anchor: pick("fitAnchor"), animation: pick("fitAnim"),
      scale: numeric("fitScale", 0.01, 20), yaw: numeric("fitYaw", -360, 360),
      height: numeric("fitHeight", -500, 500), startMs, endMs,
    };
  }

  function show(which) {
    if (!base || state.mode !== "skill") return;
    const isB = which === "B" && variant;
    state.replayData = isB ? variant : base;
    el("fitA").classList.toggle("active", !isB);
    el("fitB").classList.toggle("active", !!isB);
    // Rebuild just the scene instances. Keep the playback position and camera intact.
    state.replayPool.clear();
    state.lastReplayIdx = -1;
    sync(0, false);
    const path = (isB && chosen.effect) || pick("fitTrack");
    eventStrip(state.replayData, path, state, sync);
    const label = isB ? "B 试装" : "A 原版";
    el("hudModelTitle").textContent = [label, keyOf(base).toUpperCase(), base.skillName].join(" · ");
    const names = isB ? [chosen.body || casterPath(base), path] : [casterPath(base), path];
    status([label, ...names.filter(Boolean).map(nameOf)].join(" · ") + "。伤害沿用同一段 Lua 录制。");
  }

  async function apply(bodyChanged = false, previous = null) {
    if (!base) return;
    const current = ++generation;
    try {
      const body = pick("fitBody") || casterPath(base), effect = pick("fitFx");
      const [bodyRt, fxRt] = await Promise.all([ensureRuntime(body), ensureRuntime(effect)]);
      if (current !== generation) return;
      if (pick("fitBody") && !bodyRt) throw new Error("本体加载失败，请先在资产页检查该模型。");
      if (effect && !fxRt) throw new Error("特效加载失败，请先在资产页检查该模型。");
      if (bodyChanged) sockets(bodyRt?.data, previous?.animation, previous?.anchor);
      chosen = settings();
      variant = fitReplay(base, chosen);
      show("B");
    } catch (err) {
      variant = null;
      show("A");
      status(err.message, true);
    }
  }

  function reset() {
    if (!base) return;
    ++generation;
    chosen = variant = null;
    el("fitQuery").value = "";
    fillLibrary("", "");
    const [paths, track] = originalTrack(base);
    el("fitTrack").replaceChildren(...paths.map(p => option(nameOf(p), p)), option("追加独立特效", ""));
    el("fitTrack").value = track;
    sockets(state.runtimeCache.get(casterPath(base))?.data);
    el("fitScale").value = 1;
    el("fitYaw").value = el("fitHeight").value = 0;
    windowForTrack();
    show("A");
  }

  function manifest() {
    const fit = settings();
    const assets = [...new Set([...(base.modelsUsed || []), casterPath(base), fit.body, fit.track, fit.effect].filter(Boolean))].map(path => {
      const model = state.runtimeCache.get(path)?.data;
      const entry = state.catalog.find(m => m.path === path);
      return {
        path, source: model?.assetSource || entry?.source || "native",
        original: entry?.originalPath || path, label: entry?.name || nameOf(path), sha256: model?.sha256,
        dependencies: (model?.textures || []).map(t => ({
          path: t.path, replaceableId: t.replaceableId, status: t.status, sha256: t.sha256,
        })),
      };
    });
    return {
      schema: "vfx-studio.fit/1", key: keyOf(base), fit, assets,
      notes: currentNotes(),
      scene: {
        target: base.target, terrain: base.terrainMode, dummy: base.dummyMode, ground: state.ground,
        camPreset: state.camPreset, orbit: state.orbit, time: state.replayTimeSec, playing: state.playing,
      },
      hits: base.telemetry.hitEvents || [], castAreas: base.telemetry.castAreas || [],
    };
  }

  async function restore(saved) {
    if (saved?.schema !== "vfx-studio.fit/1" || saved.key !== keyOf(base) || !saved.fit) {
      throw new Error("请先选择清单对应的英雄和技能再载入。");
    }
    const scene = saved.scene || {};
    const target = scene.target || {};
    if (Number.isFinite(target.x) && Number.isFinite(target.y) &&
        ["slope", "flat"].includes(scene.terrain) && ["single", "pack", "none"].includes(scene.dummy) &&
        (base.target.x !== target.x || base.target.y !== target.y ||
         base.terrainMode !== scene.terrain || base.dummyMode !== scene.dummy)) {
      el("inpTargetX").value = target.x;
      el("inpTargetY").value = target.y;
      el("selTerrain").value = scene.terrain;
      el("selDummy").value = scene.dummy;
      await runReplay(base.heroId, base.slot);
      if (keyOf(base) !== saved.key || state.mode !== "skill") return;
    }
    const rec = base;
    const fit = saved.fit;
    if (!state.full && [fit.body, fit.effect].some(s => s?.startsWith("d7rsc/"))) await refreshCatalog(true);
    if (rec !== base) return;
    const missing = (saved.assets || []).filter(a => {
      if (a.source === "native") return false;
      const match = state.catalog.find(m => m.path === a.path);
      return !match || (a.sha256 && match.sha256 !== a.sha256);
    });
    if (missing.length) {
      reset();
      throw new Error("素材缺失或版本变动，保留原版回放 · " + missing.map(m => m.label).join(" / "));
    }
    const restored = notesFor(rec, saved);
    for (const f of fields) notes(f).value = restored[f];
    el("fitQuery").value = "";
    fillLibrary(fit.body, fit.effect);
    for (const [id, field] of [["Track", "track"], ["Scale", "scale"], ["Yaw", "yaw"],
      ["Height", "height"], ["Start", "startMs"], ["End", "endMs"]]) {
      el("fit" + id).value = fit[field];
    }
    if (pick("fitTrack") !== fit.track) throw new Error("当前录制中没有该轨道。请核对地形和靶子。");
    const orbit = scene.orbit;
    if (orbit && [orbit.yaw, orbit.pitch, orbit.dist].every(Number.isFinite) &&
        orbit.dist > 0 && orbit.dist <= 9500 && Array.isArray(orbit.target) &&
        orbit.target.length === 3 && orbit.target.every(Number.isFinite) &&
        ["combat", "front", "side", "top", "back"].includes(scene.camPreset)) {
      state.orbit = orbit;
      state.camPreset = scene.camPreset;
      syncCamButtons();
    }
    if (["slate", "grass", "stone", "black"].includes(scene.ground)) {
      document.querySelector('[data-ground="' + scene.ground + '"]').click();
    }
    if (Number.isFinite(scene.time)) {
      state.replayTimeSec = Math.min(base.duration, Math.max(0, scene.time));
      state.playing = Boolean(scene.playing);
      el("btnPlay").textContent = state.playing ? "⏸ 暂停" : "▶ 播放";
    }
    await apply(true, fit);
  }

  async function bind(rec, example = false) {
    const same = base && keyOf(base) === keyOf(rec);
    const reuse = same && variant && el("fitB").classList.contains("active");
    const previous = same ? chosen : null;
    if (!same && base) drafts.set(keyOf(base), currentNotes());
    base = rec;
    const next = pending;
    pending = null;
    if (!same) loadNotes(rec);
    if (reuse && !example && !next) return apply();
    reset();
    if (example) {
      const ring = rec.slot === "e";
      const search = ring ? "wind_crease" : "wind_lance";
      if (!ring && !state.full) {
        status("正在索引完整库…");
        await refreshCatalog(true);
      }
      if (base !== rec) return;
      const model = state.catalog.find(m => m.source !== "project" && matchesAsset(m, search));
      if (!model) {
        status("未找到 " + search + "。保留本图原版，可继续选择其他特效。", true);
        return;
      }
      fillLibrary("", model.path);
      // wind_lance is authored along -X, 360 units long vs. the map's 273-unit +X shaft.
      el("fitYaw").value = ring ? 0 : 180;
      el("fitScale").value = ring ? 0.85 : 0.76;
      el("fitHeight").value = ring ? 0 : 55;
      await apply();
    } else if (next) {
      fillLibrary(next.hero ? next.path : previous?.body || "", next.hero ? previous?.effect || "" : next.path);
      if (previous) {
        el("fitTrack").value = previous.track;
        el("fitScale").value = previous.scale;
        el("fitYaw").value = previous.yaw;
        el("fitHeight").value = previous.height;
        el("fitStart").value = previous.startMs;
        el("fitEnd").value = previous.endMs;
      }
      await apply(true, next.hero ? null : previous);
    }
  }

  const safe = fn => async () => {
    try { await fn(); } catch (err) { status(err.message, true); }
  };
  el("fitSelection").onclick = () => {
    const model = state.currentPayload.model;
    pending = { hero: model.assetType === "hero", path: model.sourcePath };
    switchMode("skill");
  };
  el("fitLoadFull").onclick = safe(async () => { await refreshCatalog(true); fillLibrary(); });
  el("fitQuery").oninput = () => fillLibrary();
  el("fitBody").onchange = () => apply(true);
  el("fitFx").onchange = () => apply();
  el("fitSettings").onchange = ev => { if (ev.target.id !== "fitHits") apply(); };
  el("fitTrack").onchange = () => { windowForTrack(); apply(); };
  el("fitReset").onclick = reset;
  el("fitA").onclick = () => { ++generation; show("A"); };
  el("fitB").onclick = () => apply();
  el("fitSave").onclick = safe(() => {
    localStorage.setItem(storageKey(base), JSON.stringify(manifest()));
    status("已保存在当前浏览器 · " + keyOf(base));
  });
  el("fitRestore").onclick = safe(async () => {
    const text = localStorage.getItem(storageKey(base));
    if (!text) throw new Error("此技能还没有保存的搭配。");
    await restore(JSON.parse(text));
  });
  el("fitImport").onchange = safe(async () => {
    const file = el("fitImport").files[0];
    if (!file || file.size > 1024 * 1024) throw new Error("请选择 1 MiB 内的搭配 JSON。");
    el("fitImport").value = "";
    await restore(JSON.parse(await file.text()));
  });
  el("fitExport").onclick = safe(async () => {
    const data = manifest();
    const response = await fetch("/api/fitting/export", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error((await response.json()).error);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(await response.blob());
    a.download = data.key.replace(":", "-") + "-fit.zip";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    status("已导出搭配和依赖清单。游侠与三位新英雄可附本图适配版，外部素材仅记录引用。");
  });
  for (const b of document.querySelectorAll("[data-example]")) {
    b.onclick = () => runReplay("H007", b.dataset.example, false, true);
  }
  return { bind, display: () => pending && base ? bind(base) : show(state.replayData === variant ? "B" : "A") };
}

export function drawHitLocations(ctx, project, rec, frame) {
  if (!el("fitHits").checked) return;
  for (const area of rec.telemetry.castAreas || []) {
    const age = frame.t - area.time;
    const lock = area.phase === "lock";
    const lifetime = lock ? 0.2 : 0.42;
    if (age < -1e-6 || age >= lifetime - 1e-6) continue;
    ctx.save();
    ctx.strokeStyle = lock ? "#f6d572" : "#7dd3fc";
    ctx.lineWidth = 1.5;
    ctx.globalAlpha = 0.85 * (1 - Math.max(0, age - lifetime / 2) * 2 / lifetime);
    if (lock) ctx.setLineDash([5, 4]);
    for (const outline of areaOutlines(rec.heroId, area)) {
      ctx.beginPath();
      for (const [x, y] of outline) {
        const z = terrainHeight(rec.terrainMode, x, y);
        const p = project([x, y, z + 3]);
        if (p) ctx.lineTo(...p);
      }
      ctx.closePath();
      ctx.stroke();
    }
    ctx.restore();
  }
  for (const hit of rec.telemetry.hitEvents || []) {
    const age = frame.t - hit.time;
    if (age < 0 || age > 0.32) continue;
    const unit = frame.units.find(u => Math.hypot(hit.x - u.x, hit.y - u.y) < 1);
    ctx.save();
    ctx.strokeStyle = "#ff7869";
    ctx.globalAlpha = 1 - age / 0.32;
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i <= 28; i++) {
      const a = i * Math.PI / 14;
      const point = project([hit.x + 39 * Math.cos(a), hit.y + 39 * Math.sin(a), (unit?.terrainZ || 0) + 3]);
      if (point) ctx.lineTo(...point);
    }
    ctx.stroke();
    ctx.restore();
  }
}
