#!/usr/bin/env python3
"""Blender 3.4.1 headless sculptor for H010 《深海蓝鲸 · 大肥鱼》 (DeepSeek Whale Maid).

Builds directly in War3 1.27a coordinate space:
  +X = Front, +Y = Character Left (Screen Right in Front view), +Z = Up
  Height: 0 (shoe sole) .. 100 (headdress crest), ahoge tip ~113.

V5+ Production Polish:
  - True 2.0-head-tall Nendoroid Q-Chibi proportions with sculpted squishy mochi face (Front + Side C-cheek).
  - Seamless temple coverage in Side view (zero skin peek behind headband) + silky continuous back hair crown.
  - 11 seamlessly overlapping sculpted white lace petals forming the ruffled maid headdress.
  - Broad iconic whale-fin ears with 3-lobe pale scalloped underside + turquoise gem clips.
  - Compact adorable navy maid dress, puffy bow + cyan diamond gem, crisp DeepSeek spouting whale apron,
    gold wave embroidery + twin hem bows, fluffy white petticoat, Mary Jane shoes, and sweeping iridescent
    scaled whale tail + broad twin-lobed fluke.
  - Clean War3 1.27a budget (~7,900 tris / ~215 KB, 21 bones, 9 animations).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from typing import Callable, Dict, List, Sequence, Tuple

import bpy
import bmesh
from mathutils import Vector

argv = sys.argv
user_args = argv[argv.index("--") + 1 :] if "--" in argv else []
OUT_JSON = Path(user_args[0]).resolve() if user_args else Path("dafeiyu_mesh.json").resolve()
GAME_MESH = "--game-mesh" in user_args
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

BONE_NAMES = [
    "Root",        # 0
    "Hips",        # 1
    "Spine",       # 2
    "Chest",       # 3
    "Head",        # 4
    "HairBackL",   # 5
    "HairBackC",   # 6
    "HairBackR",   # 7
    "FinEarL",     # 8
    "FinEarR",     # 9
    "Ahoge",       # 10
    "UpperArmL",   # 11
    "LowerArmL",   # 12
    "UpperArmR",   # 13
    "LowerArmR",   # 14
    "LegL",        # 15
    "LegR",        # 16
    "TailBase",    # 17
    "TailMid",     # 18
    "TailTip",     # 19
    "SpellAura",   # 20
]
BONE_ID = {n: i for i, n in enumerate(BONE_NAMES)}

PIVOTS: Dict[str, List[float]] = {
    "Root":      [0.0,   0.0,  0.0],
    "Hips":      [0.0,   0.0, 31.0],
    "Spine":     [0.0,   0.0, 38.0],
    "Chest":     [0.0,   0.0, 44.5],
    "Head":      [0.0,   0.0, 50.5],
    "HairBackL": [-5.0, 22.0, 71.0],
    "HairBackC": [-18.0, 0.0, 71.0],
    "HairBackR": [-5.0,-22.0, 71.0],
    "FinEarL":   [-1.5, 24.5, 69.5],
    "FinEarR":   [-1.5,-24.5, 69.5],
    "Ahoge":     [1.0,   1.5, 98.5],
    "UpperArmL": [1.0,  10.8, 44.8],
    "LowerArmL": [2.8,  16.2, 36.8],
    "UpperArmR": [1.0, -10.8, 44.8],
    "LowerArmR": [2.8, -16.2, 36.8],
    "LegL":      [0.8,   7.0, 14.5],
    "LegR":      [0.8,  -7.0, 14.5],
    "TailBase":  [-8.0,  0.0, 25.0],
    "TailMid":   [-21.0, -7.5, 12.5],
    "TailTip":   [-28.0,-26.5,  5.8],
    "SpellAura": [-18.0, 0.0, 54.0],
}

MATRIX_GROUPS: List[List[int]] = [[i] for i in range(len(BONE_NAMES))]
MGRP_CACHE: Dict[Tuple[int, ...], int] = {(i,): i for i in range(len(BONE_NAMES))}


def mgrp(*names: str) -> int:
    key = tuple(BONE_ID[n] for n in names)
    if key not in MGRP_CACHE:
        MGRP_CACHE[key] = len(MATRIX_GROUPS)
        MATRIX_GROUPS.append(list(key))
    return MGRP_CACHE[key]


PARTS: List[dict] = []


def add_bmesh_part(
    name: str,
    material: str,
    bm: bmesh.types.BMesh,
    uv_fn: Callable[[Vector, Vector, int, int], Tuple[float, float]] | None,
    mgrp_fn: Callable[[Vector], int],
    *,
    recalc_normals: bool = True,
    existing_uv_layer: str | None = None,
) -> None:
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    me = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True

    tri = obj.modifiers.new("Triangulate", "TRIANGULATE")
    tri.quad_method = "BEAUTY"

    dg = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(dg)
    me_f = eval_obj.to_mesh()
    me_f.calc_loop_triangles()

    uv_layer = me_f.uv_layers.get(existing_uv_layer) if existing_uv_layer else me_f.uv_layers.active
    uv_data = uv_layer.data if uv_layer else None

    verts = []
    vgroups = []
    for v in me_f.vertices:
        co = eval_obj.matrix_world @ v.co
        verts.append([round(co.x, 4), round(co.y, 4), round(co.z, 4)])
        vgroups.append(int(mgrp_fn(co)))

    faces = []
    fuvs = []
    for lt in me_f.loop_triangles:
        f_idx = []
        f_uv = []
        for li in lt.loops:
            vi = me_f.loops[li].vertex_index
            f_idx.append(vi)
            if uv_fn is not None:
                co = eval_obj.matrix_world @ me_f.vertices[vi].co
                no = me_f.vertices[vi].normal
                u, v_coord = uv_fn(co, no, vi, li)
            elif uv_data is not None:
                uv = uv_data[li].uv
                u, v_coord = float(uv.x), 1.0 - float(uv.y)
            else:
                u, v_coord = 0.5, 0.5
            f_uv.append([round(max(0.001, min(0.999, u)), 5), round(max(0.001, min(0.999, v_coord)), 5)])
        faces.append(f_idx)
        fuvs.append(f_uv)

    PARTS.append({
        "name": name,
        "material": material,
        "verts": verts,
        "vgroups": vgroups,
        "faces": faces,
        "fuvs": fuvs,
    })

    eval_obj.to_mesh_clear()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me, do_unlink=True)


def eval_catmull_rom(pts: Sequence[Vector], t: float) -> Vector:
    n = len(pts)
    if n == 1:
        return pts[0].copy()
    if n == 2:
        return pts[0].lerp(pts[1], t)
    s = max(0.0, min(1.0, t)) * (n - 1)
    i = min(n - 2, int(s))
    u = s - i
    p0 = pts[max(0, i - 1)]
    p1 = pts[i]
    p2 = pts[i + 1]
    p3 = pts[min(n - 1, i + 2)]
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )


def make_swept_strand_bmesh(
    ctrl_pts: Sequence[Tuple[float, float, float]],
    rx_fn: Callable[[float], float],
    ry_fn: Callable[[float], float],
    *,
    n_len: int = 10,
    n_rad: int = 6,
    up_hint: Tuple[float, float, float] = (1.0, 0.0, 0.0),
    u_range: Tuple[float, float] = (0.04, 0.52),
    v_range: Tuple[float, float] = (0.04, 0.96),
    cap_start: bool = True,
    cap_end: bool = True,
    flatness: float = 0.0,
) -> bmesh.types.BMesh:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    pts = [Vector(p) for p in ctrl_pts]
    hint = Vector(up_hint).normalized()

    if GAME_MESH and n_rad <= 8:
        n_rad = max(4, n_rad - 1)
        n_len = max(2, n_len - 1)
    ts = [i / float(n_len) for i in range(n_len + 1)]
    centers = [eval_catmull_rom(pts, t) for t in ts]
    tangents: List[Vector] = []
    for i in range(len(centers)):
        if i == 0:
            tg = centers[1] - centers[0]
        elif i == len(centers) - 1:
            tg = centers[-1] - centers[-2]
        else:
            tg = centers[i + 1] - centers[i - 1]
        if tg.length < 1e-6:
            tg = Vector((0, 0, -1))
        tangents.append(tg.normalized())

    n0 = hint - tangents[0] * hint.dot(tangents[0])
    if n0.length < 1e-4:
        alt = Vector((0, 1, 0))
        n0 = alt - tangents[0] * alt.dot(tangents[0])
    n_vec = n0.normalized()

    rings: List[List[bmesh.types.BMVert]] = []
    for i, (c, tg, t) in enumerate(zip(centers, tangents, ts)):
        if i > 0:
            n_vec = n_vec - tg * n_vec.dot(tg)
            if n_vec.length < 1e-4:
                n_vec = Vector((1, 0, 0)) - tg * tg.x
            n_vec.normalize()
        b_vec = tg.cross(n_vec).normalized()
        rx = max(0.18, rx_fn(t))
        ry = max(0.18, ry_fn(t))
        ring = []
        for j in range(n_rad):
            ang = 2.0 * math.pi * j / n_rad
            ca, sa = math.cos(ang), math.sin(ang)
            if flatness > 0.0 and ca < 0.0:
                ca *= (1.0 - flatness)
            ring.append(bm.verts.new(c + n_vec * (ca * rx) + b_vec * (sa * ry)))
        rings.append(ring)

    u0, u1 = u_range
    v0, v1 = v_range
    for i in range(n_len):
        va = 1.0 - (v0 + (v1 - v0) * ts[i])
        vb = 1.0 - (v0 + (v1 - v0) * ts[i + 1])
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            ua = u0 + (u1 - u0) * (j / float(n_rad))
            ub = u0 + (u1 - u0) * ((j + 1) / float(n_rad))
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            for lp, (uu, vv) in zip(f.loops, [(ua, va), (ub, va), (ub, vb), (ua, vb)]):
                lp[uv_layer].uv = (uu, vv)

    if cap_start:
        c0 = bm.verts.new(centers[0] - tangents[0] * 0.35)
        va = 1.0 - v0
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            f = bm.faces.new((c0, rings[0][jn], rings[0][j]))
            for lp in f.loops:
                lp[uv_layer].uv = ((u0 + u1) * 0.5, va)
    if cap_end:
        c1 = bm.verts.new(centers[-1] + tangents[-1] * 0.55)
        vb = 1.0 - v1
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            f = bm.faces.new((c1, rings[-1][j], rings[-1][jn]))
            for lp in f.loops:
                lp[uv_layer].uv = ((u0 + u1) * 0.5, vb)
    return bm


def make_lathe_bmesh(
    profile: Sequence[Tuple[float, float, float]],
    n_seg: int = 22,
    *,
    wave_amp_fn: Callable[[float, float], float] | None = None,
    x_offset_fn: Callable[[float], float] | None = None,
    theta_min: float = -math.pi,
    theta_max: float = math.pi,
    closed_theta: bool = True,
    u_box: Tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
    cap_top: bool = False,
    cap_bot: bool = False,
) -> bmesh.types.BMesh:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    u0, v0, u1, v1 = u_box
    n_rings = len(profile)
    cols = n_seg if closed_theta else (n_seg + 1)

    rings: List[List[bmesh.types.BMVert]] = []
    for i, (z, rx, ry) in enumerate(profile):
        t = i / float(max(1, n_rings - 1))
        xoff = x_offset_fn(t) if x_offset_fn else 0.0
        ring = []
        for j in range(cols):
            s = j / float(n_seg)
            th = theta_min + (theta_max - theta_min) * s
            w = wave_amp_fn(t, th) if wave_amp_fn else 0.0
            x = xoff + math.cos(th) * (rx + w)
            y = math.sin(th) * (ry + w)
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)

    for i in range(n_rings - 1):
        t0 = i / float(max(1, n_rings - 1))
        t1 = (i + 1) / float(max(1, n_rings - 1))
        va = 1.0 - (v0 + (v1 - v0) * t0)
        vb = 1.0 - (v0 + (v1 - v0) * t1)
        for j in range(n_seg):
            jn = (j + 1) % n_seg if closed_theta else (j + 1)
            ua = u0 + (u1 - u0) * (j / float(n_seg))
            ub = u0 + (u1 - u0) * ((j + 1) / float(n_seg))
            f = bm.faces.new((rings[i][j], rings[i + 1][j], rings[i + 1][jn], rings[i][jn]))
            for lp, (uu, vv) in zip(f.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                lp[uv_layer].uv = (uu, vv)

    if cap_top and closed_theta:
        ct = bm.verts.new(Vector((x_offset_fn(0.0) if x_offset_fn else 0.0, 0.0, profile[0][0])))
        va = 1.0 - v0
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((ct, rings[0][j], rings[0][jn]))
            for lp in f.loops:
                lp[uv_layer].uv = ((u0 + u1) * 0.5, va)
    if cap_bot and closed_theta:
        cb = bm.verts.new(Vector((x_offset_fn(1.0) if x_offset_fn else 0.0, 0.0, profile[-1][0])))
        vb = 1.0 - v1
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((cb, rings[-1][jn], rings[-1][j]))
            for lp in f.loops:
                lp[uv_layer].uv = ((u0 + u1) * 0.5, vb)
    return bm


def build_head() -> None:
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=18, radius=1.0)
    cx, cy, cz = 1.4, 0.0, 71.5
    rx, ry, rz = 20.8, 24.4, 21.8

    for v in bm.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        front_w = max(0.0, nx)
        cheek_band = math.exp(-((nz + 0.36) / 0.33) ** 2)
        eye_dip = math.exp(-((nz + 0.02) / 0.16) ** 2) * (front_w ** 1.6)
        crown_taper = max(0.0, nz - 0.18)

        x = nx * rx + front_w * cheek_band * 3.4 - eye_dip * 0.95
        y = ny * ry * (1.0 + 0.135 * cheek_band - 0.11 * crown_taper)
        z = nz * rz
        if nz < -0.66:
            z = (-0.66 + (nz + 0.66) * 0.62) * rz
        v.co = Vector((cx + x, cy + y, cz + z))

    def head_uv(co: Vector, _no: Vector, _vi: int, _li: int) -> Tuple[float, float]:
        dx, dy, dz = co.x - cx, co.y - cy, co.z - cz
        if dx < -3.5:
            return (0.04, 0.04)
        ang_y = math.atan2(dy, max(3.5, dx + 5.5))
        u = 0.50 + (ang_y / 0.96) * 0.45
        v_c = 0.50 - (dz / 22.2) * 0.46
        return (max(0.02, min(0.98, u)), max(0.02, min(0.98, v_c)))

    add_bmesh_part("HeadFace", "face", bm, head_uv, lambda _p: mgrp("Head"))


def build_hair() -> None:
    bm_cap = bmesh.new()
    bmesh.ops.create_uvsphere(bm_cap, u_segments=20 if GAME_MESH else 24, v_segments=14 if GAME_MESH else 16, radius=1.0)
    cx, cy, cz = -0.8, 0.0, 73.2
    to_del = []
    for v in bm_cap.verts:
        nx, ny, nz = v.co.x, v.co.y, v.co.z
        # Cleanly open front face & baby-cheek window while sealing temple behind ear gem!
        if nx > 0.34 and nz < 0.16:
            to_del.append(v)
            continue
        back_w = max(0.0, -nx)
        x = nx * (23.0 + back_w * 4.6)
        y = ny * (27.2 + (1.0 - abs(nz)) * 1.8)
        z = nz * 23.8
        if nz < -0.10 and nx < 0.16:
            z -= (-0.10 - nz) * 16.5 * (0.4 + 0.6 * back_w)
            y *= 1.0 + (-0.10 - nz) * 0.12
        v.co = Vector((cx + x, cy + y, cz + z))
    if to_del:
        bmesh.ops.delete(bm_cap, geom=to_del, context="VERTS")

    def cap_uv(co: Vector, _no: Vector, _vi: int, _li: int) -> Tuple[float, float]:
        th = math.atan2(co.y, -co.x)
        u = 0.29 + (th / math.pi) * 0.21
        v_c = 0.04 + (97.5 - co.z) / 82.0 * 0.62
        return (max(0.04, min(0.54, u)), max(0.03, min(0.72, v_c)))

    add_bmesh_part("HairCap", "hair", bm_cap, cap_uv, lambda p: mgrp("Head") if p.z > 60.0 else mgrp("Head", "HairBackC"))

    bm_bc = make_swept_strand_bmesh(
        [
            ( 6.5,  0.4, 95.8),
            (18.5,  0.5, 89.8),
            (23.6,  0.2, 82.2),
            (23.8, -0.4, 76.2),
            (23.0, -1.2, 72.8),
        ],
        rx_fn=lambda t: 3.3 * (0.62 + 0.52 * math.sin(t * math.pi)) * (1.0 - 0.52 * (t ** 2.3)),
        ry_fn=lambda t: 8.6 * (0.68 + 0.42 * math.sin(t * math.pi)) * (1.0 - 0.60 * (t ** 2.2)),
        n_len=8, n_rad=6, up_hint=(1.0, 0.0, 0.15),
        u_range=(0.06, 0.50), v_range=(0.04, 0.42), flatness=0.48,
    )
    add_bmesh_part("HairBang_Center", "hair", bm_bc, None, lambda _p: mgrp("Head"), existing_uv_layer="UVMap")

    for side, sname in [(1.0, "L"), (-1.0, "R")]:
        bm_bw = make_swept_strand_bmesh(
            [
                ( 6.0, side * 5.2, 95.2),
                (17.2, side * 8.0, 89.0),
                (21.8, side * 11.4, 81.5),
                (20.6, side * 14.5, 74.8),
            ],
            rx_fn=lambda t: 2.8 * (0.60 + 0.50 * math.sin(t * math.pi)) * (1.0 - 0.65 * (t ** 2.0)),
            ry_fn=lambda t: 5.4 * (0.72 + 0.35 * math.sin(t * math.pi)) * (1.0 - 0.76 * (t ** 1.9)),
            n_len=7, n_rad=6, up_hint=(1.0, side * 0.35, 0.15),
            u_range=(0.06, 0.50), v_range=(0.05, 0.40), flatness=0.45,
        )
        add_bmesh_part(f"HairBang_Arch_{sname}", "hair", bm_bw, None, lambda _p: mgrp("Head"), existing_uv_layer="UVMap")

        bm_tp = make_swept_strand_bmesh(
            [
                ( 2.8, side * 8.5, 94.6),
                (10.8, side * 17.0, 87.6),
                (13.2, side * 23.6, 79.0),
                (11.4, side * 26.8, 70.2),
                ( 9.2, side * 28.0, 64.2),
            ],
            rx_fn=lambda t: 4.5 * (0.68 + 0.45 * math.sin(t * math.pi)) * (1.0 - 0.62 * (t ** 2.2)),
            ry_fn=lambda t: 7.8 * (0.72 + 0.38 * math.sin(t * math.pi)) * (1.0 - 0.70 * (t ** 2.0)),
            n_len=8, n_rad=6, up_hint=(0.65, side * 0.75, 0.1),
            u_range=(0.06, 0.50), v_range=(0.06, 0.46), flatness=0.35,
        )
        add_bmesh_part(f"HairCanopy_{sname}", "hair", bm_tp, None, lambda _p: mgrp("Head"), existing_uv_layer="UVMap")

        bm_ck = make_swept_strand_bmesh(
            [
                ( 4.8, side * 23.2, 77.2),
                ( 7.8, side * 27.0, 67.8),
                ( 9.6, side * 27.6, 59.0),
                (10.8, side * 23.8, 52.8),
                (10.5, side * 19.8, 49.5),
            ],
            rx_fn=lambda t: 3.8 * (0.75 + 0.35 * math.sin(t * math.pi)) * (1.0 - 0.75 * (t ** 1.9)),
            ry_fn=lambda t: 5.6 * (0.78 + 0.32 * math.sin(t * math.pi)) * (1.0 - 0.80 * (t ** 1.8)),
            n_len=8, n_rad=6, up_hint=(0.8, side * 0.6, 0.0),
            u_range=(0.06, 0.50), v_range=(0.18, 0.64), flatness=0.30,
        )
        add_bmesh_part(f"HairCheekCurl_{sname}", "hair", bm_ck, None, lambda _p: mgrp("Head"), existing_uv_layer="UVMap")

    ahoge_pts = [
        ( 0.8,  2.0,  98.2),
        ( 1.2, -1.2, 108.0),
        ( 0.8, -8.8, 113.5),
        ( 0.2,-17.0, 109.5),
        (-0.2,-21.8, 103.5),
    ]
    bm_ah = make_swept_strand_bmesh(
        ahoge_pts,
        rx_fn=lambda t: 1.85 * (1.0 - 0.82 * (t ** 1.25)),
        ry_fn=lambda t: 2.6 * (1.0 - 0.82 * (t ** 1.25)),
        n_len=8, n_rad=6, up_hint=(1.0, 0.0, 0.0),
        u_range=(0.08, 0.44), v_range=(0.05, 0.32),
    )
    add_bmesh_part("HairAhoge", "hair", bm_ah, None, lambda _p: mgrp("Ahoge"), existing_uv_layer="UVMap")

    hair_cape_profile = [
        (74.0, 23.2, 26.8),
        (61.0, 24.4, 29.0),
        (48.0, 25.2, 31.2),
        (35.0, 26.2, 33.4),
        (24.5, 24.6, 31.2),
        (19.0, 21.0, 26.0),
    ]
    bm_cape = make_lathe_bmesh(
        hair_cape_profile, n_seg=18,
        wave_amp_fn=lambda t, th: (1.9 * math.sin(th * 6.0) + 1.4 * math.sin(t * math.pi * 2.0)) * (t ** 0.7),
        x_offset_fn=lambda t: -1.8 - 2.2 * math.sin(t * math.pi),
        theta_min=math.radians(66.0), theta_max=math.radians(294.0),
        closed_theta=False, u_box=(0.04, 0.14, 0.52, 0.94),
    )
    for v in bm_cape.verts:
        if v.co.x < -12.0 and abs(v.co.y) < 14.0 and v.co.z < 34.0:
            center_f = 1.0 - (abs(v.co.y) / 14.0) ** 1.6
            low_f = max(0.0, (34.0 - v.co.z) / 15.0)
            v.co.z += center_f * low_f * 9.5

    def cape_mgrp(co: Vector) -> int:
        if co.z > 65.0:
            return mgrp("Head")
        b_lo = "HairBackL" if co.y > 11.0 else ("HairBackR" if co.y < -11.0 else "HairBackC")
        return mgrp("Head", b_lo) if co.z > 54.0 else mgrp(b_lo)

    add_bmesh_part("HairBackMantle", "hair", bm_cape, None, cape_mgrp, existing_uv_layer="UVMap")

    curl_specs = [
        ("WaveFrontL", [( 1.5, 21.5, 70.0), ( 2.5, 29.8, 51.0), (-0.5, 32.5, 36.0), (-4.0, 38.2, 23.5), ( 0.8, 34.5, 14.2)], 6.0, 3.0, "HairBackL"),
        ("WaveFrontR", [( 1.5,-21.5, 70.0), ( 2.5,-29.8, 51.0), (-0.5,-32.5, 36.0), (-4.0,-38.2, 23.5), ( 0.8,-34.5, 14.2)], 6.0, 3.0, "HairBackR"),
        ("WaveMidL",   [(-7.0, 20.5, 72.0), (-13.5, 30.8, 52.0), (-17.2, 35.5, 36.0), (-19.5, 39.0, 22.5), (-14.5, 34.0, 14.0)], 6.8, 3.3, "HairBackL"),
        ("WaveMidR",   [(-7.0,-20.5, 72.0), (-13.5,-30.8, 52.0), (-17.2,-35.5, 36.0), (-19.5,-39.0, 22.5), (-14.5,-34.0, 14.0)], 6.8, 3.3, "HairBackR"),
        ("WaveBackL1", [(-12.5, 14.5, 73.0), (-23.0, 21.5, 54.0), (-28.5, 27.0, 37.5), (-30.2, 29.2, 24.0), (-25.8, 24.5, 16.5)], 7.2, 3.2, "HairBackL"),
        ("WaveBackR1", [(-12.5,-14.5, 73.0), (-23.0,-21.5, 54.0), (-28.5,-27.0, 37.5), (-30.2,-29.2, 24.0), (-25.8,-24.5, 16.5)], 7.2, 3.2, "HairBackR"),
        ("WaveBackL2", [(-14.5,  6.5, 74.0), (-25.5, 10.5, 55.0), (-30.2, 14.2, 40.0), (-29.8, 16.5, 28.0), (-26.5, 14.0, 21.5)], 7.0, 3.1, "HairBackC"),
        ("WaveBackR2", [(-14.5, -6.5, 74.0), (-25.5,-10.5, 55.0), (-30.2,-14.2, 40.0), (-29.8,-16.5, 28.0), (-26.5,-14.0, 21.5)], 7.0, 3.1, "HairBackC"),
    ]
    for sname, pts, wm, tm, bone_lo in curl_specs:
        bm_s = make_swept_strand_bmesh(
            pts,
            rx_fn=lambda t, tm=tm: tm * (0.45 + 0.72 * math.sin(min(1.0, t * 1.15) * math.pi)) * (1.0 - 0.80 * (t ** 1.85)),
            ry_fn=lambda t, wm=wm: wm * (0.58 + 0.56 * math.sin(min(1.0, t * 1.15) * math.pi)) * (1.0 - 0.84 * (t ** 1.75)),
            n_len=7, n_rad=5, up_hint=(-1.0, 0.0, 0.0),
            u_range=(0.05, 0.51), v_range=(0.14, 0.97), flatness=0.25,
        )

        def make_hair_mgrp(b_lo: str) -> Callable[[Vector], int]:
            def _fn(co: Vector) -> int:
                return mgrp("Head") if co.z > 65.0 else (mgrp("Head", b_lo) if co.z > 54.0 else mgrp(b_lo))
            return _fn

        add_bmesh_part(f"Hair_{sname}", "hair", bm_s, None, make_hair_mgrp(bone_lo), existing_uv_layer="UVMap")


def small_sphere(mesh, u, v):
    # 保留头像原始精度，战斗模型只简化小配饰和四肢的截面。
    if GAME_MESH:
        u, v = max(6, u - 3), max(4, v - 2)
    return bmesh.ops.create_uvsphere(mesh, u_segments=u, v_segments=v, radius=1.0)


def build_headdress() -> None:
    bm = bmesh.new()
    band_pts = []
    n_b = 14
    for i in range(n_b + 1):
        s = i / float(n_b)
        ang = math.radians(-78.0 + 156.0 * s)
        sa, ca = math.sin(ang), math.cos(ang)
        band_pts.append((2.4 - ca * 5.2, sa * 26.8, 73.2 + ca * 24.4))
    bm_band = make_swept_strand_bmesh(
        band_pts, rx_fn=lambda _t: 2.8, ry_fn=lambda _t: 3.6,
        n_len=14, n_rad=6, up_hint=(1.0, 0.0, 0.0),
        u_range=(0.04, 0.46), v_range=(0.76, 0.96),
    )
    add_bmesh_part("HeaddressBand", "outfit", bm_band, None, lambda _p: mgrp("Head"), existing_uv_layer="UVMap")

    n_puffs = 11
    for i in range(n_puffs):
        s = i / float(n_puffs - 1)
        ang = math.radians(-74.0 + 148.0 * s)
        sa, ca = math.sin(ang), math.cos(ang)
        nx_a, ny_a, nz_a = -0.18 * ca, sa, ca
        ln = math.sqrt(nx_a * nx_a + ny_a * ny_a + nz_a * nz_a) or 1.0
        nx_a, ny_a, nz_a = nx_a / ln, ny_a / ln, nz_a / ln
        tx_a, ty_a, tz_a = 0.0, ca, -sa
        fx_a, fy_a, fz_a = 0.98, 0.0, 0.18

        end_scale = 0.78 + 0.22 * (math.sin(s * math.pi) ** 0.30)
        px = 2.4 - ca * 5.2 + nx_a * (2.6 * end_scale)
        py = sa * 26.8 + ny_a * (2.8 * end_scale)
        pz = 73.2 + ca * 24.4 + nz_a * (2.8 * end_scale)

        ret = small_sphere(bm, 8, 6)
        for v in ret["verts"]:
            u_rad = v.co.z * (4.4 * end_scale)
            u_tan = v.co.y * (5.8 * end_scale)
            u_fb  = v.co.x * (2.3 * end_scale)
            v.co = Vector((
                px + nx_a * u_rad + tx_a * u_tan + fx_a * u_fb,
                py + ny_a * u_rad + ty_a * u_tan + fy_a * u_fb,
                pz + nz_a * u_rad + tz_a * u_tan + fz_a * u_fb,
            ))

    add_bmesh_part(
        "HeaddressPuffs", "outfit", bm,
        lambda co, no, _vi, _li: (
            0.25 + max(-0.20, min(0.20, co.y * 0.007)),
            0.74 + max(0.0, min(0.14, (1.0 - max(0.0, no.z * 0.6 + no.x * 0.4)) * 0.13)),
        ),
        lambda _p: mgrp("Head"),
    )


def build_fin_ears() -> None:
    for side, sname, bname in [(1.0, "L", "FinEarL"), (-1.0, "R", "FinEarR")]:
        bm = bmesh.new()
        uv_layer = bm.loops.layers.uv.new("UVMap")
        n_u, n_v = 10, 5
        top_g, bot_g = [], []

        for iu in range(n_u + 1):
            t = iu / float(n_u)
            ey = side * (24.0 + 21.5 * t)
            ex = -0.2 - 11.2 * (t ** 1.15)
            ez_top = 72.5 - 11.5 * (t ** 1.05) + 1.8 * math.sin(t * math.pi)
            scallop = 2.6 * abs(math.sin(t * math.pi * 3.0)) * (1.0 - 0.30 * t)
            chord = (12.2 * (1.0 - 0.72 * (t ** 1.35)) + scallop) * (0.65 + 0.35 * math.sin(min(1.0, t * 1.1 + 0.12) * math.pi) ** 0.35)
            thick_max = 2.5 * (1.0 - 0.74 * t)

            t_row, b_row = [], []
            for iv in range(n_v + 1):
                w = iv / float(n_v)
                arch = math.sin(w * math.pi)
                px = ex - 3.8 * w * (1.0 - 0.25 * t)
                py = ey - side * 1.5 * w * (1.0 - t)
                pz = ez_top - chord * w
                ht = thick_max * (arch ** 0.6)
                if iv == 0 or iv == n_v:
                    vs = bm.verts.new(Vector((px, py, pz)))
                    t_row.append(vs)
                    b_row.append(vs)
                else:
                    t_row.append(bm.verts.new(Vector((px + ht, py, pz + ht * 0.25))))
                    b_row.append(bm.verts.new(Vector((px - ht, py, pz - ht * 0.25))))
            top_g.append(t_row)
            bot_g.append(b_row)

        u0, v0, u1, v1 = 0.58, 0.04, 0.97, 0.50
        for iu in range(n_u):
            ua, ub = u0 + (u1 - u0) * (iu / float(n_u)), u0 + (u1 - u0) * ((iu + 1) / float(n_u))
            for iv in range(n_v):
                va, vb = 1.0 - (v0 + (v1 - v0) * (iv / float(n_v))), 1.0 - (v0 + (v1 - v0) * ((iv + 1) / float(n_v)))
                ft = bm.faces.new((top_g[iu][iv], top_g[iu + 1][iv], top_g[iu + 1][iv + 1], top_g[iu][iv + 1]))
                for lp, (uu, vv) in zip(ft.loops, [(ua, va), (ub, va), (ub, vb), (ua, vb)]):
                    lp[uv_layer].uv = (uu, vv)
                fb = bm.faces.new((bot_g[iu][iv], bot_g[iu][iv + 1], bot_g[iu + 1][iv + 1], bot_g[iu + 1][iv]))
                for lp, (uu, vv) in zip(fb.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                    lp[uv_layer].uv = (uu, vv)

        add_bmesh_part(f"FinEar_{sname}", "hair", bm, None, lambda _p, bn=bname: mgrp(bn), existing_uv_layer="UVMap")

        bm_g = bmesh.new()
        ret = small_sphere(bm_g, 10, 7)
        gx, gy, gz = 3.2, side * 26.6, 74.8
        for v in ret["verts"]:
            v.co = Vector((gx + v.co.x * 2.8, gy + v.co.y * 2.5, gz + v.co.z * 3.3))
        add_bmesh_part(
            f"EarGem_{sname}", "hair", bm_g,
            lambda co, _no, _vi, _li, gz=gz, gx=gx: (
                0.77 + max(-0.13, min(0.13, (co.x - gx) * 0.04)),
                0.73 - max(-0.13, min(0.13, (co.z - gz) * 0.04)),
            ),
            lambda _p: mgrp("Head"),
        )


def build_outfit() -> None:
    skirt_profile = [
        (50.8,  6.8,  7.6),
        (46.8,  9.8, 11.4),
        (41.2, 10.4, 11.6),
        (34.5, 14.5, 16.2),
        (26.8, 18.8, 21.0),
        (19.0, 22.4, 24.8),
        (12.2, 24.4, 27.0),
        (11.9, 21.2, 23.4),
    ]

    def skirt_wave(t: float, th: float) -> float:
        if t < 0.32 or t > 0.96:
            return 0.0
        amp = 1.15 * ((t - 0.32) / 0.64) ** 1.25
        return amp * math.cos(th * 12.0)

    bm_dress = make_lathe_bmesh(
        skirt_profile, n_seg=24, wave_amp_fn=skirt_wave,
        u_box=(0.02, 0.02, 0.50, 0.70), cap_top=True, cap_bot=False,
    )
    add_bmesh_part(
        "MaidDress", "outfit", bm_dress, None,
        lambda co: mgrp("Chest") if co.z > 43.0 else (mgrp("Spine") if co.z > 36.0 else mgrp("Hips")),
        existing_uv_layer="UVMap",
    )

    petti_profile = [
        (14.5, 20.6, 22.6),
        (10.8, 24.4, 26.8),
        ( 7.6, 25.8, 28.2),
        ( 7.3, 21.4, 23.4),
    ]
    bm_petti = make_lathe_bmesh(
        petti_profile, n_seg=26,
        wave_amp_fn=lambda t, th: 1.55 * math.cos(th * 16.0) if (0.25 < t < 0.9) else 0.0,
        u_box=(0.02, 0.74, 0.48, 0.98), cap_top=False, cap_bot=True,
    )
    add_bmesh_part("Petticoat", "outfit", bm_petti, None, lambda _p: mgrp("Hips"), existing_uv_layer="UVMap")

    apron_profile = [
        (41.2, 11.6, 12.6),
        (35.0, 15.6, 17.0),
        (28.5, 19.4, 21.0),
        (22.5, 22.0, 23.8),
        (18.0, 23.4, 25.2),
    ]
    bm_apron = make_lathe_bmesh(
        apron_profile, n_seg=16,
        wave_amp_fn=lambda t, th: 0.80 * math.cos(th * 14.0) if t > 0.72 else 0.0,
        theta_min=math.radians(-50.0), theta_max=math.radians(50.0),
        closed_theta=False, u_box=(0.52, 0.02, 0.98, 0.54),
    )
    for v in bm_apron.verts:
        if v.co.z < 26.0:
            side_f = min(1.0, abs(v.co.y) / 19.0)
            v.co.z += (side_f ** 2.0) * 4.8
    add_bmesh_part("MaidApron", "outfit", bm_apron, None, lambda _p: mgrp("Hips"), existing_uv_layer="UVMap")

    for side, sname in [(1.0, "L"), (-1.0, "R")]:
        pts = [
            ( 6.8, side * 6.0, 49.0),
            (10.2, side * 7.2, 46.0),
            (11.2, side * 6.8, 42.5),
            (11.6, side * 6.2, 40.0),
        ]
        bm_fr = make_swept_strand_bmesh(
            pts, rx_fn=lambda _t: 1.3, ry_fn=lambda t: 2.3 + 0.5 * math.sin(t * math.pi * 6.0),
            n_len=6, n_rad=5, up_hint=(1.0, 0.0, 0.0),
            u_range=(0.04, 0.46), v_range=(0.76, 0.96),
        )
        add_bmesh_part(f"ShoulderFrill_{sname}", "outfit", bm_fr, None, lambda _p: mgrp("Chest"), existing_uv_layer="UVMap")

    bm_bow = bmesh.new()
    for side in (-1.0, 1.0):
        ret = small_sphere(bm_bow, 10, 6)
        for v in ret["verts"]:
            lx = v.co.x * 2.0
            ly = v.co.y * 5.2 + side * 4.8
            lz = v.co.z * (2.6 + 1.0 * abs(v.co.y))
            v.co = Vector((12.0 + lx - abs(ly) * 0.14, ly, 48.2 + lz))
    ret_k = small_sphere(bm_bow, 8, 6)
    for v in ret_k["verts"]:
        v.co = Vector((13.4 + v.co.x * 1.8, v.co.y * 2.2, 48.2 + v.co.z * 2.2))
    add_bmesh_part("NeckBow", "outfit", bm_bow, lambda _co, _no, _vi, _li: (0.25, 0.25), lambda _p: mgrp("Chest"))

    bm_diam = bmesh.new()
    cx_d, cy_d, cz_d = 15.0, 0.0, 48.2
    v_top = bm_diam.verts.new(Vector((cx_d, cy_d, cz_d + 2.6)))
    v_bot = bm_diam.verts.new(Vector((cx_d, cy_d, cz_d - 2.6)))
    v_l   = bm_diam.verts.new(Vector((cx_d, cy_d + 2.2, cz_d)))
    v_r   = bm_diam.verts.new(Vector((cx_d, cy_d - 2.2, cz_d)))
    v_f   = bm_diam.verts.new(Vector((cx_d + 1.4, cy_d, cz_d)))
    v_b   = bm_diam.verts.new(Vector((cx_d - 0.6, cy_d, cz_d)))
    for tri_v in [
        (v_f, v_top, v_l), (v_f, v_l, v_bot), (v_f, v_bot, v_r), (v_f, v_r, v_top),
        (v_b, v_l, v_top), (v_b, v_bot, v_l), (v_b, v_r, v_bot), (v_b, v_top, v_r),
    ]:
        bm_diam.faces.new(tri_v)
    add_bmesh_part(
        "NeckGem", "outfit", bm_diam,
        lambda co, _no, _vi, _li: (0.86 + (co.y * 0.02), 0.68 - (co.z - cz_d) * 0.02),
        lambda _p: mgrp("Chest"),
    )

    for side, sname in [(1.0, "L"), (-1.0, "R")]:
        bm_hb = bmesh.new()
        th = side * math.radians(34.0)
        bx, by, bz = math.cos(th) * 23.6, math.sin(th) * 25.8, 16.8
        tx, ty, nx_s, ny_s = -math.sin(th), math.cos(th), math.cos(th), math.sin(th)
        for bs in (-1.0, 1.0):
            ret = small_sphere(bm_hb, 8, 5)
            for v in ret["verts"]:
                off_t = v.co.y * 2.3 + bs * 2.1
                off_n = v.co.x * 1.1
                v.co = Vector((bx + tx * off_t + nx_s * off_n, by + ty * off_t + ny_s * off_n, bz + v.co.z * 1.5))
        add_bmesh_part(f"HemBow_{sname}", "outfit", bm_hb, lambda _co, _no, _vi, _li: (0.78, 0.90), lambda _p: mgrp("Hips"))

    for side, sname, b_up, b_lo in [(1.0, "L", "UpperArmL", "LowerArmL"), (-1.0, "R", "UpperArmR", "LowerArmR")]:
        s_pts = [
            (0.8, side * 10.4, 45.2),
            (2.2, side * 15.2, 39.8),
            (3.4, side * 19.0, 34.4),
            (4.2, side * 21.0, 30.2),
        ]
        bm_sl = make_swept_strand_bmesh(
            s_pts,
            rx_fn=lambda t: 4.1 + 0.8 * math.sin(t * math.pi) - 0.5 * t,
            ry_fn=lambda t: 4.1 + 0.8 * math.sin(t * math.pi) - 0.5 * t,
            n_len=6, n_rad=8, up_hint=(1.0, 0.0, 0.0),
            u_range=(0.05, 0.44), v_range=(0.08, 0.36),
        )
        add_bmesh_part(
            f"Sleeve_{sname}", "outfit", bm_sl, None,
            lambda co, bu=b_up, bl=b_lo: mgrp(bu) if co.z > 39.0 else (mgrp(bu, bl) if co.z > 35.5 else mgrp(bl)),
            existing_uv_layer="UVMap",
        )

        bm_cf = make_swept_strand_bmesh(
            [(3.9, side * 20.4, 31.4), (4.4, side * 21.6, 29.2)],
            rx_fn=lambda t: 4.0 + 0.9 * t, ry_fn=lambda t: 4.0 + 0.9 * t,
            n_len=2, n_rad=8, up_hint=(1.0, 0.0, 0.0),
            u_range=(0.05, 0.44), v_range=(0.76, 0.96),
        )
        add_bmesh_part(f"Cuff_{sname}", "outfit", bm_cf, None, lambda _p, bl=b_lo: mgrp(bl), existing_uv_layer="UVMap")

        bm_h = bmesh.new()
        ret_h = small_sphere(bm_h, 10, 7)
        hx, hy, hz = 4.8, side * 22.8, 27.2
        for v in ret_h["verts"]:
            v.co = Vector((hx + v.co.x * 3.1, hy + v.co.y * 3.0, hz + v.co.z * 3.1))
        add_bmesh_part(f"Hand_{sname}", "outfit", bm_h, lambda _co, _no, _vi, _li: (0.92, 0.90), lambda _p, bl=b_lo: mgrp(bl))

    for side, sname, b_leg in [(1.0, "L", "LegL"), (-1.0, "R", "LegR")]:
        ly = side * 7.4
        bm_leg = make_lathe_bmesh(
            [(13.0, 4.5, 4.5), (8.5, 4.2, 4.2), (3.8, 3.9, 3.9)],
            n_seg=10, x_offset_fn=lambda _t: 0.6,
            u_box=(0.52, 0.56, 0.72, 0.72), cap_top=True, cap_bot=False,
        )
        for v in bm_leg.verts:
            v.co.y += ly
        add_bmesh_part(f"Sock_{sname}", "outfit", bm_leg, None, lambda _p, bl=b_leg: mgrp(bl), existing_uv_layer="UVMap")

        bm_shoe = bmesh.new()
        ret_s = small_sphere(bm_shoe, 12, 8)
        for v in ret_s["verts"]:
            nx, ny, nz = v.co.x, v.co.y, v.co.z
            x = 2.2 + nx * (5.9 if nx > 0 else 4.5)
            y = ly + ny * 4.7
            z = max(0.0, 2.7 + (nz * 2.7 if nz >= -0.4 else (-0.4 + (nz + 0.4) * 0.45) * 2.7))
            v.co = Vector((x, y, z))
        add_bmesh_part(
            f"Shoe_{sname}", "outfit", bm_shoe,
            lambda co, _no, _vi, _li: (0.56 + max(0.0, min(0.14, (co.x + 2.0) * 0.012)), 0.90 - max(0.0, min(0.10, co.z * 0.018))),
            lambda _p, bl=b_leg: mgrp(bl),
        )


def build_whale_tail() -> None:
    tail_pts = [
        (-6.0,   0.0, 26.5),
        (-16.5, -1.8, 20.5),
        (-25.5, -7.5, 13.0),
        (-31.2,-17.0,  7.5),
        (-32.4,-27.2,  5.8),
        (-31.0,-35.2,  5.8),
    ]
    bm_tail = make_swept_strand_bmesh(
        tail_pts,
        rx_fn=lambda t: 9.2 * (1.0 - 0.72 * (t ** 1.05)) + 0.7,
        ry_fn=lambda t: 10.4 * (1.0 - 0.72 * (t ** 1.05)) + 0.7,
        n_len=14, n_rad=10, up_hint=(0.0, 0.0, 1.0),
        u_range=(0.02, 0.98), v_range=(0.02, 0.68),
        cap_start=True, cap_end=True,
    )

    def tail_mgrp(co: Vector) -> int:
        if co.z > 17.0:
            return mgrp("TailBase")
        if co.z > 11.8:
            return mgrp("TailBase", "TailMid")
        if co.y > -18.0:
            return mgrp("TailMid")
        if co.y > -25.5:
            return mgrp("TailMid", "TailTip")
        return mgrp("TailTip")

    add_bmesh_part("WhaleTailBody", "tail", bm_tail, None, tail_mgrp, existing_uv_layer="UVMap")

    fluke_lobes = [
        ("Upper", [
            (-31.0, -34.8,  6.8),
            (-35.8, -40.2, 11.2),
            (-41.2, -45.6, 15.0),
            (-44.8, -49.5, 16.4),
        ], 1.0),
        ("Lower", [
            (-31.0, -34.8,  5.4),
            (-36.8, -40.6,  3.5),
            (-43.2, -46.0,  2.2),
            (-48.2, -50.2,  1.2),
        ], -1.0),
    ]
    for lname, cpts, lsign in fluke_lobes:
        bm_f = bmesh.new()
        uv_layer = bm_f.loops.layers.uv.new("UVMap")
        vpts = [Vector(p) for p in cpts]
        n_s, n_c = 9, 5
        front_g, back_g = [], []
        for i in range(n_s + 1):
            s = i / float(n_s)
            c = eval_catmull_rom(vpts, s)
            blade_h = 6.9 * (math.sin(max(0.06, min(0.97, s * 0.92 + 0.08)) * math.pi) ** 0.62) + 1.0 * (1.0 - s)
            blade_x = 4.8 * (math.sin(max(0.06, min(0.97, s * 0.92 + 0.08)) * math.pi) ** 0.62)
            th_max = 1.9 * (1.0 - 0.72 * s)
            f_row, b_row = [], []
            for j in range(n_c + 1):
                w = j / float(n_c)
                arch = math.sin(w * math.pi)
                px = c.x - blade_x * w
                py = c.y + 2.4 * w * (1.0 - 0.35 * s)
                pz = max(0.8, c.z - lsign * blade_h * w)
                ht = th_max * (arch ** 0.55)
                if j == 0 or j == n_c:
                    vs = bm_f.verts.new(Vector((px, py, pz)))
                    f_row.append(vs)
                    b_row.append(vs)
                else:
                    f_row.append(bm_f.verts.new(Vector((px + ht * 0.75, py + ht * 0.65, pz))))
                    b_row.append(bm_f.verts.new(Vector((px - ht * 0.75, py - ht * 0.65, pz))))
            front_g.append(f_row)
            back_g.append(b_row)

        u0, v0, u1, v1 = 0.04, 0.71, 0.96, 0.98
        for i in range(n_s):
            ua, ub = u0 + (u1 - u0) * (i / float(n_s)), u0 + (u1 - u0) * ((i + 1) / float(n_s))
            for j in range(n_c):
                va, vb = 1.0 - (v0 + (v1 - v0) * (j / float(n_c))), 1.0 - (v0 + (v1 - v0) * ((j + 1) / float(n_c)))
                ff = bm_f.faces.new((front_g[i][j], front_g[i + 1][j], front_g[i + 1][j + 1], front_g[i][j + 1]))
                for lp, (uu, vv) in zip(ff.loops, [(ua, va), (ub, va), (ub, vb), (ua, vb)]):
                    lp[uv_layer].uv = (uu, vv)
                fb = bm_f.faces.new((back_g[i][j], back_g[i][j + 1], back_g[i + 1][j + 1], back_g[i + 1][j]))
                for lp, (uu, vv) in zip(fb.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                    lp[uv_layer].uv = (uu, vv)
        add_bmesh_part(f"WhaleFluke_{lname}", "tail", bm_f, None, lambda _p: mgrp("TailTip"), existing_uv_layer="UVMap")


def build_spell_aura() -> None:
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    cx, cy, cz = -30.0, 0.0, 56.0
    r_in, r_out = 28.0, 46.0
    segs = 28
    in_v, out_v = [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        in_v.append(bm.verts.new(Vector((cx, cy + math.cos(a) * r_in, cz + math.sin(a) * r_in))))
        out_v.append(bm.verts.new(Vector((cx, cy + math.cos(a) * r_out, cz + math.sin(a) * r_out))))
    for i in range(segs):
        jn = (i + 1) % segs
        ua, ub = i / float(segs), (i + 1) / float(segs)
        f = bm.faces.new((in_v[i], out_v[i], out_v[jn], in_v[jn]))
        for lp, (uu, vv) in zip(f.loops, [(ua, 1.0), (ua, 0.0), (ub, 0.0), (ub, 1.0)]):
            lp[uv_layer].uv = (uu, vv)
    add_bmesh_part("SpellHydroHalo", "fx", bm, None, lambda _p: mgrp("SpellAura"), existing_uv_layer="UVMap")


build_head()
build_hair()
build_headdress()
build_fin_ears()
build_outfit()
build_whale_tail()
build_spell_aura()

total_verts = sum(len(p["verts"]) for p in PARTS)
total_tris = sum(len(p["faces"]) for p in PARTS)
by_mat: Dict[str, int] = {}
for p in PARTS:
    by_mat[p["material"]] = by_mat.get(p["material"], 0) + len(p["faces"])

print(f"[OK] Blender sculpted DeepSeek Whale Maid (Production): {total_tris} tris, {total_verts} verts, {len(PARTS)} parts")
print("     By material:", by_mat)

payload = {
    "bones": BONE_NAMES,
    "pivots": PIVOTS,
    "matrix_groups": MATRIX_GROUPS,
    "parts": PARTS,
}
OUT_JSON.write_text(json.dumps(payload), encoding="utf-8")
print(f"[OK] Saved mesh JSON: {OUT_JSON}")
