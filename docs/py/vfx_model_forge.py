#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》War3 1.27a 3D 特效模型全面翻新工坊（28 个核心 VFX）。

翻新清单：
  1. common/models/ (11): CommonLootBeam + 10 个 Vfx* 通用核心特效
  2. elements/models/ (11): 5 系 ElementEnchant + 5 系 ElementMark + ElementReactBurst
  3. hero/loot 补强 (6): WarlordQuakeRing, WarlordChargePreview, RangerMarkCrest, LootBeamR1..R3

每个模型均经过 mdx800_codec.parse_mdx_binary + war3-model (war3mdlx) 双重二进制验证，
并渲染 3 张高分辨多模型对比预览图至 docs/art/。
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Sequence, Tuple

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import build_map
import check_resource_imports
import mdx800_codec as codec
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"
ART_DIR = ROOT / "docs" / "art"

Vec3 = Tuple[float, float, float]
Mesh = Tuple[List[Vec3], List[Tuple[int, ...]], List[List[Tuple[float, float]]]]


# ---------------------------------------------------------------------------
# 3D 程序化特效几何体基元
# ---------------------------------------------------------------------------
def merge_meshes(meshes: Sequence[Mesh]) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for mv, mf, mu in meshes:
        base = len(verts)
        verts.extend(mv)
        for f, uvs in zip(mf, mu):
            faces.append(tuple(i + base for i in f))
            fuvs.append(list(uvs))
    return verts, faces, fuvs


def make_quad_xy(radius: float, z: float = 8.0) -> Mesh:
    r = float(radius)
    verts = [(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)]
    faces = [(0, 1, 2, 3)]
    fuvs = [[(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]]
    return verts, faces, fuvs


def make_energy_ring(r_in: float, r_out: float, z_in: float, z_out: float, segs: int = 24, radial_uv: bool = True) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        a = (i / segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        verts.append((ca * r_in, sa * r_in, z_in))
        verts.append((ca * r_out, sa * r_out, z_out))
    for i in range(segs):
        i0 = i * 2
        i1 = i0 + 1
        i2 = i0 + 3
        i3 = i0 + 2
        faces.append((i0, i1, i2, i3))
        if radial_uv:
            a0 = (i / segs) * math.tau
            a1 = ((i + 1) / segs) * math.tau
            in_k = (r_in / max(1e-4, r_out)) * 0.48
            out_k = 0.48
            fuvs.append([
                (0.5 + math.cos(a0) * in_k, 0.5 + math.sin(a0) * in_k),
                (0.5 + math.cos(a0) * out_k, 0.5 + math.sin(a0) * out_k),
                (0.5 + math.cos(a1) * out_k, 0.5 + math.sin(a1) * out_k),
                (0.5 + math.cos(a1) * in_k, 0.5 + math.sin(a1) * in_k),
            ])
        else:
            u0, u1 = i / segs, (i + 1) / segs
            fuvs.append([(u0, 0.05), (u0, 0.95), (u1, 0.95), (u1, 0.05)])
    return verts, faces, fuvs


def make_beam_cylinder(
    r_bot: float,
    r_top: float,
    z0: float,
    z1: float,
    segs: int = 24,
    twist_deg: float = 0.0,
    u_reps: float = 1.0,
    length_segs: int = 8,
) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    lsegs = max(1, int(length_segs))
    twist = math.radians(twist_deg)
    stride = segs + 1
    for li in range(lsegs + 1):
        lu = li / lsegs
        zz = z0 + (z1 - z0) * lu
        rr = r_bot + (r_top - r_bot) * lu
        tw = twist * lu
        for si in range(segs + 1):
            a = (si / segs) * math.tau + tw
            verts.append((math.cos(a) * rr, math.sin(a) * rr, zz))
    for li in range(lsegs):
        v0 = 0.98 - (li / lsegs) * 0.96
        v1 = 0.98 - ((li + 1) / lsegs) * 0.96
        for si in range(segs):
            i0 = li * stride + si
            i1 = i0 + 1
            i2 = i0 + stride + 1
            i3 = i0 + stride
            faces.append((i0, i3, i2, i1))
            u0 = (si / segs) * u_reps
            u1 = ((si + 1) / segs) * u_reps
            fuvs.append([(u0, v0), (u0, v1), (u1, v1), (u1, v0)])
    return verts, faces, fuvs


def make_crystal_gem(
    r_xy: float,
    h_top: float,
    h_bot: float,
    z_center: float = 0.0,
    segs: int = 8,
) -> Mesh:
    verts: List[Vec3] = [(0.0, 0.0, z_center + h_top), (0.0, 0.0, z_center - h_bot)]
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        a = (i / segs) * math.tau
        verts.append((math.cos(a) * r_xy, math.sin(a) * r_xy, z_center))
    for i in range(segs):
        i0 = 2 + i
        i1 = 2 + i + 1
        u0 = 0.16 + 0.68 * (i / segs)
        u1 = 0.16 + 0.68 * ((i + 1) / segs)
        faces.append((0, i0, i1))
        fuvs.append([(0.5, 0.12), (u0, 0.50), (u1, 0.50)])
        faces.append((1, i1, i0))
        fuvs.append([(0.5, 0.88), (u1, 0.50), (u0, 0.50)])
    return verts, faces, fuvs


def make_spin_keys_z(t0: int, t1: int, turns: float = 1.0) -> List[Tuple[int, float, float, float]]:
    steps = max(4, int(round(abs(turns) * 4)))
    keys: List[Tuple[int, float, float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        ms = int(round(t0 + (t1 - t0) * u))
        keys.append((ms, 0.0, 0.0, u * turns * 360.0))
    return keys


def make_slash_crescent(
    r_in: float,
    r_out: float,
    arc_deg: float = 170.0,
    z: float = 48.0,
    tilt_x_deg: float = 0.0,
    tilt_y_deg: float = 0.0,
    z_lift: float = 14.0,
    segs: int = 28,
) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    q = codec.euler_deg_to_quat_xyzw(tilt_x_deg, tilt_y_deg, 0.0)
    half_a = math.radians(arc_deg) * 0.5
    for i in range(segs + 1):
        u = i / segs
        a = -half_a + u * (2.0 * half_a)
        # 两端自然收尖的月牙弧宽
        taper = math.sin(u * math.pi) ** 0.55
        ro = r_in + (r_out - r_in) * (0.28 + 0.72 * taper)
        ri = r_in
        p_in = codec.quat_rotate_vec(q, (math.cos(a) * ri, math.sin(a) * ri, 0.0))
        p_out = codec.quat_rotate_vec(q, (math.cos(a) * ro, math.sin(a) * ro, z_lift * taper))
        verts.append((p_in[0], p_in[1], p_in[2] + z))
        verts.append((p_out[0], p_out[1], p_out[2] + z))
    for i in range(segs):
        i0 = i * 2
        faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
        u0, u1 = i / segs, (i + 1) / segs
        fuvs.append([(u0, 0.96), (u0, 0.04), (u1, 0.04), (u1, 0.96)])
    return verts, faces, fuvs


def make_cone_fan(r_in: float, r_out: float, half_angle_deg: float = 38.0, z_in: float = 14.0, z_out: float = 36.0, segs: int = 14) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    ha = math.radians(half_angle_deg)
    for i in range(segs + 1):
        u = i / segs
        a = -ha + u * (2.0 * ha)
        ca, sa = math.cos(a), math.sin(a)
        verts.append((ca * r_in, sa * r_in, z_in))
        verts.append((ca * r_out, sa * r_out, z_out))
    for i in range(segs):
        i0 = i * 2
        faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
        u0, u1 = i / segs, (i + 1) / segs
        fuvs.append([(u0, 0.96), (u0, 0.04), (u1, 0.04), (u1, 0.96)])
    return verts, faces, fuvs


def make_crystal_crown(count: int = 8, radius: float = 120.0, h_min: float = 95.0, h_max: float = 145.0, z0: float = 4.0) -> Mesh:
    meshes: List[Mesh] = []
    for k in range(count):
        a = (k / count) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa, ca
        cx, cy = ca * radius, sa * radius
        h = h_min + (h_max - h_min) * (0.5 + 0.5 * math.sin(k * 2.1))
        w = 20.0 + (k % 2) * 7.0
        lean = 26.0
        tip = (cx + ca * lean, cy + sa * lean, z0 + h)
        b0 = (cx + ca * w, cy + sa * w, z0)
        b1 = (cx + px * w * 0.72, cy + py * w * 0.72, z0)
        b2 = (cx - ca * w * 0.75, cy - sa * w * 0.75, z0)
        b3 = (cx - px * w * 0.72, cy - py * w * 0.72, z0)
        verts = [b0, b1, b2, b3, tip]
        faces = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
        uv_tri = [(0.15, 0.95), (0.85, 0.95), (0.5, 0.08)]
        fuvs = [list(uv_tri) for _ in range(4)]
        meshes.append((verts, faces, fuvs))
    return merge_meshes(meshes)


def make_crossed_planes(w: float, h: float, z_center: float = 64.0, planes: int = 3) -> Mesh:
    meshes: List[Mesh] = []
    hw, hh = w * 0.5, h * 0.5
    for k in range(planes):
        a = (k / planes) * math.pi
        ca, sa = math.cos(a), math.sin(a)
        verts = [
            (-ca * hw, -sa * hw, z_center - hh),
            (ca * hw, sa * hw, z_center - hh),
            (ca * hw, sa * hw, z_center + hh),
            (-ca * hw, -sa * hw, z_center + hh),
        ]
        faces = [(0, 1, 2, 3)]
        fuvs = [[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]]
        meshes.append((verts, faces, fuvs))
    return merge_meshes(meshes)


def make_dome_shell(radius: float, height: float, z0: float = 6.0, segs: int = 16, rings: int = 4) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for r_i in range(rings + 1):
        v = r_i / rings
        phi = v * (math.pi * 0.48)
        rr = radius * math.cos(phi)
        zz = z0 + height * math.sin(phi)
        for s_i in range(segs + 1):
            a = (s_i / segs) * math.tau
            verts.append((math.cos(a) * rr, math.sin(a) * rr, zz))
    stride = segs + 1
    for r_i in range(rings):
        for s_i in range(segs):
            i0 = r_i * stride + s_i
            i1 = i0 + 1
            i2 = i0 + stride + 1
            i3 = i0 + stride
            faces.append((i0, i1, i2, i3))
            u0, u1 = s_i / segs, (s_i + 1) / segs
            v0, v1 = 1.0 - r_i / rings, 1.0 - (r_i + 1) / rings
            fuvs.append([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return verts, faces, fuvs


def make_orbit_keys(t0: int, t1: int, radius: float, z0: float, z1: float, turns: float = 1.0, phase_deg: float = 0.0, steps: int = 10) -> List[Tuple[int, float, float, float]]:
    eff_steps = max(int(steps), int(round(max(1.0, abs(turns)) * 28)))
    keys = []
    p0 = math.radians(phase_deg)
    for i in range(eff_steps + 1):
        u = i / eff_steps
        ms = int(round(t0 + (t1 - t0) * u))
        a = p0 + u * turns * math.tau
        z = z0 + (z1 - z0) * u
        keys.append((ms, math.cos(a) * radius, math.sin(a) * radius, z))
    return keys


# ---------------------------------------------------------------------------
# 1. Common 11 核心特效模型规格
# ---------------------------------------------------------------------------
COMMON_TEXS = [
    r"common\textures\CommonScorch.blp",       # 0 Blend dark contrast
    r"common\textures\CommonSpellRune.blp",    # 1 Rune circle
    r"common\textures\CommonShockRing.blp",    # 2 Shock ring
    r"common\textures\CommonFlameWave.blp",    # 3 Swirling wave/flame
    r"common\textures\CommonFrostShard.blp",   # 4 Crystal/shard
    r"common\textures\CommonSlashArc.blp",     # 5 Crescent blade
    r"common\textures\CommonRibbonTrail.blp",  # 6 Ribbon streak
    r"common\textures\CommonCloud4x4.blp",     # 7 4x4 additive energy cloud
    r"common\textures\CommonSmoke4x4.blp",     # 8 4x4 blend dark smoke
    r"common\textures\CommonSpark.blp",        # 9 Star spark
    r"common\textures\CommonDangerRing.blp",   # 10 Saturated crimson danger ring
    r"common\textures\CommonFireBurst.blp",    # 11 Deep magma fire burst
    r"common\textures\CommonBeamShaft.blp",    # 12 Smooth top-faded golden beam shaft
]


def build_common_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    # 1) CommonLootBeam (房间传送门星辉金柱：丝滑顶部渐隐，无生硬截断)
    specs.append(("common/models/CommonLootBeam.mdx", {
        "name": "CommonLootBeam",
        "bounds_radius": 380.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 260, True), ("Stand", 300, 1900, False), ("Death", 1940, 2300, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (240, 0.78), (1900, 0.78), (2300, 0.0)]},
            {"tex_id": 12, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (240, 0.82), (1900, 0.82), (2300, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.85},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "RuneSpin", "parent": 0, "pivot": (0, 0, 12), "rot": make_spin_keys_z(0, 2300, 1.0), "scl": [(0, 0.25), (260, 1.0), (1900, 1.04), (2300, 0.3)]},
            {"name": "BeamShaft", "parent": 0, "pivot": (0, 0, 0), "rot": make_spin_keys_z(0, 2300, -1.0), "scl": [(0, 0.2, 0.2, 0.1), (260, 1.0, 1.0, 1.0), (1900, 1.0, 1.0, 1.0), (2300, 0.2, 0.2, 0.1)]},
            {"name": "RibbonA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(300, 1900, 72.0, 14.0, 300.0, turns=2.0, phase_deg=0.0)},
            {"name": "RibbonB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(300, 1900, 72.0, 14.0, 300.0, turns=2.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_energy_ring(46.0, 122.0, 10.0, 18.0, 32, True), "material_id": 0, "bone_id": 1},
            {"geo": merge_meshes([make_beam_cylinder(46.0, 20.0, 6.0, 330.0, 20, 40.0, 2.0), make_beam_cylinder(72.0, 42.0, 8.0, 250.0, 20, -50.0, 2.0)]), "material_id": 1, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.0, 0.78, 0.26), "alpha": [(0, 0.0), (240, 0.90), (1900, 0.90), (2300, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.86, 0.42), "alpha": [(0, 0.0), (240, 0.85), (1900, 0.85), (2300, 0.0)]},
        ],
        "ribbons": [
            {"name": "PortalRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.82, "life": 0.42, "rate": 46, "material_id": 2, "color": (1.0, 0.80, 0.24), "visibility": [(0, 0), (300, 1), (1860, 1), (1900, 0)]},
            {"name": "PortalRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.78, "life": 0.42, "rate": 46, "material_id": 2, "color": (1.0, 0.94, 0.62), "visibility": [(0, 0), (300, 1), (1860, 1), (1900, 0)]},
        ],
        "emitters": [
            {"name": "Mist4x4", "parent": 0, "pivot": (0, 0, 24), "tex_id": 7, "rows": 4, "cols": 4, "speed": 135, "lat": 14, "grav": -35, "life": 1.15, "rate": [(0, 0), (260, 14), (1880, 14), (1940, 0)], "l": 76, "w": 76, "c1": (1.0, 0.92, 0.56), "c2": (0.98, 0.72, 0.18), "c3": (0.30, 0.62, 1.0), "alpha": (135, 100, 0), "scale": (30, 56, 78)},
            {"name": "RiseSparks", "parent": 0, "pivot": (0, 0, 18), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.85, "speed": 235, "lat": 12, "grav": -60, "life": 0.95, "rate": [(0, 0), (260, 28), (1880, 28), (1940, 0)], "l": 98, "w": 98, "c1": (1.0, 0.96, 0.72), "c2": (1.0, 0.78, 0.24), "c3": (0.45, 0.88, 1.0), "alpha": (245, 200, 0), "scale": (14, 10, 4)},
        ],
    }, 1100.0))

    # 2) VfxTelegraphCircle (Boss 鲜明猩红危险预警圆环，无五芒星，32 段平滑圆环)
    specs.append(("common/models/VfxTelegraphCircle.mdx", {
        "name": "VfxTelegraphCircle",
        "bounds_radius": 340.0,
        "preview_ortho": 265.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 1500, False), ("Death", 1533, 1800, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.62), (1500, 0.72), (1800, 0.0)]},
            {"tex_id": 10, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.92), (1500, 0.95), (1800, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (200, 0.72), (1500, 0.85), (1800, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.88},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "OuterRing", "parent": 0, "pivot": (0, 0, 12), "rot": [(0, 0, 0, 0), (900, 0, 0, 90), (1800, 0, 0, 180)]},
            {"name": "ChargeFill", "parent": 0, "pivot": (0, 0, 14), "rot": [(0, 0, 0, 0), (1500, 0, 0, -140)], "scl": [(0, 0.18), (233, 0.30), (1480, 1.00), (1800, 1.06)]},
            {"name": "RimOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(233, 1500, 196.0, 16.0, 16.0, turns=1.5, phase_deg=0.0)},
            {"name": "RimOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(233, 1500, 196.0, 16.0, 16.0, turns=1.5, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(210.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": make_quad_xy(212.0, 12.0), "material_id": 1, "bone_id": 1},
            {"geo": make_energy_ring(146.0, 198.0, 14.0, 18.0, 32, True), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (180, 0.68), (1500, 0.75), (1800, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.16, 0.08), "alpha": [(0, 0.0), (180, 0.96), (1500, 0.98), (1800, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.24, 0.08), "alpha": [(0, 0.0), (220, 0.70), (1480, 0.92), (1800, 0.0)]},
        ],
        "ribbons": [
            {"name": "WarnRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.85, "life": 0.28, "rate": 48, "material_id": 3, "color": (1.0, 0.14, 0.06), "visibility": [(0, 0), (233, 1), (1490, 1), (1533, 0)]},
            {"name": "WarnRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.85, "life": 0.28, "rate": 48, "material_id": 3, "color": (1.0, 0.36, 0.08), "visibility": [(0, 0), (233, 1), (1490, 1), (1533, 0)]},
        ],
        "emitters": [
            {"name": "WarnEmbers", "parent": 0, "pivot": (0, 0, 14), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.65, "speed": 165, "lat": 20, "grav": -30, "life": 0.65, "rate": [(0, 0), (200, 32), (1480, 56), (1533, 0)], "l": 230, "w": 230, "c1": (1.0, 0.72, 0.28), "c2": (1.0, 0.18, 0.06), "c3": (0.72, 0.04, 0.03), "alpha": (235, 185, 0), "scale": (12, 8, 3)},
        ],
    }, 950.0))

    # 3) VfxShockwaveRing (全场景重击琥珀金震荡波环)
    specs.append(("common/models/VfxShockwaveRing.mdx", {
        "name": "VfxShockwaveRing",
        "bounds_radius": 420.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 600, False), ("Death", 633, 900, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.78), (600, 0.55), (900, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (120, 0.88), (580, 0.74), (900, 0.0)]},
            {"tex_id": 11, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (150, 0.82), (560, 0.58), (900, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.86},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "RingExpand", "parent": 0, "pivot": (0, 0, 18), "rot": [(0, 0, 0, 0), (900, 0, 0, 90)], "scl": [(0, 0.18), (220, 0.95), (600, 1.44), (900, 1.66)]},
            {"name": "CrownExpand", "parent": 0, "pivot": (0, 0, 12), "rot": [(0, 0, 0, 0), (900, 0, 0, -110)], "scl": [(0, 0.20, 0.20, 0.30), (240, 0.95, 0.95, 1.10), (650, 1.32, 1.32, 0.55), (900, 1.48, 1.48, 0.20)]},
            {"name": "ArcA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(60, 620, 192.0, 26.0, 42.0, turns=0.85, phase_deg=0.0)},
            {"name": "ArcB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(60, 620, 192.0, 26.0, 42.0, turns=0.85, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(215.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": make_energy_ring(92.0, 180.0, 12.0, 46.0, 32, True), "material_id": 1, "bone_id": 1},
            {"geo": make_beam_cylinder(95.0, 162.0, 8.0, 88.0, 24, 35.0, 2.0), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (140, 0.80), (600, 0.55), (900, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.72, 0.22), "alpha": [(0, 0.0), (120, 0.92), (600, 0.78), (900, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.44, 0.10), "alpha": [(0, 0.0), (150, 0.84), (600, 0.60), (900, 0.0)]},
        ],
        "ribbons": [
            {"name": "ShockRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 15, "height_below": 15, "alpha": 0.86, "life": 0.26, "rate": 50, "material_id": 3, "color": (1.0, 0.78, 0.26), "visibility": [(0, 0), (60, 1), (580, 1), (630, 0)]},
            {"name": "ShockRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 15, "height_below": 15, "alpha": 0.86, "life": 0.26, "rate": 50, "material_id": 3, "color": (1.0, 0.40, 0.10), "visibility": [(0, 0), (60, 1), (580, 1), (630, 0)]},
        ],
        "emitters": [
            {"name": "XYShock", "parent": 0, "pivot": (0, 0, 16), "tex_id": 2, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.58, "squirt": True, "rate": [(0, 2), (60, 0)], "l": 1, "w": 1, "c1": (1.0, 0.90, 0.56), "c2": (1.0, 0.58, 0.14), "c3": (0.82, 0.20, 0.04), "alpha": (220, 165, 0), "scale": (60, 250, 360)},
            {"name": "DustSmoke", "parent": 0, "pivot": (0, 0, 18), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 210, "lat": 72, "grav": 40, "life": 0.72, "rate": [(0, 52), (180, 28), (340, 0)], "l": 85, "w": 85, "c1": (0.36, 0.30, 0.26), "c2": (0.24, 0.20, 0.18), "c3": (0.14, 0.12, 0.12), "alpha": (160, 120, 0), "scale": (44, 78, 108)},
            {"name": "BlastSparks", "parent": 0, "pivot": (0, 0, 24), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.95, "speed": 390, "lat": 65, "grav": 260, "life": 0.55, "rate": [(0, 110), (160, 48), (300, 0)], "l": 60, "w": 60, "c1": (1.0, 0.96, 0.76), "c2": (1.0, 0.66, 0.18), "c3": (0.95, 0.24, 0.06), "alpha": (255, 225, 0), "scale": (18, 12, 4)},
        ],
    }, 320.0))

    # 4) VfxShockwaveCone (统一琥珀烈焰扇形冲击波，弧形柔化边界)
    specs.append(("common/models/VfxShockwaveCone.mdx", {
        "name": "VfxShockwaveCone",
        "bounds_radius": 380.0,
        "preview_ortho": 305.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 566, False), ("Death", 600, 833, True)],
        "textures": COMMON_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (833, 0.0, -2.2, 0.0)]],
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.70), (566, 0.45), (833, 0.0)]},
            {"tex_id": 11, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": [(0, 0.0), (120, 0.88), (540, 0.72), (833, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (110, 0.90), (520, 0.70), (833, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.84},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "ConeWave", "parent": 0, "pivot": (0, 0, 24), "scl": [(0, 0.25, 0.25, 0.5), (200, 0.96, 0.96, 1.0), (580, 1.24, 1.18, 0.8), (833, 1.38, 1.26, 0.4)]},
            {"name": "WaveFront", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 560, 210.0, 32.0, 38.0, turns=0.26, phase_deg=-46.0)},
            {"name": "WaveBack", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 560, 155.0, 26.0, 32.0, turns=-0.26, phase_deg=46.0)},
        ],
        "geosets": [
            {"geo": make_cone_fan(18.0, 240.0, 42.0, 6.0, 8.0, 16), "material_id": 0, "bone_id": 0},
            {"geo": make_cone_fan(24.0, 225.0, 40.0, 14.0, 44.0, 18), "material_id": 1, "bone_id": 1},
            {"geo": make_slash_crescent(140.0, 225.0, 88.0, 32.0, 0.0, 0.0, 16.0, 20), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (140, 0.72), (566, 0.45), (833, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.54, 0.14), "alpha": [(0, 0.0), (120, 0.90), (566, 0.74), (833, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.76, 0.24), "alpha": [(0, 0.0), (110, 0.94), (566, 0.72), (833, 0.0)]},
        ],
        "ribbons": [
            {"name": "ConeRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 16, "height_below": 14, "alpha": 0.84, "life": 0.26, "rate": 48, "material_id": 3, "color": (1.0, 0.74, 0.20), "visibility": [(0, 0), (40, 1), (520, 1), (580, 0)]},
            {"name": "ConeRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 14, "height_below": 12, "alpha": 0.80, "life": 0.26, "rate": 48, "material_id": 3, "color": (1.0, 0.42, 0.10), "visibility": [(0, 0), (40, 1), (520, 1), (580, 0)]},
        ],
        "emitters": [
            {"name": "ConeClouds", "parent": 0, "pivot": (36, 0, 34), "rot": [(0, 0, 78, 0)], "tex_id": 7, "rows": 4, "cols": 4, "speed": 340, "lat": 34, "grav": -25, "life": 0.54, "rate": [(0, 62), (220, 32), (420, 0)], "l": 28, "w": 55, "c1": (1.0, 0.90, 0.55), "c2": (1.0, 0.50, 0.12), "c3": (0.82, 0.14, 0.04), "alpha": (205, 150, 0), "scale": (34, 64, 88)},
            {"name": "ConeSparks", "parent": 0, "pivot": (30, 0, 30), "rot": [(0, 0, 82, 0)], "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.90, "speed": 450, "lat": 36, "grav": 120, "life": 0.48, "rate": [(0, 88), (200, 36), (380, 0)], "l": 24, "w": 42, "c1": (1.0, 0.98, 0.80), "c2": (1.0, 0.66, 0.18), "c3": (1.0, 0.22, 0.05), "alpha": (250, 215, 0), "scale": (16, 10, 4)},
        ],
    }, 310.0))

    # 5) VfxSlashHorizontal (疾风钢青横斩刀光)
    specs.append(("common/models/VfxSlashHorizontal.mdx", {
        "name": "VfxSlashHorizontal",
        "bounds_radius": 320.0,
        "preview_ortho": 245.0,
        "sequences": [("Birth", 0, 166, True), ("Stand", 200, 466, False), ("Death", 500, 700, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (90, 0.92), (420, 0.72), (700, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.90},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "SlashSweep", "parent": 0, "pivot": (0, 0, 52), "rot": [(0, 0, 0, -55), (166, 0, 0, 18), (466, 0, 0, 48), (700, 0, 0, 62)], "scl": [(0, 0.55), (140, 1.12), (466, 1.24), (700, 1.32)]},
            {"name": "BladeTipA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(20, 340, 175.0, 56.0, 58.0, turns=0.52, phase_deg=-95.0)},
            {"name": "BladeTipB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(20, 340, 132.0, 50.0, 52.0, turns=0.52, phase_deg=-95.0)},
        ],
        "geosets": [
            {"geo": make_slash_crescent(72.0, 190.0, 185.0, 52.0, 8.0, -4.0, 16.0, 24), "material_id": 0, "bone_id": 1},
            {"geo": make_slash_crescent(112.0, 178.0, 165.0, 58.0, -5.0, 4.0, 8.0, 22), "material_id": 0, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.24, 0.78, 1.0), "alpha": [(0, 0.0), (90, 0.94), (466, 0.76), (700, 0.0)]},
            {"geoset_id": 1, "color": (0.76, 0.96, 1.0), "alpha": [(0, 0.0), (90, 0.85), (420, 0.58), (700, 0.0)]},
        ],
        "ribbons": [
            {"name": "SlashRibOuter", "parent": 2, "pivot": (0, 0, 0), "height_above": 20, "height_below": 20, "alpha": 0.90, "life": 0.22, "rate": 54, "material_id": 1, "color": (0.26, 0.80, 1.0), "visibility": [(0, 0), (20, 1), (320, 1), (360, 0)]},
            {"name": "SlashRibInner", "parent": 3, "pivot": (0, 0, 0), "height_above": 11, "height_below": 11, "alpha": 0.82, "life": 0.20, "rate": 54, "material_id": 1, "color": (0.86, 0.98, 1.0), "visibility": [(0, 0), (20, 1), (320, 1), (360, 0)]},
        ],
        "emitters": [
            {"name": "SlashSparks", "parent": 2, "pivot": (0, 0, 0), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 1.05, "speed": 310, "lat": 48, "grav": 90, "life": 0.42, "rate": [(0, 0), (20, 95), (280, 44), (350, 0)], "l": 16, "w": 16, "c1": (0.96, 1.0, 1.0), "c2": (0.34, 0.86, 1.0), "c3": (0.14, 0.40, 1.0), "alpha": (255, 210, 0), "scale": (15, 10, 3)},
            {"name": "SlashMist", "parent": 2, "pivot": (0, 0, 0), "tex_id": 7, "rows": 4, "cols": 4, "speed": 105, "lat": 55, "grav": -20, "life": 0.45, "rate": [(0, 0), (20, 36), (280, 18), (350, 0)], "l": 18, "w": 18, "c1": (0.72, 0.96, 1.0), "c2": (0.24, 0.72, 1.0), "c3": (0.10, 0.30, 0.88), "alpha": (145, 95, 0), "scale": (24, 46, 62)},
        ],
    }, 240.0))

    # 6) VfxSlashCross (鲜明双交叉 X 斩：双交错 3D 弧刃 + 弧形流光带 + 中心交汇星爆，无多余底圆)
    specs.append(("common/models/VfxSlashCross.mdx", {
        "name": "VfxSlashCross",
        "bounds_radius": 340.0,
        "preview_ortho": 255.0,
        "sequences": [("Birth", 0, 166, True), ("Stand", 200, 466, False), ("Death", 500, 733, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 0.95), (440, 0.76), (733, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.90},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (90, 0.95), (340, 0.55), (600, 0.0)]},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "CrossA", "parent": 0, "pivot": (0, 0, 64), "rot": [(0, 38, 28, -40), (180, 38, 28, 18), (480, 38, 28, 36)], "scl": [(0, 0.45), (140, 1.15), (466, 1.24)]},
            {"name": "CrossB", "parent": 0, "pivot": (0, 0, 64), "rot": [(0, 38, -28, 140), (200, 38, -28, 198), (500, 38, -28, 216)], "scl": [(0, 0.45), (150, 1.15), (480, 1.24)]},
            {"name": "RibArcA", "parent": 1, "pivot": (0, 0, 0), "trn": make_orbit_keys(20, 360, 165.0, 64.0, 64.0, turns=0.45, phase_deg=-80.0)},
            {"name": "RibArcB", "parent": 2, "pivot": (0, 0, 0), "trn": make_orbit_keys(25, 365, 165.0, 64.0, 64.0, turns=-0.45, phase_deg=80.0)},
        ],
        "geosets": [
            {"geo": make_slash_crescent(68.0, 192.0, 175.0, 64.0, 0.0, 0.0, 14.0, 22), "material_id": 0, "bone_id": 1},
            {"geo": make_slash_crescent(68.0, 192.0, 175.0, 64.0, 0.0, 0.0, 14.0, 22), "material_id": 0, "bone_id": 2},
            {"geo": make_crossed_planes(105.0, 105.0, 64.0, 2), "material_id": 2, "bone_id": 0},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.24, 0.86, 1.0), "alpha": [(0, 0.0), (80, 0.96), (466, 0.78), (733, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.78, 0.24), "alpha": [(0, 0.0), (100, 0.96), (466, 0.78), (733, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.96, 0.80), "alpha": [(0, 0.0), (90, 0.95), (360, 0.45), (600, 0.0)]},
        ],
        "ribbons": [
            {"name": "CrossRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.90, "life": 0.22, "rate": 54, "material_id": 1, "color": (0.28, 0.90, 1.0), "visibility": [(0, 0), (20, 1), (340, 1), (370, 0)]},
            {"name": "CrossRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.90, "life": 0.22, "rate": 54, "material_id": 1, "color": (1.0, 0.80, 0.24), "visibility": [(0, 0), (40, 1), (360, 1), (390, 0)]},
        ],
        "emitters": [
            {"name": "CrossSparks", "parent": 0, "pivot": (0, 0, 64), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 1.05, "speed": 390, "lat": 78, "grav": 130, "life": 0.46, "rate": [(0, 115), (180, 44), (320, 0)], "l": 30, "w": 30, "c1": (1.0, 1.0, 0.92), "c2": (0.34, 0.90, 1.0), "c3": (1.0, 0.72, 0.18), "alpha": (255, 225, 0), "scale": (17, 11, 4)},
        ],
    }, 250.0))

    # 7) VfxSlashHeavyCleave (重劈猩红烈焰宽斩：明显更宽厚、深红炽金焰光)
    specs.append(("common/models/VfxSlashHeavyCleave.mdx", {
        "name": "VfxSlashHeavyCleave",
        "bounds_radius": 360.0,
        "preview_ortho": 270.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 533, False), ("Death", 566, 833, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (130, 0.78), (533, 0.50), (833, 0.0)]},
            {"tex_id": 11, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (110, 0.92), (500, 0.74), (833, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 0.90), (480, 0.68), (833, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.90},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "HeavyArc", "parent": 0, "pivot": (0, 0, 52), "rot": [(0, 12, -8, -68), (200, 12, -8, 18), (533, 12, -8, 45)], "scl": [(0, 0.48), (180, 1.18), (533, 1.32)]},
            {"name": "TipOuter", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(25, 380, 208.0, 56.0, 48.0, turns=0.58, phase_deg=-105.0)},
            {"name": "TipInner", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(25, 380, 146.0, 48.0, 42.0, turns=0.58, phase_deg=-105.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(198.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": make_slash_crescent(68.0, 224.0, 218.0, 50.0, 10.0, -6.0, 24.0, 26), "material_id": 1, "bone_id": 1},
            {"geo": make_slash_crescent(118.0, 210.0, 195.0, 58.0, 4.0, -3.0, 16.0, 24), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (130, 0.80), (533, 0.50), (833, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.18, 0.06), "alpha": [(0, 0.0), (100, 0.96), (533, 0.78), (833, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.68, 0.18), "alpha": [(0, 0.0), (100, 0.90), (480, 0.66), (833, 0.0)]},
        ],
        "ribbons": [
            {"name": "CleaveRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 26, "height_below": 22, "alpha": 0.90, "life": 0.28, "rate": 54, "material_id": 3, "color": (1.0, 0.18, 0.06), "visibility": [(0, 0), (25, 1), (360, 1), (390, 0)]},
            {"name": "CleaveRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 15, "height_below": 13, "alpha": 0.85, "life": 0.24, "rate": 54, "material_id": 3, "color": (1.0, 0.76, 0.20), "visibility": [(0, 0), (25, 1), (360, 1), (390, 0)]},
        ],
        "emitters": [
            {"name": "CleaveSmoke", "parent": 2, "pivot": (0, 0, 0), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 115, "lat": 65, "grav": -35, "life": 0.62, "rate": [(0, 0), (30, 48), (320, 22), (400, 0)], "l": 26, "w": 26, "c1": (0.30, 0.14, 0.14), "c2": (0.18, 0.10, 0.10), "c3": (0.09, 0.07, 0.07), "alpha": (175, 130, 0), "scale": (38, 66, 92)},
            {"name": "CleaveFlames", "parent": 2, "pivot": (0, 0, 0), "tex_id": 7, "rows": 4, "cols": 4, "speed": 140, "lat": 55, "grav": -65, "life": 0.50, "rate": [(0, 0), (30, 56), (320, 26), (400, 0)], "l": 24, "w": 24, "c1": (1.0, 0.84, 0.36), "c2": (1.0, 0.26, 0.06), "c3": (0.72, 0.06, 0.04), "alpha": (210, 150, 0), "scale": (30, 54, 76)},
            {"name": "CleaveSparks", "parent": 2, "pivot": (0, 0, 0), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 1.15, "speed": 390, "lat": 60, "grav": 220, "life": 0.52, "rate": [(0, 0), (25, 115), (320, 44), (400, 0)], "l": 20, "w": 20, "c1": (1.0, 0.96, 0.72), "c2": (1.0, 0.44, 0.08), "c3": (0.90, 0.10, 0.04), "alpha": (255, 220, 0), "scale": (18, 11, 4)},
        ],
    }, 280.0))

    # 8) VfxSpellFireBurst (深熔岩炽焰爆震：多层次赤红->橙焰->金核，收紧环绕火鞭无杂线)
    specs.append(("common/models/VfxSpellFireBurst.mdx", {
        "name": "VfxSpellFireBurst",
        "bounds_radius": 420.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 666, False), ("Death", 700, 1000, True)],
        "textures": COMMON_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (1000, 0.0, -2.0, 0.0)]],
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (120, 0.84), (666, 0.60), (1000, 0.0)]},
            {"tex_id": 11, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": [(0, 0.0), (110, 0.86), (620, 0.68), (1000, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (130, 0.82), (650, 0.64), (1000, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.85},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "FireDome", "parent": 0, "pivot": (0, 0, 10), "rot": [(0, 0, 0, 0), (1000, 0, 0, 140)], "scl": [(0, 0.22), (180, 1.05), (666, 1.35), (1000, 1.48)]},
            {"name": "FireRing", "parent": 0, "pivot": (0, 0, 0), "rot": [(0, 0, 0, 0), (1000, 0, 0, -180)], "scl": [(0, 0.25), (200, 1.02), (666, 1.24), (1000, 0.65)]},
            {"name": "WhipA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 660, 138.0, 18.0, 126.0, turns=1.25, phase_deg=0.0)},
            {"name": "WhipB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 660, 138.0, 18.0, 126.0, turns=1.25, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(215.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": make_dome_shell(142.0, 114.0, 8.0, 20, 5), "material_id": 1, "bone_id": 1},
            {"geo": make_energy_ring(108.0, 190.0, 12.0, 32.0, 32, True), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (120, 0.84), (666, 0.60), (1000, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.44, 0.08), "alpha": [(0, 0.0), (110, 0.88), (666, 0.70), (1000, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.34, 0.06), "alpha": [(0, 0.0), (130, 0.86), (666, 0.66), (1000, 0.0)]},
        ],
        "ribbons": [
            {"name": "FireWhipA", "parent": 3, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.84, "life": 0.28, "rate": 52, "material_id": 3, "color": (1.0, 0.36, 0.06), "visibility": [(0, 0), (40, 1), (620, 1), (680, 0)]},
            {"name": "FireWhipB", "parent": 4, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.84, "life": 0.28, "rate": 52, "material_id": 3, "color": (1.0, 0.72, 0.16), "visibility": [(0, 0), (40, 1), (620, 1), (680, 0)]},
        ],
        "emitters": [
            {"name": "FireSmoke4x4", "parent": 0, "pivot": (0, 0, 26), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 185, "lat": 62, "grav": -65, "life": 0.82, "rate": [(0, 62), (240, 32), (480, 0)], "l": 95, "w": 95, "c1": (0.28, 0.18, 0.14), "c2": (0.16, 0.12, 0.10), "c3": (0.08, 0.08, 0.08), "alpha": (185, 135, 0), "scale": (52, 88, 124)},
            {"name": "FireCloud4x4", "parent": 0, "pivot": (0, 0, 22), "tex_id": 7, "rows": 4, "cols": 4, "speed": 215, "lat": 55, "grav": -95, "life": 0.68, "rate": [(0, 76), (240, 40), (520, 0)], "l": 80, "w": 80, "c1": (1.0, 0.82, 0.34), "c2": (1.0, 0.30, 0.06), "c3": (0.72, 0.06, 0.02), "alpha": (210, 165, 0), "scale": (44, 78, 108)},
            {"name": "FireRingXY", "parent": 0, "pivot": (0, 0, 16), "tex_id": 2, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.56, "squirt": True, "rate": [(0, 2), (60, 0)], "l": 1, "w": 1, "c1": (1.0, 0.84, 0.38), "c2": (1.0, 0.36, 0.06), "c3": (0.75, 0.08, 0.02), "alpha": (210, 150, 0), "scale": (70, 240, 350)},
            {"name": "FireSparks", "parent": 0, "pivot": (0, 0, 32), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 1.0, "speed": 430, "lat": 65, "grav": 280, "life": 0.62, "rate": [(0, 120), (220, 45), (420, 0)], "l": 56, "w": 56, "c1": (1.0, 0.96, 0.70), "c2": (1.0, 0.54, 0.12), "c3": (0.95, 0.14, 0.03), "alpha": (250, 215, 0), "scale": (18, 12, 4)},
        ],
    }, 340.0))

    # 9) VfxSpellFrostNova (极寒冰川青蓝冰晶新星)
    specs.append(("common/models/VfxSpellFrostNova.mdx", {
        "name": "VfxSpellFrostNova",
        "bounds_radius": 420.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 233, True), ("Stand", 266, 800, False), ("Death", 833, 1133, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (160, 0.84), (800, 0.74), (1133, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.92), (800, 0.82), (1133, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.86},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "FrostRune", "parent": 0, "pivot": (0, 0, 12), "rot": [(0, 0, 0, 0), (1133, 0, 0, 120)], "scl": [(0, 0.22), (220, 1.06), (800, 1.28), (1133, 1.36)]},
            {"name": "IceCrown", "parent": 0, "pivot": (0, 0, 4), "rot": [(0, 0, 0, 0), (1133, 0, 0, -45)], "scl": [(0, 0.4, 0.4, 0.08), (210, 1.05, 1.05, 1.15), (800, 1.12, 1.12, 1.0), (1133, 1.15, 1.15, 0.15)]},
            {"name": "FrostOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(80, 820, 172.0, 24.0, 96.0, turns=1.25, phase_deg=0.0)},
            {"name": "FrostOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(80, 820, 172.0, 24.0, 96.0, turns=1.25, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_energy_ring(88.0, 198.0, 10.0, 26.0, 32, True), "material_id": 0, "bone_id": 1},
            {"geo": merge_meshes([make_crystal_crown(10, 126.0, 92.0, 158.0, 4.0), make_crystal_crown(6, 72.0, 56.0, 95.0, 4.0)]), "material_id": 1, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.16, 0.68, 1.0), "alpha": [(0, 0.0), (160, 0.88), (800, 0.80), (1133, 0.0)]},
            {"geoset_id": 1, "color": (0.34, 0.84, 1.0), "alpha": [(0, 0.0), (180, 0.94), (800, 0.86), (1133, 0.0)]},
        ],
        "ribbons": [
            {"name": "FrostRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.85, "life": 0.34, "rate": 48, "material_id": 2, "color": (0.28, 0.80, 1.0), "visibility": [(0, 0), (80, 1), (780, 1), (830, 0)]},
            {"name": "FrostRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.80, "life": 0.34, "rate": 48, "material_id": 2, "color": (0.72, 0.95, 1.0), "visibility": [(0, 0), (80, 1), (780, 1), (830, 0)]},
        ],
        "emitters": [
            {"name": "FrostMist4x4", "parent": 0, "pivot": (0, 0, 24), "tex_id": 7, "rows": 4, "cols": 4, "speed": 185, "lat": 68, "grav": 25, "life": 0.85, "rate": [(0, 74), (300, 38), (640, 0)], "l": 125, "w": 125, "c1": (0.78, 0.96, 1.0), "c2": (0.24, 0.74, 1.0), "c3": (0.10, 0.34, 0.92), "alpha": (195, 150, 0), "scale": (44, 80, 114)},
            {"name": "FrostShockXY", "parent": 0, "pivot": (0, 0, 16), "tex_id": 2, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.62, "squirt": True, "rate": [(0, 2), (60, 0)], "l": 1, "w": 1, "c1": (0.86, 0.98, 1.0), "c2": (0.28, 0.80, 1.0), "c3": (0.10, 0.38, 0.95), "alpha": (215, 155, 0), "scale": (65, 255, 375)},
            {"name": "IceSparks", "parent": 0, "pivot": (0, 0, 38), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.80, "speed": 350, "lat": 72, "grav": 180, "life": 0.68, "rate": [(0, 105), (280, 48), (560, 0)], "l": 95, "w": 95, "c1": (0.96, 1.0, 1.0), "c2": (0.42, 0.88, 1.0), "c3": (0.18, 0.50, 1.0), "alpha": (250, 210, 0), "scale": (16, 11, 4)},
        ],
    }, 420.0))

    # 10) VfxSpellArcaneOrb (悬浮 3D 秘法星璇宝珠：3 倾斜星环 + 紫洋红能量核 + 3 螺旋丝带，无平面底法阵)
    specs.append(("common/models/VfxSpellArcaneOrb.mdx", {
        "name": "VfxSpellArcaneOrb",
        "bounds_radius": 340.0,
        "preview_ortho": 250.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 1233, False), ("Death", 1266, 1600, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.86), (1233, 0.86), (1600, 0.0)]},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.92), (1233, 0.92), (1600, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.86},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "GyroA", "parent": 0, "pivot": (0, 0, 96), "rot": [(0, 48, 0, 0), (800, 48, 180, 180), (1600, 48, 360, 360)], "scl": [(0, 0.2), (200, 1.0), (1233, 1.05), (1600, 0.2)]},
            {"name": "GyroB", "parent": 0, "pivot": (0, 0, 96), "rot": [(0, -52, 32, 0), (800, -52, 32, -240), (1600, -52, 32, -480)], "scl": [(0, 0.2), (200, 1.0), (1233, 1.0), (1600, 0.2)]},
            {"name": "CoreSpin", "parent": 0, "pivot": (0, 0, 96), "rot": [(0, 0, 0, 0), (800, 0, 0, 180), (1600, 0, 0, 360)], "scl": [(0, 0.2), (200, 1.0), (1233, 1.08), (1600, 0.2)]},
            {"name": "OrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1260, 116.0, 52.0, 144.0, turns=2.0, phase_deg=0.0)},
            {"name": "OrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1260, 116.0, 144.0, 52.0, turns=2.0, phase_deg=120.0)},
            {"name": "OrbC", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1260, 94.0, 96.0, 96.0, turns=-2.0, phase_deg=240.0)},
        ],
        "geosets": [
            {"geo": make_energy_ring(76.0, 124.0, 96.0, 96.0, 32, True), "material_id": 0, "bone_id": 1},
            {"geo": make_energy_ring(84.0, 134.0, 96.0, 96.0, 32, True), "material_id": 0, "bone_id": 2},
            {"geo": make_crossed_planes(102.0, 102.0, 96.0, 3), "material_id": 1, "bone_id": 3},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.68, 0.24, 1.0), "alpha": [(0, 0.0), (180, 0.92), (1233, 0.92), (1600, 0.0)]},
            {"geoset_id": 1, "color": (0.94, 0.36, 1.0), "alpha": [(0, 0.0), (180, 0.88), (1233, 0.88), (1600, 0.0)]},
            {"geoset_id": 2, "color": (0.86, 0.56, 1.0), "alpha": [(0, 0.0), (180, 0.95), (1233, 0.95), (1600, 0.0)]},
        ],
        "ribbons": [
            {"name": "ArcRibA", "parent": 4, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.86, "life": 0.34, "rate": 48, "material_id": 2, "color": (0.76, 0.28, 1.0), "visibility": [(0, 0), (200, 1), (1230, 1), (1270, 0)]},
            {"name": "ArcRibB", "parent": 5, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.82, "life": 0.34, "rate": 48, "material_id": 2, "color": (0.36, 0.78, 1.0), "visibility": [(0, 0), (200, 1), (1230, 1), (1270, 0)]},
            {"name": "ArcRibC", "parent": 6, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.84, "life": 0.30, "rate": 46, "material_id": 2, "color": (1.0, 0.44, 0.94), "visibility": [(0, 0), (200, 1), (1230, 1), (1270, 0)]},
        ],
        "emitters": [
            {"name": "ArcNebula", "parent": 0, "pivot": (0, 0, 96), "tex_id": 7, "rows": 4, "cols": 4, "speed": 90, "lat": 180, "grav": 0, "life": 0.78, "rate": [(0, 0), (180, 26), (1230, 26), (1280, 0)], "l": 50, "w": 50, "c1": (0.96, 0.74, 1.0), "c2": (0.68, 0.24, 1.0), "c3": (0.24, 0.14, 0.90), "alpha": (185, 135, 0), "scale": (32, 58, 82)},
            {"name": "ArcSparks", "parent": 0, "pivot": (0, 0, 96), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.75, "speed": 215, "lat": 180, "grav": 0, "life": 0.58, "rate": [(0, 0), (180, 38), (1230, 38), (1280, 0)], "l": 60, "w": 60, "c1": (1.0, 0.92, 1.0), "c2": (0.82, 0.38, 1.0), "c3": (0.36, 0.68, 1.0), "alpha": (250, 210, 0), "scale": (15, 10, 4)},
        ],
    }, 760.0))

    # 11) VfxSpellHolyAura (圣盾壁垒 / 霍克暖金圣光领域：顶部丝滑渐隐无锯齿截断)
    specs.append(("common/models/VfxSpellHolyAura.mdx", {
        "name": "VfxSpellHolyAura",
        "bounds_radius": 400.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 233, True), ("Stand", 266, 1466, False), ("Death", 1500, 1766, True)],
        "textures": COMMON_TEXS,
        "materials": [
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (200, 0.82), (1466, 0.78), (1766, 0.0)]},
            {"tex_id": 12, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (220, 0.80), (1466, 0.76), (1766, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.85},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "HolyMandala", "parent": 0, "pivot": (0, 0, 12), "rot": [(0, 0, 0, 0), (880, 0, 0, 120), (1766, 0, 0, 240)], "scl": [(0, 0.25), (233, 1.05), (1466, 1.08), (1766, 0.40)]},
            {"name": "LightCathedral", "parent": 0, "pivot": (0, 0, 0), "rot": [(0, 0, 0, 0), (1766, 0, 0, -180)], "scl": [(0, 0.3, 0.3, 0.1), (240, 1.0, 1.0, 1.0), (1466, 1.05, 1.05, 1.05), (1766, 0.3, 0.3, 0.2)]},
            {"name": "HelixA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(220, 1480, 146.0, 18.0, 225.0, turns=1.75, phase_deg=0.0)},
            {"name": "HelixB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(220, 1480, 146.0, 18.0, 225.0, turns=1.75, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(198.0, 12.0), "material_id": 0, "bone_id": 1},
            {"geo": merge_meshes([make_beam_cylinder(148.0, 114.0, 8.0, 245.0, 24, 36.0, 2.0), make_beam_cylinder(86.0, 62.0, 8.0, 285.0, 20, -36.0, 2.0)]), "material_id": 1, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.0, 0.78, 0.22), "alpha": [(0, 0.0), (200, 0.88), (1466, 0.84), (1766, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.84, 0.32), "alpha": [(0, 0.0), (220, 0.82), (1466, 0.78), (1766, 0.0)]},
        ],
        "ribbons": [
            {"name": "HolyRibA", "parent": 3, "pivot": (0, 0, 0), "height_above": 15, "height_below": 15, "alpha": 0.84, "life": 0.40, "rate": 48, "material_id": 2, "color": (1.0, 0.82, 0.24), "visibility": [(0, 0), (220, 1), (1440, 1), (1490, 0)]},
            {"name": "HolyRibB", "parent": 4, "pivot": (0, 0, 0), "height_above": 15, "height_below": 15, "alpha": 0.80, "life": 0.40, "rate": 48, "material_id": 2, "color": (1.0, 0.92, 0.48), "visibility": [(0, 0), (220, 1), (1440, 1), (1490, 0)]},
        ],
        "emitters": [
            {"name": "HolyMist", "parent": 0, "pivot": (0, 0, 26), "tex_id": 7, "rows": 4, "cols": 4, "speed": 130, "lat": 24, "grav": -45, "life": 1.05, "rate": [(0, 0), (200, 22), (1440, 22), (1500, 0)], "l": 170, "w": 170, "c1": (1.0, 0.94, 0.64), "c2": (1.0, 0.78, 0.20), "c3": (0.92, 0.52, 0.08), "alpha": (165, 120, 0), "scale": (40, 68, 96)},
            {"name": "HolySparks", "parent": 0, "pivot": (0, 0, 20), "tex_id": 9, "head_or_tail": "Tail", "tail_length": 0.80, "speed": 210, "lat": 18, "grav": -60, "life": 0.95, "rate": [(0, 0), (200, 34), (1440, 34), (1500, 0)], "l": 190, "w": 190, "c1": (1.0, 0.98, 0.82), "c2": (1.0, 0.84, 0.28), "c3": (1.0, 0.64, 0.12), "alpha": (250, 215, 0), "scale": (16, 11, 4)},
        ],
    }, 850.0))

    return specs


# ---------------------------------------------------------------------------
# 2. 五大元素 11 特效模型规格（平滑圆轨 RIBB + 高辨识度冰/水/雷区隔 + 放大头顶印记）
# ---------------------------------------------------------------------------
ELEM_PALETTES = {
    "Fire":    {"tex": r"elements\textures\ElemFire.blp",    "c1": (1.0, 0.94, 0.66), "c2": (1.0, 0.42, 0.08), "c3": (0.85, 0.10, 0.04)},
    "Frost":   {"tex": r"elements\textures\ElemFrost.blp",   "c1": (0.94, 0.99, 1.0), "c2": (0.64, 0.93, 1.0), "c3": (0.34, 0.72, 1.0)},
    "Water":   {"tex": r"elements\textures\ElemWater.blp",   "c1": (0.48, 0.95, 1.0), "c2": (0.06, 0.62, 0.96), "c3": (0.04, 0.28, 0.82)},
    "Thunder": {"tex": r"elements\textures\ElemThunder.blp", "c1": (0.92, 0.98, 1.0), "c2": (0.50, 0.72, 1.0), "c3": (0.58, 0.28, 1.0)},
    "Light":   {"tex": r"elements\textures\ElemLight.blp",   "c1": (1.0, 0.98, 0.84), "c2": (1.0, 0.82, 0.26), "c3": (1.0, 0.54, 0.08)},
}


def build_element_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    for ename, pal in ELEM_PALETTES.items():
        etexs = [
            pal["tex"],                         # 0 Element emblem
            r"elements\textures\ElemRibbon.blp",    # 1 Ribbon
            r"elements\textures\ElemCloud4x4.blp",  # 2 4x4 energy wisp
            r"elements\textures\ElemSpark.blp",     # 3 Spark
        ]
        # ElementEnchant* (周身丝滑双螺旋附着光环)
        specs.append((f"elements/models/ElementEnchant{ename}.mdx", {
            "name": f"ElementEnchant{ename}",
            "bounds_radius": 240.0,
            "preview_ortho": 180.0,
            "sequences": [("Birth", 0, 200, True), ("Stand", 233, 1200, False), ("Death", 1233, 1500, True)],
            "textures": etexs,
            "materials": [
                {"tex_id": 0, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.90), (1200, 0.90), (1500, 0.0)]},
                {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.76},
            ],
            "bones": [
                {"name": "Root", "pivot": (0, 0, 0)},
                {"name": "AuraRing", "parent": 0, "pivot": (0, 0, 46), "rot": make_spin_keys_z(0, 1500, 1.0), "scl": [(0, 0.25), (200, 1.0), (1200, 1.05), (1500, 0.25)]},
                {"name": "RibOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1230, 58.0, 22.0, 96.0, turns=1.8, phase_deg=0.0)},
                {"name": "RibOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1230, 58.0, 96.0, 22.0, turns=1.8, phase_deg=180.0)},
            ],
            "geosets": [
                {"geo": make_energy_ring(34.0, 72.0, 36.0, 52.0, 28, True), "material_id": 0, "bone_id": 1},
                {"geo": make_beam_cylinder(48.0, 36.0, 16.0, 92.0, 20, 50.0, 2.0), "material_id": 0, "bone_id": 1},
            ],
            "geoset_anims": [
                {"geoset_id": 0, "color": pal["c2"], "alpha": [(0, 0.0), (180, 0.94), (1200, 0.94), (1500, 0.0)]},
                {"geoset_id": 1, "color": pal["c1"], "alpha": [(0, 0.0), (180, 0.72), (1200, 0.72), (1500, 0.0)]},
            ],
            "ribbons": [
                {"name": f"EnchRibA_{ename}", "parent": 2, "pivot": (0, 0, 0), "height_above": 9, "height_below": 9, "alpha": 0.76, "life": 0.34, "rate": 46, "material_id": 1, "color": pal["c2"], "visibility": [(0, 0), (200, 1), (1200, 1), (1240, 0)]},
                {"name": f"EnchRibB_{ename}", "parent": 3, "pivot": (0, 0, 0), "height_above": 9, "height_below": 9, "alpha": 0.70, "life": 0.34, "rate": 46, "material_id": 1, "color": pal["c1"], "visibility": [(0, 0), (200, 1), (1200, 1), (1240, 0)]},
            ],
            "emitters": [
                {"name": f"EnchCloud_{ename}", "parent": 0, "pivot": (0, 0, 48), "tex_id": 2, "rows": 4, "cols": 4, "speed": 64, "lat": 48, "grav": -35, "life": 0.72, "rate": [(0, 0), (180, 20), (1200, 20), (1240, 0)], "l": 56, "w": 56, "c1": pal["c1"], "c2": pal["c2"], "c3": pal["c3"], "alpha": (190, 140, 0), "scale": (22, 40, 56)},
                {"name": f"EnchSpark_{ename}", "parent": 0, "pivot": (0, 0, 46), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.80 if ename == "Thunder" else 0.65, "speed": 155 if ename == "Thunder" else 125, "lat": 72, "grav": -40, "life": 0.56, "rate": [(0, 0), (180, 32 if ename == "Thunder" else 22), (1200, 32 if ename == "Thunder" else 22), (1240, 0)], "l": 64, "w": 64, "c1": pal["c1"], "c2": pal["c2"], "c3": pal["c3"], "alpha": (255, 215, 0), "scale": (12, 8, 3)},
            ],
        }, 720.0))

        # ElementMark* (立体浮空八角菱晶 + 水平柔光元素符文环 + 柔光光晕，彻底消灭交叉纸片陀螺仪！)
        specs.append((f"elements/models/ElementMark{ename}.mdx", {
            "name": f"ElementMark{ename}",
            "bounds_radius": 220.0,
            "preview_ortho": 165.0,
            "sequences": [("Birth", 0, 200, True), ("Stand", 233, 1200, False), ("Death", 1233, 1500, True)],
            "textures": etexs,
            "materials": [
                {"tex_id": 0, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (160, 0.94), (1200, 0.94), (1500, 0.0)]},
                {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.78},
            ],
            "bones": [
                {"name": "Root", "pivot": (0, 0, 0)},
                {"name": "CrestSpin", "parent": 0, "pivot": (0, 0, 52), "rot": make_spin_keys_z(0, 1500, 1.0), "trn": [(0, 0, 0, 0), (720, 0, 0, 10), (1440, 0, 0, 0)], "scl": [(0, 0.2), (180, 1.04), (1200, 1.02), (1500, 0.2)]},
                {"name": "MarkHaloOrb", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1230, 50.0, 42.0, 52.0, turns=2.0, phase_deg=0.0)},
            ],
            "geosets": [
                {"geo": make_crystal_gem(16.0, 26.0, 22.0, 62.0, segs=8), "material_id": 0, "bone_id": 1},
                {"geo": make_quad_xy(48.0, 36.0), "material_id": 0, "bone_id": 1},
                {"geo": make_energy_ring(30.0, 52.0, 38.0, 42.0, 32, True), "material_id": 0, "bone_id": 1},
            ],
            "geoset_anims": [
                {"geoset_id": 0, "color": pal["c1"], "alpha": [(0, 0.0), (160, 0.96), (1200, 0.96), (1500, 0.0)]},
                {"geoset_id": 1, "color": pal["c1"], "alpha": [(0, 0.0), (160, 0.88), (1200, 0.88), (1500, 0.0)]},
                {"geoset_id": 2, "color": pal["c2"], "alpha": [(0, 0.0), (160, 0.86), (1200, 0.86), (1500, 0.0)]},
            ],
            "ribbons": [
                {"name": f"MarkRib_{ename}", "parent": 2, "pivot": (0, 0, 0), "height_above": 6, "height_below": 6, "alpha": 0.74, "life": 0.28, "rate": 46, "material_id": 1, "color": pal["c2"], "visibility": [(0, 0), (200, 1), (1200, 1), (1240, 0)]},
            ],
            "emitters": [
                {"name": f"MarkAuraGlow_{ename}", "parent": 0, "pivot": (0, 0, 62), "tex_id": 3, "head_or_tail": "Head", "speed": 10, "lat": 180, "grav": 0, "life": 0.45, "rate": [(0, 0), (180, 8), (1200, 8), (1240, 0)], "l": 14, "w": 14, "c1": pal["c1"], "c2": pal["c2"], "c3": pal["c3"], "alpha": (165, 110, 0), "scale": (42, 62, 74)},
                {"name": f"MarkSpark_{ename}", "parent": 0, "pivot": (0, 0, 52), "tex_id": 3, "head_or_tail": "Tail" if ename == "Thunder" else "Head", "tail_length": 0.85, "speed": 115 if ename == "Thunder" else 70, "lat": 120, "grav": -25, "life": 0.52, "rate": [(0, 0), (180, 22), (1200, 22), (1240, 0)], "l": 44, "w": 44, "c1": pal["c1"], "c2": pal["c2"], "c3": pal["c3"], "alpha": (245, 200, 0), "scale": (13, 9, 3)},
            ],
        }, 720.0))

    # ElementReactBurst (五星元素反应高光大爆发)
    react_texs = [
        r"common\textures\CommonScorch.blp",     # 0 Blend contrast
        r"elements\textures\ElemReactRing.blp",  # 1 Prismatic ring
        r"elements\textures\ElemLight.blp",      # 2 Star flare
        r"elements\textures\ElemRibbon.blp",     # 3 Ribbon
        r"elements\textures\ElemCloud4x4.blp",   # 4 4x4 energy burst
        r"elements\textures\ElemSpark.blp",      # 5 Spark
    ]
    specs.append(("elements/models/ElementReactBurst.mdx", {
        "name": "ElementReactBurst",
        "bounds_radius": 380.0,
        "preview_ortho": 275.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 500, False), ("Death", 533, 800, True)],
        "textures": react_texs,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (110, 0.72), (500, 0.45), (800, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 1.0), (480, 0.80), (800, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (90, 1.0), (440, 0.65), (800, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "ReactRing", "parent": 0, "pivot": (0, 0, 22), "rot": [(0, 0, 0, 0), (800, 0, 0, 160)], "scl": [(0, 0.22), (180, 1.08), (500, 1.48), (800, 1.65)]},
            {"name": "ReactStar", "parent": 0, "pivot": (0, 0, 74), "rot": [(0, 0, 0, 0), (800, 0, 0, -190)], "scl": [(0, 0.25), (160, 1.25), (500, 0.92), (800, 0.25)]},
            {"name": "Arc1", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(30, 520, 155.0, 20.0, 175.0, turns=1.1, phase_deg=0.0, steps=10)},
            {"name": "Arc2", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(30, 520, 155.0, 20.0, 175.0, turns=1.1, phase_deg=120.0, steps=10)},
            {"name": "Arc3", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(30, 520, 155.0, 20.0, 175.0, turns=1.1, phase_deg=240.0, steps=10)},
        ],
        "geosets": [
            {"geo": make_quad_xy(190.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": make_energy_ring(76.0, 168.0, 14.0, 44.0, 32, True), "material_id": 1, "bone_id": 1},
            {"geo": make_crystal_gem(34.0, 72.0, 48.0, 78.0, segs=10), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (110, 0.72), (500, 0.45), (800, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.88, 0.42), "alpha": [(0, 0.0), (100, 1.0), (500, 0.82), (800, 0.0)]},
            {"geoset_id": 2, "color": (0.88, 0.96, 1.0), "alpha": [(0, 0.0), (90, 1.0), (480, 0.70), (800, 0.0)]},
        ],
        "ribbons": [
            {"name": "ReactRib1", "parent": 3, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "life": 0.26, "rate": 48, "material_id": 3, "color": (1.0, 0.82, 0.30), "visibility": [(0, 0), (30, 1), (490, 1), (530, 0)]},
            {"name": "ReactRib2", "parent": 4, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "life": 0.26, "rate": 48, "material_id": 3, "color": (0.45, 0.94, 1.0), "visibility": [(0, 0), (30, 1), (490, 1), (530, 0)]},
            {"name": "ReactRib3", "parent": 5, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "life": 0.26, "rate": 48, "material_id": 3, "color": (1.0, 0.48, 0.96), "visibility": [(0, 0), (30, 1), (490, 1), (530, 0)]},
        ],
        "emitters": [
            {"name": "ReactCloud", "parent": 0, "pivot": (0, 0, 42), "tex_id": 4, "rows": 4, "cols": 4, "speed": 220, "lat": 72, "grav": -60, "life": 0.62, "rate": [(0, 90), (200, 38), (420, 0)], "l": 64, "w": 64, "c1": (1.0, 1.0, 0.92), "c2": (1.0, 0.78, 0.30), "c3": (0.45, 0.85, 1.0), "alpha": (235, 185, 0), "scale": (40, 74, 102)},
            {"name": "ReactXY", "parent": 0, "pivot": (0, 0, 18), "tex_id": 1, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.52, "squirt": True, "rate": [(0, 2), (50, 0)], "l": 1, "w": 1, "c1": (1.0, 1.0, 0.95), "c2": (1.0, 0.82, 0.32), "c3": (0.55, 0.88, 1.0), "alpha": (250, 180, 0), "scale": (60, 240, 340)},
            {"name": "ReactSparks", "parent": 0, "pivot": (0, 0, 48), "tex_id": 5, "head_or_tail": "Tail", "tail_length": 0.95, "speed": 410, "lat": 85, "grav": 160, "life": 0.54, "rate": [(0, 115), (180, 40), (360, 0)], "l": 42, "w": 42, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.86, 0.36), "c3": (0.46, 0.90, 1.0), "alpha": (255, 225, 0), "scale": (18, 11, 4)},
        ],
    }, 280.0))

    return specs


# ---------------------------------------------------------------------------
# 3. 英雄 & 掉落薄弱 VFX 补强（6 个模型补齐动态 RIBB + 3D 立体网格 + 高级粒子）
# ---------------------------------------------------------------------------
def build_hero_loot_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    # 1) WarlordQuakeRing (补齐 2 条熔岩震荡 RIBB + 3D 立体裂地光环)
    wl_texs = [
        r"warlord\textures\WarlordScorch.blp",   # 0 Blend crater
        r"warlord\textures\WarlordQuake.blp",    # 1 Quake ring
        r"warlord\textures\WarlordSlash.blp",    # 2 Ribbon streak
        r"warlord\textures\WarlordEmber.blp",    # 3 4x4 flame/ember
        r"warlord\textures\WarlordSmoke.blp",    # 4 4x4 dark smoke
        r"warlord\textures\WarlordSpark.blp",    # 5 Spark
    ]
    specs.append(("warlord/models/WarlordQuakeRing.mdx", {
        "name": "WarlordQuakeRing",
        "bounds_radius": 440.0,
        "preview_ortho": 300.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 666, False), ("Death", 700, 1000, True)],
        "textures": wl_texs,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (120, 0.86), (666, 0.62), (1000, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (110, 1.0), (640, 0.80), (1000, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "QuakeRing", "parent": 0, "pivot": (0, 0, 14), "rot": [(0, 0, 0, 0), (1000, 0, 0, 80)], "scl": [(0, 0.25), (200, 1.05), (666, 1.48), (1000, 1.65)]},
            {"name": "SeismicRibA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 680, 210.0, 22.0, 56.0, turns=0.9, phase_deg=0.0, steps=12)},
            {"name": "SeismicRibB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(40, 680, 210.0, 22.0, 56.0, turns=0.9, phase_deg=180.0, steps=12)},
        ],
        "geosets": [
            {"geo": make_quad_xy(230.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": merge_meshes([make_energy_ring(95.0, 195.0, 10.0, 48.0, 24, True), make_crystal_crown(8, 142.0, 52.0, 96.0, 4.0)]), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (120, 0.86), (666, 0.62), (1000, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.56, 0.16), "alpha": [(0, 0.0), (110, 1.0), (666, 0.82), (1000, 0.0)]},
        ],
        "ribbons": [
            {"name": "QuakeRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 22, "height_below": 22, "life": 0.28, "rate": 50, "material_id": 2, "color": (1.0, 0.42, 0.10), "visibility": [(0, 0), (40, 1), (640, 1), (690, 0)]},
            {"name": "QuakeRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 22, "height_below": 22, "life": 0.28, "rate": 50, "material_id": 2, "color": (1.0, 0.84, 0.30), "visibility": [(0, 0), (40, 1), (640, 1), (690, 0)]},
        ],
        "emitters": [
            {"name": "QuakeSmoke", "parent": 0, "pivot": (0, 0, 20), "tex_id": 4, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 210, "lat": 72, "grav": 40, "life": 0.82, "rate": [(0, 68), (220, 36), (480, 0)], "l": 105, "w": 105, "c1": (0.30, 0.20, 0.16), "c2": (0.18, 0.13, 0.11), "c3": (0.09, 0.08, 0.08), "alpha": (190, 135, 0), "scale": (52, 88, 125)},
            {"name": "QuakeFlame", "parent": 0, "pivot": (0, 0, 18), "tex_id": 3, "rows": 4, "cols": 4, "speed": 220, "lat": 62, "grav": -65, "life": 0.65, "rate": [(0, 86), (220, 44), (480, 0)], "l": 95, "w": 95, "c1": (1.0, 0.94, 0.68), "c2": (1.0, 0.38, 0.08), "c3": (0.76, 0.08, 0.04), "alpha": (245, 195, 0), "scale": (42, 76, 108)},
            {"name": "QuakeXY", "parent": 0, "pivot": (0, 0, 14), "tex_id": 1, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.58, "squirt": True, "rate": [(0, 2), (60, 0)], "l": 1, "w": 1, "c1": (1.0, 0.92, 0.60), "c2": (1.0, 0.44, 0.10), "c3": (0.78, 0.12, 0.04), "alpha": (245, 180, 0), "scale": (80, 265, 395)},
            {"name": "QuakeSparks", "parent": 0, "pivot": (0, 0, 26), "tex_id": 5, "head_or_tail": "Tail", "tail_length": 1.0, "speed": 430, "lat": 68, "grav": 290, "life": 0.62, "rate": [(0, 125), (200, 48), (420, 0)], "l": 65, "w": 65, "c1": (1.0, 1.0, 0.85), "c2": (1.0, 0.58, 0.14), "c3": (0.90, 0.14, 0.04), "alpha": (255, 225, 0), "scale": (19, 12, 4)},
        ],
    }, 340.0))

    # 2) WarlordChargePreview (蓄力斩预览：补齐 2 条向中心汇聚的猩红蓄势 RIBB + 双发射器)
    wcp_texs = [
        r"warlord\textures\WarlordScorch.blp",
        r"warlord\textures\WarlordFissure.blp",
        r"warlord\textures\WarlordSlash.blp",
        r"warlord\textures\WarlordSpark.blp",
    ]
    specs.append(("warlord/models/WarlordChargePreview.mdx", {
        "name": "WarlordChargePreview",
        "bounds_radius": 360.0,
        "preview_ortho": 275.0,
        "sequences": [("Birth", 0, 166, True), ("Stand", 200, 1200, False), ("Death", 1233, 1500, True)],
        "textures": wcp_texs,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (1200, 0.0, -2.0, 0.0), (1500, 0.0, -2.5, 0.0)]],
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.72), (1200, 0.72), (1500, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": [(0, 0.0), (140, 0.96), (1200, 0.96), (1500, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "ConeBase", "parent": 0, "pivot": (0, 0, 12), "scl": [(0, 0.35), (166, 1.0), (1200, 1.08), (1500, 0.40)]},
            {"name": "EdgeFlowL", "parent": 0, "pivot": (0, 0, 0), "trn": [(166, 28, 22, 18), (680, 215, 138, 26), (1200, 28, 22, 18)]},
            {"name": "EdgeFlowR", "parent": 0, "pivot": (0, 0, 0), "trn": [(166, 28, -22, 18), (680, 215, -138, 26), (1200, 28, -22, 18)]},
        ],
        "geosets": [
            {"geo": make_cone_fan(16.0, 255.0, 42.0, 6.0, 8.0, 14), "material_id": 0, "bone_id": 0},
            {"geo": make_cone_fan(22.0, 248.0, 38.0, 12.0, 20.0, 14), "material_id": 1, "bone_id": 1},
            {"geo": make_slash_crescent(185.0, 258.0, 82.0, 18.0, 0.0, 0.0, 6.0, 16), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "alpha": [(0, 0.0), (140, 0.72), (1200, 0.72), (1500, 0.0)]},
            {"geoset_id": 1, "color": (1.0, 0.36, 0.12), "alpha": [(0, 0.0), (140, 0.96), (1200, 0.96), (1500, 0.0)]},
            {"geoset_id": 2, "color": (1.0, 0.84, 0.34), "alpha": [(0, 0.0), (160, 1.0), (1200, 1.0), (1500, 0.0)]},
        ],
        "ribbons": [
            {"name": "PrevRibL", "parent": 2, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "life": 0.28, "rate": 46, "material_id": 2, "color": (1.0, 0.36, 0.10), "visibility": [(0, 0), (166, 1), (1180, 1), (1220, 0)]},
            {"name": "PrevRibR", "parent": 3, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "life": 0.28, "rate": 46, "material_id": 2, "color": (1.0, 0.76, 0.24), "visibility": [(0, 0), (166, 1), (1180, 1), (1220, 0)]},
        ],
        "emitters": [
            {"name": "PrevEmbers", "parent": 0, "pivot": (120, 0, 18), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.75, "speed": 175, "lat": 28, "grav": -40, "life": 0.62, "rate": [(0, 0), (166, 38), (1180, 48), (1230, 0)], "l": 160, "w": 160, "c1": (1.0, 0.95, 0.70), "c2": (1.0, 0.40, 0.10), "c3": (0.85, 0.08, 0.04), "alpha": (250, 200, 0), "scale": (14, 9, 3)},
        ],
    }, 640.0))

    # 3) RangerMarkCrest (逐风游侠猎手印记：R=95 -> R=240 + 双环流光 RIBB + 清晰交叉风纹)
    rg_texs = [
        r"ranger\textures\RangerGaleVortex.blp",
        r"ranger\textures\RangerArrowStreak.blp",
        r"ranger\textures\RangerSpark.blp",
    ]
    specs.append(("ranger/models/RangerMarkCrest.mdx", {
        "name": "RangerMarkCrest",
        "bounds_radius": 240.0,
        "preview_ortho": 180.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 233, 1200, False), ("Death", 1233, 1500, True)],
        "textures": rg_texs,
        "materials": [
            {"tex_id": 0, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 1.0), (1200, 1.0), (1500, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "CrestSpin", "parent": 0, "pivot": (0, 0, 48), "rot": [(0, 0, 0, 0), (750, 0, 0, 180), (1500, 0, 0, 360)], "scl": [(0, 0.22), (200, 1.05), (1200, 1.0), (1500, 0.25)]},
            {"name": "OrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1230, 52.0, 42.0, 56.0, turns=2.0, phase_deg=0.0, steps=12)},
            {"name": "OrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1230, 52.0, 56.0, 42.0, turns=-2.0, phase_deg=180.0, steps=12)},
        ],
        "geosets": [
            {"geo": make_crossed_planes(72.0, 72.0, 52.0, 3), "material_id": 0, "bone_id": 1},
            {"geo": make_energy_ring(30.0, 56.0, 42.0, 48.0, 20, True), "material_id": 0, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.62, 1.0, 0.88), "alpha": [(0, 0.0), (180, 1.0), (1200, 1.0), (1500, 0.0)]},
            {"geoset_id": 1, "color": (0.45, 0.92, 1.0), "alpha": [(0, 0.0), (180, 0.92), (1200, 0.92), (1500, 0.0)]},
        ],
        "ribbons": [
            {"name": "MarkRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 9, "height_below": 9, "life": 0.34, "rate": 44, "material_id": 1, "color": (0.50, 1.0, 0.86), "visibility": [(0, 0), (200, 1), (1200, 1), (1240, 0)]},
            {"name": "MarkRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 9, "height_below": 9, "life": 0.34, "rate": 44, "material_id": 1, "color": (0.48, 0.88, 1.0), "visibility": [(0, 0), (200, 1), (1200, 1), (1240, 0)]},
        ],
        "emitters": [
            {"name": "MarkWindSpark", "parent": 0, "pivot": (0, 0, 48), "tex_id": 2, "head_or_tail": "Tail", "tail_length": 0.70, "speed": 120, "lat": 120, "grav": -30, "life": 0.56, "rate": [(0, 0), (180, 24), (1200, 24), (1240, 0)], "l": 44, "w": 44, "c1": (1.0, 1.0, 1.0), "c2": (0.52, 1.0, 0.86), "c3": (0.30, 0.78, 1.0), "alpha": (255, 210, 0), "scale": (12, 8, 3)},
        ],
    }, 700.0))

    # 4..9) LootBeamR1..R6 (全 6 阶饱和稀有度区隔 + 8 段细分平滑光柱 + 0 FM3)
    loot_tiers = [
        (1, 210.0, (0.88, 0.93, 1.0),  (0.70, 0.80, 0.94), (0.48, 0.60, 0.80)),
        (2, 255.0, (0.52, 1.0, 0.68),  (0.10, 0.92, 0.36), (0.04, 0.62, 0.22)),
        (3, 305.0, (0.58, 0.90, 1.0),  (0.14, 0.56, 1.0),  (0.06, 0.30, 0.94)),
        (4, 345.0, (0.86, 0.56, 1.0),  (0.68, 0.22, 1.0),  (0.44, 0.08, 0.86)),
        (5, 390.0, (1.0, 0.94, 0.58),  (1.0, 0.66, 0.12),  (0.88, 0.36, 0.04)),
        (6, 435.0, (1.0, 0.78, 0.68),  (1.0, 0.20, 0.24),  (0.76, 0.06, 0.14)),
    ]
    for tier, height, c1, c2, c3 in loot_tiers:
        ltexs = [
            f"loot\\textures\\LootBeamR{tier}.blp",
            r"loot\textures\LootBeamHalo.blp",
            r"loot\textures\LootBeamSpark.blp",
            r"common\textures\CommonRibbonTrail.blp",
        ]
        bones = [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "PillarSpin", "parent": 0, "pivot": (0, 0, 0), "rot": make_spin_keys_z(0, 2200, 1.0), "scl": [(0, 0.2, 0.2, 0.1), (220, 1.0, 1.0, 1.0), (1860, 1.0, 1.0, 1.0), (2200, 0.2, 0.2, 0.1)]},
            {"name": "HaloSpin", "parent": 0, "pivot": (0, 0, 10), "rot": make_spin_keys_z(0, 2200, -1.0)},
            {"name": "LootRibPivotA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(260, 1860, 38.0 + min(3, tier) * 7.0, 12.0, height * 0.92, turns=1.8, phase_deg=0.0)},
        ]
        if tier >= 3:
            bones.append({"name": "LootRibPivotB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(260, 1860, 56.0, 16.0, height * 0.88, turns=-1.8, phase_deg=180.0)})

        geosets = [
            {"geo": make_beam_cylinder(22.0 + tier * 4.0, 10.0 + tier * 2.0, 4.0, height, 20, 30.0, 2.0), "material_id": 0, "bone_id": 1},
            {"geo": make_energy_ring(26.0, 66.0 + tier * 10.0, 10.0, 18.0, 28, True), "material_id": 1, "bone_id": 2},
        ]
        geoset_anims = [
            {"geoset_id": 0, "color": c2, "alpha": [(0, 0.0), (200, 0.86), (1860, 0.86), (2200, 0.0)]},
            {"geoset_id": 1, "color": c2, "alpha": [(0, 0.0), (200, 0.78), (1860, 0.78), (2200, 0.0)]},
        ]
        if tier >= 2:
            geosets.append({"geo": make_energy_ring(52.0 + tier * 6.0, 82.0 + tier * 10.0, 12.0, 22.0, 32, True), "material_id": 1, "bone_id": 2})
            geoset_anims.append({"geoset_id": 2, "color": c3, "alpha": [(0, 0.0), (200, 0.74), (1860, 0.74), (2200, 0.0)]})

        ribbons = [
            {"name": f"LootRibR{tier}A", "parent": 3, "pivot": (0, 0, 0), "height_above": 7 + tier * 2, "height_below": 7 + tier * 2, "alpha": 0.82, "life": 0.40, "rate": 46, "material_id": 2, "color": c2, "visibility": [(0, 0), (260, 1), (1820, 1), (1870, 0)]},
        ]
        if tier >= 3:
            ribbons.append({"name": f"LootRibR{tier}B", "parent": 4, "pivot": (0, 0, 0), "height_above": 11, "height_below": 11, "alpha": 0.78, "life": 0.40, "rate": 46, "material_id": 2, "color": c1, "visibility": [(0, 0), (260, 1), (1820, 1), (1870, 0)]})

        specs.append((f"loot/models/LootBeamR{tier}.mdx", {
            "name": f"LootBeamR{tier}",
            "bounds_radius": max(290.0, height + 80.0),
            "preview_ortho": 255.0,
            "sequences": [("Birth", 0, 220, True), ("Stand", 260, 1860, False), ("Death", 1900, 2200, True)],
            "textures": ltexs,
            "materials": [
                {"tex_id": 0, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (200, 0.86), (1860, 0.86), (2200, 0.0)]},
                {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (200, 0.76), (1860, 0.76), (2200, 0.0)]},
                {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.84},
            ],
            "bones": bones,
            "geosets": geosets,
            "geoset_anims": geoset_anims,
            "ribbons": ribbons,
            "emitters": [
                {"name": f"LootMoteR{tier}", "parent": 0, "pivot": (0, 0, 18), "tex_id": 2, "head_or_tail": "Tail", "tail_length": 0.80, "speed": 155 + tier * 28, "lat": 16, "grav": -35, "life": 0.95, "rate": [(0, 0), (220, 14 + tier * 10), (1840, 14 + tier * 10), (1900, 0)], "l": 56 + tier * 12, "w": 56 + tier * 12, "c1": c1, "c2": c2, "c3": c3, "alpha": (255, 225, 0), "scale": (12 + tier * 2, 9 + tier, 3)},
                {"name": f"LootGlowR{tier}", "parent": 0, "pivot": (0, 0, 14), "tex_id": 1, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.90, "rate": [(0, 0), (240, 2.0), (1840, 2.0), (1900, 0)], "l": 1, "w": 1, "c1": c2, "c2": c2, "c3": c3, "alpha": (130, 75, 0), "scale": (44, 105 + tier * 18, 150 + tier * 22)},
            ],
        }, 1050.0))

    return specs


# ---------------------------------------------------------------------------
# 渲染预览接触表与双引擎验证
# ---------------------------------------------------------------------------
def load_tex_map(textures: Sequence[object]) -> Dict[str, Image.Image]:
    cache: Dict[str, Image.Image] = {}
    for t in textures:
        path_str = t["path"] if isinstance(t, dict) else str(t)
        if path_str and path_str not in cache:
            p = RES_DIR.joinpath(*path_str.replace("/", "\\").split("\\"))
            cache[path_str] = art.decode_blp1_to_rgba(p)
    return cache


def render_contact_sheet(items: List[Tuple[str, dict, float]], out_png: Path, cols: int = 4, tile: int = 280) -> None:
    rows = math.ceil(len(items) / cols)
    pad = 12
    label_h = 26
    sheet_w = cols * tile + (cols + 1) * pad
    sheet_h = rows * (tile + label_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (16, 19, 25))
    draw = ImageDraw.Draw(canvas)

    # 俯斜 52 度 War3 标准视角相机
    cam = (0.0, -340.0, 410.0, 52.0, 0.0)
    for idx, (rel, spec, peak_ms) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tile + pad)
        y0 = pad + r * (tile + label_h + pad)
        tex_imgs = load_tex_map(spec["textures"])
        frame = codec.render_vfx_frame(spec, tex_imgs, peak_ms, cam, size=tile)
        canvas.paste(frame, (x0, y0))
        draw.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(72, 84, 108), width=1)
        label = Path(rel).stem + f"  (pe2:{len(spec.get('emitters', []))} rib:{len(spec.get('ribbons', []))})"
        draw.text((x0 + 6, y0 + tile + 5), label, fill=(235, 220, 175))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def validate_with_war3_model(mdx_paths: List[Path]) -> None:
    node_check = (
        "const fs=require('fs');"
        "const {parseMDX}=require('./tools/vfx_toolkit/node_modules/war3-model');"
        "for (const p of process.argv.slice(1)) {"
        "  const b=fs.readFileSync(p);"
        "  const m=parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));"
        "  if (m.Version !== 800) throw new Error('Bad version in '+p);"
        "  if (!(m.GeosetAnims && m.GeosetAnims.length > 0)) throw new Error('Missing GEOA in '+p);"
        "}"
        "console.log('[OK] war3-model verified', process.argv.length - 1, 'refurbished MDX800 files.');"
    )
    subprocess.run(["node", "-e", node_check, *[str(p) for p in mdx_paths]], cwd=ROOT, check=True)


def cap_vfx_budget(spec: dict, max_pre2_rate: float = 56.0, max_ribb_rate: int = 32) -> None:
    """War3 1.27a DX9 粒子/条带性能预算护栏：防止高并发团战粒子池溢出掉帧或闪退。"""
    for em in spec.get("emitters", []):
        rate = em.get("rate")
        if isinstance(rate, (int, float)):
            if rate > max_pre2_rate:
                em["rate"] = max_pre2_rate
        elif isinstance(rate, list):
            em["rate"] = [(ms, min(float(v), max_pre2_rate)) for ms, v in rate]
    for rb in spec.get("ribbons", []):
        r = rb.get("rate")
        if isinstance(r, (int, float)) and r > max_ribb_rate:
            rb["rate"] = int(max_ribb_rate)


def main() -> int:
    common_specs = build_common_specs()
    elem_specs = build_element_specs()
    hero_specs = build_hero_loot_specs()
    all_specs = common_specs + elem_specs + hero_specs

    written: List[Path] = []
    for rel, spec, _peak in all_specs:
        cap_vfx_budget(spec)
        _mdl_text, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        assert info["geoset_anims"] >= 1, f"{rel} missing GEOA"
        assert info["emitters"] >= 1, f"{rel} missing PRE2"
        assert info["ribbons"] >= 1, f"{rel} missing RIBB"
        out_path = RES_DIR / rel
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(mdx_bytes)
        written.append(out_path)

    print(f"[OK] vfx_model_forge: compiled & mdx800_codec-verified {len(written)} upgraded VFX MDX models.")
    validate_with_war3_model(written)

    # 同步 imp.ini 并校验全部 62 个资源路径闭合
    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    rc = check_resource_imports.main()
    if rc != 0:
        return rc

    # 渲染 3 张特效预览接触表图
    print("[INFO] Rendering 3D VFX preview contact sheets...")
    render_contact_sheet(common_specs, ART_DIR / "vfx_common_preview.png", cols=4, tile=260)
    render_contact_sheet(elem_specs, ART_DIR / "vfx_elements_preview.png", cols=4, tile=240)
    render_contact_sheet(hero_specs, ART_DIR / "vfx_hero_loot_preview.png", cols=3, tile=260)
    print("[OK] Saved preview sheets in docs/art/ (vfx_common_preview.png, vfx_elements_preview.png, vfx_hero_loot_preview.png).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
