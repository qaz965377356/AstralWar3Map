#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》二次元英雄 H009《星穹圣女 · 露米娜》全套美术资产工坊。

生成并双重验证（mdx800_codec + war3-model）：
  1. 6 张高清贴图（map/resource/astral/textures/）：
     - AstralMaidenBody.blp (512x512 二次元赛璐璐分块图集：瞳孔/双马尾/星冠/学院礼裙/长靴)
     - AstralMaidenWings.blp (256x256 星光羽翼)
     - AstralMaidenHalo.blp (256x256 八芒星穹光环)
     - AstralBeamTex.blp (256x256 高能扫射激光束贴图)
     - AstralSpark.blp (128x128 十字星芒)
     - AstralPortraitBg.blp (256x256 星空星云头像背景)
  2. 7 个 MDX800 3D 模型（map/resource/astral/models/）：
     - AstralMaiden.mdx (主英雄模型：完整骨骼/双马尾摆动/羽翼展开/头部星冠/CLID/挂点)
     - AstralMaiden_Portrait.mdx (二次元特写 3D 头像)
     - AstralBeamRay.mdx (大招头部持续扫射 3D 高能光波：沿 +X 轴 0..760，支持 3D 俯仰实时转向)
     - AstralBeamImpact.mdx (大招光波落点移动灼烧圈)
     - AstralPrismLance.mdx (Q 星芒折射穿透射线)
     - AstralGravityRing.mdx (W 星穹引力环 / E 光翼羽环)
     - AstralBolt.mdx (普攻星光飞弹)
  3. 6 张自定义图标 + 自动补全对应 DISBTN/DISPASBTN（map/resource/astral/icons/）。
  4. 渲染预览图 docs/art/astral_maiden_preview.png 供视觉验收。
"""
from __future__ import annotations

import math
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
try:
    from scipy.ndimage import gaussian_filter
except ImportError:
    def gaussian_filter(arr: np.ndarray, sigma: float = 1.0, **_kw) -> np.ndarray:
        a = np.asarray(arr, dtype=np.float32)
        mn, mx = float(a.min()), float(a.max())
        span = max(1e-6, mx - mn)
        norm = np.clip((a - mn) / span * 255.0, 0, 255).astype(np.uint8)
        blurred = Image.fromarray(norm).filter(ImageFilter.GaussianBlur(radius=float(sigma)))
        return mn + (np.asarray(blurred, dtype=np.float32) / 255.0) * span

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
# 1. 基础网格构建工具（圆润二次元人体 + 褶裙 + 飘逸双马尾 + 3D 光束）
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


def map_uv_box(uv_box: Tuple[float, float, float, float], u: float, v: float) -> Tuple[float, float]:
    u0, v0, u1, v1 = uv_box
    return (u0 + (u1 - u0) * max(0.0, min(1.0, u)), v0 + (v1 - v0) * max(0.0, min(1.0, v)))


def make_ellipsoid(
    center: Vec3,
    radii: Vec3,
    uv_box: Tuple[float, float, float, float],
    stacks: int = 10,
    slices: int = 16,
    face_front_u: bool = False,
) -> Mesh:
    cx, cy, cz = center
    rx, ry, rz = radii
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(stacks + 1):
        v = i / stacks
        phi = -math.pi * 0.5 + v * math.pi  # -pi/2 (bottom) -> +pi/2 (top)
        cp, sp = math.cos(phi), math.sin(phi)
        for j in range(slices + 1):
            u = j / slices
            # angle 0 at +X (War3 front facing!)
            theta = (u - 0.5) * math.tau
            x = cx + rx * cp * math.cos(theta)
            y = cy + ry * cp * math.sin(theta)
            z = cz + rz * sp
            verts.append((x, y, z))
    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            i0 = i * stride + j
            i1 = i0 + 1
            i2 = i0 + stride + 1
            i3 = i0 + stride
            faces.append((i0, i1, i2, i3))
            u0, u1 = j / slices, (j + 1) / slices
            v0, v1 = 1.0 - i / stacks, 1.0 - (i + 1) / stacks
            if face_front_u:
                # 将 +X 正脸区域映射到 uv_box 中央，背面留作发区
                fuvs.append([
                    map_uv_box(uv_box, u0, v0),
                    map_uv_box(uv_box, u1, v0),
                    map_uv_box(uv_box, u1, v1),
                    map_uv_box(uv_box, u0, v1),
                ])
            else:
                fuvs.append([
                    map_uv_box(uv_box, u0, v0),
                    map_uv_box(uv_box, u1, v0),
                    map_uv_box(uv_box, u1, v1),
                    map_uv_box(uv_box, u0, v1),
                ])
    return verts, faces, fuvs


def make_lathe_z(
    profile: Sequence[Tuple[float, float, float]],
    uv_box: Tuple[float, float, float, float],
    segs: int = 16,
    center_xy: Tuple[float, float] = (0.0, 0.0),
    pleat_amp: float = 0.0,
    pleat_freq: int = 10,
) -> Mesh:
    """profile: [(z, rx, ry), ...] 自下而上旋转扫描体（支持百褶裙起伏）。"""
    cx, cy = center_xy
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    n_rings = len(profile)
    for r_i, (z, rx, ry) in enumerate(profile):
        t_h = r_i / max(1, n_rings - 1)
        pleat_k = 1.0 - t_h  # 裙摆下缘褶皱最明显
        for s_i in range(segs + 1):
            u = s_i / segs
            a = u * math.tau
            p = 1.0 + pleat_amp * pleat_k * math.cos(a * pleat_freq)
            verts.append((cx + math.cos(a) * rx * p, cy + math.sin(a) * ry * p, z))
    stride = segs + 1
    for r_i in range(n_rings - 1):
        v0 = 1.0 - r_i / max(1, n_rings - 1)
        v1 = 1.0 - (r_i + 1) / max(1, n_rings - 1)
        for s_i in range(segs):
            i0 = r_i * stride + s_i
            i1 = i0 + 1
            i2 = i0 + stride + 1
            i3 = i0 + stride
            faces.append((i0, i1, i2, i3))
            u0, u1 = s_i / segs, (s_i + 1) / segs
            fuvs.append([
                map_uv_box(uv_box, u0, v0),
                map_uv_box(uv_box, u1, v0),
                map_uv_box(uv_box, u1, v1),
                map_uv_box(uv_box, u0, v1),
            ])
    return verts, faces, fuvs


def make_curved_tube(
    spine: Sequence[Tuple[Vec3, float]],
    uv_box: Tuple[float, float, float, float],
    segs: int = 10,
) -> Mesh:
    """沿 3D 骨架曲线生成圆润渐变管体（用于飘逸双马尾、丝带、手臂与腿部）。"""
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    n = len(spine)
    for i, (pt, rad) in enumerate(spine):
        if i == 0:
            nxt = spine[1][0]
            tx, ty, tz = nxt[0] - pt[0], nxt[1] - pt[1], nxt[2] - pt[2]
        elif i == n - 1:
            prv = spine[i - 1][0]
            tx, ty, tz = pt[0] - prv[0], pt[1] - prv[1], pt[2] - prv[2]
        else:
            prv, nxt = spine[i - 1][0], spine[i + 1][0]
            tx, ty, tz = nxt[0] - prv[0], nxt[1] - prv[1], nxt[2] - prv[2]
        tl = math.sqrt(tx * tx + ty * ty + tz * tz) or 1.0
        tx, ty, tz = tx / tl, ty / tl, tz / tl
        # 构建正交标架
        ref = (0.0, 0.0, 1.0) if abs(tz) < 0.9 else (1.0, 0.0, 0.0)
        bx = ty * ref[2] - tz * ref[1]
        by = tz * ref[0] - tx * ref[2]
        bz = tx * ref[1] - ty * ref[0]
        bl = math.sqrt(bx * bx + by * by + bz * bz) or 1.0
        bx, by, bz = bx / bl, by / bl, bz / bl
        nx = by * tz - bz * ty
        ny = bz * tx - bx * tz
        nz = bx * ty - by * tx
        for j in range(segs + 1):
            a = (j / segs) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            vx = pt[0] + rad * (ca * bx + sa * nx)
            vy = pt[1] + rad * (ca * by + sa * ny)
            vz = pt[2] + rad * (ca * bz + sa * nz)
            verts.append((vx, vy, vz))
    stride = segs + 1
    for i in range(n - 1):
        v0, v1 = i / (n - 1), (i + 1) / (n - 1)
        for j in range(segs):
            i0 = i * stride + j
            i1 = i0 + 1
            i2 = i0 + stride + 1
            i3 = i0 + stride
            faces.append((i0, i1, i2, i3))
            u0, u1 = j / segs, (j + 1) / segs
            fuvs.append([
                map_uv_box(uv_box, u0, v0),
                map_uv_box(uv_box, u1, v0),
                map_uv_box(uv_box, u1, v1),
                map_uv_box(uv_box, u0, v1),
            ])
    return verts, faces, fuvs


def make_quad_panel(p0: Vec3, p1: Vec3, p2: Vec3, p3: Vec3, uv_box=(0.0, 0.0, 1.0, 1.0)) -> Mesh:
    u0, v0, u1, v1 = uv_box
    return [p0, p1, p2, p3], [(0, 1, 2, 3)], [[(u0, v1), (u1, v1), (u1, v0), (u0, v0)]]


def make_beam_tube_x(x0: float, x1: float, r0: float, r1: float, segs: int = 16, twist_deg: float = 0.0, u_reps: float = 2.0) -> Mesh:
    """沿 +X 轴延伸的 3D 激光束管体（供头部扫射光波与 Q 穿透光束使用，x=0 为发射源点）。"""
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    twist = math.radians(twist_deg)
    for i in range(segs + 1):
        a0 = (i / segs) * math.tau
        a1 = a0 + twist
        verts.append((x0, math.cos(a0) * r0, math.sin(a0) * r0))
        verts.append((x1, math.cos(a1) * r1, math.sin(a1) * r1))
    for i in range(segs):
        i0 = i * 2
        faces.append((i0, i0 + 2, i0 + 3, i0 + 1))
        v0, v1 = i / segs, (i + 1) / segs
        fuvs.append([(0.02, v0), (0.02, v1), (u_reps, v1), (u_reps, v0)])
    return verts, faces, fuvs


def make_beam_cross_x(x0: float, x1: float, half_w0: float, half_w1: float, planes: int = 3) -> Mesh:
    """沿 +X 轴延伸的多交叉发光面片（从任意俯视角都能看到耀眼立体核心光柱）。"""
    meshes: List[Mesh] = []
    for k in range(planes):
        a = (k / planes) * math.pi
        cy, cz = math.cos(a), math.sin(a)
        verts = [
            (x0, -cy * half_w0, -cz * half_w0),
            (x1, -cy * half_w1, -cz * half_w1),
            (x1, cy * half_w1, cz * half_w1),
            (x0, cy * half_w0, cz * half_w0),
        ]
        faces = [(0, 1, 2, 3)]
        fuvs = [[(0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98)]]
        meshes.append((verts, faces, fuvs))
    return merge_meshes(meshes)


def make_ring_yz(x_pos: float, r_in: float, r_out: float, segs: int = 24) -> Mesh:
    """垂直于 +X 光束轴的能量脉冲环。"""
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        a = (i / segs) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        verts.append((x_pos, ca * r_in, sa * r_in))
        verts.append((x_pos, ca * r_out, sa * r_out))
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


def make_ring_xy(r_in: float, r_out: float, z_in: float, z_out: float, segs: int = 28) -> Mesh:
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


def make_crossed_planes(w: float, h: float, z_center: float, planes: int = 3) -> Mesh:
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


def make_orbit_keys(t0: int, t1: int, radius: float, z0: float, z1: float, turns: float = 1.0, phase_deg: float = 0.0) -> List[Tuple[int, float, float, float]]:
    steps = max(24, int(round(max(1.0, abs(turns)) * 28)))
    p0 = math.radians(phase_deg)
    keys = []
    for i in range(steps + 1):
        u = i / steps
        ms = int(round(t0 + (t1 - t0) * u))
        a = p0 + u * turns * math.tau
        z = z0 + (z1 - z0) * u
        keys.append((ms, math.cos(a) * radius, math.sin(a) * radius, z))
    return keys


def make_beam_helix_keys(t0: int, t1: int, x0: float, x1: float, radius: float, turns: float = 2.0, phase_deg: float = 0.0) -> List[Tuple[int, float, float, float]]:
    steps = max(28, int(round(max(1.0, abs(turns)) * 20)))
    p0 = math.radians(phase_deg)
    keys = []
    for i in range(steps + 1):
        u = i / steps
        ms = int(round(t0 + (t1 - t0) * u))
        x = x0 + (x1 - x0) * u
        a = p0 + u * turns * math.tau
        keys.append((ms, x, math.cos(a) * radius, math.sin(a) * radius))
    return keys


# ---------------------------------------------------------------------------
# 2. 高清二次元角色贴图 + 特效贴图 + 6 套自定义厚涂图标
# ---------------------------------------------------------------------------
def save_blp(img: Image.Image, rel_path: str, *, opaque: bool = False, quality: int = 92) -> Path:
    out = RES_DIR / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    if opaque:
        raw = art.encode_blp1_jpeg(img.convert("RGB"), quality=quality, has_alpha=False)
    else:
        raw = art.encode_blp1_jpeg(img.convert("RGBA"), quality=quality, has_alpha=True)
    out.write_bytes(raw)
    art.decode_blp1_to_rgba(out)
    return out


# Body 512x512 UV Atlas 分区
UV_FACE  = (0.00, 0.00, 0.50, 0.50)  # 左上：二次元面容（正脸含大眼/腮红/发际）
UV_HAIR  = (0.50, 0.00, 1.00, 0.50)  # 右上：银白->天青淡紫渐变双马尾发丝
UV_DRESS = (0.00, 0.50, 0.50, 1.00)  # 左下：星夜深蓝+珍珠白+鎏金边星穹礼裙
UV_GOLD  = (0.50, 0.50, 0.75, 0.75)  # 右下左：星冠鎏金与水晶
UV_SKIN  = (0.75, 0.50, 1.00, 0.75)  # 右下右：柔和二次元肤色
UV_BOOTS = (0.50, 0.75, 1.00, 1.00)  # 右下底：过膝白金星辉长靴+丝带


def build_body_atlas(size: int = 512) -> Image.Image:
    img = Image.new("RGBA", (size, size), (242, 232, 224, 255))
    draw = ImageDraw.Draw(img)
    half = size // 2

    # --- 1) 左上 UV_FACE (0..256, 0..256): 居中为 +X 正脸 ---
    # 整区先铺银白后脑发色，中间 U=0.25..0.75 铺柔软杏白二次元脸蛋
    draw.rectangle([0, 0, half, half], fill=(230, 240, 255, 255))
    for x in range(half):
        # 细微发丝明暗
        s = int(12 * math.sin(x * 0.25))
        draw.line([(x, 0), (x, half)], fill=(min(255, 226 + s), min(255, 238 + s), 255, 255))
    # 脸颊区（正脸在 u=0.5 附近）
    face_l, face_r = int(half * 0.28), int(half * 0.72)
    face_t, face_b = int(half * 0.24), int(half * 0.86)
    draw.rounded_rectangle([face_l, face_t, face_r, face_b], radius=28, fill=(255, 234, 220, 255))
    # 柔和刘海（锯齿齐刘海）
    bangs_pts = [
        (face_l - 8, 0), (face_r + 8, 0),
        (face_r + 8, int(half * 0.42)),
        (int(half * 0.68), int(half * 0.34)),
        (int(half * 0.61), int(half * 0.43)),
        (int(half * 0.54), int(half * 0.33)),
        (int(half * 0.50), int(half * 0.44)),
        (int(half * 0.44), int(half * 0.33)),
        (int(half * 0.37), int(half * 0.43)),
        (int(half * 0.31), int(half * 0.35)),
        (face_l - 8, int(half * 0.42)),
    ]
    draw.polygon(bangs_pts, fill=(238, 246, 255, 255))
    # 粉嫩脸颊腮红
    blush = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    bd.ellipse([int(half * 0.32), int(half * 0.58), int(half * 0.42), int(half * 0.66)], fill=(255, 145, 165, 130))
    bd.ellipse([int(half * 0.58), int(half * 0.58), int(half * 0.68), int(half * 0.66)], fill=(255, 145, 165, 130))
    blush = blush.filter(ImageFilter.GaussianBlur(radius=4))
    img.alpha_composite(blush)
    draw = ImageDraw.Draw(img)
    # 闪亮星青色二次元大眼睛（左右对称）
    for ex_f in (0.41, 0.59):
        cx = int(half * ex_f)
        cy = int(half * 0.52)
        ew, eh = 13, 15
        # 上睫毛弧
        draw.ellipse([cx - ew - 2, cy - eh - 2, cx + ew + 2, cy + eh], fill=(28, 36, 72, 255))
        # 眼白
        draw.ellipse([cx - ew, cy - eh + 2, cx + ew, cy + eh], fill=(252, 254, 255, 255))
        # 虹膜深星蓝 -> 亮青渐变
        draw.ellipse([cx - ew + 2, cy - eh + 3, cx + ew - 2, cy + eh - 1], fill=(24, 96, 220, 255))
        draw.ellipse([cx - ew + 4, cy - eh + 8, cx + ew - 4, cy + eh - 2], fill=(80, 224, 255, 255))
        # 深邃瞳孔 + 双星高光
        draw.ellipse([cx - 5, cy - 4, cx + 5, cy + 5], fill=(16, 36, 108, 255))
        draw.ellipse([cx - 6, cy - 8, cx - 1, cy - 3], fill=(255, 255, 255, 255))
        draw.ellipse([cx + 2, cy + 3, cx + 5, cy + 6], fill=(255, 255, 255, 255))
    # 额心星冠印记
    tcx, tcy = int(half * 0.50), int(half * 0.31)
    draw.polygon([(tcx, tcy - 8), (tcx + 5, tcy), (tcx, tcy + 8), (tcx - 5, tcy)], fill=(86, 236, 255, 255), outline=(255, 212, 84, 255))
    # 甜美微笑小嘴
    draw.arc([int(half * 0.46), int(half * 0.65), int(half * 0.54), int(half * 0.72)], 15, 165, fill=(212, 102, 118, 255), width=2)

    # --- 2) 右上 UV_HAIR (256..512, 0..256): 银白 -> 天蓝 -> 淡星紫丝滑发丝渐变 ---
    for y in range(half):
        t = y / max(1, half - 1)
        # 顶部圣洁银白 -> 中段梦幻天青 -> 发梢淡紫蓝
        if t < 0.55:
            k = t / 0.55
            r = int(246 * (1 - k) + 190 * k)
            g = int(250 * (1 - k) + 230 * k)
            b = int(255 * (1 - k) + 255 * k)
        else:
            k = (t - 0.55) / 0.45
            r = int(190 * (1 - k) + 150 * k)
            g = int(230 * (1 - k) + 178 * k)
            b = 255
        draw.line([(half, y), (size - 1, y)], fill=(r, g, b, 255))
    for x in range(half, size, 3):
        hi = 16 if ((x // 3) % 2 == 0) else -10
        for y in range(0, half, 2):
            p = img.getpixel((x, y))
            img.putpixel((x, y), (max(0, min(255, p[0] + hi)), max(0, min(255, p[1] + hi)), min(255, p[2] + max(0, hi)), 255))
    # 天使发环高光带
    draw.rectangle([half, int(half * 0.24), size - 1, int(half * 0.30)], fill=(255, 255, 255, 255))

    # --- 3) 左下 UV_DRESS (0..256, 256..512): 珍珠白水手上衣 + 星夜深蓝金边百褶裙 ---
    for y in range(half, size):
        t = (y - half) / max(1, half - 1)
        if t < 0.42:
            # 上半身珍珠白配天蓝领结光影
            c = (244, 248, 255, 255)
        elif t < 0.48:
            # 鎏金星光腰带
            c = (255, 212, 82, 255)
        elif t < 0.88:
            # 深星夜皇家蓝裙身 + 星空渐变
            k = (t - 0.48) / 0.40
            c = (int(28 + 26 * k), int(48 + 70 * k), int(124 + 98 * k), 255)
        elif t < 0.93:
            # 下摆双金边
            c = (255, 218, 96, 255)
        else:
            c = (120, 232, 255, 255)
        draw.line([(0, y), (half - 1, y)], fill=c)
    # 裙褶竖向星辉纹与小星星点缀
    for x in range(0, half, 16):
        draw.line([(x, half + int(half * 0.48)), (x, size - 1)], fill=(18, 30, 82, 255), width=2)
    rng = np.random.default_rng(2026)
    for _ in range(42):
        sx = int(rng.integers(6, half - 6))
        sy = int(rng.integers(half + int(half * 0.52), size - 22))
        draw.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(220, 248, 255, 255))
    # 胸口亮青星徽
    draw.polygon([(half // 2, half + 32), (half // 2 + 18, half + 54), (half // 2, half + 76), (half // 2 - 18, half + 54)],
                 fill=(92, 232, 255, 255), outline=(255, 216, 92, 255))

    # --- 4) 右下左 UV_GOLD (256..384, 256..384): 圣洁鎏金 + 青色星晶 ---
    q = size // 4
    for y in range(half, half + q):
        t = (y - half) / max(1, q - 1)
        c = (255, int(226 - 40 * t), int(122 - 64 * t), 255)
        draw.line([(half, y), (half + q - 1, y)], fill=c)
    draw.ellipse([half + 24, half + 24, half + q - 24, half + q - 24], fill=(116, 244, 255, 255), outline=(255, 246, 190, 255), width=4)

    # --- 5) 右下右 UV_SKIN (384..512, 256..384): 柔和二次元暖白肤色 ---
    draw.rectangle([half + q, half, size - 1, half + q - 1], fill=(255, 232, 216, 255))

    # --- 6) 右下底 UV_BOOTS (256..512, 384..512): 纯白过膝袜 + 精致细金边 + 星夜蓝短靴 ---
    for y in range(half + q, size):
        t = (y - (half + q)) / max(1, q - 1)
        if t < 0.05:
            c = (255, 218, 96, 255)
        elif t < 0.68:
            c = (244, 249, 255, 255)
        elif t < 0.74:
            c = (112, 226, 255, 255)
        else:
            c = (34, 62, 146, 255)
        draw.line([(half, y), (size - 1, y)], fill=c)

    return img


def build_wings_tex(size: int = 256) -> Image.Image:
    """透亮二次元星光天使羽翼（Additive 贴图：白青内核 + 幻彩天蓝淡紫羽梢）。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    # 主翼弧形轮廓（U=0 为翼根，U=1 为翼尖；V=0 上缘，V=1 下缘羽毛）
    top_curve = 0.14 + 0.18 * (U ** 1.4)
    bot_curve = 0.90 - 0.30 * (U ** 1.2) + 0.08 * np.sin(U * math.tau * 4.5) * (0.4 + 0.6 * U)
    inside = (V >= top_curve) & (V <= bot_curve)
    mask = gaussian_filter(inside.astype(np.float32), sigma=2.4)
    # 多层发光羽枝纹
    feathers = (0.5 + 0.5 * np.cos((U * 6.5 - V * 3.0) * math.tau)) ** 2.2
    spine = np.exp(-(((V - (top_curve + 0.08)) / 0.09) ** 2.0)) * (1.0 - U * 0.35)
    fade_x = np.clip((U / 0.12), 0.0, 1.0) * np.clip(((1.0 - U) / 0.14), 0.0, 1.0)
    alpha = np.clip((mask * (0.42 + 0.55 * feathers) + spine * 0.85) * fade_x, 0.0, 1.0)
    hot = np.clip(spine + feathers * 0.45, 0.0, 1.0)
    rr = np.clip(0.38 + 0.42 * U + 0.45 * hot, 0.0, 1.0)
    gg = np.clip(0.76 - 0.12 * U + 0.32 * hot, 0.0, 1.0)
    bb = np.ones_like(U)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_halo_tex(size: int = 256) -> Image.Image:
    """二次元星穹八芒星光环（青金双环 + 清晰星芒射线）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y)
    ang = np.arctan2(y, x)
    outer = np.exp(-(((r - 0.80) / 0.045) ** 2.0))
    inner = np.exp(-(((r - 0.56) / 0.035) ** 2.0)) * 0.85
    star4 = (np.abs(np.cos(ang * 2.0)) ** 14.0) * (1.0 - np.clip((r - 0.10) / 0.84, 0, 1))
    star8 = (np.abs(np.cos(ang * 4.0 + math.pi / 4.0)) ** 10.0) * (1.0 - np.clip((r - 0.10) / 0.64, 0, 1)) * 0.72
    ticks = (np.cos(ang * 12.0) > 0.78).astype(np.float32) * np.exp(-(((r - 0.68) / 0.06) ** 2.0)) * 0.85
    ticks = gaussian_filter(ticks, sigma=0.9)
    core = np.exp(-((r / 0.22) ** 2.2))
    edge = 1.0 - np.clip((r - 0.88) / 0.11, 0, 1)
    alpha = np.clip((outer + inner + star4 * 0.95 + star8 + ticks + core * 0.85) * edge, 0.0, 1.0)
    gold = np.clip(outer * 0.85 + ticks, 0.0, 1.0)
    cyan = np.clip(inner + star4 + star8 + core, 0.0, 1.0)
    rr = np.clip(0.32 * cyan + 1.00 * gold + 0.55 * core, 0.0, 1.0)
    gg = np.clip(0.88 * cyan + 0.82 * gold + 0.45 * core, 0.0, 1.0)
    bb = np.clip(1.00 * cyan + 0.28 * gold + 0.40 * core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_beam_tex(size: int = 256) -> Image.Image:
    """参考图级高冲击力动漫激光贴图（U 轴 100% 无缝周期滚动无断截！）：
    中心炽白过曝核 -> 电青星芒 -> 绚丽电浆紫红边缘，配高速纵向能量流纹，在亮色草地/石地同样极度醒目！"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dv = np.abs(V - 0.5) * 2.0
    # 炽白核心（宽而刺眼）+ 绚丽紫青电浆中带 + 柔顺外晕
    core = np.exp(-((dv / 0.28) ** 2.4))
    inner_band = np.exp(-((dv / 0.56) ** 2.0))
    outer_aura = np.exp(-((dv / 0.86) ** 1.8))
    # 沿 U 轴 100% 周期无缝的高速能量激流纹（无首尾黑边断截！）
    streak1 = (0.5 + 0.5 * np.sin(U * math.tau * 3.0 + V * math.tau * 2.0)) ** 2.0
    streak2 = (0.5 + 0.5 * np.sin(U * math.tau * 5.0 - V * math.tau * 3.0)) ** 2.4
    pulse = 0.86 + 0.14 * np.sin(U * math.tau * 4.0)
    v_fade = 1.0 - np.clip((dv - 0.82) / 0.18, 0.0, 1.0)
    alpha = np.clip((core * 1.0 + inner_band * 0.82 + outer_aura * 0.48 + (streak1 * 0.40 + streak2 * 0.30) * inner_band) * pulse * v_fade, 0.0, 1.0)
    # 色彩层次：核心纯白(1,1,1) -> 过渡绚丽紫红/星青电浆 -> 外缘深紫罗兰发光
    magenta_mix = np.clip((dv - 0.18) / 0.55, 0.0, 1.0)
    rr = np.clip(core * 1.0 + inner_band * (0.52 + 0.46 * magenta_mix) + streak2 * 0.35 * inner_band, 0.0, 1.0)
    gg = np.clip(core * 0.98 + inner_band * (0.76 - 0.48 * magenta_mix) + streak1 * 0.32 * inner_band, 0.0, 1.0)
    bb = np.clip(core * 1.0 + outer_aura * 1.0, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_plasma_plume_tex(size: int = 256) -> Image.Image:
    """参考图级冲天沸腾白热紫红等离子喷焰贴图（底部宽大爆发 -> 顶部多股炽热火焰舌，边缘自然羽化无硬框！）。"""
    u = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)  # v=0 顶部 -> v=1 底部地面
    X, V = np.meshgrid(u, v)
    # 底部宽大、向上略微收束翻卷的火柱包络
    h_frac = 1.0 - V  # 0=地面, 1=顶焰
    width_env = 0.56 * (1.0 - 0.42 * (h_frac ** 1.15)) + 0.10 * np.sin(h_frac * math.pi * 2.5)
    # 有机火焰湍流扭动（让火焰呈参考图般的沸腾云火形态，绝非规则几何！）
    wobble = 0.14 * np.sin(h_frac * math.tau * 2.2 + X * 3.1) + 0.08 * np.cos(h_frac * math.tau * 3.8 - X * 5.2)
    d_x = np.abs(X + wobble * (0.35 + 0.65 * h_frac)) / np.maximum(0.15, width_env)
    turb = 0.76 + 0.24 * np.sin(X * 7.5 + h_frac * 9.0) * np.cos(X * 4.5 - h_frac * 6.5)
    v_top_fade = np.clip((1.0 - h_frac) / 0.28, 0.0, 1.0)
    v_bot_fade = np.clip(h_frac / 0.10, 0.0, 1.0)
    x_edge_fade = 1.0 - np.clip((np.abs(X) - 0.80) / 0.19, 0.0, 1.0)
    core = np.exp(-((d_x / 0.46) ** 2.2)) * np.exp(-(((h_frac - 0.34) / 0.46) ** 2.0))
    plume = np.exp(-((d_x / 0.92) ** 2.0)) * turb * v_top_fade * v_bot_fade * x_edge_fade
    alpha = np.clip(plume * 0.92 + core * 0.65, 0.0, 1.0)
    # 炽白核心 -> 霓虹洋红/紫罗兰外焰 -> 极淡电青火尖
    rr = np.clip(core * 1.0 + plume * 0.96, 0.0, 1.0)
    gg = np.clip(core * 0.95 + plume * (0.28 + 0.32 * core), 0.0, 1.0)
    bb = np.clip(core * 1.0 + plume * 1.00, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_scorch_crater_tex(size: int = 256) -> Image.Image:
    """参考图级地面焦黑灼烧深坑与余烬贴图（Blend 暗色焦土底痕 + 中心淡紫炽热裂纹，边缘柔和羽化）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    ang = np.arctan2(Y, X)
    # 有机不规则焦土边缘
    noise = 0.09 * np.sin(ang * 5.0 + r * 6.0) + 0.06 * np.cos(ang * 9.0 - r * 4.0)
    rn = np.maximum(0.0, r + noise)
    soot = np.exp(-((rn / 0.65) ** 2.6)) * (1.0 - np.clip((r - 0.82) / 0.17, 0.0, 1.0))
    # 中心细微紫红熔灼裂纹
    cracks = (np.abs(np.sin(ang * 7.0 + r * 4.5)) < 0.09).astype(np.float32) * np.exp(-((r / 0.42) ** 2.0))
    hot_core = np.exp(-((r / 0.24) ** 2.2)) * 0.45 + cracks * 0.55
    alpha = np.clip(soot * 0.94, 0.0, 0.94)
    rr = np.clip(0.06 + 0.58 * hot_core, 0.0, 1.0)
    gg = np.clip(0.04 + 0.18 * hot_core, 0.0, 1.0)
    bb = np.clip(0.09 + 0.68 * hot_core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_shock_ripple_tex(size: int = 256) -> Image.Image:
    """高冲击力霓虹紫青同心冲击波纹贴图（用于地面扩张波动 WaveRing 与光束高速冲击环）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    ang = np.arctan2(Y, X)
    crest = np.exp(-(((r - 0.78) / 0.095) ** 2.0))
    trail = np.exp(-(((r - 0.63) / 0.15) ** 2.0)) * 0.60 * (r < 0.78)
    rays = (0.74 + 0.26 * np.sin(ang * 16.0))
    edge = 1.0 - np.clip((r - 0.90) / 0.09, 0.0, 1.0)
    alpha = np.clip((crest * 1.0 + trail) * rays * edge, 0.0, 1.0)
    # 外波峰纯白电青，内拖尾霓虹洋红紫
    rr = np.clip(0.96 * crest + 0.90 * trail, 0.0, 1.0)
    gg = np.clip(0.93 * crest + 0.36 * trail, 0.0, 1.0)
    bb = np.clip(1.00 * (crest + trail), 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_spark_tex(size: int = 128) -> Image.Image:
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y)
    core = np.exp(-((r / 0.20) ** 2.0))
    cross = (np.exp(-((np.abs(x) / 0.05) ** 2.0)) * np.exp(-((np.abs(y) / 0.76) ** 2.0))
             + np.exp(-((np.abs(y) / 0.05) ** 2.0)) * np.exp(-((np.abs(x) / 0.76) ** 2.0))) * 0.95
    edge = 1.0 - np.clip((r - 0.78) / 0.20, 0, 1)
    alpha = np.clip((core + cross) * edge, 0.0, 1.0)
    rr = np.clip(0.55 + 0.45 * core, 0.0, 1.0)
    gg = np.clip(0.90 + 0.10 * core, 0.0, 1.0)
    bb = np.ones_like(r)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_portrait_bg(size: int = 256) -> Image.Image:
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dist = np.sqrt((U - 0.5) ** 2 + (V - 0.42) ** 2)
    glow = np.exp(-((dist / 0.48) ** 2.0))
    aurora = np.exp(-(((V - 0.35 - 0.12 * np.sin(U * math.tau)) / 0.18) ** 2.0)) * 0.55
    rr = np.clip(0.05 + 0.16 * glow + 0.18 * aurora, 0.0, 1.0)
    gg = np.clip(0.09 + 0.34 * glow + 0.28 * aurora, 0.0, 1.0)
    bb = np.clip(0.24 + 0.58 * glow + 0.45 * aurora, 0.0, 1.0)
    img = Image.fromarray(np.clip(np.stack([rr, gg, bb], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)
    rng = np.random.default_rng(77)
    for _ in range(55):
        sx, sy = int(rng.integers(4, size - 4)), int(rng.integers(4, size - 4))
        rad = int(rng.integers(1, 3))
        draw.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=(220, 246, 255))
    return img


def draw_icon_frame(base: Image.Image, passive: bool = False) -> Image.Image:
    im = base.resize((64, 64), Image.Resampling.LANCZOS).convert("RGBA")
    draw = ImageDraw.Draw(im)
    if passive:
        draw.rectangle([0, 0, 63, 63], outline=(40, 56, 86, 255), width=2)
    else:
        draw.rectangle([0, 0, 63, 63], outline=(24, 28, 42, 255), width=2)
        draw.rectangle([2, 2, 61, 61], outline=(168, 224, 255, 255), width=1)
        draw.rectangle([3, 3, 60, 60], outline=(255, 214, 96, 255), width=1)
    return im


def build_all_icons() -> List[Path]:
    icons_dir = RES_DIR / "astral" / "icons"
    dis_dir = RES_DIR / "ReplaceableTextures" / "CommandButtonsDisabled"
    icons_dir.mkdir(parents=True, exist_ok=True)
    dis_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    def emit_icon(name: str, paint_fn, passive: bool = False) -> None:
        canvas = Image.new("RGBA", (128, 128), (14, 22, 54, 255))
        paint_fn(canvas)
        glow = canvas.filter(ImageFilter.GaussianBlur(radius=4))
        canvas = Image.blend(canvas, glow, alpha=0.22)
        icon = draw_icon_frame(canvas, passive=passive)
        out_p = icons_dir / name
        out_p.write_bytes(art.encode_blp1_jpeg(icon.convert("RGB"), quality=90, has_alpha=False))
        dis_img = art.make_disabled_icon(icon)
        (dis_dir / ("DIS" + name)).write_bytes(art.encode_blp1_jpeg(dis_img, quality=85, has_alpha=False))
        written.append(out_p)

    # 1) Hero portrait icon (二次元银发少女特写 + 青色大眼 + 额心星冠)
    def paint_hero(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            t = y / 127.0
            d.line([(0, y), (127, y)], fill=(int(18 + 24 * t), int(34 + 62 * t), int(92 + 102 * t), 255))
        # 背景光环
        d.ellipse([18, 10, 110, 102], outline=(255, 218, 96, 255), width=4)
        d.ellipse([24, 16, 104, 96], outline=(100, 235, 255, 255), width=2)
        # 飘逸银白双马尾
        d.polygon([(26, 44), (10, 96), (22, 124), (42, 92)], fill=(196, 230, 255, 255))
        d.polygon([(102, 44), (118, 96), (106, 124), (86, 92)], fill=(196, 230, 255, 255))
        # 肩部礼服
        d.polygon([(34, 127), (46, 94), (82, 94), (94, 127)], fill=(34, 58, 140, 255))
        d.polygon([(50, 96), (64, 118), (78, 96)], fill=(246, 250, 255, 255))
        # 头发轮廓 + 鹅蛋脸
        d.ellipse([30, 20, 98, 92], fill=(234, 244, 255, 255))
        d.ellipse([38, 38, 90, 94], fill=(255, 234, 220, 255))
        # 刘海
        d.polygon([(36, 36), (92, 36), (88, 56), (76, 46), (64, 58), (52, 46), (40, 56)], fill=(240, 248, 255, 255))
        # 二次元青蓝大眼
        for cx in (51, 77):
            d.ellipse([cx - 8, 58, cx + 8, 76], fill=(20, 38, 90, 255))
            d.ellipse([cx - 6, 60, cx + 6, 75], fill=(64, 216, 255, 255))
            d.ellipse([cx - 3, 63, cx + 3, 70], fill=(16, 34, 96, 255))
            d.ellipse([cx - 4, 61, cx - 1, 64], fill=(255, 255, 255, 255))
        # 鎏金星冠
        d.polygon([(46, 34), (64, 18), (82, 34), (64, 42)], fill=(255, 212, 82, 255))
        d.polygon([(64, 24), (70, 33), (64, 40), (58, 33)], fill=(110, 246, 255, 255))

    # 2) Q: 星芒折射
    def paint_q(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            d.line([(0, y), (127, y)], fill=(12, 26, 68, 255))
        d.line([(10, 108), (64, 64)], fill=(70, 218, 255, 255), width=14)
        d.line([(10, 108), (64, 64)], fill=(240, 254, 255, 255), width=6)
        d.line([(64, 64), (118, 22)], fill=(96, 232, 255, 255), width=12)
        d.line([(64, 64), (120, 68)], fill=(255, 214, 92, 255), width=8)
        d.line([(64, 64), (82, 118)], fill=(180, 146, 255, 255), width=8)
        d.polygon([(64, 42), (82, 64), (64, 86), (46, 64)], fill=(255, 255, 255, 255), outline=(92, 238, 255, 255))

    # 3) W: 星穹引力环
    def paint_w(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            d.line([(0, y), (127, y)], fill=(16, 20, 64, 255))
        d.ellipse([14, 14, 114, 114], outline=(168, 128, 255, 255), width=6)
        d.ellipse([26, 26, 102, 102], outline=(76, 224, 255, 255), width=5)
        d.polygon([(64, 18), (74, 54), (110, 64), (74, 74), (64, 110), (54, 74), (18, 64), (54, 54)], fill=(116, 238, 255, 255), outline=(255, 220, 110, 255))
        d.ellipse([52, 52, 76, 76], fill=(255, 255, 255, 255))

    # 4) E: 光翼瞬步
    def paint_e(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            d.line([(0, y), (127, y)], fill=(14, 34, 76, 255))
        d.polygon([(64, 72), (12, 24), (18, 64), (36, 84), (54, 88)], fill=(112, 234, 255, 255), outline=(245, 252, 255, 255))
        d.polygon([(64, 72), (116, 24), (110, 64), (92, 84), (74, 88)], fill=(112, 234, 255, 255), outline=(245, 252, 255, 255))
        d.polygon([(64, 48), (76, 74), (64, 100), (52, 74)], fill=(255, 222, 108, 255))
        d.ellipse([58, 66, 70, 80], fill=(255, 255, 255, 255))

    # 5) R: 天穹极光·星冠扫射（头部星冠射出通天扫射激光！）
    def paint_r(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            d.line([(0, y), (127, y)], fill=(14, 18, 56, 255))
        # 耀眼斜向扫射主激光柱
        d.polygon([(36, 30), (52, 22), (124, 102), (96, 124)], fill=(70, 220, 255, 255))
        d.polygon([(40, 28), (48, 24), (116, 108), (104, 118)], fill=(255, 255, 255, 255))
        # 地面冲击爆裂弧
        d.ellipse([78, 92, 124, 124], outline=(255, 214, 82, 255), width=5)
        # 左上方发光星冠与光翼轮廓
        d.ellipse([14, 12, 58, 56], outline=(255, 218, 92, 255), width=4)
        d.polygon([(22, 34), (36, 14), (50, 34), (36, 46)], fill=(255, 244, 190, 255))
        d.ellipse([30, 24, 46, 40], fill=(120, 248, 255, 255))

    # 6) Passive: 星辉过载
    def paint_pas(im: Image.Image) -> None:
        d = ImageDraw.Draw(im)
        for y in range(128):
            d.line([(0, y), (127, y)], fill=(18, 24, 58, 255))
        for cx, cy, col in [(64, 30, (255, 220, 104, 255)), (34, 68, (96, 232, 255, 255)), (94, 68, (186, 148, 255, 255)), (64, 96, (124, 244, 255, 255))]:
            d.polygon([(cx, cy - 16), (cx + 6, cy - 6), (cx + 16, cy), (cx + 6, cy + 6), (cx, cy + 16), (cx - 6, cy + 6), (cx - 16, cy), (cx - 6, cy - 6)], fill=col)
        d.ellipse([54, 54, 74, 74], fill=(255, 255, 255, 255))

    emit_icon("BTNAstralMaidenHero.blp", paint_hero)
    emit_icon("BTNAstralQ.blp", paint_q)
    emit_icon("BTNAstralW.blp", paint_w)
    emit_icon("BTNAstralE.blp", paint_e)
    emit_icon("BTNAstralR.blp", paint_r)
    emit_icon("PASBTNAstralPassive.blp", paint_pas, passive=True)
    return written


# ---------------------------------------------------------------------------
# 3. 主角色 3D 模型（AstralMaiden.mdx）与特写头像（AstralMaiden_Portrait.mdx）
# ---------------------------------------------------------------------------
def build_maiden_geometry() -> Dict[str, Mesh]:
    """构建精致二次元少女全身几何分块（头身比 ~1:4.8，大双马尾 + 星冠 + 星光羽翼）。"""
    # 头部（稍大二次元比例，正脸朝 +X）
    head = make_ellipsoid((0.0, 0.0, 86.0), (14.5, 13.8, 15.0), UV_FACE, stacks=12, slices=20, face_front_u=True)
    # 精致小巧额心鎏金星冠（贴合发际线上缘，绝不遮挡双眼）
    tiara_band = make_ring_xy(12.4, 14.2, 95.5, 97.6, segs=20)
    tiara_gem = make_ellipsoid((13.6, 0.0, 98.2), (2.4, 2.2, 3.6), UV_GOLD, stacks=8, slices=10)
    tiara_spike_l = make_curved_tube([((10.0, 6.2, 97.0), 1.4), ((12.2, 9.2, 103.5), 0.5)], UV_GOLD, segs=6)
    tiara_spike_r = make_curved_tube([((10.0, -6.2, 97.0), 1.4), ((12.2, -9.2, 103.5), 0.5)], UV_GOLD, segs=6)
    tiara = merge_meshes([tiara_band, tiara_gem, tiara_spike_l, tiara_spike_r])

    # 飘逸后掠长双马尾（从耳后斜向后垂落，绝不遮挡/穿模双臂）+ 对称鎏金发结
    tie_l = make_ellipsoid((-7.0, 13.5, 90.0), (3.4, 3.4, 3.4), UV_GOLD, stacks=6, slices=8)
    tie_r = make_ellipsoid((-7.0, -13.5, 90.0), (3.4, 3.4, 3.4), UV_GOLD, stacks=6, slices=8)
    tail_l = merge_meshes([tie_l, make_curved_tube([
        ((-7.0, 14.0, 89.0), 5.6),
        ((-16.0, 21.0, 74.0), 6.6),
        ((-23.0, 26.0, 54.0), 6.0),
        ((-29.0, 29.0, 32.0), 4.4),
        ((-34.0, 32.0, 15.0), 2.0),
    ], UV_HAIR, segs=10)])
    tail_r = merge_meshes([tie_r, make_curved_tube([
        ((-7.0, -14.0, 89.0), 5.6),
        ((-16.0, -21.0, 74.0), 6.6),
        ((-23.0, -26.0, 54.0), 6.0),
        ((-29.0, -29.0, 32.0), 4.4),
        ((-34.0, -32.0, 15.0), 2.0),
    ], UV_HAIR, segs=10)])
    # 后脑飘逸长发帘
    hair_back = make_curved_tube([
        ((-9.0, 0.0, 88.0), 10.5),
        ((-14.0, 0.0, 72.0), 9.2),
        ((-17.0, 0.0, 56.0), 6.4),
    ], UV_HAIR, segs=10)

    # 纤细二次元上身 + 鎏金领结 + 星夜百褶裙
    torso = make_lathe_z([
        (48.0, 8.8, 10.5),
        (56.0, 7.6, 9.2),
        (64.0, 9.6, 11.8),
        (70.0, 8.2, 10.2),
        (73.5, 4.5, 4.8),
    ], UV_DRESS, segs=16)
    neck = make_lathe_z([(72.0, 4.0, 4.0), (77.0, 3.8, 3.8)], UV_SKIN, segs=10)
    skirt = make_lathe_z([
        (26.0, 24.5, 25.5),
        (34.0, 19.5, 20.5),
        (42.5, 13.2, 14.2),
        (49.5, 9.2, 10.6),
    ], UV_DRESS, segs=24, pleat_amp=0.075, pleat_freq=12)

    # 双臂（带自然微弯袖手）
    arm_l = make_curved_tube([
        ((0.0, 11.5, 67.0), 3.4),
        ((4.5, 16.5, 56.0), 3.0),
        ((10.5, 18.0, 46.5), 2.6),
    ], UV_SKIN, segs=8)
    arm_r = make_curved_tube([
        ((0.0, -11.5, 67.0), 3.4),
        ((4.5, -16.5, 56.0), 3.0),
        ((10.5, -18.0, 46.5), 2.6),
    ], UV_SKIN, segs=8)

    # 双腿（纯正杏白肤色大腿至膝盖 z=19，膝下白袜星蓝短靴，彻底消除黄色大腿）
    leg_l = merge_meshes([
        make_curved_tube([((0.0, 6.5, 36.0), 4.6), ((0.5, 7.0, 19.0), 3.8)], UV_SKIN, segs=8),
        make_curved_tube([((0.5, 7.0, 19.0), 4.0), ((1.5, 7.4, 3.0), 3.7), ((5.5, 7.4, 1.5), 3.1)], UV_BOOTS, segs=8),
    ])
    leg_r = merge_meshes([
        make_curved_tube([((0.0, -6.5, 36.0), 4.6), ((0.5, -7.0, 19.0), 3.8)], UV_SKIN, segs=8),
        make_curved_tube([((0.5, -7.0, 19.0), 4.0), ((1.5, -7.4, 3.0), 3.7), ((5.5, -7.4, 1.5), 3.1)], UV_BOOTS, segs=8),
    ])

    # 星光双翼（左右各双层羽片，斜向后上方优雅伸展）
    wing_l = merge_meshes([
        make_quad_panel((-9.0, 8.0, 62.0), (-28.0, 56.0, 94.0), (-22.0, 60.0, 66.0), (-9.0, 10.0, 48.0)),
        make_quad_panel((-11.0, 9.0, 56.0), (-29.0, 44.0, 42.0), (-23.0, 38.0, 25.0), (-10.0, 8.0, 44.0)),
    ])
    wing_r = merge_meshes([
        make_quad_panel((-9.0, -8.0, 62.0), (-28.0, -56.0, 94.0), (-22.0, -60.0, 66.0), (-9.0, -10.0, 48.0)),
        make_quad_panel((-11.0, -9.0, 56.0), (-29.0, -44.0, 42.0), (-23.0, -38.0, 25.0), (-10.0, -8.0, 44.0)),
    ])

    # 脑后悬浮八芒星穹光环（立在头后）
    back_halo = make_ring_yz(-18.0, 15.0, 30.0, segs=24)
    bh_v = [(v[0], v[1], v[2] + 88.0) for v in back_halo[0]]
    back_halo = (bh_v, back_halo[1], back_halo[2])

    # 悬浮于腰侧的精致星光棱晶（不再浮在脸旁抢镜）
    orb = make_crossed_planes(14.0, 14.0, 56.0, planes=2)
    orb = ([(v[0] + 10.0, v[1] - 28.0, v[2]) for v in orb[0]], orb[1], orb[2])

    return {
        "head": merge_meshes([head, hair_back]),
        "tiara": tiara,
        "tail_l": tail_l,
        "tail_r": tail_r,
        "torso": merge_meshes([torso, neck]),
        "skirt": skirt,
        "arm_l": arm_l,
        "arm_r": arm_r,
        "leg_l": leg_l,
        "leg_r": leg_r,
        "wing_l": wing_l,
        "wing_r": wing_r,
        "back_halo": back_halo,
        "orb": orb,
    }


def build_maiden_model_spec() -> dict:
    parts = build_maiden_geometry()
    # 完整 War3 英雄序列（含大招浮空扫射专属 Spell Channel）
    sequences = [
        ("Stand",         0,     2000, False),
        ("Stand Ready",   2333,  4000, False),
        ("Walk",          4333,  5333, False, 320.0),
        ("Attack - 1",    5666,  6666, True),
        ("Attack - 2",    7000,  8000, True),
        ("Spell",         8333,  9500, True),
        ("Spell Channel", 9833,  11833, False),
        ("Death",         12166, 13666, True),
        ("Dissipate",     14000, 15800, True),
    ]
    textures = [
        r"astral\textures\AstralMaidenBody.blp",   # 0
        r"astral\textures\AstralMaidenWings.blp",  # 1
        r"astral\textures\AstralMaidenHalo.blp",   # 2
        r"astral\textures\AstralSpark.blp",        # 3
        r"common\textures\CommonRibbonTrail.blp",  # 4
    ]
    materials = [
        {"tex_id": 0, "filter_mode": "None", "unshaded": False, "two_sided": True, "no_depth_set": False},
        {"tex_id": 1, "filter_mode": "Additive", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
        {"tex_id": 2, "filter_mode": "Additive", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.88},
        {"tex_id": 4, "filter_mode": "Additive", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.72},
    ]

    bones = [
        # 0 Root
        {"name": "Root", "pivot": (0, 0, 0),
         "trn": [(0, 0, 0, 4), (1000, 0, 0, 10), (2000, 0, 0, 4),
                 (2333, 0, 0, 8), (3166, 0, 0, 14), (4000, 0, 0, 8),
                 (4333, 0, 0, 6), (4833, 0, 0, 12), (5333, 0, 0, 6),
                 (9833, 0, 0, 14), (10833, 0, 0, 22), (11833, 0, 0, 14),
                 (12166, 0, 0, 4), (13666, 0, 0, -18), (15800, 0, 0, -42)],
         "rot": [(0, 0, 0, 0), (12166, 0, 0, 0), (13666, 0, -78, 0), (15800, 0, -85, 0)]},
        # 1 Torso
        {"name": "Torso", "parent": 0, "pivot": (0, 0, 48),
         "rot": [(0, 0, 0, 0), (4333, 0, 10, 0), (5333, 0, 10, 0),
                 (5666, 0, 0, -12), (6166, 0, 8, 16), (6666, 0, 0, 0),
                 (8333, 0, -8, 0), (8900, 0, -14, 0), (9500, 0, 0, 0),
                 (9833, 0, -12, 0), (10833, 0, -16, 0), (11833, 0, -12, 0)]},
        # 2 Head
        {"name": "Head", "parent": 1, "pivot": (0, 0, 76),
         "rot": [(0, 0, 0, 0), (1000, 0, -2, 3), (2000, 0, 0, 0),
                 (9833, 0, -4, 0), (10833, 0, -2, 4), (11833, 0, -4, 0)]},
        # 3 TiaraGem (额心星冠：精致微涨，绝不挡眼)
        {"name": "TiaraGem", "parent": 2, "pivot": (13.6, 0, 98.2),
         "scl": [(0, 1.0), (8333, 1.0), (8900, 1.08), (9500, 1.0), (9833, 1.08), (10833, 1.14), (11833, 1.08)]},
        # 4 TwinTailL
        {"name": "TwinTailL", "parent": 2, "pivot": (-7, 14, 89),
         "rot": [(0, 4, -8, 0), (1000, 10, -14, 6), (2000, 4, -8, 0),
                 (4333, 8, -22, 0), (4833, 14, -28, 5), (5333, 8, -22, 0),
                 (9833, 16, -24, 0), (10833, 24, -30, 6), (11833, 16, -24, 0)]},
        # 5 TwinTailR
        {"name": "TwinTailR", "parent": 2, "pivot": (-7, -14, 89),
         "rot": [(0, -4, -8, 0), (1000, -10, -14, -6), (2000, -4, -8, 0),
                 (4333, -8, -22, 0), (4833, -14, -28, -5), (5333, -8, -22, 0),
                 (9833, -16, -24, 0), (10833, -24, -30, -6), (11833, -16, -24, 0)]},
        # 6 ArmL (大招姿态：优雅前上方斜抬施法，绝非僵直 T-Pose)
        {"name": "ArmL", "parent": 1, "pivot": (0, 11.5, 67),
         "rot": [(0, 8, 0, 0), (1000, 12, -4, 4), (2000, 8, 0, 0),
                 (5666, 12, -35, 25), (6166, 20, -68, 45), (6666, 8, 0, 0),
                 (8333, 28, -42, 18), (8900, 36, -54, 24), (9500, 8, 0, 0),
                 (9833, 30, -46, 22), (10833, 36, -56, 28), (11833, 30, -46, 22)]},
        # 7 ArmR
        {"name": "ArmR", "parent": 1, "pivot": (0, -11.5, 67),
         "rot": [(0, -8, 0, 0), (1000, -12, -4, -4), (2000, -8, 0, 0),
                 (7000, -12, -35, -25), (7500, -20, -68, -45), (8000, -8, 0, 0),
                 (8333, -28, -42, -18), (8900, -36, -54, -24), (9500, -8, 0, 0),
                 (9833, -30, -46, -22), (10833, -36, -56, -28), (11833, -30, -46, -22)]},
        # 8 Skirt
        {"name": "Skirt", "parent": 0, "pivot": (0, 0, 48),
         "rot": [(0, 0, 0, 0), (4333, 0, -12, 0), (5333, 0, -12, 0), (9833, 0, -8, 0)]},
        # 9 LegL
        {"name": "LegL", "parent": 0, "pivot": (0, 6.5, 36),
         "rot": [(0, 0, 4, 0), (4333, 0, 22, 0), (4833, 0, -18, 0), (5333, 0, 22, 0), (9833, 0, -14, 0)]},
        # 10 LegR
        {"name": "LegR", "parent": 0, "pivot": (0, -6.5, 36),
         "rot": [(0, 0, -4, 0), (4333, 0, -18, 0), (4833, 0, 22, 0), (5333, 0, -18, 0), (9833, 0, 10, 0)]},
        # 11 WingL (待机微扇，大招优雅展翼 1.38x)
        {"name": "WingL", "parent": 1, "pivot": (-9, 8, 60),
         "rot": [(0, 0, 0, 8), (1000, 0, 0, 20), (2000, 0, 0, 8),
                 (8333, 0, 0, 28), (9500, 0, 0, 8),
                 (9833, 0, 0, 32), (10833, 0, 0, 42), (11833, 0, 0, 32)],
         "scl": [(0, 1.0), (8333, 1.25), (9500, 1.0), (9833, 1.38), (11833, 1.38), (12166, 0.2)]},
        # 12 WingR
        {"name": "WingR", "parent": 1, "pivot": (-9, -8, 60),
         "rot": [(0, 0, 0, -8), (1000, 0, 0, -20), (2000, 0, 0, -8),
                 (8333, 0, 0, -28), (9500, 0, 0, -8),
                 (9833, 0, 0, -32), (10833, 0, 0, -42), (11833, 0, 0, -32)],
         "scl": [(0, 1.0), (8333, 1.25), (9500, 1.0), (9833, 1.38), (11833, 1.38), (12166, 0.2)]},
        # 13 BackHalo (脑后慢旋八芒星环)
        {"name": "BackHalo", "parent": 1, "pivot": (-18, 0, 88),
         "rot": [(0, 0, 0, 0), (2000, 180, 0, 0), (4000, 360, 0, 0), (9833, 0, 0, 0), (11833, 360, 0, 0)],
         "scl": [(0, 1.0), (9833, 1.18), (11833, 1.18), (12166, 0.1)]},
        # 14 OrbFloat (身侧浮动星芒)
        {"name": "OrbFloat", "parent": 1, "pivot": (10, -28, 56),
         "trn": [(0, 0, 0, 0), (1000, 0, 0, 6), (2000, 0, 0, 0)],
         "rot": [(0, 0, 0, 0), (2000, 0, 0, 360)]},
        # 15 RibTailL (左马尾尖微光丝带)
        {"name": "RibTailL", "parent": 4, "pivot": (-34, 32, 16)},
        # 16 RibTailR (右马尾尖微光丝带)
        {"name": "RibTailR", "parent": 5, "pivot": (-34, -32, 16)},
    ]

    geosets = [
        {"geo": parts["head"],      "material_id": 0, "bone_id": 2},
        {"geo": parts["tiara"],     "material_id": 0, "bone_id": 3},
        {"geo": parts["tail_l"],    "material_id": 0, "bone_id": 4},
        {"geo": parts["tail_r"],    "material_id": 0, "bone_id": 5},
        {"geo": parts["torso"],     "material_id": 0, "bone_id": 1},
        {"geo": parts["skirt"],     "material_id": 0, "bone_id": 8},
        {"geo": parts["arm_l"],     "material_id": 0, "bone_id": 6},
        {"geo": parts["arm_r"],     "material_id": 0, "bone_id": 7},
        {"geo": parts["leg_l"],     "material_id": 0, "bone_id": 9},
        {"geo": parts["leg_r"],     "material_id": 0, "bone_id": 10},
        {"geo": parts["orb"],       "material_id": 2, "bone_id": 14},
        {"geo": parts["wing_l"],    "material_id": 1, "bone_id": 11},
        {"geo": parts["wing_r"],    "material_id": 1, "bone_id": 12},
        {"geo": parts["back_halo"], "material_id": 2, "bone_id": 13},
    ]

    # Death/Dissipate 柔和渐隐
    fade_alpha = [(0, 1.0), (13200, 1.0), (15600, 0.0)]
    geoset_anims = [{"geoset_id": i, "alpha": fade_alpha} for i in range(len(geosets))]

    attachments = [
        {"name": "Origin Ref",     "parent": 0, "pivot": (0, 0, 0)},
        {"name": "Chest Ref",      "parent": 1, "pivot": (0, 0, 58)},
        {"name": "Head Ref",       "parent": 2, "pivot": (12, 0, 94)},
        {"name": "Overhead Ref",   "parent": 2, "pivot": (0, 0, 118)},
        {"name": "Weapon Ref",     "parent": 14, "pivot": (16, -24, 74)},
        {"name": "Hand Left Ref",  "parent": 6, "pivot": (8, 20, 45)},
        {"name": "Hand Right Ref", "parent": 7, "pivot": (8, -20, 45)},
    ]

    collisions = [
        {"name": "CollisionSphere", "parent": 0, "pivot": (0.0, 0.0, 52.0), "shape_type": 2, "verts": ((0.0, 0.0, 52.0),), "radius": 44.0},
    ]

    ribbons = [
        {"name": "TailGlowL", "parent": 15, "pivot": (-25, 34, 18), "height_above": 3.5, "height_below": 3.5, "alpha": 0.55, "life": 0.24, "rate": 22, "material_id": 3, "color": (0.48, 0.90, 1.0), "visibility": [(0, 1), (12166, 0)]},
        {"name": "TailGlowR", "parent": 16, "pivot": (-25, -34, 18), "height_above": 3.5, "height_below": 3.5, "alpha": 0.55, "life": 0.24, "rate": 22, "material_id": 3, "color": (0.68, 0.72, 1.0), "visibility": [(0, 1), (12166, 0)]},
    ]

    emitters = [
        {"name": "AuraStars", "parent": 1, "pivot": (0, 0, 62), "tex_id": 3, "speed": 26, "lat": 120, "grav": -18, "life": 0.85, "rate": [(0, 8), (9833, 18), (12166, 0)], "l": 42, "w": 42, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.92, 1.0), "c3": (0.76, 0.58, 1.0), "alpha": (220, 160, 0), "scale": (7, 5, 2)},
    ]

    return {
        "name": "AstralMaiden",
        "bounds_radius": 185.0,
        "preview_ortho": 114.0,
        "sequences": sequences,
        "textures": textures,
        "materials": materials,
        "bones": bones,
        "geosets": geosets,
        "geoset_anims": geoset_anims,
        "attachments": attachments,
        "collisions": collisions,
        "ribbons": ribbons,
        "emitters": emitters,
    }


def build_maiden_portrait_spec() -> dict:
    parts = build_maiden_geometry()
    # 星空背景板放于身后 x = -48
    bg_quad = make_quad_panel((-48, -68, 22), (-48, 68, 22), (-48, 68, 148), (-48, -68, 148))
    return {
        "name": "AstralMaiden_Portrait",
        "bounds_radius": 140.0,
        "sequences": [("Portrait", 0, 2200, False), ("Portrait Talk", 2500, 4400, False)],
        "textures": [
            r"astral\textures\AstralMaidenBody.blp",      # 0
            r"astral\textures\AstralMaidenWings.blp",     # 1
            r"astral\textures\AstralMaidenHalo.blp",      # 2
            r"astral\textures\AstralPortraitBg.blp",      # 3
        ],
        "materials": [
            {"tex_id": 0, "filter_mode": "None", "unshaded": False, "two_sided": True, "no_depth_set": False},
            {"tex_id": 1, "filter_mode": "Additive", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.88},
            {"tex_id": 2, "filter_mode": "Additive", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.85},
            {"tex_id": 3, "filter_mode": "None", "unshaded": True, "two_sided": True, "no_depth_set": False},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "Head", "parent": 0, "pivot": (0, 0, 76),
             "rot": [(0, 0, 0, 0), (1100, 0, -4, 5), (2200, 0, 0, 0), (2500, 0, -5, -4), (3450, 0, 3, 6), (4400, 0, -5, -4)]},
            {"name": "HaloSpin", "parent": 0, "pivot": (-16, 0, 88), "rot": [(0, 0, 0, 0), (2200, 180, 0, 0), (4400, 360, 0, 0)]},
        ],
        "geosets": [
            {"geo": merge_meshes([parts["head"], parts["tiara"], parts["tail_l"], parts["tail_r"]]), "material_id": 0, "bone_id": 1},
            {"geo": merge_meshes([parts["torso"], parts["arm_l"], parts["arm_r"]]), "material_id": 0, "bone_id": 0},
            {"geo": merge_meshes([parts["wing_l"], parts["wing_r"]]), "material_id": 1, "bone_id": 0},
            {"geo": parts["back_halo"], "material_id": 2, "bone_id": 2},
            {"geo": bg_quad, "material_id": 3, "bone_id": 0},
        ],
        "cameras": [
            {"name": "PortraitCam", "position": (76.0, -8.0, 84.0), "target": (0.0, 0.0, 82.0), "fov": 0.65, "near_clip": 8.0, "far_clip": 600.0},
        ],
    }


# ---------------------------------------------------------------------------
# 4. 露米娜 5 套专属技能 VFX 模型（单句柄 3D 扫射光波 + 落点灼烧 + 折射光束 + 星穹环 + 飞弹）
# ---------------------------------------------------------------------------
ASTRAL_TEXS = [
    r"common\textures\CommonScorch.blp",       # 0 Blend dark contrast
    r"astral\textures\AstralBeamTex.blp",      # 1 High-energy anime beam
    r"astral\textures\AstralMaidenHalo.blp",   # 2 8-point astral seal
    r"astral\textures\AstralSpark.blp",        # 3 4-point star spark
    r"common\textures\CommonRibbonTrail.blp",  # 4 Smooth ribbon
    r"common\textures\CommonCloud4x4.blp",     # 5 4x4 cloud
    r"common\textures\CommonShockRing.blp",    # 6 Shock ring
    r"astral\textures\AstralPlasmaPlume.blp",  # 7 Billowing vertical white-magenta plasma geyser
    r"astral\textures\AstralScorchCrater.blp", # 8 Dark charred scorch crater + violet magma fissures
    r"astral\textures\AstralShockRipple.blp",  # 9 Bold electric magenta-cyan shockwave ripple
]


def build_astral_vfx_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    def make_pulse_ring_tracks(phase_idx: int) -> Tuple[List[Tuple[int, float, float, float]], List[Tuple[int, float]], List[Tuple[int, float]]]:
        """构造沿光束 +X 轴从额心 (x=18) 高速冲向地面落点 (x=720) 的动态冲击波环轨迹（3 环错峰接力，视觉冲击力拉满！）。"""
        t0, t1 = 200, 1800
        dur = t1 - t0
        cycle = dur // 2  # 每 800ms 完成一次从头到地的高速冲刺
        offset = int((phase_idx / 3.0) * cycle)
        trn_keys: List[Tuple[int, float, float, float]] = [(0, 18.0, 0.0, 0.0)]
        scl_keys: List[Tuple[int, float]] = [(0, 0.25)]
        alp_keys: List[Tuple[int, float]] = [(0, 0.0)]
        steps = 24
        for i in range(steps + 1):
            t = t0 + int(round(dur * i / steps))
            p = ((t - t0 + offset) % cycle) / float(cycle)
            # p in [0, 1): 快速加速冲向地面，末端瞬间消隐复位避免回飞穿帮
            x = 18.0 + 702.0 * (p ** 0.85)
            sc = 0.42 + 1.18 * p
            al = 0.0 if (p < 0.05 or p > 0.88) else (0.96 * math.sin(min(1.0, (p - 0.05) / 0.83) * math.pi))
            trn_keys.append((t, x, 0.0, 0.0))
            scl_keys.append((t, sc))
            alp_keys.append((t, al))
        trn_keys.append((2140, 720.0, 0.0, 0.0))
        scl_keys.append((2140, 0.2))
        alp_keys.append((2140, 0.0))
        return trn_keys, scl_keys, alp_keys

    pr1_trn, pr1_scl, pr1_alp = make_pulse_ring_tracks(0)
    pr2_trn, pr2_scl, pr2_alp = make_pulse_ring_tracks(1)
    pr3_trn, pr3_scl, pr3_alp = make_pulse_ring_tracks(2)

    # 1) AstralBeamRay (参考图级：窄额心聚束 -> 粗壮白热紫青锥形巨炮 + 单轨高对比暗紫底鞘 + 3 道高速冲击环，沿 +X 轴 0..760!)
    specs.append(("astral/models/AstralBeamRay.mdx", {
        "name": "AstralBeamRay",
        "bounds_radius": 860.0,
        "preview_ortho": 420.0,
        "sequences": [("Birth", 0, 180, True), ("Stand", 200, 1800, False), ("Death", 1840, 2140, True)],
        "textures": ASTRAL_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (200, -0.75, 0.0, 0.0), (1800, -6.75, 0.0, 0.0), (2140, -7.8, 0.0, 0.0)]],
        "materials": [
            # 0: Blend 深紫罗兰对比底晕外鞘（亮色草地/石地上衬出刀刻般白热激光轮廓！单轨KGAO防二次压暗）
            {"tex_id": 1, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            # 1: AddAlpha 真线性高能白热/紫青光柱
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            # 2: AddAlpha 额心聚能法阵
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            # 3: AddAlpha 螺旋能量丝带
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.96},
            # 4: AddAlpha 粗壮霓虹冲击波环（沿光束高速冲向地面！）
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "BeamCore", "parent": 0, "pivot": (0, 0, 0),
             "rot": [(200, 0, 0, 0), (1000, 180, 0, 0), (1800, 360, 0, 0)],
             "scl": [(0, 0.25, 0.45, 0.45), (80, 1.0, 1.12, 1.12), (200, 1.0, 1.08, 1.08), (600, 1.0, 0.96, 0.96), (1000, 1.0, 1.10, 1.10), (1400, 1.0, 0.97, 0.97), (1800, 1.0, 1.08, 1.08), (2140, 0.85, 0.08, 0.08)]},
            {"name": "MuzzleSeal", "parent": 0, "pivot": (12, 0, 0),
             "rot": [(200, 0, 0, 0), (1000, -180, 0, 0), (1800, -360, 0, 0)],
             "scl": [(0, 0.35), (80, 1.30), (200, 1.28), (1000, 1.15), (1800, 1.28), (2140, 0.1)]},
            {"name": "HelixA", "parent": 0, "pivot": (0, 0, 0), "trn": make_beam_helix_keys(200, 1740, 20.0, 720.0, 62.0, turns=2.5, phase_deg=0.0)},
            {"name": "HelixB", "parent": 0, "pivot": (0, 0, 0), "trn": make_beam_helix_keys(200, 1740, 20.0, 720.0, 62.0, turns=2.5, phase_deg=180.0)},
            {"name": "PulseRing1", "parent": 0, "pivot": (0, 0, 0), "trn": pr1_trn, "scl": pr1_scl},
            {"name": "PulseRing2", "parent": 0, "pivot": (0, 0, 0), "trn": pr2_trn, "scl": pr2_scl},
            {"name": "PulseRing3", "parent": 0, "pivot": (0, 0, 0), "trn": pr3_trn, "scl": pr3_scl},
        ],
        "geosets": [
            # 0: Blend 深紫罗兰宽大对比底鞘（从额心 r=28 喇叭状扩张至落点 r=104！）
            {"geo": merge_meshes([
                make_beam_cross_x(0.0, 760.0, 32.0, 104.0, planes=3),
                make_beam_tube_x(0.0, 760.0, 24.0, 88.0, segs=16, twist_deg=-90.0, u_reps=2.0),
            ]), "material_id": 0, "bone_id": 1},
            # 1: AddAlpha 炽白高压核心锥（额心 r=18 锐利聚焦 -> 落点 r=58 咆哮巨炮！）
            {"geo": merge_meshes([
                make_beam_cross_x(0.0, 760.0, 18.0, 58.0, planes=4),
                make_beam_tube_x(0.0, 760.0, 14.0, 44.0, segs=16, twist_deg=120.0, u_reps=2.0),
            ]), "material_id": 1, "bone_id": 1},
            # 2: AddAlpha 绚丽紫青电浆外鞘（包裹白热核的咆哮能量气流）
            {"geo": make_beam_tube_x(8.0, 756.0, 28.0, 82.0, segs=18, twist_deg=-160.0, u_reps=2.5), "material_id": 1, "bone_id": 1},
            # 3: AddAlpha 额心聚能法阵环
            {"geo": make_ring_yz(12.0, 14.0, 82.0, segs=24), "material_id": 2, "bone_id": 2},
            # 4/5/6: 3 道粗壮发光高速冲击波环（面片式整圆冲击波，清晰醒目无细线感！）
            {"geo": make_quad_panel((0.0, -104.0, -104.0), (0.0, 104.0, -104.0), (0.0, 104.0, 104.0), (0.0, -104.0, 104.0)), "material_id": 4, "bone_id": 5},
            {"geo": make_quad_panel((0.0, -104.0, -104.0), (0.0, 104.0, -104.0), (0.0, 104.0, 104.0), (0.0, -104.0, 104.0)), "material_id": 4, "bone_id": 6},
            {"geo": make_quad_panel((0.0, -104.0, -104.0), (0.0, 104.0, -104.0), (0.0, 104.0, 104.0), (0.0, -104.0, 104.0)), "material_id": 4, "bone_id": 7},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.42, 0.12, 0.78), "alpha": [(0, 0.0), (60, 0.84), (1800, 0.84), (2140, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.96, 1.00), "alpha": [(0, 0.0), (60, 1.00), (1800, 1.00), (2140, 0.0)]},
            {"geoset_id": 2, "color": (0.94, 0.44, 1.00), "alpha": [(0, 0.0), (60, 0.98), (1800, 0.98), (2140, 0.0)]},
            {"geoset_id": 3, "color": (0.58, 0.94, 1.00), "alpha": [(0, 0.0), (60, 0.98), (1800, 0.98), (2140, 0.0)]},
            {"geoset_id": 4, "color": (0.96, 0.58, 1.00), "alpha": pr1_alp},
            {"geoset_id": 5, "color": (0.52, 0.96, 1.00), "alpha": pr2_alp},
            {"geoset_id": 6, "color": (1.00, 0.88, 0.58), "alpha": pr3_alp},
        ],
        "ribbons": [
            {"name": "BeamHelixA", "parent": 3, "pivot": (0, 0, 0), "height_above": 20, "height_below": 20, "alpha": 0.94, "life": 0.25, "rate": 32, "material_id": 3, "color": (0.96, 0.50, 1.0), "visibility": [(0, 0), (160, 1), (1680, 1), (1700, 0)]},
            {"name": "BeamHelixB", "parent": 4, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.92, "life": 0.25, "rate": 32, "material_id": 3, "color": (0.46, 0.94, 1.0), "visibility": [(0, 0), (160, 1), (1680, 1), (1700, 0)]},
        ],
        "emitters": [
            {"name": "MuzzleSparks", "parent": 0, "pivot": (14, 0, 0), "rot": [(0, 0, 90, 0)], "tex_id": 3, "head_or_tail": "Tail", "tail_length": 1.15, "speed": 780, "lat": 22, "grav": 0, "life": 0.62, "rate": [(0, 0), (100, 50), (1800, 50), (1860, 0)], "l": 30, "w": 30, "c1": (1.0, 1.0, 1.0), "c2": (0.96, 0.44, 1.0), "c3": (0.38, 0.90, 1.0), "alpha": (255, 225, 0), "scale": (28, 19, 7)},
            {"name": "MuzzleHaloCloud", "parent": 0, "pivot": (12, 0, 0), "tex_id": 5, "rows": 4, "cols": 4, "speed": 85, "lat": 180, "grav": 0, "life": 0.42, "rate": [(0, 0), (100, 28), (1800, 28), (1860, 0)], "l": 34, "w": 34, "c1": (1.0, 0.96, 1.0), "c2": (0.90, 0.42, 1.0), "c3": (0.42, 0.88, 1.0), "alpha": (225, 165, 0), "scale": (56, 88, 112)},
        ],
    }, 950.0))

    # 2) AstralBeamImpact (冲天白热紫红等离子喷焰柱 + 焦黑裂地底坑 + 双重扩张霓虹地面波纹！单轨高对比)
    specs.append(("astral/models/AstralBeamImpact.mdx", {
        "name": "AstralBeamImpact",
        "bounds_radius": 420.0,
        "preview_ortho": 300.0,
        "sequences": [("Birth", 0, 150, True), ("Stand", 180, 1500, False), ("Death", 1540, 1840, True)],
        "textures": ASTRAL_TEXS,
        "materials": [
            {"tex_id": 8, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 7, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "PlumePulse", "parent": 0, "pivot": (0, 0, 12),
             "rot": [(180, 0, 0, 0), (840, 0, 0, 180), (1500, 0, 0, 360)],
             "scl": [(0, 0.40, 0.40, 0.30), (90, 1.18, 1.18, 1.24), (510, 1.06, 1.06, 1.00), (840, 1.24, 1.24, 1.28), (1170, 1.08, 1.08, 1.02), (1500, 1.18, 1.18, 1.22), (1840, 0.15, 0.15, 0.10)]},
            {"name": "WaveRingA", "parent": 0, "pivot": (0, 0, 12),
             "scl": [(0, 0.30), (180, 0.32), (820, 2.02), (840, 0.32), (1480, 2.02), (1500, 0.32), (1840, 2.15)]},
            {"name": "WaveRingB", "parent": 0, "pivot": (0, 0, 12),
             "scl": [(0, 0.30), (180, 1.15), (500, 2.02), (520, 0.32), (1160, 2.02), (1180, 0.32), (1500, 1.15), (1840, 2.15)]},
        ],
        "geosets": [
            {"geo": make_quad_panel((-205, -205, 6), (205, -205, 6), (205, 205, 6), (-205, 205, 6)), "material_id": 0, "bone_id": 0},
            {"geo": merge_meshes([
                make_crossed_planes(255.0, 285.0, 138.0, planes=4),
                make_crossed_planes(200.0, 180.0, 74.0, planes=3),
            ]), "material_id": 2, "bone_id": 1},
            {"geo": make_quad_panel((-145, -145, 16), (145, -145, 16), (145, 145, 16), (-145, 145, 16)), "material_id": 3, "bone_id": 1},
            {"geo": make_quad_panel((-172, -172, 12), (172, -172, 12), (172, 172, 12), (-172, 172, 12)), "material_id": 1, "bone_id": 2},
            {"geo": make_quad_panel((-172, -172, 13), (172, -172, 13), (172, 172, 13), (-172, 172, 13)), "material_id": 1, "bone_id": 3},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (60, 0.96), (1500, 0.94), (1840, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.90, 1.00), "alpha": [(0, 0.0), (60, 1.00), (1500, 1.00), (1840, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.94, 1.00), "alpha": [(0, 0.0), (60, 0.98), (1500, 0.98), (1840, 0.0)]},
            {"geoset_id": 3, "color": (0.98, 0.58, 1.00), "alpha": [(0, 0.0), (80, 1.00), (760, 0.22), (820, 0.0), (840, 1.00), (1420, 0.22), (1480, 0.0), (1840, 0.0)]},
            {"geoset_id": 4, "color": (0.54, 0.95, 1.00), "alpha": [(0, 0.0), (80, 0.65), (480, 0.0), (520, 1.00), (1100, 0.22), (1160, 0.0), (1180, 1.00), (1500, 0.65), (1840, 0.0)]},
        ],
        "emitters": [
            {"name": "ImpWaveQuad", "parent": 0, "pivot": (0, 0, 15), "tex_id": 9, "xy_quad": True, "speed": 10, "lat": 20, "grav": 0, "life": 0.52, "rate": [(0, 0), (75, 6), (1500, 6), (1560, 0)], "l": 16, "w": 16, "c1": (1.0, 0.98, 1.0), "c2": (0.96, 0.44, 1.0), "c3": (0.42, 0.92, 1.0), "alpha": (255, 205, 0), "scale": (105, 265, 360)},
            {"name": "ImpSparks", "parent": 0, "pivot": (0, 0, 26), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 1.05, "speed": 460, "lat": 72, "grav": 260, "life": 0.50, "rate": [(0, 0), (75, 48), (1500, 48), (1560, 0)], "l": 68, "w": 68, "c1": (1.0, 1.0, 1.0), "c2": (0.98, 0.48, 1.0), "c3": (0.44, 0.94, 1.0), "alpha": (255, 235, 0), "scale": (24, 16, 6)},
            {"name": "ImpPlasmaCloud", "parent": 0, "pivot": (0, 0, 32), "tex_id": 5, "rows": 4, "cols": 4, "speed": 210, "lat": 55, "grav": -120, "life": 0.58, "rate": [(0, 0), (75, 36), (1500, 36), (1560, 0)], "l": 66, "w": 66, "c1": (1.0, 0.96, 1.0), "c2": (0.96, 0.36, 1.0), "c3": (0.52, 0.16, 0.88), "alpha": (245, 190, 0), "scale": (76, 134, 180)},
        ],
    }, 760.0))

    # 2.5) AstralBeamWake (贴地焦黑沟壑灼痕 + 滚滚黑烟紫烬 + 低矮扩张地面波纹，单轨 45ms 瞬达)
    specs.append(("astral/models/AstralBeamWake.mdx", {
        "name": "AstralBeamWake",
        "bounds_radius": 280.0,
        "preview_ortho": 230.0,
        "sequences": [("Birth", 0, 110, True), ("Stand", 130, 460, False), ("Death", 480, 720, True)],
        "textures": ASTRAL_TEXS,
        "materials": [
            {"tex_id": 8, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 7, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "WakeFlare", "parent": 0, "pivot": (0, 0, 10), "scl": [(0, 0.45, 0.45, 0.35), (65, 1.15, 1.15, 1.20), (460, 0.90, 0.90, 0.78), (720, 0.20, 0.20, 0.12)]},
            {"name": "WakeRipple", "parent": 0, "pivot": (0, 0, 10), "scl": [(0, 0.40), (130, 1.02), (500, 1.68), (720, 1.90)]},
        ],
        "geosets": [
            {"geo": make_quad_panel((-165, -165, 5), (165, -165, 5), (165, 165, 5), (-165, 165, 5)), "material_id": 0, "bone_id": 0},
            {"geo": make_crossed_planes(148.0, 138.0, 62.0, planes=3), "material_id": 1, "bone_id": 1},
            {"geo": make_quad_panel((-145, -145, 10), (145, -145, 10), (145, 145, 10), (-145, 145, 10)), "material_id": 2, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (45, 0.92), (460, 0.78), (720, 0.0)]},
            {"geoset_id": 1, "color": (0.98, 0.58, 1.00), "alpha": [(0, 0.0), (45, 0.98), (360, 0.62), (720, 0.0)]},
            {"geoset_id": 2, "color": (0.96, 0.54, 1.00), "alpha": [(0, 0.0), (45, 0.98), (440, 0.45), (720, 0.0)]},
        ],
        "emitters": [
            {"name": "WakeAshSmoke", "parent": 0, "pivot": (0, 0, 18), "tex_id": 5, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 75, "lat": 65, "grav": -40, "life": 0.62, "squirt": True, "rate": [(0, 8), (80, 0)], "l": 72, "w": 72, "c1": (0.24, 0.16, 0.28), "c2": (0.14, 0.12, 0.16), "c3": (0.08, 0.08, 0.10), "alpha": (200, 135, 0), "scale": (64, 105, 140)},
            {"name": "WakeEmbers", "parent": 0, "pivot": (0, 0, 18), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.85, "speed": 260, "lat": 65, "grav": 180, "life": 0.42, "squirt": True, "rate": [(0, 16), (80, 0)], "l": 56, "w": 56, "c1": (1.0, 1.0, 1.0), "c2": (0.98, 0.44, 1.0), "c3": (0.44, 0.92, 1.0), "alpha": (255, 220, 0), "scale": (18, 12, 4)},
        ],
    }, 240.0))

    # 3) AstralPrismLance (Q 星芒折射穿透棱晶光矛：加宽暗紫对比底鞘 0.82->0.70 + 单轨炽白青紫光矛 + 45ms 瞬达峰值)
    specs.append(("astral/models/AstralPrismLance.mdx", {
        "name": "AstralPrismLance",
        "bounds_radius": 620.0,
        "preview_ortho": 340.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 150, 460, False), ("Death", 490, 720, True)],
        "textures": ASTRAL_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (720, -3.2, 0.0, 0.0)]],
        "materials": [
            {"tex_id": 1, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.94},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "LanceAxis", "parent": 0, "pivot": (0, 0, 0), "scl": [(0, 0.35, 1.15, 1.15), (70, 1.0, 1.04, 1.04), (460, 1.04, 0.85, 0.85), (720, 1.08, 0.1, 0.1)]},
            {"name": "LanceTrail", "parent": 0, "pivot": (0, 0, 0), "trn": make_beam_helix_keys(0, 260, 30.0, 520.0, 30.0, turns=1.6, phase_deg=0.0)},
        ],
        "geosets": [
            {"geo": make_beam_cross_x(20.0, 540.0, 28.0, 44.0, planes=2), "material_id": 0, "bone_id": 1},
            {"geo": merge_meshes([
                make_beam_tube_x(0.0, 80.0, 6.0, 26.0, segs=12, twist_deg=30.0, u_reps=0.4),
                make_beam_tube_x(80.0, 420.0, 26.0, 32.0, segs=14, twist_deg=70.0, u_reps=1.5),
                make_beam_tube_x(420.0, 555.0, 36.0, 2.0, segs=8, twist_deg=0.0, u_reps=0.6),
                make_beam_cross_x(30.0, 520.0, 24.0, 32.0, planes=3),
            ]), "material_id": 1, "bone_id": 1},
            {"geo": merge_meshes([
                make_ring_yz(90.0, 14.0, 58.0, segs=20),
                make_ring_yz(415.0, 18.0, 64.0, segs=20),
            ]), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.38, 0.14, 0.76), "alpha": [(0, 0.0), (45, 0.82), (460, 0.70), (720, 0.0)]},
            {"geoset_id": 1, "color": (0.82, 0.98, 1.00), "alpha": [(0, 0.0), (45, 1.00), (460, 0.92), (720, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.88, 0.44), "alpha": [(0, 0.0), (45, 0.98), (460, 0.88), (720, 0.0)]},
        ],
        "ribbons": [
            {"name": "PrismRib", "parent": 2, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.94, "life": 0.22, "rate": 32, "material_id": 3, "color": (1.0, 0.86, 0.44), "visibility": [(0, 1), (250, 1), (280, 0)]},
        ],
        "emitters": [
            {"name": "PrismSparks", "parent": 2, "pivot": (0, 0, 0), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.95, "speed": 280, "lat": 65, "grav": 80, "life": 0.42, "rate": [(0, 44), (220, 24), (280, 0)], "l": 18, "w": 18, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.92, 1.0), "c3": (0.92, 0.48, 1.0), "alpha": (255, 225, 0), "scale": (22, 14, 5)},
        ],
    }, 220.0))

    # 4) AstralGravityRing (W 星穹引力聚怪环 & E 光翼星环 & R 脚下 5s 无缝循环星穹法阵，单轨 60ms 瞬达)
    specs.append(("astral/models/AstralGravityRing.mdx", {
        "name": "AstralGravityRing",
        "bounds_radius": 380.0,
        "preview_ortho": 270.0,
        "sequences": [("Birth", 0, 180, True), ("Stand", 200, 1000, False), ("Death", 1040, 1340, True)],
        "textures": ASTRAL_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.94},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "SealSpin", "parent": 0, "pivot": (0, 0, 14), "rot": [(200, 0, 0, 0), (600, 0, 0, 180), (1000, 0, 0, 360)], "scl": [(0, 0.35), (80, 1.02), (200, 1.02), (600, 1.10), (1000, 1.02), (1340, 1.28)]},
            {"name": "PullOrbA", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1000, 175.0, 22.0, 56.0, turns=1.0, phase_deg=0.0)},
            {"name": "PullOrbB", "parent": 0, "pivot": (0, 0, 0), "trn": make_orbit_keys(200, 1000, 175.0, 22.0, 56.0, turns=1.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": make_quad_panel((-205, -205, 6), (205, -205, 6), (205, 205, 6), (-205, 205, 6)), "material_id": 0, "bone_id": 0},
            {"geo": make_quad_panel((-198, -198, 14), (198, -198, 14), (198, 198, 14), (-198, 198, 14)), "material_id": 1, "bone_id": 1},
            {"geo": make_ring_xy(98.0, 192.0, 16.0, 46.0, segs=32), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.32, 0.14, 0.62), "alpha": [(0, 0.0), (60, 0.88), (1000, 0.88), (1340, 0.0)]},
            {"geoset_id": 1, "color": (0.58, 0.94, 1.00), "alpha": [(0, 0.0), (60, 1.00), (1000, 1.00), (1340, 0.0)]},
            {"geoset_id": 2, "color": (0.94, 0.54, 1.00), "alpha": [(0, 0.0), (60, 0.98), (1000, 0.98), (1340, 0.0)]},
        ],
        "ribbons": [
            {"name": "GravRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 19, "height_below": 19, "alpha": 0.94, "life": 0.28, "rate": 32, "material_id": 2, "color": (0.46, 0.94, 1.0), "visibility": [(0, 0), (160, 1), (920, 1), (940, 0)]},
            {"name": "GravRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 19, "height_below": 19, "alpha": 0.94, "life": 0.28, "rate": 32, "material_id": 2, "color": (0.96, 0.50, 1.0), "visibility": [(0, 0), (160, 1), (920, 1), (940, 0)]},
        ],
        "emitters": [
            {"name": "GravSparks", "parent": 0, "pivot": (0, 0, 26), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.85, "speed": 260, "lat": 72, "grav": -55, "life": 0.58, "rate": [(0, 44), (1000, 40), (1060, 0)], "l": 120, "w": 120, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.92, 1.0), "c3": (0.92, 0.48, 1.0), "alpha": (255, 225, 0), "scale": (22, 15, 6)},
        ],
    }, 520.0))

    # 5) AstralBolt (高辨识度星辉彗星飞弹，新增暗紫 Blend(2) 核心对比底 + AddAlpha 全亮 + 45ms 瞬达)
    specs.append(("astral/models/AstralBolt.mdx", {
        "name": "AstralBolt",
        "bounds_radius": 180.0,
        "preview_ortho": 150.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 150, 950, False), ("Death", 980, 1220, True)],
        "textures": ASTRAL_TEXS,
        "materials": [
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.95},
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "StarSpin", "parent": 0, "pivot": (0, 0, 0), "rot": [(0, 0, 0, 0), (550, 180, 0, 180), (1100, 360, 0, 360)]},
        ],
        "geosets": [
            {"geo": make_crossed_planes(92.0, 92.0, 0.0, planes=3), "material_id": 0, "bone_id": 1},
            # 流线型水滴彗尾（前端在 x=+28 尖锐收口入星核，彻底消除直立平切硬边！）
            {"geo": merge_meshes([
                make_beam_tube_x(-122.0, -4.0, 2.0, 26.0, segs=12, twist_deg=45.0, u_reps=0.8),
                make_beam_tube_x(-4.0, 30.0, 26.0, 1.0, segs=12, twist_deg=15.0, u_reps=0.3),
            ]), "material_id": 1, "bone_id": 0},
            {"geo": make_ring_yz(0.0, 14.0, 40.0, segs=20), "material_id": 2, "bone_id": 1},
            # 暗紫 Blend(2) 核心对比底，确保在白昼草地上飞弹轮廓锐利可见
            {"geo": make_ellipsoid((4.0, 0.0, 0.0), (26.0, 22.0, 22.0), (0.15, 0.15, 0.85, 0.85), stacks=8, slices=10), "material_id": 4, "bone_id": 0},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.88, 0.99, 1.00), "alpha": [(0, 0.0), (45, 1.00), (950, 1.00), (1220, 0.0)]},
            {"geoset_id": 1, "color": (0.96, 0.54, 1.00), "alpha": [(0, 0.0), (45, 0.98), (950, 0.98), (1220, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.88, 0.44), "alpha": [(0, 0.0), (45, 0.96), (950, 0.96), (1220, 0.0)]},
            {"geoset_id": 3, "color": (0.34, 0.12, 0.68), "alpha": [(0, 0.0), (45, 0.86), (950, 0.86), (1220, 0.0)]},
        ],
        "ribbons": [
            {"name": "BoltTail", "parent": 0, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.94, "life": 0.24, "rate": 28, "material_id": 3, "color": (0.50, 0.94, 1.0), "visibility": [(0, 1), (950, 1), (980, 0)]},
        ],
        "emitters": [
            {"name": "BoltSpark", "parent": 0, "pivot": (-10, 0, 0), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.80, "speed": 90, "lat": 120, "grav": 0, "life": 0.38, "rate": [(0, 30), (950, 30), (980, 0)], "l": 18, "w": 18, "c1": (1.0, 1.0, 1.0), "c2": (0.94, 0.50, 1.0), "c3": (0.48, 0.92, 1.0), "alpha": (255, 220, 0), "scale": (20, 14, 5)},
        ],
    }, 520.0))

    return specs


# ---------------------------------------------------------------------------
# 5. 双引擎验证与全资产可视化预览接触表渲染
# ---------------------------------------------------------------------------
def load_tex_map(textures: Sequence[object]) -> Dict[str, Image.Image]:
    cache: Dict[str, Image.Image] = {}
    for t in textures:
        path_str = t["path"] if isinstance(t, dict) else str(t)
        if path_str and path_str not in cache:
            p = RES_DIR.joinpath(*path_str.replace("/", "\\").split("\\"))
            cache[path_str] = art.decode_blp1_to_rgba(p)
    return cache


def render_preview_sheet(hero_spec: dict, vfx_specs: List[Tuple[str, dict, float]], out_png: Path) -> None:
    tile = 260
    cols = 4
    pad = 12
    label_h = 26
    # 8 格：主角色正面(Stand)、主角色大招展翼(Spell Channel)、6 张自定义图标拼图、以及 5 个专属 VFX
    rows = 2
    sheet_w = cols * tile + (cols + 1) * pad
    sheet_h = rows * (tile + label_h) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (16, 19, 28))
    draw = ImageDraw.Draw(canvas)

    hero_tex = load_tex_map(hero_spec["textures"])
    tiles: List[Tuple[str, Image.Image]] = []
    # Tile 1: 英雄正面 3/4 视角（Stand）
    f_front = codec.render_character_frame(hero_spec, hero_tex, 600.0, (168.0, -100.0, 88.0, 0.0, 0.0, 56.0), size=tile)
    tiles.append(("AstralMaiden (Front Stand)", f_front))
    # Tile 2: 英雄大招展翼态（Spell Channel，斜俯视角，留足四周光翼边距）
    f_ult = codec.render_character_frame(hero_spec, hero_tex, 10800.0, (152.0, -172.0, 138.0, 0.0, 0.0, 62.0), size=tile)
    tiles.append(("AstralMaiden (Ult Wings)", f_ult))
    # Tile 3: 6 张图标展示格
    icon_panel = Image.new("RGB", (tile, tile), (18, 22, 34))
    ip_draw = ImageDraw.Draw(icon_panel)
    icon_names = ["BTNAstralMaidenHero.blp", "BTNAstralQ.blp", "BTNAstralW.blp", "BTNAstralE.blp", "BTNAstralR.blp", "PASBTNAstralPassive.blp"]
    for idx, nm in enumerate(icon_names):
        r, c = divmod(idx, 3)
        im = art.decode_blp1_to_rgba(RES_DIR / "astral" / "icons" / nm).resize((72, 72), Image.Resampling.NEAREST).convert("RGB")
        ix = 14 + c * 80
        iy = 36 + r * 104
        icon_panel.paste(im, (ix, iy))
        ip_draw.text((ix + 2, iy + 76), nm.replace("BTNAstral", "").replace("PAS", "P:").replace(".blp", "")[:10], fill=(215, 232, 255))
    tiles.append(("H009 Icons (Hero + QWERP)", icon_panel))

    # Tiles 4..8: 5 个专属 VFX 预览
    for rel, spec, peak_ms in vfx_specs:
        tx_map = load_tex_map(spec["textures"])
        cam = (280.0, -450.0, 320.0, 20.0, 280.0) if "Ray" in rel or "Lance" in rel else (0.0, -340.0, 400.0, 48.0, 0.0)
        fr = codec.render_vfx_frame(spec, tx_map, peak_ms, cam, size=tile)
        tiles.append((Path(rel).stem, fr))

    for idx, (label, im) in enumerate(tiles[:8]):
        r, c = divmod(idx, cols)
        x0 = pad + c * (tile + pad)
        y0 = pad + r * (tile + label_h + pad)
        canvas.paste(im, (x0, y0))
        draw.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(78, 96, 128), width=1)
        draw.text((x0 + 6, y0 + tile + 5), label, fill=(235, 224, 180))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def validate_with_war3_model(mdx_paths: List[Path]) -> None:
    war3_model_dir = ROOT / "tools" / "vfx_toolkit" / "node_modules" / "war3-model"
    if war3_model_dir.is_dir():
        node_check = (
            "const fs=require('fs');"
            "const {parseMDX}=require('./tools/vfx_toolkit/node_modules/war3-model');"
            "for (const p of process.argv.slice(1)) {"
            "  const b=fs.readFileSync(p);"
            "  const m=parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));"
            "  if (m.Version !== 800) throw new Error('Bad version in '+p);"
            "}"
            "console.log('[OK] war3-model verified', process.argv.length - 1, 'AstralMaiden MDX800 files.');"
        )
        subprocess.run(["node", "-e", node_check, *[str(p) for p in mdx_paths]], cwd=ROOT, check=True)
        return
    studio_dir = str(ROOT / "tools" / "vfx_studio")
    if studio_dir not in sys.path:
        sys.path.insert(0, studio_dir)
    from blp_cache import BlpCache  # noqa: E402
    from mdx_parser import parse_mdx_file  # noqa: E402
    from vfx_audit import audit_parsed_model  # noqa: E402

    cache = BlpCache(RES_DIR)
    for p in mdx_paths:
        parsed = parse_mdx_file(p, RES_DIR)
        assert parsed["version"] == 800, f"Bad version in {p}"
        rep = audit_parsed_model(parsed, cache, strict_vfx=True, resource_root=RES_DIR)
        assert rep["errors"] == 0, f"Audit error in {p.name}: {rep['issues']}"
    print(f"[OK] vfx_studio verified {len(mdx_paths)} AstralMaiden MDX800 files.")


def main() -> int:
    vfx_only = "--vfx-only" in sys.argv[1:]
    vfx_specs = build_astral_vfx_specs()

    if vfx_only:
        save_blp(build_beam_tex(256), "astral/textures/AstralBeamTex.blp", opaque=False, quality=94)
        save_blp(build_plasma_plume_tex(256), "astral/textures/AstralPlasmaPlume.blp", opaque=False, quality=94)
        save_blp(build_scorch_crater_tex(256), "astral/textures/AstralScorchCrater.blp", opaque=False, quality=94)
        save_blp(build_shock_ripple_tex(256), "astral/textures/AstralShockRipple.blp", opaque=False, quality=94)
        written: List[Path] = []
        for rel, spec, _ in vfx_specs:
            _mdl, mdx_bytes = codec.compile_model(spec)
            info = codec.parse_mdx_binary(mdx_bytes)
            assert info["format_version"] == 800
            out_p = RES_DIR / rel
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(mdx_bytes)
            written.append(out_p)
        print(f"[OK] Recompiled {len(written)} AddAlpha high-impact AstralMaiden VFX MDX800 models (V2 hero preserved).")
        validate_with_war3_model(written)
        # 渲染白昼草石背景下的 6 格新版大招与技能 VFX 预览图（真实反映 War3 亮地对比度！）
        tile, pad, lh = 260, 12, 26
        sheet = Image.new("RGB", (tile * 3 + pad * 4, (tile + lh) * 2 + pad * 3), (36, 44, 38))
        draw = ImageDraw.Draw(sheet)
        for idx, (rel, spec, peak_ms) in enumerate(vfx_specs[:6]):
            tx_map = load_tex_map(spec["textures"])
            cam = (280.0, -450.0, 320.0, 20.0, 280.0) if ("Ray" in rel or "Lance" in rel) else (0.0, -340.0, 400.0, 48.0, 0.0)
            fr = codec.render_vfx_frame(spec, tx_map, peak_ms, cam, size=tile)
            r, c = divmod(idx, 3)
            x0, y0 = pad + c * (tile + pad), pad + r * (tile + lh + pad)
            sheet.paste(fr, (x0, y0))
            draw.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(102, 124, 152), width=1)
            draw.text((x0 + 6, y0 + tile + 5), Path(rel).stem + " (AddAlpha)", fill=(242, 234, 198))
        out_png = ART_DIR / "astral_ult_v2_preview.png"
        sheet.save(out_png)
        print(f"[OK] Saved high-impact VFX preview: {out_png}")
        imp_count = build_map.sync_imp_ini()
        print(f"[OK] Synced imp.ini ({imp_count} resources).")
        return check_resource_imports.main()

    # 1) 生成 6 张高清贴图
    save_blp(build_body_atlas(512), "astral/textures/AstralMaidenBody.blp", opaque=True, quality=92)
    save_blp(build_wings_tex(256), "astral/textures/AstralMaidenWings.blp", opaque=False, quality=92)
    save_blp(build_halo_tex(256), "astral/textures/AstralMaidenHalo.blp", opaque=False, quality=92)
    save_blp(build_beam_tex(256), "astral/textures/AstralBeamTex.blp", opaque=False, quality=92)
    save_blp(build_spark_tex(128), "astral/textures/AstralSpark.blp", opaque=False, quality=92)
    save_blp(build_portrait_bg(256), "astral/textures/AstralPortraitBg.blp", opaque=True, quality=90)
    print("[OK] Generated 6 AstralMaiden BLP1 textures.")

    # 2) 生成 6 套自定义图标 + DISBTN/DISPASBTN
    icons = build_all_icons()
    print(f"[OK] Generated {len(icons)} AstralMaiden icons + matching DISBTN/DISPASBTN.")

    # 3) 编译角色、头像与 5 套专属技能 VFX
    written: List[Path] = []
    hero_spec = build_maiden_model_spec()
    portrait_spec = build_maiden_portrait_spec()
    vfx_specs = build_astral_vfx_specs()

    for rel, spec in [
        ("astral/models/AstralMaiden.mdx", hero_spec),
        ("astral/models/AstralMaiden_Portrait.mdx", portrait_spec),
        *[(r, s) for r, s, _ in vfx_specs],
    ]:
        _mdl, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        out_p = RES_DIR / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(mdx_bytes)
        written.append(out_p)

    print(f"[OK] Compiled {len(written)} AstralMaiden MDX800 models.")
    validate_with_war3_model(written)

    # 4) 同步 imp.ini 并闭环检查全图资源
    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    rc = check_resource_imports.main()
    if rc != 0:
        return rc

    # 5) 渲染预览图
    render_preview_sheet(hero_spec, vfx_specs, ART_DIR / "astral_maiden_preview.png")
    print("[OK] Saved preview sheet docs/art/astral_maiden_preview.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
