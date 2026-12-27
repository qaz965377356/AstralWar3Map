// Pure preview transforms. Do not modify the Live-Lua recording or its hit events.
// Matches terrainHeightAt() in lua_vfx_sandbox.lua; also used for WebGL depth and outlines.
export function terrainHeight(mode, x, y) {
  return mode === "slope" ? Math.min(64, Math.max(-48, (x - 120) * 0.09 + y * 0.04)) : 0;
}

export function terrainIntersection(mode, [x, y, z], [dx, dy, dz]) {
  const planes = mode === "slope" ? [[0.09,0.04,-10.8], [0,0,-48], [0,0,64]] : [[0,0,0]];
  let closest = Infinity;
  for (const [a, b, c] of planes) {
    const denom = dz - a*dx - b*dy;
    if (Math.abs(denom) < 1e-6) continue;
    const t = (a*x + b*y + c - z) / denom;
    if (t > 0 && t < closest && Math.abs(terrainHeight(mode, x + t*dx, y + t*dy) - z - t*dz) < 1e-5) {
      closest = t;
    }
  }
  return Number.isFinite(closest) ? [x + dx*closest, y + dy*closest] : null;
}

export function groundStrip() {
  // Align three planar strips to the sandbox ramp's two clamp boundaries.
  const gradient = Math.hypot(0.09, 0.04), dx = 0.09 / gradient, dy = 0.04 / gradient;
  const vertices = [];
  for (const s of [-4400, (-48 + 10.8) / gradient, (64 + 10.8) / gradient, 4400]) {
    for (const t of [-4400, 4400]) {
      const x = dx*s - dy*t, y = dy*s + dx*t;
      vertices.push(x, y, terrainHeight("slope", x, y));
    }
  }
  return new Float32Array(vertices);
}

export function effectTracks(rec, path) {
  const tracks = new Map();
  for (const [i, frame] of rec.frames.entries()) {
    for (const fx of frame.effects || []) {
      if (fx.modelPath !== path) continue;
      if (!tracks.has(fx.id)) tracks.set(fx.id, { start: i, samples: [] });
      tracks.get(fx.id).samples.push(fx);
    }
  }
  return [...tracks.values()];
}

export function trackWindow(rec, path) {
  const track = effectTracks(rec, path)[0];
  const ms = 1000 * rec.dt;
  return track
    ? [Math.round(track.start * ms), Math.round((track.start + track.samples.length) * ms)]
    : [0, Math.min(600, Math.round(rec.duration * 1000))];
}

export function fitReplay(rec, fit) {
  const [start, end] = trackWindow(rec, fit.track);
  const keepEffects = !fit.effect && fit.scale === 1 && !fit.yaw && !fit.height && fit.anchor === "event"
    && fit.startMs === start && fit.endMs === Math.min(end, Math.round(rec.duration * 1000));
  const frames = rec.frames.map(f => ({
    ...f,
    units: f.units.map(u => u.role === "caster"
      ? { ...u, modelPath: fit.body || u.modelPath, anim: fit.animation || u.anim } : u),
    effects: keepEffects ? f.effects : f.effects.filter(fx => fx.modelPath !== fit.track),
  }));
  if (!keepEffects && (fit.effect || fit.track)) {
    const tracks = effectTracks(rec, fit.track);
    if (!fit.track) {
      tracks.push({ start: 0, samples: [{ id: "preview", x: 0, y: 0, z: 0 }] });
    }
    const dt = 1000 * rec.dt;
    const first = Math.round(fit.startMs / dt);
    const span = Math.max(1, Math.round((fit.endMs - fit.startMs) / dt));
    for (const track of tracks) {
      const start = first + track.start - tracks[0].start;
      for (let j = 0; j < span && start + j < frames.length; j++) {
        // Preserve each original emission's transform. Extend with the last sample if requested.
        const src = track.samples[Math.min(track.samples.length - 1, j)];
        frames[start + j].effects.push({
          ...src, modelPath: fit.effect || src.modelPath, ageSec: j * rec.dt, preview: fit,
        });
      }
    }
  }
  return { ...rec, frames };
}

// Resolve animated attachment positions after the interpolated caster has been skinned.
export function fitMatrix(original, fit, caster, target) {
  let m = original || caster?.worldMatrix;
  if (fit.anchor.startsWith("atch:") && caster) {
    const id = Number(fit.anchor.slice(5));
    const node = caster.runtime.nodesById.get(id);
    const bone = caster.nodeMatrices.get(id);
    if (node && bone) {
      const p = node.pivot || [0, 0, 0];
      m = new Float32Array(bone);
      for (let k = 0; k < 3; k++) {
        m[k + 12] += bone[k] * p[0] + bone[k + 4] * p[1] + bone[k + 8] * p[2];
      }
    }
  } else if (fit.anchor === "caster" && caster) {
    m = caster.worldMatrix;
  } else if (fit.anchor === "target" && target) {
    m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, target.x, target.y, target.z || 0, 1];
  }
  if (!m) return original;
  const out = new Float32Array(m);
  const angle = fit.yaw * Math.PI / 180;
  const c = Math.cos(angle), s = Math.sin(angle);
  for (const i of [0, 4, 8]) {
    out[i] = fit.scale * (c * m[i] - s * m[i + 1]);
    out[i + 1] = fit.scale * (s * m[i] + c * m[i + 1]);
    out[i + 2] = fit.scale * m[i + 2];
  }
  out[14] += fit.height || 0;
  return out;
}

// XY boundaries in map units. All distances and angles come from the recorded cast.
function arc(x, y, radius, start = 0, span = 2 * Math.PI, count = 48) {
  return Array.from({length: count + 1}, (_, i) => {
    const angle = start + span * i / count;
    return [x + radius * Math.cos(angle), y + radius * Math.sin(angle)];
  });
}

function capsule(x0, y0, x1, y1, radius) {
  const axis = Math.atan2(y1 - y0, x1 - x0);
  return [...arc(x0, y0, radius, axis + Math.PI / 2, Math.PI, 20),
          ...arc(x1, y1, radius, axis - Math.PI / 2, Math.PI, 20)];
}

export function areaOutlines(hero, area) {
  const { slot, phase, x, y, fromX, fromY, radius: r, halfWidth: w, reach: d } = area;
  const yaw = (area.yaw || 0) * Math.PI / 180;
  const c = Math.cos(yaw), s = Math.sin(yaw);
  const rotate = (x0, y0, xy) => xy.map(([a, b]) => [x0 + a*c - b*s, y0 + a*s + b*c]);
  if (hero === "H020") {
    if (phase === "step" && w) return [capsule(fromX, fromY, x, y, w)];
    if (phase === "cut" && w && d) return [rotate(fromX, fromY, [[0,w],[d,w],[d,-w],[0,-w]])];
    return r && ["open","tide","deluge","parry","guard"].includes(phase) ? [arc(x,y,r)] : [];
  }
  if (hero === "H019") {
    if (phase === "flight" && w) return [capsule(fromX, fromY, x, y, w)];
    if (slot === "q" && w && (phase === "lance" || phase === "return")) {
      const len = d || Math.hypot(x - fromX, y - fromY);
      const yw = (phase === "lance" && Number.isFinite(area.yaw)) ? area.yaw * Math.PI / 180
        : Math.atan2(y - fromY, x - fromX);
      const c0 = Math.cos(yw), s0 = Math.sin(yw);
      return [[[fromX, fromY],
        [fromX + c0 * len - s0 * w, fromY + s0 * len + c0 * w],
        [fromX + c0 * len + s0 * w, fromY + s0 * len - c0 * w],
        [fromX - s0 * w, fromY + c0 * w]]];
    }
    return r && ["omen", "impact", "judgement"].includes(phase) ? [arc(x, y, r)] : [];
  }
  if (hero === "H018") {
    if (phase === "flight" && w) return [capsule(fromX, fromY, x, y, w)];
    return r && phase !== "cast" ? [arc(x, y, r)] : [];
  }
  if (hero === "H017") {
    if (phase === "stride" && w) return [capsule(fromX, fromY, x, y, w)];
    if (phase === "gather" && r) {
      const areas = [arc(x, y, r)];
      if (Number.isFinite(fromX) && w) areas.push(capsule(fromX, fromY, x, y, w));
      return areas;
    }
    return r && ["place", "festival"].includes(phase) ? [arc(x, y, r)] : [];
  }
  if (hero === "H014" && (slot === "w" || slot === "r")) {
    if (!w || !r || !["lock", "impact"].includes(phase)) return [];
    return [rotate(x, y, [[-r,-w], [-w,-w], [-w,-r], [w,-r], [w,-w], [r,-w],
                          [r,w], [w,w], [w,r], [-w,r], [-w,w], [-r,w]])];
  }
  if (hero === "H013" && slot === "r" && area.points && w) {
    return [arc(x, y, r), ...area.points.map(p => capsule(p.x, p.y, x, y, w))];
  }
  if (hero === "H013" && (slot === "w" || phase === "recall") && w) {
    return [capsule(fromX, fromY, x, y, w)];
  }
  if (area.halfAngle && d) {
    const half = area.halfAngle * Math.PI / 180;
    return [[[fromX, fromY], ...arc(fromX, fromY, d, yaw - half, 2 * half)]];
  }
  if ((hero === "H007" && (slot === "q" || slot === "a")) || (hero === "H015" && slot === "r") ||
      (hero === "H016" && ["e","r"].includes(slot))) {
    const lanes = d && w ? [rotate(fromX, fromY, [[0,-w], [d,-w], [d,w], [0,w]])] : [];
    if (hero === "H007" && r) lanes.push(arc(x, y, r));
    return lanes;
  }
  if (r && ((hero === "H007" && ["w","e"].includes(slot)) ||
            (hero === "H016" && slot === "w") ||
            (hero === "H014" && ["q","e"].includes(slot)))) return [arc(x, y, r)];
  return [];
}
