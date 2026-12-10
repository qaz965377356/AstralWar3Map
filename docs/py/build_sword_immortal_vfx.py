#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》H008 青莲剑仙《万剑归宗》3D 飞剑特效重做工坊。

生成并双重验证（mdx800_codec + war3-model）：
  1. 3 张全新剑仙专属高清特效贴图（不修改英雄本体 SwordImmortalWeapons.blp）：
     - map/resource/swordimmortal/textures/SwordImmortalBladeVfx.blp  (256x256 青莲仙剑光刃)
     - map/resource/swordimmortal/textures/SwordImmortalArrayVfx.blp  (512x512 青莲八卦太虚剑阵)
     - map/resource/swordimmortal/textures/SwordImmortalSlashVfx.blp  (256x256 十字剑气斩痕与地裂光刃)
  2. 3 个彻底重做的 3D 飞剑大招 MDX800 模型（全 AddAlpha(4) + 暗青墨 Blend(2) 底衬，0 FM3）：
     - map/resource/swordimmortal/models/SwordImmortalMyriadUlt.mdx  (12 把立体青金飞剑双层凌空剑阵)
     - map/resource/swordimmortal/models/SwordImmortalRain.mdx       (5 把斜切流光飞剑穿刺插地 + 剑气拖尾)
     - map/resource/swordimmortal/models/SwordImmortalGiantSword.mdx (460u 镇渊太虚巨剑天降插地 + 八方放射剑气刃)
"""
from __future__ import annotations

import math
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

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
# 1. 基础几何构造器 & 3D 立体仙侠飞剑网格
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


def transform_mesh(
    mesh: Mesh,
    *,
    offset: Vec3 = (0.0, 0.0, 0.0),
    rot_deg: Vec3 = (0.0, 0.0, 0.0),
    scale: float = 1.0,
) -> Mesh:
    verts, faces, fuvs = mesh
    q = codec.euler_deg_to_quat_xyzw(*rot_deg)
    ox, oy, oz = offset
    out_v: List[Vec3] = []
    for vx, vy, vz in verts:
        rx, ry, rz = codec.quat_rotate_vec(q, (vx * scale, vy * scale, vz * scale))
        out_v.append((rx + ox, ry + oy, rz + oz))
    return out_v, list(faces), [list(u) for u in fuvs]


def make_quad_xy(radius: float, z: float = 8.0) -> Mesh:
    r = float(radius)
    return [(-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z)], [(0, 1, 2, 3)], [[(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)]]


def make_ring_xy(r_in: float, r_out: float, z_in: float, z_out: float, segs: int = 32) -> Mesh:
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
        faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
        a0, a1 = (i / segs) * math.tau, ((i + 1) / segs) * math.tau
        ik = (r_in / max(1e-4, r_out)) * 0.48
        ok = 0.48
        fuvs.append([
            (0.5 + math.cos(a0) * ik, 0.5 + math.sin(a0) * ik),
            (0.5 + math.cos(a0) * ok, 0.5 + math.sin(a0) * ok),
            (0.5 + math.cos(a1) * ok, 0.5 + math.sin(a1) * ok),
            (0.5 + math.cos(a1) * ik, 0.5 + math.sin(a1) * ik),
        ])
    return verts, faces, fuvs


def make_3d_sword_mesh(
    length: float = 150.0,
    blade_w: float = 15.0,
    thickness: float = 4.6,
    *,
    tip_down: bool = True,
    with_aura: bool = True,
) -> Mesh:
    """构建具有清晰立体棱脊、双翼仙侠剑格与剑柄的 3D 飞剑实体（默认 z=0 为剑尖，z=+length 为剑首）。
    当 tip_down=False 时反向朝上；配套发光剑气十字鞘使远距俯视角依然锋芒毕露。"""
    s_dir = 1.0 if tip_down else -1.0
    z_tip = 0.0
    z_shoulder = length * 0.16 * s_dir
    z_guard = length * 0.72 * s_dir
    z_hilt = length * 0.94 * s_dir
    z_pommel = length * 1.00 * s_dir

    w_sh = blade_w * 0.72
    w_gd = blade_w * 1.00
    t_sh = thickness * 0.75
    t_gd = thickness * 1.05
    gw = blade_w * 2.15  # 宽展飞翼护手，高空极易辨识“剑”之十字轮廓
    gt = thickness * 1.35

    verts: List[Vec3] = [
        # 0: 剑尖
        (0.0, 0.0, z_tip),
        # 1..4: 剑锋肩部菱形截面 (L, Front, R, Back)
        (-w_sh, 0.0, z_shoulder),
        (0.0, t_sh, z_shoulder),
        (w_sh, 0.0, z_shoulder),
        (0.0, -t_sh, z_shoulder),
        # 5..8: 剑身根部菱形截面
        (-w_gd, 0.0, z_guard),
        (0.0, t_gd, z_guard),
        (w_gd, 0.0, z_guard),
        (0.0, -t_gd, z_guard),
        # 9..14: 仙侠双翼护手剑格
        (-gw, 0.0, z_guard + 0.06 * length * s_dir),
        (gw, 0.0, z_guard + 0.06 * length * s_dir),
        (0.0, gt, z_guard + 0.03 * length * s_dir),
        (0.0, -gt, z_guard + 0.03 * length * s_dir),
        (-gw * 0.45, 0.0, z_guard - 0.03 * length * s_dir),
        (gw * 0.45, 0.0, z_guard - 0.03 * length * s_dir),
        # 15..19: 剑柄与剑首
        (-blade_w * 0.24, 0.0, z_hilt),
        (0.0, thickness * 0.48, z_hilt),
        (blade_w * 0.24, 0.0, z_hilt),
        (0.0, -thickness * 0.48, z_hilt),
        (0.0, 0.0, z_pommel),
    ]

    faces: List[Tuple[int, ...]] = [
        # 剑锋四棱面 (tip -> shoulder)
        (0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1),
        # 剑身四棱面 (shoulder -> guard)
        (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 8, 4), (4, 8, 5, 1),
        # 双翼剑格立体棱面
        (13, 9, 11), (13, 12, 9), (9, 11, 15), (9, 15, 12),
        (14, 11, 10), (14, 10, 12), (10, 17, 11), (10, 12, 17),
        (11, 16, 17), (11, 15, 16), (12, 18, 15), (12, 17, 18),
        # 剑柄 & 剑首棱锥
        (15, 19, 16), (16, 19, 17), (17, 19, 18), (18, 19, 15),
    ]

    # 精确映射至 SwordImmortalBladeVfx.blp（v=0.04 剑尖 -> v=0.72 剑格 -> v=0.96 剑首；u=0.5 中脊 -> u=0.08/0.92 剑锋）
    uv_tip = (0.50, 0.04)
    uv_sh = [(0.12, 0.22), (0.50, 0.22), (0.88, 0.22), (0.50, 0.22)]
    uv_gd = [(0.10, 0.70), (0.50, 0.70), (0.90, 0.70), (0.50, 0.70)]
    uv_wing_l, uv_wing_r = (0.04, 0.76), (0.96, 0.76)
    uv_g_c = (0.50, 0.76)
    uv_hilt = (0.50, 0.90)
    uv_pom = (0.50, 0.97)

    fuvs: List[List[Tuple[float, float]]] = [
        [uv_tip, uv_sh[0], uv_sh[1]],
        [uv_tip, uv_sh[1], uv_sh[2]],
        [uv_tip, uv_sh[2], uv_sh[3]],
        [uv_tip, uv_sh[3], uv_sh[0]],
        [uv_sh[0], uv_gd[0], uv_gd[1], uv_sh[1]],
        [uv_sh[1], uv_gd[1], uv_gd[2], uv_sh[2]],
        [uv_sh[2], uv_gd[2], uv_gd[3], uv_sh[3]],
        [uv_sh[3], uv_gd[3], uv_gd[0], uv_sh[0]],
        [uv_gd[0], uv_wing_l, uv_g_c],
        [uv_gd[0], uv_g_c, uv_wing_l],
        [uv_wing_l, uv_g_c, uv_hilt],
        [uv_wing_l, uv_hilt, uv_g_c],
        [uv_gd[2], uv_g_c, uv_wing_r],
        [uv_gd[2], uv_wing_r, uv_g_c],
        [uv_wing_r, uv_hilt, uv_g_c],
        [uv_wing_r, uv_g_c, uv_hilt],
        [uv_g_c, uv_hilt, uv_hilt],
        [uv_g_c, uv_hilt, uv_hilt],
        [uv_g_c, uv_hilt, uv_hilt],
        [uv_g_c, uv_hilt, uv_hilt],
        [uv_hilt, uv_pom, uv_hilt],
        [uv_hilt, uv_pom, uv_hilt],
        [uv_hilt, uv_pom, uv_hilt],
        [uv_hilt, uv_pom, uv_hilt],
    ]

    mesh = (verts, faces, fuvs)
    if not with_aura:
        return mesh

    # 外包一层正交十字剑气光翼片（沿剑身中心放大轮廓，保证任何角度皆有锐利剑锋光影）
    aw = blade_w * 1.45
    az0, az1 = z_tip, z_pommel
    aura_v: List[Vec3] = [
        (-aw, 0.0, az0), (aw, 0.0, az0), (aw, 0.0, az1), (-aw, 0.0, az1),
        (0.0, -aw, az0), (0.0, aw, az0), (0.0, aw, az1), (0.0, -aw, az1),
    ]
    aura_f: List[Tuple[int, ...]] = [(0, 1, 2, 3), (4, 5, 6, 7)]
    uv_quad = [(0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98)]
    aura_u = [list(uv_quad), list(uv_quad)]
    return merge_meshes([mesh, (aura_v, aura_f, aura_u)])


def make_radial_ground_blades(
    count: int = 8,
    r_in: float = 42.0,
    r_out: float = 285.0,
    half_w: float = 26.0,
    z_base: float = 12.0,
    z_crest: float = 68.0,
) -> Mesh:
    """在地面放射出 N 道立体三角剑气光刃（代替普通圆球爆炸！）。"""
    meshes: List[Mesh] = []
    for k in range(count):
        a = (k / count) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        px, py = -sa, ca
        p_in = (ca * r_in, sa * r_in, z_base)
        p_out = (ca * r_out, sa * r_out, z_base + 14.0)
        p_top = (ca * (r_in * 0.45 + r_out * 0.55), sa * (r_in * 0.45 + r_out * 0.55), z_crest)
        p_l = (ca * (r_in * 0.65 + r_out * 0.35) + px * half_w, sa * (r_in * 0.65 + r_out * 0.35) + py * half_w, z_base + 4.0)
        p_r = (ca * (r_in * 0.65 + r_out * 0.35) - px * half_w, sa * (r_in * 0.65 + r_out * 0.35) - py * half_w, z_base + 4.0)
        # 竖立剑气翼 + 贴地扇形剑痕
        verts = [p_in, p_top, p_out, p_l, p_r]
        faces = [(0, 1, 2), (0, 3, 2, 4)]
        fuvs = [
            [(0.50, 0.72), (0.50, 0.25), (0.50, 0.01)],
            [(0.50, 0.72), (0.12, 0.42), (0.50, 0.01), (0.88, 0.42)],
        ]
        meshes.append((verts, faces, fuvs))
    return merge_meshes(meshes)


def make_orbit_keys(
    t0: int,
    t1: int,
    radius: float,
    z0: float,
    z1: float,
    turns: float = 1.0,
    phase_deg: float = 0.0,
) -> List[Tuple[int, float, float, float]]:
    steps = max(32, int(round(max(1.0, abs(turns)) * 28)))
    p0 = math.radians(phase_deg)
    keys: List[Tuple[int, float, float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        ms = int(round(t0 + (t1 - t0) * u))
        a = p0 + u * turns * math.tau
        z = z0 + (z1 - z0) * u
        keys.append((ms, math.cos(a) * radius, math.sin(a) * radius, z))
    return keys


def make_spin_keys_z(t0: int, t1: int, turns: float = 1.0) -> List[Tuple[int, float, float, float]]:
    """按 <=90 度步进生成绕 Z 轴顺滑旋转关键帧。"""
    steps = max(4, int(round(abs(turns) * 4)))
    keys: List[Tuple[int, float, float, float]] = []
    for i in range(steps + 1):
        u = i / steps
        ms = int(round(t0 + (t1 - t0) * u))
        keys.append((ms, 0.0, 0.0, u * turns * 360.0))
    return keys


# ---------------------------------------------------------------------------
# 2. 剑仙专属高清 VFX 贴图（青莲冰青 / 炽白剑脊 / 流金护手）
# ---------------------------------------------------------------------------
def save_blp(img: Image.Image, rel_path: str, *, opaque: bool = False, quality: int = 93) -> Path:
    out = RES_DIR / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    if opaque:
        raw = art.encode_blp1_jpeg(img.convert("RGB"), quality=quality, has_alpha=False)
    else:
        raw = art.encode_blp1_jpeg(img.convert("RGBA"), quality=quality, has_alpha=True)
    out.write_bytes(raw)
    art.decode_blp1_to_rgba(out)
    return out


def build_blade_vfx_tex(size: int = 256) -> Image.Image:
    """高辨识度仙侠青莲灵剑光刃贴图（v=0 剑尖 -> v=0.72 剑格 -> v=0.98 剑首）。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dx = np.abs(U - 0.5) * 2.0

    # 剑身半宽包络：剑尖收锐 -> 中段稳宽 -> 剑格展翼 -> 剑柄收窄
    blade_mask = (V <= 0.72).astype(np.float32)
    taper_tip = np.clip(V / 0.22, 0.0, 1.0) ** 0.75
    half_env = np.where(V <= 0.72, 0.10 + 0.34 * taper_tip, 0.14)
    # 剑格横翼 (0.70..0.78)
    guard_band = np.exp(-(((V - 0.74) / 0.032) ** 2.0)) * np.exp(-((dx / 0.92) ** 3.0))
    # 剑首星芒 (0.90..0.98)
    pommel = np.exp(-(((V - 0.93) / 0.045) ** 2.0)) * np.exp(-((dx / 0.26) ** 2.0))

    d_norm = dx / np.maximum(0.06, half_env)
    ridge = np.exp(-((d_norm / 0.20) ** 2.2)) * blade_mask
    edge_glow = np.exp(-((d_norm / 0.85) ** 2.2)) * blade_mask
    aura = np.exp(-((d_norm / 1.45) ** 2.0)) * blade_mask * 0.42
    # 剑身青莲灵纹脉冲
    lotus_wave = 0.85 + 0.15 * np.sin(V * 28.0)
    hilt_core = np.exp(-((dx / 0.16) ** 2.0)) * (V > 0.72).astype(np.float32) * (1.0 - np.clip((V - 0.95) / 0.05, 0.0, 1.0))

    v_edge = np.clip(V / 0.04, 0.0, 1.0) * (1.0 - np.clip((V - 0.96) / 0.04, 0.0, 1.0))
    alpha = np.clip((ridge + edge_glow * 0.88 + aura + guard_band * 0.95 + hilt_core * 0.85 + pommel * 0.90) * v_edge, 0.0, 1.0)

    cyan_body = np.clip(edge_glow * lotus_wave + aura, 0.0, 1.0)
    gold_trim = np.clip(guard_band + pommel + hilt_core * 0.7, 0.0, 1.0)
    white_core = np.clip(ridge, 0.0, 1.0)

    rr = np.clip(0.24 * cyan_body + 1.00 * gold_trim + 0.96 * white_core, 0.0, 1.0)
    gg = np.clip(0.92 * cyan_body + 0.84 * gold_trim + 1.00 * white_core, 0.0, 1.0)
    bb = np.clip(1.00 * cyan_body + 0.34 * gold_trim + 1.00 * white_core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_array_vfx_tex(size: int = 512) -> Image.Image:
    """512x512 青莲八卦太虚剑阵符文贴图（极细锐利外环 + 八方剑印 + 青莲剑徽，冷冽青金配色）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    ang = np.arctan2(Y, X)

    outer = np.exp(-(((r - 0.86) / 0.015) ** 2.0))
    mid = np.exp(-(((r - 0.70) / 0.012) ** 2.0)) * 0.90
    inner = np.exp(-(((r - 0.44) / 0.014) ** 2.0)) * 0.85

    # 八卦方阵刻度 & 八方剑芒射线
    ticks = (np.cos(ang * 16.0) > 0.82).astype(np.float32) * np.exp(-(((r - 0.78) / 0.036) ** 2.0)) * 0.80
    ticks = gaussian_filter(ticks, sigma=0.7)
    sword_rays = (np.abs(np.cos(ang * 4.0)) ** 24.0) * (1.0 - np.clip((r - 0.12) / 0.76, 0, 1)) * 0.88
    # 青莲花瓣波纹
    lotus = np.exp(-(((r - (0.30 + 0.08 * np.abs(np.cos(ang * 4.0)))) / 0.016) ** 2.0)) * 0.82
    core_cross = (
        np.exp(-((np.abs(X) / 0.016) ** 2.0)) * np.exp(-((np.abs(Y) / 0.24) ** 2.0))
        + np.exp(-((np.abs(Y) / 0.016) ** 2.0)) * np.exp(-((np.abs(X) / 0.24) ** 2.0))
    ) * 0.85
    edge = 1.0 - np.clip((r - 0.92) / 0.07, 0, 1)

    cyan = np.clip(outer + mid + sword_rays + lotus + core_cross, 0.0, 1.0)
    gold = np.clip(inner + ticks, 0.0, 1.0)
    alpha = np.clip((cyan + gold * 0.90) * edge, 0.0, 1.0)

    rr = np.clip(0.28 * cyan + 1.00 * gold + 0.55 * core_cross, 0.0, 1.0)
    gg = np.clip(0.92 * cyan + 0.84 * gold + 0.96 * core_cross, 0.0, 1.0)
    bb = np.clip(1.00 * cyan + 0.36 * gold + 1.00 * core_cross, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_slash_vfx_tex(size: int = 256) -> Image.Image:
    """锐利十字剑气与放射状剑光刃贴图（用于剑雨落地十字斩与巨剑八方剑气）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    ang = np.arctan2(Y, X)

    # 极锐利的十字斩波 + 45 度副剑痕
    c1 = np.exp(-((np.abs(X) / 0.045) ** 2.0)) * np.exp(-((np.abs(Y) / 0.86) ** 2.2))
    c2 = np.exp(-((np.abs(Y) / 0.045) ** 2.0)) * np.exp(-((np.abs(X) / 0.86) ** 2.2))
    xr = (X + Y) * 0.7071
    yr = (Y - X) * 0.7071
    d1 = np.exp(-((np.abs(xr) / 0.032) ** 2.0)) * np.exp(-((np.abs(yr) / 0.68) ** 2.2)) * 0.72
    d2 = np.exp(-((np.abs(yr) / 0.032) ** 2.0)) * np.exp(-((np.abs(xr) / 0.68) ** 2.2)) * 0.72

    ring = np.exp(-(((r - 0.58) / 0.036) ** 2.0)) * (0.65 + 0.35 * np.cos(ang * 8.0)) * 0.75
    core = np.exp(-((r / 0.14) ** 2.2))
    edge = 1.0 - np.clip((r - 0.88) / 0.11, 0, 1)

    alpha = np.clip((c1 + c2 + d1 + d2 + ring + core * 0.8) * edge, 0.0, 1.0)
    white = np.clip((c1 + c2) * 0.85 + core, 0.0, 1.0)
    cyan = np.clip(c1 + c2 + d1 + d2 + ring, 0.0, 1.0)

    rr = np.clip(0.32 * cyan + 0.72 * white, 0.0, 1.0)
    gg = np.clip(0.92 * cyan + 0.98 * white, 0.0, 1.0)
    bb = np.clip(1.00 * cyan + 1.00 * white, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


# ---------------------------------------------------------------------------
# 3. 3 个万剑归宗核心 MDX800 规格（全 AddAlpha(4) + 暗青墨 Blend(2) 底衬）
# ---------------------------------------------------------------------------
SI_VFX_TEXS = [
    r"common\textures\CommonScorch.blp",               # 0 Blend 暗青墨剑域底衬
    r"swordimmortal\textures\SwordImmortalBladeVfx.blp", # 1 AddAlpha 青莲飞剑刃
    r"swordimmortal\textures\SwordImmortalArrayVfx.blp", # 2 AddAlpha 八卦太虚剑阵
    r"swordimmortal\textures\SwordImmortalSlashVfx.blp", # 3 AddAlpha 十字剑气刃
    r"common\textures\CommonRibbonTrail.blp",          # 4 AddAlpha 剑气丝带拖尾
    r"swordimmortal\textures\SwordImmortalShockRing.blp", # 5 AddAlpha 冲击环
    r"swordimmortal\textures\SwordImmortalSpark.blp",  # 6 AddAlpha 星芒剑屑
]


def build_sword_immortal_vfx_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    # 1) SwordImmortalMyriadUlt.mdx：双层凌空 12 飞剑剑阵 + 地面八卦符文 + 4 条盘旋剑气丝带（无任何爆炸云团！）
    inner_blades = []
    for k in range(6):
        a = k * 60.0
        rad = math.radians(a)
        # 剑尖朝下微向阵心内倾（+22° 倾斜），清晰展示剑形轮廓
        b = make_3d_sword_mesh(142.0, 13.5, 4.2, tip_down=True, with_aura=True)
        b = transform_mesh(b, offset=(math.cos(rad) * 145.0, math.sin(rad) * 145.0, 145.0), rot_deg=(0.0, 18.0, a))
        inner_blades.append(b)
    outer_blades = []
    for k in range(6):
        a = k * 60.0 + 30.0
        rad = math.radians(a)
        b = make_3d_sword_mesh(158.0, 15.0, 4.5, tip_down=True, with_aura=True)
        b = transform_mesh(b, offset=(math.cos(rad) * 238.0, math.sin(rad) * 238.0, 210.0), rot_deg=(0.0, 22.0, a))
        outer_blades.append(b)

    specs.append(("swordimmortal/models/SwordImmortalMyriadUlt.mdx", {
        "name": "SwordImmortalMyriadUlt",
        "bounds_radius": 520.0,
        "preview_ortho": 380.0,
        "sequences": [("Birth", 0, 220, True), ("Stand", 240, 1440, False), ("Death", 1470, 1840, True)],
        "textures": SI_VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.78), (1440, 0.72), (1840, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (160, 0.96), (1440, 0.94), (1840, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (160, 1.00), (1440, 1.00), (1840, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.90},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "GroundArraySpin", "parent": 0, "pivot": (0, 0, 12),
             "rot": make_spin_keys_z(240, 1440, 1.0),
             "scl": [(0, 0.25), (200, 1.04), (240, 1.0), (1440, 1.06), (1840, 1.25)]},
            {"name": "InnerSwordRing", "parent": 0, "pivot": (0, 0, 145),
             "trn": [(0, 0, 0, 95), (220, 0, 0, 0), (1440, 0, 0, 0), (1760, 0, 0, -140), (1840, 0, 0, -160)],
             "rot": make_spin_keys_z(240, 1440, 1.0),
             "scl": [(0, 0.35), (220, 1.0), (1440, 1.0), (1780, 0.85), (1840, 0.15)]},
            {"name": "OuterSwordRing", "parent": 0, "pivot": (0, 0, 210),
             "trn": [(0, 0, 0, 120), (220, 0, 0, 0), (1440, 0, 0, 0), (1780, 0, 0, -190), (1840, 0, 0, -210)],
             "rot": make_spin_keys_z(240, 1440, -1.0),
             "scl": [(0, 0.35), (220, 1.0), (1440, 1.0), (1780, 0.88), (1840, 0.15)]},
            {"name": "SwordRibOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(240, 1440, 175.0, 115.0, 240.0, turns=2.0, phase_deg=0.0)},
            {"name": "SwordRibOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(240, 1440, 175.0, 115.0, 240.0, turns=2.0, phase_deg=180.0)},
            {"name": "SwordRibOrbC", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(240, 1440, 260.0, 260.0, 120.0, turns=-2.0, phase_deg=90.0)},
            {"name": "SwordRibOrbD", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(240, 1440, 260.0, 260.0, 120.0, turns=-2.0, phase_deg=270.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(310.0, 5.0), "material_id": 0, "bone_id": 0},
            {"geo": make_quad_xy(300.0, 12.0), "material_id": 1, "bone_id": 1},
            {"geo": make_ring_xy(185.0, 295.0, 14.0, 32.0, segs=36), "material_id": 1, "bone_id": 1},
            {"geo": merge_meshes(inner_blades), "material_id": 2, "bone_id": 2},
            {"geo": merge_meshes(outer_blades), "material_id": 2, "bone_id": 3},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.14, 0.28, 0.42), "alpha": [(0, 0.0), (140, 0.78), (1440, 0.72), (1840, 0.0)]},
            {"geoset_id": 1, "color": (0.58, 0.96, 1.00), "alpha": [(0, 0.0), (160, 0.96), (1440, 0.94), (1840, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.88, 0.48), "alpha": [(0, 0.0), (160, 0.82), (1440, 0.82), (1840, 0.0)]},
            {"geoset_id": 3, "color": (0.72, 0.98, 1.00), "alpha": [(0, 0.0), (160, 1.00), (1440, 1.00), (1840, 0.0)]},
            {"geoset_id": 4, "color": (0.96, 0.92, 0.62), "alpha": [(0, 0.0), (160, 0.98), (1440, 0.98), (1840, 0.0)]},
        ],
        "ribbons": [
            {"name": "UltSwordRibA", "parent": 4, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.90, "life": 0.28, "rate": 42, "material_id": 3, "color": (0.48, 0.96, 1.0), "visibility": [(0, 0), (240, 1), (1400, 1), (1440, 0)]},
            {"name": "UltSwordRibB", "parent": 5, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.90, "life": 0.28, "rate": 42, "material_id": 3, "color": (0.48, 0.96, 1.0), "visibility": [(0, 0), (240, 1), (1400, 1), (1440, 0)]},
            {"name": "UltSwordRibC", "parent": 6, "pivot": (0, 0, 0), "height_above": 11, "height_below": 11, "alpha": 0.86, "life": 0.28, "rate": 42, "material_id": 3, "color": (1.00, 0.86, 0.44), "visibility": [(0, 0), (240, 1), (1400, 1), (1440, 0)]},
            {"name": "UltSwordRibD", "parent": 7, "pivot": (0, 0, 0), "height_above": 11, "height_below": 11, "alpha": 0.86, "life": 0.28, "rate": 42, "material_id": 3, "color": (1.00, 0.86, 0.44), "visibility": [(0, 0), (240, 1), (1400, 1), (1440, 0)]},
        ],
        "emitters": [
            {"name": "UltSwordSparks", "parent": 0, "pivot": (0, 0, 110), "tex_id": 6, "head_or_tail": "Tail", "tail_length": 1.10, "speed": 310, "lat": 85, "grav": -60, "life": 0.56, "rate": [(0, 0), (160, 42), (1440, 42), (1500, 0)], "l": 240, "w": 240, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.96, 1.0), "c3": (1.0, 0.86, 0.42), "alpha": (250, 200, 0), "scale": (14, 9, 3)},
        ],
    }, 850.0))

    # 2) SwordImmortalRain.mdx：5 把斜切流光飞剑高速贯穿插地 + 划空剑气丝带 + 落地十字剑气斩痕（绝无炸烟圆球！）
    rain_configs = [
        # (dx, dy, len, w, rot_x, rot_y, rot_z, delay_ms)
        (0.0,   0.0,   162.0, 15.0, 6.0,  -8.0,  15.0,  0),
        (-74.0, 48.0,  146.0, 13.5, -10.0, 12.0, 72.0,  35),
        (68.0,  54.0,  148.0, 13.5, 11.0,  10.0, 145.0, 70),
        (-56.0, -68.0, 144.0, 13.5, -9.0, -13.0, 218.0, 105),
        (76.0,  -50.0, 150.0, 14.0, 12.0, -9.0,  296.0, 135),
    ]
    rain_bones: List[dict] = [
        {"name": "Root", "pivot": (0, 0, 0)},
        {"name": "SlashMark", "parent": 0, "pivot": (0, 0, 10), "scl": [(0, 0.1), (180, 0.15), (280, 1.18), (540, 1.32), (760, 1.48)]},
    ]
    rain_geosets: List[dict] = [
        {"geo": make_quad_xy(135.0, 8.0), "material_id": 0, "bone_id": 0},
        {"geo": make_quad_xy(142.0, 12.0), "material_id": 2, "bone_id": 1},
    ]
    rain_geoa: List[dict] = [
        {"geoset_id": 0, "color": (0.14, 0.28, 0.42), "alpha": [(0, 0.0), (180, 0.65), (540, 0.50), (760, 0.0)]},
        {"geoset_id": 1, "color": (0.58, 0.96, 1.00), "alpha": [(0, 0.0), (170, 0.0), (240, 0.98), (520, 0.45), (760, 0.0)]},
    ]
    rain_ribbons: List[dict] = []
    for idx, (dx, dy, slen, sw, rx, ry, rz, dly) in enumerate(rain_configs):
        b_id = 2 + idx
        t_hit = 210 + dly
        t_end = 760
        mesh = transform_mesh(
            make_3d_sword_mesh(slen, sw, 4.2, tip_down=True, with_aura=True),
            offset=(dx, dy, 0.0),
            rot_deg=(rx, ry, rz),
        )
        rain_bones.append({
            "name": f"RainBlade{idx}",
            "parent": 0,
            "pivot": (dx, dy, 24.0),
            "trn": [
                (0, 0.0, 0.0, 490.0),
                (max(10, dly), 0.0, 0.0, 490.0),
                (t_hit, 0.0, 0.0, -14.0),
                (t_hit + 45, 0.0, 0.0, -8.0),
                (560, 0.0, 0.0, -8.0),
                (t_end, 0.0, 0.0, -24.0),
            ],
            "scl": [
                (0, 0.2),
                (max(10, dly), 0.95),
                (t_hit, 1.05),
                (560, 1.0),
                (t_end, 0.15),
            ],
        })
        rain_geosets.append({"geo": mesh, "material_id": 1, "bone_id": b_id})
        rain_geoa.append({
            "geoset_id": 2 + idx,
            "color": (0.72, 0.98, 1.00) if idx % 2 == 0 else (0.94, 0.92, 0.62),
            "alpha": [(0, 0.0), (max(10, dly + 20), 1.0), (560, 0.95), (t_end, 0.0)],
        })
        if idx < 3:
            rain_ribbons.append({
                "name": f"RainTrail{idx}",
                "parent": b_id,
                "pivot": (dx, dy, 58.0),
                "height_above": 10,
                "height_below": 10,
                "alpha": 0.92,
                "life": 0.20,
                "rate": 46,
                "material_id": 3,
                "color": (0.50, 0.96, 1.0) if idx != 1 else (1.0, 0.88, 0.48),
                "visibility": [(0, 0), (max(5, dly), 1), (t_hit + 40, 1), (t_hit + 70, 0)],
            })

    specs.append(("swordimmortal/models/SwordImmortalRain.mdx", {
        "name": "SwordImmortalRain",
        "bounds_radius": 460.0,
        "preview_ortho": 290.0,
        "sequences": [("Birth", 0, 240, True), ("Stand", 260, 560, False), ("Death", 580, 760, True)],
        "textures": SI_VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (180, 0.65), (540, 0.50), (760, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (40, 1.00), (560, 0.95), (760, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (170, 0.0), (240, 0.98), (520, 0.45), (760, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
        ],
        "bones": rain_bones,
        "geosets": rain_geosets,
        "geoset_anims": rain_geoa,
        "ribbons": rain_ribbons,
        "emitters": [
            {"name": "RainSwordSparks", "parent": 0, "pivot": (0, 0, 22), "tex_id": 6, "head_or_tail": "Tail", "tail_length": 1.15, "speed": 360, "lat": 48, "grav": 180, "life": 0.40, "rate": [(0, 0), (180, 48), (440, 18), (520, 0)], "l": 95, "w": 95, "c1": (1.0, 1.0, 1.0), "c2": (0.50, 0.96, 1.0), "c3": (1.0, 0.86, 0.45), "alpha": (255, 210, 0), "scale": (13, 9, 3)},
        ],
    }, 340.0))

    # 3) SwordImmortalGiantSword.mdx：460u 镇渊青莲太虚巨剑天降插地 + 双螺旋剑气丝带 + 八方立体放射剑气光刃！
    giant_blade = make_3d_sword_mesh(460.0, 44.0, 13.0, tip_down=True, with_aura=True)
    radial_blades = make_radial_ground_blades(count=8, r_in=36.0, r_out=310.0, half_w=26.0, z_base=10.0, z_crest=78.0)

    specs.append(("swordimmortal/models/SwordImmortalGiantSword.mdx", {
        "name": "SwordImmortalGiantSword",
        "bounds_radius": 580.0,
        "preview_ortho": 380.0,
        "sequences": [("Birth", 0, 260, True), ("Stand", 280, 1140, False), ("Death", 1170, 1500, True)],
        "textures": SI_VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (220, 0.84), (1140, 0.72), (1500, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 1.00), (1140, 1.00), (1500, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (220, 0.0), (300, 0.98), (960, 0.52), (1500, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (220, 0.0), (300, 0.96), (920, 0.25), (1500, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.94},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "GiantBlade", "parent": 0, "pivot": (0, 0, 20.0),
             "trn": [(0, 0.0, 0.0, 680.0), (240, 0.0, 0.0, -32.0), (310, 0.0, 0.0, -24.0), (1140, 0.0, 0.0, -24.0), (1500, 0.0, 0.0, -56.0)],
             "scl": [(0, 0.85, 0.85, 1.15), (240, 1.05, 1.05, 1.0), (310, 1.0, 1.0, 1.0), (1140, 1.0, 1.0, 1.0), (1500, 0.25, 0.25, 0.80)]},
            {"name": "RadialSlashWave", "parent": 0, "pivot": (0, 0, 10.0),
             "scl": [(0, 0.10), (230, 0.15), (340, 1.05), (960, 1.38), (1500, 1.52)]},
            {"name": "ShockRingA", "parent": 0, "pivot": (0, 0, 12.0),
             "scl": [(0, 0.10), (230, 0.22), (620, 1.55), (1140, 1.85), (1500, 2.05)]},
            {"name": "GiantHelixA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(20, 420, 92.0, 620.0, 22.0, turns=2.0, phase_deg=0.0)},
            {"name": "GiantHelixB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(20, 420, 92.0, 620.0, 22.0, turns=2.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_xy(330.0, 6.0), "material_id": 0, "bone_id": 0},
            {"geo": giant_blade, "material_id": 1, "bone_id": 1},
            {"geo": radial_blades, "material_id": 1, "bone_id": 2},
            {"geo": make_quad_xy(245.0, 12.0), "material_id": 3, "bone_id": 3},
            {"geo": make_quad_xy(230.0, 14.0), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.14, 0.28, 0.42), "alpha": [(0, 0.0), (220, 0.84), (1140, 0.72), (1500, 0.0)]},
            {"geoset_id": 1, "color": (0.82, 0.98, 1.00), "alpha": [(0, 0.0), (80, 1.00), (1140, 1.00), (1500, 0.0)]},
            {"geoset_id": 2, "color": (0.58, 0.96, 1.00), "alpha": [(0, 0.0), (220, 0.0), (300, 0.98), (960, 0.52), (1500, 0.0)]},
            {"geoset_id": 3, "color": (0.64, 0.96, 1.00), "alpha": [(0, 0.0), (220, 0.0), (300, 0.96), (920, 0.25), (1500, 0.0)]},
            {"geoset_id": 4, "color": (1.00, 0.90, 0.56), "alpha": [(0, 0.0), (220, 0.0), (300, 0.94), (960, 0.45), (1500, 0.0)]},
        ],
        "ribbons": [
            {"name": "GiantSpiralA", "parent": 4, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.94, "life": 0.28, "rate": 46, "material_id": 4, "color": (0.48, 0.96, 1.0), "visibility": [(0, 0), (20, 1), (400, 1), (430, 0)]},
            {"name": "GiantSpiralB", "parent": 5, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.92, "life": 0.28, "rate": 46, "material_id": 4, "color": (1.00, 0.86, 0.46), "visibility": [(0, 0), (20, 1), (400, 1), (430, 0)]},
        ],
        "emitters": [
            {"name": "GiantSwordSparks", "parent": 0, "pivot": (0, 0, 32), "tex_id": 6, "head_or_tail": "Tail", "tail_length": 1.35, "speed": 520, "lat": 65, "grav": 240, "life": 0.55, "rate": [(0, 0), (230, 72), (620, 32), (820, 0)], "l": 90, "w": 90, "c1": (1.0, 1.0, 1.0), "c2": (0.50, 0.96, 1.0), "c3": (1.0, 0.86, 0.44), "alpha": (255, 225, 0), "scale": (18, 12, 4)},
            {"name": "GiantImpactXY", "parent": 0, "pivot": (0, 0, 16), "tex_id": 5, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.55, "squirt": True, "rate": [(0, 0), (240, 2), (270, 0)], "l": 1, "w": 1, "c1": (1.0, 1.0, 1.0), "c2": (0.52, 0.96, 1.0), "c3": (1.0, 0.86, 0.44), "alpha": (240, 150, 0), "scale": (90, 280, 420)},
        ],
    }, 480.0))

    # 4..5) SwordImmortalBoomerangFire / Thunder (z=64 悬空高速旋斩飞剑 + 32 段剑气光环 + 双螺旋 RIBB，0 FM3！)
    horiz_sword = transform_mesh(
        make_3d_sword_mesh(136.0, 15.0, 4.4, tip_down=True, with_aura=True),
        offset=(76.0, 0.0, 64.0),
        rot_deg=(0.0, -90.0, 0.0),
    )
    for elem_name, c_blade, c_ring, c_spark in [
        ("Fire",    (1.00, 0.68, 0.28), (1.00, 0.36, 0.10), (1.00, 0.22, 0.05)),
        ("Thunder", (0.68, 0.96, 1.00), (0.36, 0.78, 1.00), (0.52, 0.42, 1.00)),
    ]:
        specs.append((f"swordimmortal/models/SwordImmortalBoomerang{elem_name}.mdx", {
            "name": f"SwordImmortalBoomerang{elem_name}",
            "bounds_radius": 240.0,
            "preview_ortho": 185.0,
            "sequences": [("Birth", 0, 120, True), ("Stand", 150, 1000, False), ("Death", 1030, 1400, True)],
            "textures": SI_VFX_TEXS,
            "materials": [
                {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 1.00), (1000, 1.00), (1400, 0.0)]},
                {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 0.90), (1000, 0.90), (1400, 0.0)]},
                {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
            ],
            "bones": [
                {"name": "Root", "pivot": (0, 0, 64)},
                {"name": "BoomSpin", "parent": 0, "pivot": (0, 0, 64), "rot": make_spin_keys_z(150, 1000, 2.0)},
                {"name": "BoomTipA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(60, 1020, 74.0, 64.0, 64.0, turns=2.5, phase_deg=0.0)},
                {"name": "BoomTipB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(60, 1020, 74.0, 64.0, 64.0, turns=2.5, phase_deg=180.0)},
            ],
            "geosets": [
                {"geo": horiz_sword, "material_id": 0, "bone_id": 1},
                {"geo": make_ring_xy(42.0, 78.0, 62.0, 66.0, segs=32), "material_id": 1, "bone_id": 1},
            ],
            "geoset_anims": [
                {"geoset_id": 0, "color": c_blade, "alpha": [(0, 0.0), (80, 1.00), (1000, 1.00), (1400, 0.0)]},
                {"geoset_id": 1, "color": c_ring,  "alpha": [(0, 0.0), (80, 0.90), (1000, 0.90), (1400, 0.0)]},
            ],
            "ribbons": [
                {"name": f"BoomRibA_{elem_name}", "parent": 2, "pivot": (0, 0, 0), "height_above": 12, "height_below": 12, "alpha": 0.92, "life": 0.22, "rate": 46, "material_id": 2, "color": c_blade, "visibility": [(0, 0), (60, 1), (1000, 1), (1030, 0)]},
                {"name": f"BoomRibB_{elem_name}", "parent": 3, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.88, "life": 0.22, "rate": 46, "material_id": 2, "color": c_ring,  "visibility": [(0, 0), (60, 1), (1000, 1), (1030, 0)]},
            ],
            "emitters": [
                {"name": f"BoomSparks_{elem_name}", "parent": 0, "pivot": (0, 0, 64), "tex_id": 6, "head_or_tail": "Tail", "tail_length": 0.95, "speed": 180, "lat": 120, "grav": 40, "life": 0.42, "rate": [(0, 26), (1000, 26), (1040, 0)], "l": 56, "w": 56, "c1": (1.0, 1.0, 1.0), "c2": c_blade, "c3": c_spark, "alpha": (250, 200, 0), "scale": (14, 9, 3)},
            ],
        }, 550.0))

    # 6) SwordImmortalQiBolt (E 青莲剑心 / 剑气飞刃：3D 青莲聚气灵剑阵 + 柔光剑气环，0 FM3！)
    qi_sword = transform_mesh(
        make_3d_sword_mesh(112.0, 13.0, 4.0, tip_down=True, with_aura=True),
        offset=(64.0, 0.0, 60.0),
        rot_deg=(0.0, -90.0, 0.0),
    )
    specs.append(("swordimmortal/models/SwordImmortalQiBolt.mdx", {
        "name": "SwordImmortalQiBolt",
        "bounds_radius": 200.0,
        "preview_ortho": 165.0,
        "sequences": [("Birth", 0, 100, True), ("Stand", 120, 1200, False), ("Death", 1230, 1550, True)],
        "textures": SI_VFX_TEXS,
        "materials": [
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 1.00), (1200, 1.00), (1550, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 0.92), (1200, 0.92), (1550, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.90},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 60)},
            {"name": "QiSpin", "parent": 0, "pivot": (0, 0, 60), "rot": make_spin_keys_z(120, 1200, 1.0)},
            {"name": "QiOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(80, 1200, 56.0, 54.0, 66.0, turns=2.0, phase_deg=0.0)},
            {"name": "QiOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(80, 1200, 56.0, 66.0, 54.0, turns=2.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": qi_sword, "material_id": 0, "bone_id": 1},
            {"geo": make_ring_xy(30.0, 64.0, 58.0, 62.0, segs=32), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.64, 0.98, 1.00), "alpha": [(0, 0.0), (80, 1.00), (1200, 1.00), (1550, 0.0)]},
            {"geoset_id": 1, "color": (0.48, 0.96, 0.88), "alpha": [(0, 0.0), (80, 0.92), (1200, 0.92), (1550, 0.0)]},
        ],
        "ribbons": [
            {"name": "QiRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.90, "life": 0.24, "rate": 42, "material_id": 2, "color": (0.48, 0.96, 1.0), "visibility": [(0, 0), (80, 1), (1180, 1), (1220, 0)]},
            {"name": "QiRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 10, "height_below": 10, "alpha": 0.86, "life": 0.24, "rate": 42, "material_id": 2, "color": (1.00, 0.88, 0.46), "visibility": [(0, 0), (80, 1), (1180, 1), (1220, 0)]},
        ],
        "emitters": [
            {"name": "QiSparks", "parent": 0, "pivot": (0, 0, 60), "tex_id": 6, "head_or_tail": "Tail", "tail_length": 0.90, "speed": 150, "lat": 120, "grav": -20, "life": 0.46, "rate": [(0, 24), (1200, 24), (1230, 0)], "l": 44, "w": 44, "c1": (1.0, 1.0, 1.0), "c2": (0.50, 0.96, 1.0), "c3": (0.36, 0.90, 0.72), "alpha": (250, 200, 0), "scale": (13, 9, 3)},
        ],
    }, 550.0))

    return specs


def validate_with_war3_model(mdx_paths: List[Path]) -> None:
    node_check = (
        "const fs=require('fs');"
        "const {parseMDX}=require('./tools/vfx_toolkit/node_modules/war3-model');"
        "for (const p of process.argv.slice(1)) {"
        "  const b=fs.readFileSync(p);"
        "  const m=parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));"
        "  if (m.Version !== 800) throw new Error('Bad version in '+p);"
        "}"
        "console.log('[OK] war3-model verified', process.argv.length - 1, 'SwordImmortal VFX MDX800 files.');"
    )
    subprocess.run(["node", "-e", node_check, *[str(p) for p in mdx_paths]], cwd=ROOT, check=True)


def main() -> int:
    save_blp(build_blade_vfx_tex(256), "swordimmortal/textures/SwordImmortalBladeVfx.blp", opaque=False, quality=94)
    save_blp(build_array_vfx_tex(512), "swordimmortal/textures/SwordImmortalArrayVfx.blp", opaque=False, quality=94)
    save_blp(build_slash_vfx_tex(256), "swordimmortal/textures/SwordImmortalSlashVfx.blp", opaque=False, quality=94)

    vfx_specs = build_sword_immortal_vfx_specs()
    written: List[Path] = []
    for rel, spec, _ in vfx_specs:
        _mdl, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        out_p = RES_DIR / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(mdx_bytes)
        written.append(out_p)

    print(f"[OK] Recompiled {len(written)} SwordImmortal 3D Blade VFX MDX800 models (hero & SwordImmortalWeapons.blp preserved).")
    validate_with_war3_model(written)

    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    return check_resource_imports.main()


if __name__ == "__main__":
    raise SystemExit(main())
