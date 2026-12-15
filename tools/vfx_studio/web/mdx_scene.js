// MDX800 runtime animation evaluator, multi-bone skinner, PRE2 particle simulator, and RIBB trail builder.
// Designed around SceneInstance[] so Phase 1 (single asset) and Phase 2 (multi-instance Lua skill replay) share one pipeline.

export function b64ToFloat32(b64) {
  if (!b64) return new Float32Array(0);
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Float32Array(bytes.buffer);
}

export function b64ToUint16(b64) {
  if (!b64) return new Uint16Array(0);
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Uint16Array(bytes.buffer);
}

export function b64ToUint8(b64) {
  if (!b64) return new Uint8Array(0);
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

// Column-major 4x4 matrix math (WebGL convention)
export function mat4Identity(out = new Float32Array(16)) {
  out.fill(0);
  out[0] = out[5] = out[10] = out[15] = 1;
  return out;
}

export function mat4Mul(out, a, b) {
  const o = out || new Float32Array(16);
  const a00 = a[0], a01 = a[1], a02 = a[2], a03 = a[3];
  const a10 = a[4], a11 = a[5], a12 = a[6], a13 = a[7];
  const a20 = a[8], a21 = a[9], a22 = a[10], a23 = a[11];
  const a30 = a[12], a31 = a[13], a32 = a[14], a33 = a[15];

  for (let c = 0; c < 4; c++) {
    const b0 = b[c * 4], b1 = b[c * 4 + 1], b2 = b[c * 4 + 2], b3 = b[c * 4 + 3];
    o[c * 4]     = a00 * b0 + a10 * b1 + a20 * b2 + a30 * b3;
    o[c * 4 + 1] = a01 * b0 + a11 * b1 + a21 * b2 + a31 * b3;
    o[c * 4 + 2] = a02 * b0 + a12 * b1 + a22 * b2 + a32 * b3;
    o[c * 4 + 3] = a03 * b0 + a13 * b1 + a23 * b2 + a33 * b3;
  }
  return o;
}

export function mat4Perspective(fovRad, aspect, near, far) {
  const f = 1.0 / Math.tan(Math.max(0.05, fovRad) * 0.5);
  const nf = 1.0 / (near - far);
  const m = new Float32Array(16);
  m[0] = f / Math.max(0.05, aspect);
  m[5] = f;
  m[10] = (far + near) * nf;
  m[11] = -1;
  m[14] = 2 * far * near * nf;
  return m;
}

export function mat4LookAt(eye, target, up = [0, 0, 1]) {
  let zx = eye[0] - target[0], zy = eye[1] - target[1], zz = eye[2] - target[2];
  let zl = Math.hypot(zx, zy, zz) || 1;
  zx /= zl; zy /= zl; zz /= zl;

  let xx = up[1] * zz - up[2] * zy;
  let xy = up[2] * zx - up[0] * zz;
  let xz = up[0] * zy - up[1] * zx;
  let xl = Math.hypot(xx, xy, xz);
  if (xl < 1e-5) {
    xx = 1; xy = 0; xz = 0; xl = 1;
  }
  xx /= xl; xy /= xl; xz /= xl;

  const yx = zy * xz - zz * xy;
  const yy = zz * xx - zx * xz;
  const yz = zx * xy - zy * xx;

  const m = new Float32Array(16);
  m[0] = xx; m[1] = yx; m[2] = zx; m[3] = 0;
  m[4] = xy; m[5] = yy; m[6] = zy; m[7] = 0;
  m[8] = xz; m[9] = yz; m[10] = zz; m[11] = 0;
  m[12] = -(xx * eye[0] + xy * eye[1] + xz * eye[2]);
  m[13] = -(yx * eye[0] + yy * eye[1] + yz * eye[2]);
  m[14] = -(zx * eye[0] + zy * eye[1] + zz * eye[2]);
  m[15] = 1;
  return m;
}

function quatSlerp(q0, q1, t) {
  let x0 = q0[0], y0 = q0[1], z0 = q0[2], w0 = q0[3];
  let x1 = q1[0], y1 = q1[1], z1 = q1[2], w1 = q1[3];
  let dot = x0 * x1 + y0 * y1 + z0 * z1 + w0 * w1;
  if (dot < 0) { dot = -dot; x1 = -x1; y1 = -y1; z1 = -z1; w1 = -w1; }
  if (dot > 0.9995) {
    const rx = x0 + (x1 - x0) * t;
    const ry = y0 + (y1 - y0) * t;
    const rz = z0 + (z1 - z0) * t;
    const rw = w0 + (w1 - w0) * t;
    const n = Math.hypot(rx, ry, rz, rw) || 1;
    return [rx / n, ry / n, rz / n, rw / n];
  }
  const theta = Math.acos(Math.max(-1, Math.min(1, dot)));
  const sinT = Math.sin(theta) || 1;
  const s0 = Math.sin((1 - t) * theta) / sinT;
  const s1 = Math.sin(theta * t) / sinT;
  return [x0 * s0 + x1 * s1, y0 * s0 + y1 * s1, z0 * s0 + z1 * s1, w0 * s0 + w1 * s1];
}

function composePivotMat(out, piv, trn, q, scl) {
  const x = q[0], y = q[1], z = q[2], w = q[3];
  const n = Math.hypot(x, y, z, w) || 1;
  const qx = x / n, qy = y / n, qz = z / n, qw = w / n;
  const xx = qx * qx, yy = qy * qy, zz = qz * qz;
  const xy = qx * qy, xz = qx * qz, yz = qy * qz;
  const wx = qw * qx, wy = qw * qy, wz = qw * qz;

  const r00 = (1 - 2 * (yy + zz)) * scl[0];
  const r10 = (2 * (xy + wz)) * scl[0];
  const r20 = (2 * (xz - wy)) * scl[0];

  const r01 = (2 * (xy - wz)) * scl[1];
  const r11 = (1 - 2 * (xx + zz)) * scl[1];
  const r21 = (2 * (yz + wx)) * scl[1];

  const r02 = (2 * (xz + wy)) * scl[2];
  const r12 = (2 * (yz - wx)) * scl[2];
  const r22 = (1 - 2 * (xx + yy)) * scl[2];

  const px = piv[0], py = piv[1], pz = piv[2];
  out[0] = r00; out[1] = r10; out[2] = r20; out[3] = 0;
  out[4] = r01; out[5] = r11; out[6] = r21; out[7] = 0;
  out[8] = r02; out[9] = r12; out[10] = r22; out[11] = 0;
  out[12] = px + trn[0] - (r00 * px + r01 * py + r02 * pz);
  out[13] = py + trn[1] - (r10 * px + r11 * py + r12 * pz);
  out[14] = pz + trn[2] - (r20 * px + r21 * py + r22 * pz);
  out[15] = 1;
  return out;
}

function resolveKeys(track, tMs, globalSeqs, seqStart, seqEnd) {
  if (!track || !track.keys || track.keys.length === 0) return null;
  let tt = tMs;
  let keys = track.keys;
  if (track.globalSeqId >= 0 && globalSeqs && globalSeqs[track.globalSeqId] > 0) {
    tt = ((tMs % globalSeqs[track.globalSeqId]) + globalSeqs[track.globalSeqId]) % globalSeqs[track.globalSeqId];
  } else if (seqStart !== undefined && seqEnd !== undefined) {
    // Filter keys inside active sequence if any exist
    let first = -1, last = -1;
    for (let i = 0; i < keys.length; i++) {
      const kt = keys[i].t;
      if (kt >= seqStart && kt <= seqEnd) {
        if (first < 0) first = i;
        last = i;
      }
    }
    if (first < 0) return null; // Do not borrow tracks from adjacent animations.
    keys = keys.slice(first, last + 1);
  }
  if (tt <= keys[0].t) return [keys[0], keys[0], 0];
  if (tt >= keys[keys.length - 1].t) return [keys[keys.length - 1], keys[keys.length - 1], 0];
  let lo = 0, hi = keys.length - 1;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >> 1;
    if (keys[mid].t <= tt) lo = mid; else hi = mid;
  }
  const k0 = keys[lo], k1 = keys[hi];
  const span = k1.t - k0.t;
  const u = span > 1e-6 ? Math.max(0, Math.min(1, (tt - k0.t) / span)) : 0;
  return [k0, k1, u];
}

export function sampleScalar(track, tMs, defVal, globalSeqs, s0, s1) {
  const b = resolveKeys(track, tMs, globalSeqs, s0, s1);
  if (!b) return defVal;
  if (track.lineType === 0 || b[0] === b[1]) return b[0].v;
  return b[0].v + (b[1].v - b[0].v) * b[2];
}

export function sampleVec3(track, tMs, defVal, globalSeqs, s0, s1) {
  const b = resolveKeys(track, tMs, globalSeqs, s0, s1);
  if (!b) return defVal;
  const v0 = b[0].v;
  if (track.lineType === 0 || b[0] === b[1]) return [v0[0], v0[1], v0[2]];
  const v1 = b[1].v;
  const u = b[2];
  return [v0[0] + (v1[0] - v0[0]) * u, v0[1] + (v1[1] - v0[1]) * u, v0[2] + (v1[2] - v0[2]) * u];
}

export function sampleQuat(track, tMs, globalSeqs, s0, s1) {
  const b = resolveKeys(track, tMs, globalSeqs, s0, s1);
  if (!b) return [0, 0, 0, 1];
  if (track.lineType === 0 || b[0] === b[1]) return b[0].v;
  return quatSlerp(b[0].v, b[1].v, b[2]);
}

export class MdxModelRuntime {
  constructor(payload) {
    this.data = payload;
    this.geosets = payload.geosets.map((g) => ({
      ...g,
      verts: b64ToFloat32(g.vertsB64),
      norms: b64ToFloat32(g.normsB64),
      uvs: b64ToFloat32(g.uvsB64),
      indices: b64ToUint16(g.indicesB64),
      vgroups: b64ToUint8(g.vgroupsB64),
    }));
    this.nodesById = new Map();
    for (const n of payload.nodes || []) {
      this.nodesById.set(n.objectId, n);
    }
    this.geoaByGid = new Map();
    for (const ga of payload.geosetAnims || []) {
      this.geoaByGid.set(ga.geosetId, ga);
    }
  }
}

export class SceneInstance {
  constructor(runtime) {
    this.runtime = runtime;
    this.worldMatrix = mat4Identity();
    this.visible = true;
    this.seqIndex = 0;
    this.timeMs = 0;
    this.loop = true;

    this.nodeMatrices = new Map();
    this.skinnedGeosets = runtime.geosets.map((g) => ({
      verts: new Float32Array(g.verts.length),
      norms: new Float32Array(g.norms.length),
    }));

    // Live stateful PRE2 particle pools & RIBB trail histories
    this.emitterStates = (runtime.data.emitters || []).map((_, i) => ({
      seed: Math.imul(i+1, 0x9e3779b1),
      randomState: Math.imul(i+1, 0x9e3779b1),
      accum: 0,
      particles: [],
      lastBurst: -Infinity,
    }));
    this.ribbonStates = (runtime.data.ribbons || []).map(() => ({
      samples: [],
      lastCenter: null,
    }));
    this.lastSeqIndex = -1;
    this.lastTimeMs = -1;
  }

  selectSequence(idx, resetEffects = true) {
    const seqs = this.runtime.data.seqs || [];
    if (!seqs.length) return;
    this.seqIndex = Math.max(0, Math.min(seqs.length - 1, idx));
    this.timeMs = seqs[this.seqIndex].start;
    if (resetEffects) this.resetDynamicEffects();
  }

  resetDynamicEffects() {
    for (const es of this.emitterStates) {
      es.randomState = es.seed;
      es.accum = 0;
      es.particles.length = 0;
      es.lastBurst = -Infinity;
    }
    for (const rs of this.ribbonStates) {
      rs.samples.length = 0;
      rs.lastCenter = null;
    }
  }

  currentSeq() {
    const seqs = this.runtime.data.seqs || [];
    return seqs[this.seqIndex] || { name: "Default", start: 0, end: 1000, duration: 1000, nonLooping: false };
  }

  step(dtSec, playing = true) {
    const seq = this.currentSeq();
    const s0 = seq.start;
    const s1 = Math.max(s0 + 1, seq.end);
    let wrapped = false;
    if (playing && dtSec > 0) {
      this.timeMs += dtSec * 1000.0;
      if (this.timeMs > s1) {
        if (this.loop) {
          this.timeMs = s0 + ((this.timeMs - s0) % (s1 - s0));
          wrapped = true;
        } else {
          this.timeMs = s1;
        }
      }
    }
    if (wrapped) {
      for (const es of this.emitterStates) es.lastBurst = -Infinity;
    } else if (this.lastSeqIndex === this.seqIndex && this.timeMs < this.lastTimeMs - 40) {
      this.resetDynamicEffects();
    }
    this.lastSeqIndex = this.seqIndex;
    this.lastTimeMs = this.timeMs;

    this._evalNodes(s0, s1);
    this._skinGeosets();
    this._updateParticlesAndRibbons(Math.min(0.05, Math.max(0, playing ? dtSec : 0)), s0, s1);
  }

  seekTo(tMs) {
    const seq = this.currentSeq();
    const s0 = seq.start;
    const s1 = Math.max(s0 + 1, seq.end);
    this.timeMs = Math.max(s0, Math.min(s1, tMs));
    // Re-simulate particles/ribbons cleanly from seq start up to tMs when scrubbing
    this.resetDynamicEffects();
    const simStep = 0.033;
    const spanSec = Math.min(2.5, (this.timeMs - s0) / 1000.0);
    const steps = Math.max(1, Math.ceil(spanSec / simStep));
    const startSimMs = Math.max(s0, this.timeMs - spanSec * 1000.0);
    const saved = this.timeMs;
    for (let i = 0; i <= steps; i++) {
      this.timeMs = startSimMs + (saved - startSimMs) * (i / steps);
      this._evalNodes(s0, s1);
      this._updateParticlesAndRibbons(i === 0 ? 0 : (saved - startSimMs) / (steps * 1000.0), s0, s1);
    }
    this.timeMs = saved;
    this._evalNodes(s0, s1);
    this._skinGeosets();
    this.lastTimeMs = saved;
    this.lastSeqIndex = this.seqIndex;
  }

  _evalNodes(s0, s1) {
    const nodesById = this.runtime.nodesById;
    const gseqs = this.runtime.data.globalSeqs || [];
    const tMs = this.timeMs;
    const computed = new Map();
    const tmpLocal = new Float32Array(16);

    const resolve = (oid, depth = 0) => {
      if (computed.has(oid)) return computed.get(oid);
      if (depth > 64 || !nodesById.has(oid)) return mat4Identity();
      const n = nodesById.get(oid);
      const piv = n.pivot || [0, 0, 0];
      const trn = sampleVec3(n.trn, tMs, [0, 0, 0], gseqs, s0, s1);
      const rot = sampleQuat(n.rot, tMs, gseqs, s0, s1);
      const scl = sampleVec3(n.scl, tMs, [1, 1, 1], gseqs, s0, s1);
      const local = composePivotMat(new Float32Array(16), piv, trn, rot, scl);
      let mat;
      if (n.parentId >= 0 && n.parentId !== oid && nodesById.has(n.parentId)) {
        const pm = resolve(n.parentId, depth + 1);
        mat = mat4Mul(new Float32Array(16), pm, local);
      } else {
        mat = mat4Mul(new Float32Array(16), this.worldMatrix, local);
      }
      computed.set(oid, mat);
      return mat;
    };

    for (const oid of nodesById.keys()) resolve(oid);
    this.nodeMatrices = computed;
    void tmpLocal;
  }

  _skinGeosets() {
    const eye = mat4Identity();
    for (let gi = 0; gi < this.runtime.geosets.length; gi++) {
      const g = this.runtime.geosets[gi];
      const out = this.skinnedGeosets[gi];
      const vIn = g.verts, nIn = g.norms, vg = g.vgroups;
      const vOut = out.verts, nOut = out.norms;
      const mgs = g.matrixGroups || [];
      const nv = g.vertexCount;

      if (!mgs.length) {
        vOut.set(vIn);
        nOut.set(nIn);
        continue;
      }

      // Build averaged 4x4 matrix per matrix group (War3 equal-weight multi-bone skinning)
      const gMats = new Array(mgs.length);
      for (let i = 0; i < mgs.length; i++) {
        const grp = mgs[i];
        if (!grp.length) {
          gMats[i] = eye;
        } else if (grp.length === 1) {
          gMats[i] = this.nodeMatrices.get(grp[0]) || eye;
        } else {
          const acc = new Float32Array(16);
          for (let k = 0; k < grp.length; k++) {
            const bm = this.nodeMatrices.get(grp[k]) || eye;
            for (let c = 0; c < 16; c++) acc[c] += bm[c];
          }
          const inv = 1.0 / grp.length;
          for (let c = 0; c < 16; c++) acc[c] *= inv;
          gMats[i] = acc;
        }
      }

      for (let vi = 0; vi < nv; vi++) {
        const gIdx = Math.min(mgs.length - 1, vg[vi] || 0);
        const m = gMats[gIdx];
        const i3 = vi * 3;
        const vx = vIn[i3], vy = vIn[i3 + 1], vz = vIn[i3 + 2];
        vOut[i3]     = m[0] * vx + m[4] * vy + m[8]  * vz + m[12];
        vOut[i3 + 1] = m[1] * vx + m[5] * vy + m[9]  * vz + m[13];
        vOut[i3 + 2] = m[2] * vx + m[6] * vy + m[10] * vz + m[14];

        const nx = nIn[i3] || 0, ny = nIn[i3 + 1] || 0, nz = nIn[i3 + 2] || 1;
        let rnx = m[0] * nx + m[4] * ny + m[8]  * nz;
        let rny = m[1] * nx + m[5] * ny + m[9]  * nz;
        let rnz = m[2] * nx + m[6] * ny + m[10] * nz;
        const nl = Math.hypot(rnx, rny, rnz) || 1;
        nOut[i3] = rnx / nl; nOut[i3 + 1] = rny / nl; nOut[i3 + 2] = rnz / nl;
      }
    }
  }

  _updateParticlesAndRibbons(dtSec, s0, s1) {
    const gseqs = this.runtime.data.globalSeqs || [];
    const tMs = this.timeMs;
    const emitters = this.runtime.data.emitters || [];

    for (let ei = 0; ei < emitters.length; ei++) {
      const em = emitters[ei];
      const st = this.emitterStates[ei];
      const m = this.nodeMatrices.get(em.objectId) || this.worldMatrix;
      const piv = em.pivot || [0, 0, 0];
      const ox = m[0] * piv[0] + m[4] * piv[1] + m[8] * piv[2] + m[12];
      const oy = m[1] * piv[0] + m[5] * piv[1] + m[9] * piv[2] + m[13];
      const oz = m[2] * piv[0] + m[6] * piv[1] + m[10] * piv[2] + m[14];

      // Age existing particles
      const grav = em.gravity || 0;
      for (let i = st.particles.length - 1; i >= 0; i--) {
        const p = st.particles[i];
        p.age += dtSec;
        if (p.age >= p.life) {
          st.particles.splice(i, 1);
          continue;
        }
        p.vz -= grav * dtSec;
        p.x += p.vx * dtSec;
        p.y += p.vy * dtSec;
        p.z += p.vz * dtSec;
      }

      if (dtSec <= 0) continue;
      const tracks = em.tracks || {};
      const vis = sampleScalar(tracks.KP2V, tMs, 1.0, gseqs, s0, s1);
      const rate = sampleScalar(tracks.KP2E, tMs, em.emissionRate || 0, gseqs, s0, s1);

      let toSpawn = 0;
      if (em.squirt) {
        // A 1 ms KP2E pulse can fall entirely between two display frames.
        const bursts = tracks.KP2E?.keys || [{t:s0, v:rate}];
        for (const k of bursts) {
          if (k.t < s0 || k.t > tMs || k.t <= st.lastBurst || k.v <= 0) continue;
          st.lastBurst = k.t;
          if (tMs-k.t < (em.lifespan || .5)*1000 &&
              sampleScalar(tracks.KP2V, k.t, 1, gseqs, s0, s1) > .5) {
            toSpawn = Math.min(60, toSpawn + Math.round(k.v));
          }
        }
      } else if (vis > 0.5 && rate > 0.01) {
        st.accum += rate * dtSec;
        toSpawn = Math.min(24, Math.floor(st.accum));
        st.accum -= toSpawn;
      }

      const exl = Math.hypot(m[0], m[1], m[2]) || 1;
      const eyl = Math.hypot(m[4], m[5], m[6]) || 1;
      const ezl = Math.hypot(m[8], m[9], m[10]) || 1;
      const ex = [m[0] / exl, m[1] / exl, m[2] / exl];
      const ey = [m[4] / eyl, m[5] / eyl, m[6] / eyl];
      const ez = [m[8] / ezl, m[9] / ezl, m[10] / ezl];
      const latRad = ((em.latitude || 0) * Math.PI) / 180;
      const life = Math.max(0.04, em.lifespan || 0.5);

      // Independent streams keep paused and scrubbed frames stable.
      const random = () => {
        st.randomState = (Math.imul(st.randomState, 1664525) + 1013904223) >>> 0;
        return st.randomState / 4294967296;
      };
      for (let k = 0; k < toSpawn && st.particles.length < 220; k++) {
        const rx = (random() - 0.5) * (em.width || 0);
        const ry = (random() - 0.5) * (em.length || 0);
        const phi = random() * Math.PI * 2;
        const theta = random() * latRad;
        const sinT = Math.sin(theta), cosT = Math.cos(theta);
        const dx = ex[0] * sinT * Math.cos(phi) + ey[0] * sinT * Math.sin(phi) + ez[0] * cosT;
        const dy = ex[1] * sinT * Math.cos(phi) + ey[1] * sinT * Math.sin(phi) + ez[1] * cosT;
        const dz = ex[2] * sinT * Math.cos(phi) + ey[2] * sinT * Math.sin(phi) + ez[2] * cosT;
        const spd = (em.speed || 0) * (1 + (random() - 0.5) * 2 * (em.variation || 0));
        st.particles.push({
          x: ox + ex[0] * rx + ey[0] * ry,
          y: oy + ex[1] * rx + ey[1] * ry,
          z: oz + ex[2] * rx + ey[2] * ry,
          vx: dx * spd,
          vy: dy * spd,
          vz: dz * spd,
          age: 0,
          life,
          rot: random() * Math.PI * 2,
        });
      }
    }

    // Ribbons
    const ribbons = this.runtime.data.ribbons || [];
    for (let ri = 0; ri < ribbons.length; ri++) {
      const rb = ribbons[ri];
      const st = this.ribbonStates[ri];
      const tracks = rb.tracks || {};
      const life = Math.max(0.05, rb.lifespan || 0.25);
      const grav = rb.gravity || 0;

      for (let i = st.samples.length - 1; i >= 0; i--) {
        const smp = st.samples[i];
        smp.age += dtSec;
        if (smp.age >= life) {
          st.samples.splice(i, 1);
        } else if (grav !== 0) {
          const dz = -0.5 * grav * dtSec * dtSec;
          smp.top[2] += dz;
          smp.bot[2] += dz;
        }
      }

      const vis = sampleScalar(tracks.KRVS, tMs, 1.0, gseqs, s0, s1);
      if (vis > 0.05 && dtSec > 0) {
        const m = this.nodeMatrices.get(rb.objectId) || this.worldMatrix;
        const piv = rb.pivot || [0, 0, 0];
        const cx = m[0] * piv[0] + m[4] * piv[1] + m[8] * piv[2] + m[12];
        const cy = m[1] * piv[0] + m[5] * piv[1] + m[9] * piv[2] + m[13];
        const cz = m[2] * piv[0] + m[6] * piv[1] + m[10] * piv[2] + m[14];
        const uzl = Math.hypot(m[8], m[9], m[10]) || 1;
        const ux = m[8] / uzl, uy = m[9] / uzl, uz = m[10] / uzl;
        const ha = sampleScalar(tracks.KRHA, tMs, rb.heightAbove || 10, gseqs, s0, s1);
        const hb = sampleScalar(tracks.KRHB, tMs, rb.heightBelow || 10, gseqs, s0, s1);
        const col = sampleVec3(tracks.KRCO, tMs, rb.color || [1, 1, 1], gseqs, s0, s1);
        const alp = sampleScalar(tracks.KRAL, tMs, rb.alpha ?? 1.0, gseqs, s0, s1);
        let breakBefore = false;
        if (st.lastCenter) {
          const jumpDist = Math.hypot(cx - st.lastCenter[0], cy - st.lastCenter[1], cz - st.lastCenter[2]);
          if (jumpDist > 120) breakBefore = true;
        }
        st.lastCenter = [cx, cy, cz];
        st.samples.push({
          top: [cx + ux * ha, cy + uy * ha, cz + uz * ha],
          bot: [cx - ux * hb, cy - uy * hb, cz - uz * hb],
          color: col,
          alpha: alp,
          age: 0,
          breakBefore,
        });
        if (st.samples.length > 96) st.samples.shift();
      }
    }
  }
}
