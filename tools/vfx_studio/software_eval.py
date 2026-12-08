"""Shared MDX800 animation, skinning, PRE2 particle, and RIBB trail evaluator for offscreen rendering & tests."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def _quat_to_mat3(q: Tuple[float, float, float, float]) -> np.ndarray:
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-8:
        return np.eye(3, dtype=np.float32)
    x, y, z, w = x / n, y / n, z / n, w / n
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return np.array(
        [
            [1.0 - 2.0 * (yy + zz), 2.0 * (xy - wz), 2.0 * (xz + wy)],
            [2.0 * (xy + wz), 1.0 - 2.0 * (xx + zz), 2.0 * (yz - wx)],
            [2.0 * (xz - wy), 2.0 * (yz + wx), 1.0 - 2.0 * (xx + yy)],
        ],
        dtype=np.float32,
    )


def _quat_slerp(
    q0: Tuple[float, float, float, float],
    q1: Tuple[float, float, float, float],
    t: float,
) -> Tuple[float, float, float, float]:
    x0, y0, z0, w0 = q0
    x1, y1, z1, w1 = q1
    dot = x0 * x1 + y0 * y1 + z0 * z1 + w0 * w1
    if dot < 0.0:
        dot = -dot
        x1, y1, z1, w1 = -x1, -y1, -z1, -w1
    if dot > 0.9995:
        rx = x0 + (x1 - x0) * t
        ry = y0 + (y1 - y0) * t
        rz = z0 + (z1 - z0) * t
        rw = w0 + (w1 - w0) * t
        n = math.sqrt(rx * rx + ry * ry + rz * rz + rw * rw) or 1.0
        return (rx / n, ry / n, rz / n, rw / n)
    theta = math.acos(max(-1.0, min(1.0, dot)))
    sin_t = math.sin(theta) or 1.0
    s0 = math.sin((1.0 - t) * theta) / sin_t
    s1 = math.sin(t * theta) / sin_t
    return (x0 * s0 + x1 * s1, y0 * s0 + y1 * s1, z0 * s0 + z1 * s1, w0 * s0 + w1 * s1)


def _resolve_track_time(track: Dict[str, Any], t_ms: float, global_seqs: List[int]) -> float:
    gsid = int(track.get("globalSeqId", -1))
    if 0 <= gsid < len(global_seqs) and global_seqs[gsid] > 0:
        return t_ms % float(global_seqs[gsid])
    return t_ms


def _find_bracket(keys: List[Dict[str, Any]], t_ms: float) -> Tuple[Dict[str, Any], Dict[str, Any], float]:
    if t_ms <= keys[0]["t"]:
        return keys[0], keys[0], 0.0
    if t_ms >= keys[-1]["t"]:
        return keys[-1], keys[-1], 0.0
    lo, hi = 0, len(keys) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if keys[mid]["t"] <= t_ms:
            lo = mid
        else:
            hi = mid
    k0, k1 = keys[lo], keys[hi]
    span = float(k1["t"] - k0["t"])
    u = 0.0 if span <= 1e-6 else (t_ms - k0["t"]) / span
    return k0, k1, max(0.0, min(1.0, u))


def sample_scalar(
    track: Optional[Dict[str, Any]],
    t_ms: float,
    default: float,
    global_seqs: List[int],
    seq_range: Optional[Tuple[int, int]] = None,
) -> float:
    if not track or not track.get("keys"):
        return default
    keys = track["keys"]
    tt = _resolve_track_time(track, t_ms, global_seqs)
    if seq_range is not None and int(track.get("globalSeqId", -1)) < 0:
        s0, s1 = seq_range
        in_seq = [k for k in keys if s0 <= k["t"] <= s1]
        if in_seq:
            keys = in_seq
    k0, k1, u = _find_bracket(keys, tt)
    if int(track.get("lineType", 1)) == 0 or k0 is k1:
        return float(k0["v"])
    return float(k0["v"]) + (float(k1["v"]) - float(k0["v"])) * u


def sample_vec3(
    track: Optional[Dict[str, Any]],
    t_ms: float,
    default: Tuple[float, float, float],
    global_seqs: List[int],
    seq_range: Optional[Tuple[int, int]] = None,
) -> Tuple[float, float, float]:
    if not track or not track.get("keys"):
        return default
    keys = track["keys"]
    tt = _resolve_track_time(track, t_ms, global_seqs)
    if seq_range is not None and int(track.get("globalSeqId", -1)) < 0:
        s0, s1 = seq_range
        in_seq = [k for k in keys if s0 <= k["t"] <= s1]
        if in_seq:
            keys = in_seq
    k0, k1, u = _find_bracket(keys, tt)
    v0 = k0["v"]
    if int(track.get("lineType", 1)) == 0 or k0 is k1:
        return (float(v0[0]), float(v0[1]), float(v0[2]))
    v1 = k1["v"]
    return (
        float(v0[0]) + (float(v1[0]) - float(v0[0])) * u,
        float(v0[1]) + (float(v1[1]) - float(v0[1])) * u,
        float(v0[2]) + (float(v1[2]) - float(v0[2])) * u,
    )


def sample_quat(
    track: Optional[Dict[str, Any]],
    t_ms: float,
    global_seqs: List[int],
    seq_range: Optional[Tuple[int, int]] = None,
) -> Tuple[float, float, float, float]:
    if not track or not track.get("keys"):
        return (0.0, 0.0, 0.0, 1.0)
    keys = track["keys"]
    tt = _resolve_track_time(track, t_ms, global_seqs)
    if seq_range is not None and int(track.get("globalSeqId", -1)) < 0:
        s0, s1 = seq_range
        in_seq = [k for k in keys if s0 <= k["t"] <= s1]
        if in_seq:
            keys = in_seq
    k0, k1, u = _find_bracket(keys, tt)
    v0 = k0["v"]
    q0 = (float(v0[0]), float(v0[1]), float(v0[2]), float(v0[3]))
    if int(track.get("lineType", 1)) == 0 or k0 is k1:
        return q0
    v1 = k1["v"]
    q1 = (float(v1[0]), float(v1[1]), float(v1[2]), float(v1[3]))
    return _quat_slerp(q0, q1, u)


def eval_node_matrices(
    parsed: Dict[str, Any],
    t_ms: float,
    seq_range: Optional[Tuple[int, int]] = None,
) -> Dict[int, np.ndarray]:
    """Compute 4x4 world transform matrices for every node objectId at timestamp t_ms."""
    nodes_by_id: Dict[int, Dict[str, Any]] = parsed["nodesById"]
    global_seqs: List[int] = parsed.get("globalSeqs", [])
    cache: Dict[int, np.ndarray] = {}

    def get_mat(oid: int, depth: int = 0) -> np.ndarray:
        if oid in cache:
            return cache[oid]
        if depth > 64 or oid not in nodes_by_id:
            return np.eye(4, dtype=np.float32)
        node = nodes_by_id[oid]
        px, py, pz = node.get("pivot", [0.0, 0.0, 0.0])
        tx, ty, tz = sample_vec3(node.get("trn"), t_ms, (0.0, 0.0, 0.0), global_seqs, seq_range)
        rot_q = sample_quat(node.get("rot"), t_ms, global_seqs, seq_range)
        sx, sy, sz = sample_vec3(node.get("scl"), t_ms, (1.0, 1.0, 1.0), global_seqs, seq_range)

        r3 = _quat_to_mat3(rot_q)
        rs = r3 * np.array([sx, sy, sz], dtype=np.float32)[None, :]
        local = np.eye(4, dtype=np.float32)
        local[:3, :3] = rs
        # T(pivot + trn) * R * S * T(-pivot)
        piv_v = np.array([px, py, pz], dtype=np.float32)
        local[:3, 3] = piv_v + np.array([tx, ty, tz], dtype=np.float32) - (rs @ piv_v)

        pid = int(node.get("parentId", -1))
        if pid >= 0 and pid != oid and pid in nodes_by_id:
            world = get_mat(pid, depth + 1) @ local
        else:
            world = local
        cache[oid] = world
        return world

    for oid in nodes_by_id:
        get_mat(oid)
    return cache


def skin_geoset(
    gs: Dict[str, Any],
    node_mats: Dict[int, np.ndarray],
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute world-space skinned vertex positions (N,3) and normals (N,3) using War3 equal-weight matrix groups."""
    nv = int(gs["vertexCount"])
    if nv == 0:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.float32)

    verts = np.frombuffer(gs["_vertsBytes"], dtype="<f4").reshape(nv, 3).copy()
    if len(gs["_normsBytes"]) == nv * 12:
        norms = np.frombuffer(gs["_normsBytes"], dtype="<f4").reshape(nv, 3).copy()
    else:
        norms = np.tile(np.array([[0.0, 0.0, 1.0]], dtype=np.float32), (nv, 1))

    mgroups = gs.get("matrixGroups", [])
    vgroups = np.frombuffer(gs["_vgroupsBytes"], dtype=np.uint8) if gs["_vgroupsBytes"] else np.zeros(nv, dtype=np.uint8)
    if not mgroups:
        return verts, norms

    # Precompute averaged 4x4 matrix per matrix group
    eye4 = np.eye(4, dtype=np.float32)
    grp_mats = np.empty((len(mgroups), 4, 4), dtype=np.float32)
    for gi, grp in enumerate(mgroups):
        if not grp:
            grp_mats[gi] = eye4
        elif len(grp) == 1:
            grp_mats[gi] = node_mats.get(grp[0], eye4)
        else:
            acc = np.zeros((4, 4), dtype=np.float32)
            for bid in grp:
                acc += node_mats.get(bid, eye4)
            grp_mats[gi] = acc / float(len(grp))

    clamped_vg = np.clip(vgroups.astype(np.int32), 0, len(mgroups) - 1)
    m_per_v = grp_mats[clamped_vg]  # (N, 4, 4)
    pos_out = np.einsum("nij,nj->ni", m_per_v[:, :3, :3], verts) + m_per_v[:, :3, 3]
    nrm_out = np.einsum("nij,nj->ni", m_per_v[:, :3, :3], norms)
    nlen = np.linalg.norm(nrm_out, axis=1, keepdims=True)
    nrm_out = np.where(nlen > 1e-6, nrm_out / np.maximum(nlen, 1e-6), np.array([0.0, 0.0, 1.0], dtype=np.float32))
    return pos_out, nrm_out


def _det_hash(seed: int) -> float:
    x = ((seed * 1103515245 + 12345) ^ (seed >> 7)) & 0x7FFFFFFF
    x = ((x * 2654435761) ^ (x >> 13)) & 0x7FFFFFFF
    return (x % 100000) / 100000.0


def eval_particles_pre2(
    parsed: Dict[str, Any],
    t_ms: float,
    seq_range: Tuple[int, int],
    cam_right: np.ndarray,
    cam_up: np.ndarray,
) -> List[Dict[str, Any]]:
    """Deterministically generate world-space quads for all PRE2 particle emitters at timestamp t_ms."""
    emitters = parsed.get("emitters", [])
    if not emitters:
        return []
    global_seqs = parsed.get("globalSeqs", [])
    s0, s1 = seq_range
    out_quads: List[Dict[str, Any]] = []

    for eidx, em in enumerate(emitters):
        life_sec = max(0.02, float(em.get("lifespan", 0.5)))
        life_ms = life_sec * 1000.0
        tracks = em.get("tracks", {})
        vis_tr = tracks.get("KP2V")
        rate_tr = tracks.get("KP2E")

        # Determine emission window [win_start, t_ms]
        win_start = max(float(s0), t_ms - life_ms)
        if t_ms < s0:
            continue

        rows = max(1, int(em.get("rows", 1)))
        cols = max(1, int(em.get("cols", 1)))
        speed = float(em.get("speed", 0.0))
        variation = float(em.get("variation", 0.0))
        lat_rad = math.radians(float(em.get("latitude", 0.0)))
        grav = float(em.get("gravity", 0.0))
        width = float(em.get("width", 0.0))
        length = float(em.get("length", 0.0))
        xy_quad = bool(em.get("xyQuad", False))
        head_or_tail = int(em.get("headOrTail", 0))
        tail_len = float(em.get("tailLength", 1.0))
        time_mid = max(0.01, min(0.99, float(em.get("time", 0.5))))
        c1, c2, c3 = em["segmentColors"]
        a1, a2, a3 = [v / 255.0 for v in em["segmentAlphas"]]
        sc1, sc2, sc3 = em["segmentScaling"]
        h_uv = em.get("headUv", [0, 0, 1])
        hd_uv = em.get("headDecayUv", [0, 0, 1])
        tex_id = int(em.get("textureId", 0))
        fmode = int(em.get("filterMode", 1))
        squirt = bool(em.get("squirt", False))

        # Sample spawn timestamps
        spawn_times: List[float] = []
        if squirt:
            # Burst at start of active rate key or seq start
            burst_t = float(s0)
            burst_n = int(round(float(em.get("emissionRate", 0.0))))
            if rate_tr and rate_tr.get("keys"):
                for k in rate_tr["keys"]:
                    if s0 <= k["t"] <= t_ms and float(k["v"]) > 0:
                        burst_t = float(k["t"])
                        burst_n = int(round(float(k["v"])))
                        break
            if burst_t <= t_ms <= burst_t + life_ms:
                spawn_times = [burst_t] * min(48, max(0, burst_n))
        else:
            step_ms = 28.0
            cur = win_start
            acc = 0.0
            while cur <= t_ms + 1e-3 and len(spawn_times) < 72:
                vis = sample_scalar(vis_tr, cur, 1.0, global_seqs, seq_range)
                rate = sample_scalar(rate_tr, cur, float(em.get("emissionRate", 0.0)), global_seqs, seq_range)
                if vis > 0.5 and rate > 0.1:
                    acc += rate * (step_ms / 1000.0)
                    while acc >= 1.0 and len(spawn_times) < 72:
                        spawn_times.append(cur)
                        acc -= 1.0
                cur += step_ms

        if not spawn_times:
            continue

        # Cache emitter world matrix at a few representative timestamps for speed
        mat_now = eval_node_matrices(parsed, t_ms, seq_range).get(em["objectId"], np.eye(4, dtype=np.float32))
        piv = np.array(em.get("pivot", [0.0, 0.0, 0.0]), dtype=np.float32)

        for si, st_ms in enumerate(spawn_times):
            age_s = max(0.0, (t_ms - st_ms) / 1000.0)
            u_life = age_s / life_sec
            if u_life < 0.0 or u_life > 1.0:
                continue

            h_base = (eidx + 1) * 7919 + si * 313 + int(st_ms * 0.5)
            r1 = _det_hash(h_base + 1)
            r2 = _det_hash(h_base + 2)
            r3 = _det_hash(h_base + 3)
            r4 = _det_hash(h_base + 4)
            r5 = _det_hash(h_base + 5)

            # Emitter origin & axes in world space
            origin = (mat_now[:3, :3] @ piv) + mat_now[:3, 3]
            ex = mat_now[:3, 0]
            ey = mat_now[:3, 1]
            ez = mat_now[:3, 2]
            ex_n = ex / (np.linalg.norm(ex) or 1.0)
            ey_n = ey / (np.linalg.norm(ey) or 1.0)
            ez_n = ez / (np.linalg.norm(ez) or 1.0)

            ox = (r1 - 0.5) * width
            oy = (r2 - 0.5) * length
            pos0 = origin + ex_n * ox + ey_n * oy

            # Emission direction within latitude cone around local +Z
            phi = r3 * 2.0 * math.pi
            theta = r4 * lat_rad
            st, ct = math.sin(theta), math.cos(theta)
            dir_v = (
                ex_n * (st * math.cos(phi))
                + ey_n * (st * math.sin(phi))
                + ez_n * ct
            )
            spd = speed * (1.0 + (r5 - 0.5) * 2.0 * variation)
            vel = dir_v * spd
            pos = pos0 + vel * age_s + np.array([0.0, 0.0, -0.5 * grav * age_s * age_s], dtype=np.float32)
            cur_vel = vel + np.array([0.0, 0.0, -grav * age_s], dtype=np.float32)

            if u_life <= time_mid:
                f = u_life / time_mid
                rgb = [c1[k] + (c2[k] - c1[k]) * f for k in range(3)]
                alp = a1 + (a2 - a1) * f
                scl = sc1 + (sc2 - sc1) * f
                cell_start, cell_end = int(h_uv[0]), int(h_uv[1])
                cell_idx = int(round(cell_start + (cell_end - cell_start) * f))
            else:
                f = (u_life - time_mid) / max(1e-4, 1.0 - time_mid)
                rgb = [c2[k] + (c3[k] - c2[k]) * f for k in range(3)]
                alp = a2 + (a3 - a2) * f
                scl = sc2 + (sc3 - sc2) * f
                cell_start, cell_end = int(hd_uv[0]), int(hd_uv[1])
                cell_idx = int(round(cell_start + (cell_end - cell_start) * f))

            if alp <= 0.01 or scl <= 0.1:
                continue

            total_cells = rows * cols
            cell_idx = max(0, min(total_cells - 1, cell_idx))
            c_col = cell_idx % cols
            c_row = cell_idx // cols
            u0, u1 = c_col / float(cols), (c_col + 1) / float(cols)
            v0, v1 = c_row / float(rows), (c_row + 1) / float(rows)

            half = scl * 0.5
            if xy_quad:
                ang = r3 * 2.0 * math.pi
                rx = np.array([math.cos(ang), math.sin(ang), 0.0], dtype=np.float32) * half
                ry = np.array([-math.sin(ang), math.cos(ang), 0.0], dtype=np.float32) * half
                verts = np.array([pos - rx - ry, pos + rx - ry, pos + rx + ry, pos - rx + ry], dtype=np.float32)
            elif head_or_tail == 1:
                # Tail streak stretched along velocity
                vlen = float(np.linalg.norm(cur_vel))
                if vlen > 1.0:
                    vdir = cur_vel / vlen
                else:
                    vdir = ez_n
                tail_d = max(half * 2.2, min(260.0, vlen * 0.08 * max(0.3, tail_len)))
                side = np.cross(vdir, cam_right)
                if np.linalg.norm(side) < 1e-4:
                    side = np.cross(vdir, cam_up)
                side = (side / (np.linalg.norm(side) or 1.0)) * (half * 0.65)
                head_p = pos
                tail_p = pos - vdir * tail_d
                verts = np.array([tail_p - side, tail_p + side, head_p + side, head_p - side], dtype=np.float32)
            else:
                rx = cam_right * half
                ry = cam_up * half
                verts = np.array([pos - rx - ry, pos + rx - ry, pos + rx + ry, pos - rx + ry], dtype=np.float32)

            uvs = np.array([[u0, v1], [u1, v1], [u1, v0], [u0, v0]], dtype=np.float32)
            out_quads.append(
                {
                    "verts": verts,
                    "uvs": uvs,
                    "textureId": tex_id,
                    "pre2FilterMode": fmode,
                    "color": rgb,
                    "alpha": float(alp),
                }
            )
    return out_quads


def eval_ribbons(
    parsed: Dict[str, Any],
    t_ms: float,
    seq_range: Tuple[int, int],
) -> List[Dict[str, Any]]:
    """Generate world-space quad strips for all RIBB ribbon emitters by sampling parent bone history."""
    ribbons = parsed.get("ribbons", [])
    if not ribbons:
        return []
    global_seqs = parsed.get("globalSeqs", [])
    s0, _s1 = seq_range
    out_strips: List[Dict[str, Any]] = []

    for rb in ribbons:
        life_ms = max(40.0, float(rb.get("lifespan", 0.25)) * 1000.0)
        tracks = rb.get("tracks", {})
        vis_now = sample_scalar(tracks.get("KRVS"), t_ms, 1.0, global_seqs, seq_range)
        if vis_now <= 0.05:
            continue
        alpha = sample_scalar(tracks.get("KRAL"), t_ms, float(rb.get("alpha", 1.0)), global_seqs, seq_range)
        if alpha <= 0.01:
            continue
        ha = sample_scalar(tracks.get("KRHA"), t_ms, float(rb.get("heightAbove", 10.0)), global_seqs, seq_range)
        hb = sample_scalar(tracks.get("KRHB"), t_ms, float(rb.get("heightBelow", 10.0)), global_seqs, seq_range)
        col_def = tuple(float(c) for c in rb.get("color", [1.0, 1.0, 1.0]))
        color = sample_vec3(tracks.get("KRCO"), t_ms, col_def, global_seqs, seq_range)
        grav = float(rb.get("gravity", 0.0))

        steps = 12
        t_start = max(float(s0), t_ms - life_ms)
        if t_ms - t_start < 5.0:
            continue
        piv = np.array(rb.get("pivot", [0.0, 0.0, 0.0]), dtype=np.float32)
        oid = rb["objectId"]

        pts_top: List[np.ndarray] = []
        pts_bot: List[np.ndarray] = []
        us: List[float] = []
        for i in range(steps + 1):
            frac = i / float(steps)
            ts = t_start + (t_ms - t_start) * frac
            age_s = max(0.0, (t_ms - ts) / 1000.0)
            mats = eval_node_matrices(parsed, ts, seq_range)
            m = mats.get(oid, np.eye(4, dtype=np.float32))
            center = (m[:3, :3] @ piv) + m[:3, 3]
            up_v = m[:3, 2]
            un = float(np.linalg.norm(up_v))
            up_v = (up_v / un) if un > 1e-5 else np.array([0.0, 0.0, 1.0], dtype=np.float32)
            drop = np.array([0.0, 0.0, -0.5 * grav * age_s * age_s], dtype=np.float32)
            pts_top.append(center + up_v * ha + drop)
            pts_bot.append(center - up_v * hb + drop)
            us.append(1.0 - frac)

        # Build triangle list for strip
        verts_list: List[np.ndarray] = []
        uvs_list: List[List[float]] = []
        idx_list: List[int] = []
        for i in range(len(pts_top)):
            verts_list.append(pts_top[i])
            verts_list.append(pts_bot[i])
            uvs_list.append([us[i], 0.0])
            uvs_list.append([us[i], 1.0])
        for i in range(len(pts_top) - 1):
            b0 = i * 2
            idx_list.extend([b0, b0 + 1, b0 + 2, b0 + 2, b0 + 1, b0 + 3])

        out_strips.append(
            {
                "verts": np.array(verts_list, dtype=np.float32),
                "uvs": np.array(uvs_list, dtype=np.float32),
                "indices": np.array(idx_list, dtype=np.int32),
                "materialId": int(rb.get("materialId", 0)),
                "color": list(color),
                "alpha": float(alpha),
            }
        )
    return out_strips
