#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》H011《岁华令尹 · 今汐》(Jinhsi) 全套高精度建模、动作、图标与特效工坊。

用法：
  python3 docs/py/build_jinhsi_hero.py                     # 编译今汐模型 + 3D头像 + 图标 + 6套专属VFX + 预览图
  python3 docs/py/build_jinhsi_hero.py --vfx-only          # 仅快速重编 6 套特效与贴图
  python3 docs/py/build_jinhsi_hero.py --source path/to.vrm # 使用自定义今汐 VRM/GLB/FBX 源模型覆盖底模
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import types
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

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

    _scipy_mod = types.ModuleType("scipy")
    _ndimage_mod = types.ModuleType("scipy.ndimage")
    _ndimage_mod.gaussian_filter = gaussian_filter
    _scipy_mod.ndimage = _ndimage_mod
    sys.modules.setdefault("scipy", _scipy_mod)
    sys.modules.setdefault("scipy.ndimage", _ndimage_mod)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import build_astral_maiden as bam
import build_map
import check_resource_imports
import mdx800_codec as codec
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"
ART_DIR = ROOT / "docs" / "art"
CACHE_DIR = ROOT / "tools" / "vfx_toolkit" / "cache" / "jinhsi"
EXTRACT_DIR = CACHE_DIR / "extract"
DEFAULT_VRM = CACHE_DIR / "AvatarSample_A.vrm"

Vec3 = Tuple[float, float, float]
Mesh = Tuple[List[Vec3], List[Tuple[int, ...]], List[List[Tuple[float, float]]]]


def resolve_blender_bin() -> Path:
    found = art.find_blender()
    if found is not None and Path(found).is_file():
        return Path(found)
    home_blender = Path.home() / "Applications" / "Blender-3.4.1.app" / "Contents" / "MacOS" / "Blender"
    if home_blender.is_file():
        return home_blender
    app_blender = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if app_blender.is_file():
        return app_blender
    raise FileNotFoundError("Blender 3.4.1 not found in PATH, ~/Applications, or /Applications")


def resolve_source_model(cli_args: Sequence[str]) -> Path:
    if "--source" in cli_args:
        idx = cli_args.index("--source")
        if idx + 1 < len(cli_args):
            p = Path(cli_args[idx + 1]).expanduser().resolve()
            assert p.is_file(), f"Missing --source model: {p}"
            return p
    if CACHE_DIR.is_dir():
        for ext in (".vrm", ".glb", ".gltf", ".fbx"):
            for cand in sorted(CACHE_DIR.glob(f"*{ext}")):
                if cand.name != DEFAULT_VRM.name:
                    return cand
    assert DEFAULT_VRM.is_file(), f"Missing VRM base: {DEFAULT_VRM}"
    return DEFAULT_VRM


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


def load_tex_map(textures: Sequence[object]) -> Dict[str, Image.Image]:
    cache: Dict[str, Image.Image] = {}
    for t in textures:
        path_str = t["path"] if isinstance(t, dict) else str(t)
        if path_str and path_str not in cache:
            p = RES_DIR.joinpath(*path_str.replace("/", "\\").split("\\"))
            cache[path_str] = art.decode_blp1_to_rgba(p)
    return cache


# ---------------------------------------------------------------------------
# 1. 今汐专属二次元角色调色（银白冰青发丝 + 淡金瞳孔 + 月白玄金新中式礼裙，UV 严格隔离）
# ---------------------------------------------------------------------------
def restyle_hair_jinhsi(img: Image.Image) -> Image.Image:
    """将发丝重染为今汐专属「月华银白 + 清透冰青/淡雪青紫赛璐璐阴影」，保留原手绘发丝高光带。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    lum = np.clip(0.30 * r + 0.58 * g + 0.12 * b, 0.0, 1.0)
    # 自适应拉伸原暗发亮度范围，保留高光发环与垂坠发丝细节
    lo = float(np.percentile(lum, 5))
    hi = float(np.percentile(lum, 96))
    t = np.clip((lum - lo) / max(0.18, hi - lo), 0.0, 1.0)
    # 暗部：清透冰青月影 (0.58, 0.72, 0.84) -> 亮部：圣洁银白 (0.97, 0.99, 1.00)
    h_r = np.clip(0.56 + 0.41 * (t ** 0.85), 0.0, 1.0)
    h_g = np.clip(0.70 + 0.29 * (t ** 0.78), 0.0, 1.0)
    h_b = np.clip(0.83 + 0.17 * (t ** 0.72), 0.0, 1.0)
    out = np.stack([h_r, h_g, h_b, a], axis=-1)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def restyle_iris_jinhsi(img: Image.Image) -> Image.Image:
    """将虹膜调色为今汐标志性「淡金琥珀瞳 + 冰青微光折射」。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    lum = 0.30 * r + 0.58 * g + 0.12 * b
    # 上影偏深琥珀棕金，下虹膜亮泽淡金
    nr = np.clip(0.52 + 0.48 * (lum ** 0.72), 0.0, 1.0)
    ng = np.clip(0.36 + 0.56 * (lum ** 0.82), 0.0, 1.0)
    nb = np.clip(0.16 + 0.48 * (lum ** 1.20), 0.0, 1.0)
    na = np.clip(a * 1.12, 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([nr, ng, nb, na], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def restyle_face_skin_jinhsi(img: Image.Image) -> Image.Image:
    rgba = img.convert("RGBA")
    out = ImageEnhance.Brightness(rgba).enhance(1.04)
    out = ImageEnhance.Contrast(out).enhance(1.06)
    return out


def restyle_face_lines_jinhsi(img: Image.Image, darken: float = 0.72, alpha_boost: float = 1.28) -> Image.Image:
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r = np.clip(arr[..., 0] * darken * 0.92, 0.0, 1.0)
    g = np.clip(arr[..., 1] * darken * 0.94, 0.0, 1.0)
    b = np.clip(arr[..., 2] * darken * 1.02 + 0.03 * arr[..., 3], 0.0, 1.0)
    a = np.clip(arr[..., 3] * alpha_boost, 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([r, g, b, a], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def restyle_outfit_jinhsi(img: Image.Image, mat_name: str) -> Image.Image:
    """严格隔离于 body_skin 之外的重染：月白玄墨鎏金冰青新中式礼裙。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    sat = np.where(cmax > 1e-5, (cmax - cmin) / np.maximum(cmax, 1e-5), 0.0)
    lum = 0.30 * r + 0.58 * g + 0.12 * b
    mlow = mat_name.lower()

    if "bottom" in mlow or "skirt" in mlow:
        # 玄墨黑绸缎下裙 + 鎏金腰饰/暗纹高光
        is_belt_gold = (sat > 0.22) & (r > b * 1.15)
        nr = np.where(is_belt_gold, np.clip(r * 1.25 + 0.18, 0, 1), np.clip(lum * 0.68 + 0.04, 0, 1))
        ng = np.where(is_belt_gold, np.clip(g * 1.18 + 0.12, 0, 1), np.clip(lum * 0.74 + 0.05, 0, 1))
        nb = np.where(is_belt_gold, np.clip(b * 0.85 + 0.02, 0, 1), np.clip(lum * 0.96 + 0.09, 0, 1))
    elif "shoe" in mlow:
        # 月白金扣玄墨靴（仅金属扣部分提亮为鎏金，鞋面保持洁净玄墨/月白）
        is_gold = (sat > 0.32) & (r > b * 1.45) & (lum > 0.42)
        is_dark = lum < 0.38
        nr = np.where(is_gold, 0.96, np.where(is_dark, 0.12 + lum * 0.36, 0.92))
        ng = np.where(is_gold, 0.84, np.where(is_dark, 0.14 + lum * 0.42, 0.95))
        nb = np.where(is_gold, 0.44, np.where(is_dark, 0.22 + lum * 0.58, 0.99))
    else:
        # 上装：月白主绸缎（微带冰青冷阴影），原蓝绿缎带重染为玄金/冰青流苏，原纽扣提亮为鎏金
        is_ribbon_accent = (b > r * 1.08) & (sat > 0.22)
        is_gold_btn = (r > b * 1.15) & (sat > 0.22)
        # 月白丝绸
        pearl_r = np.clip(lum * 0.95 + 0.03, 0.0, 1.0)
        pearl_g = np.clip(lum * 0.98 + 0.03, 0.0, 1.0)
        pearl_b = np.clip(lum * 1.03 + 0.04, 0.0, 1.0)
        # 冰青金缎带
        acc_r = np.clip(0.38 + lum * 0.45, 0.0, 1.0)
        acc_g = np.clip(0.76 + lum * 0.22, 0.0, 1.0)
        acc_b = np.clip(0.88 + lum * 0.12, 0.0, 1.0)
        # 鎏金扣
        g_r = np.clip(0.95, 0.0, 1.0)
        g_g = np.clip(0.80, 0.0, 1.0)
        g_b = np.clip(0.42, 0.0, 1.0)
        nr = np.where(is_ribbon_accent, acc_r, np.where(is_gold_btn, g_r, pearl_r))
        ng = np.where(is_ribbon_accent, acc_g, np.where(is_gold_btn, g_g, pearl_g))
        nb = np.where(is_ribbon_accent, acc_b, np.where(is_gold_btn, g_b, pearl_b))

    out = Image.fromarray(np.clip(np.stack([nr, ng, nb, a], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")
    return ImageEnhance.Contrast(out).enhance(1.08)


# ---------------------------------------------------------------------------
# 2. 网格几何辅助 & 今汐专属配饰（冰晶龙角 + 浮游宽刃「时和岁稔」+ 岁华光环绸带）
# ---------------------------------------------------------------------------
def make_strip_ring_xy(r_in: float, r_out: float, z0: float, z1: float, segs: int = 32, u_reps: float = 2.0) -> Mesh:
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        u = i / segs
        a = u * math.tau
        ca, sa = math.cos(a), math.sin(a)
        verts.append((ca * r_in, sa * r_in, z0))
        verts.append((ca * r_out, sa * r_out, z1))
    for i in range(segs):
        i0 = i * 2
        faces.append((i0, i0 + 2, i0 + 3, i0 + 1))
        u0, u1 = (i / segs) * u_reps, ((i + 1) / segs) * u_reps
        fuvs.append([(u0, 0.0), (u1, 0.0), (u1, 1.0), (u0, 1.0)])
    return verts, faces, fuvs


def make_crescent_arc(r_in: float, r_out: float, a0_deg: float, a1_deg: float, z_mid: float, thick: float, segs: int = 28) -> Mesh:
    """28 段以上平滑月牙光弧（彻底避免多边形折角）。"""
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        t = i / segs
        ang = math.radians(a0_deg + (a1_deg - a0_deg) * t)
        taper = math.sin(t * math.pi) ** 0.65
        ri = r_out - (r_out - r_in) * (0.25 + 0.75 * taper)
        ca, sa = math.cos(ang), math.sin(ang)
        verts.append((ca * ri, sa * ri, z_mid - thick * 0.4 * taper))
        verts.append((ca * r_out, sa * r_out, z_mid + thick * 0.4 * taper))
    for i in range(segs):
        i0 = i * 2
        faces.append((i0, i0 + 2, i0 + 3, i0 + 1))
        u0, u1 = i / segs, (i + 1) / segs
        fuvs.append([(u0, 0.08), (u1, 0.08), (u1, 0.92), (u0, 0.92)])
    return verts, faces, fuvs


def build_jinhsi_accessories(pivots: Dict[str, List[float]]) -> Dict[str, Mesh]:
    hx, hy, hz = pivots["Head"]
    cx, cy, cz = pivots["Chest"]

    # 1) 冰晶龙角 + 额侧鎏金发簪（位于发际线上方、微微后掠，光滑冰晶纹理绝不遮眼！）
    def make_horn(sign: float) -> Mesh:
        spine = [
            ((hx + 1.2, hy + sign * 6.4, hz + 13.8), 1.65),
            ((hx - 0.6, hy + sign * 9.8, hz + 19.2), 1.35),
            ((hx - 3.8, hy + sign * 12.6, hz + 24.4), 0.98),
            ((hx - 7.8, hy + sign * 14.2, hz + 28.4), 0.52),
            ((hx - 11.2, hy + sign * 13.8, hz + 31.6), 0.18),
        ]
        main_h = bam.make_curved_tube(spine, (0.05, 0.22, 0.95, 0.78), segs=8)
        branch = bam.make_curved_tube([
            ((hx - 2.4, hy + sign * 11.4, hz + 22.0), 0.78),
            ((hx + 0.8, hy + sign * 13.6, hz + 25.8), 0.26),
        ], (0.05, 0.22, 0.95, 0.78), segs=6)
        return bam.merge_meshes([main_h, branch])

    pin_l = bam.make_curved_tube([
        ((hx + 4.4, hy + 4.8, hz + 12.2), 1.05),
        ((hx + 2.8, hy + 8.4, hz + 14.0), 0.48),
    ], (0.05, 0.22, 0.95, 0.78), segs=6)
    pin_r = bam.make_curved_tube([
        ((hx + 4.4, hy - 4.8, hz + 12.2), 1.05),
        ((hx + 2.8, hy - 8.4, hz + 14.0), 0.48),
    ], (0.05, 0.22, 0.95, 0.78), segs=6)
    horns = bam.merge_meshes([make_horn(1.0), make_horn(-1.0), pin_l, pin_r])

    # 1.5) 添补今汐标志性及腰银白冰青长发（薄纱层次扁平长发帘 + 贴耳细鬓）与新中式月白鎏金后摆！
    hair_uv = (0.04, 0.08, 0.42, 0.42)
    long_hair_back = bam.merge_meshes([
        # 主层丝滑垂瀑长发（扁平薄片，贴合后背垂至腰际）
        bam.make_quad_panel(
            (hx - 6.5, hy + 8.5, hz + 6.0), (hx - 6.5, hy - 8.5, hz + 6.0),
            (hx - 14.0, hy - 12.5, hz - 52.0), (hx - 14.0, hy + 12.5, hz - 52.0),
            uv_box=hair_uv,
        ),
        bam.make_quad_panel(
            (hx - 7.5, hy + 7.0, hz - 2.0), (hx - 7.5, hy - 7.0, hz - 2.0),
            (hx - 16.0, hy - 9.0, hz - 66.0), (hx - 16.0, hy + 9.0, hz - 66.0),
            uv_box=hair_uv,
        ),
    ])
    side_locks = bam.merge_meshes([
        bam.make_curved_tube([
            ((hx + 0.5, hy + 9.2, hz + 6.0), 1.3),
            ((hx + 1.8, hy + 9.8, hz - 5.0), 1.0),
            ((hx + 2.4, hy + 9.2, hz - 15.0), 0.25),
        ], hair_uv, segs=6),
        bam.make_curved_tube([
            ((hx + 0.5, hy - 9.2, hz + 6.0), 1.3),
            ((hx + 1.8, hy - 9.8, hz - 5.0), 1.0),
            ((hx + 2.4, hy - 9.2, hz - 15.0), 0.25),
        ], hair_uv, segs=6),
    ])
    # 新中式曳尾燕尾礼裙下摆（严格采样净白丝绸区域，零杂色渗漏）
    rear_coat = bam.merge_meshes([
        bam.make_quad_panel(
            (cx - 5.5, cy + 7.5, cz - 14.0), (cx - 5.5, cy - 7.5, cz - 14.0),
            (cx - 16.0, cy - 14.5, cz - 54.0), (cx - 16.0, cy + 14.5, cz - 54.0),
            uv_box=(0.58, 0.08, 0.88, 0.36),
        ),
    ])

    # 2) 浮游礼仪宽刃「时和岁稔」（枢轴设于剑格中心 (cx-14, cy-16, cz+10)，沿本地 +Z 垂直指向剑尖）
    bx, by, bz = cx - 14.0, cy - 16.0, cz + 10.0
    blade_core = bam.make_lathe_z([
        (bz - 28.0, .9, .9),   # 剑首尾锥
        (bz - 10.0, 1.3, 1.3),   # 剑柄
        (bz - 2.0,  7.4, 1.9),   # 龙纹剑格
        (bz + 3.0,  3.7, 1.25),   # 刃根
        (bz + 46.0, 3.25, 1.10),   # 宽刃中段
        (bz + 66.0, 2.7, .91),   # 收锋
        (bz + 74.0, .08, .08),   # 锋尖
    ], (0.05, 0.05, 0.95, 0.95), segs=8, center_xy=(bx, by))
    blade_aura = bam.merge_meshes([
        bam.make_quad_panel((bx, by - 1.7, bz - 2.0), (bx, by + 1.7, bz - 2.0), (bx, by + .05, bz + 75.0), (bx, by - .05, bz + 75.0), uv_box=(0.05, 0.25, 0.95, 0.75)),
        bam.make_quad_panel((bx - 3.9, by, bz - 2.0), (bx + 3.9, by, bz - 2.0), (bx + .05, by, bz + 75.0), (bx - .05, by, bz + 75.0), uv_box=(0.05, 0.25, 0.95, 0.75)),
    ])

    # 3) 脑后岁华时序日冕光环（位于脑后偏上，开大招/凌空态明亮展开）
    back_halo = bam.make_ring_yz(hx - 17.5, 13.0, 26.5, segs=28)
    bh_v = [(v[0], v[1] + hy, v[2] + hz + 12.0) for v in back_halo[0]]
    back_halo = (bh_v, back_halo[1], back_halo[2])

    # 4) 飘逸仙子流光绸带（左右两道，从双肩后侧环绕垂落，使用光滑流光渐隐 UV）
    ribbon_l = bam.make_curved_tube([
        ((cx - 4.0, cy + 12.0, cz + 6.0), 1.6),
        ((cx - 12.0, cy + 22.0, cz - 2.0), 2.1),
        ((cx - 15.0, cy + 26.0, cz - 18.0), 2.0),
        ((cx - 10.0, cy + 20.0, cz - 36.0), 1.2),
        ((cx - 4.0, cy + 14.0, cz - 48.0), 0.3),
    ], (0.05, 0.22, 0.95, 0.78), segs=8)
    ribbon_r = bam.make_curved_tube([
        ((cx - 4.0, cy - 12.0, cz + 6.0), 1.6),
        ((cx - 12.0, cy - 22.0, cz - 2.0), 2.1),
        ((cx - 15.0, cy - 26.0, cz - 18.0), 2.0),
        ((cx - 10.0, cy - 20.0, cz - 36.0), 1.2),
        ((cx - 4.0, cy - 14.0, cz - 48.0), 0.3),
    ], (0.05, 0.22, 0.95, 0.78), segs=8)

    return {
        "horns": horns,
        "long_hair_back": long_hair_back,
        "side_locks": side_locks,
        "rear_coat": rear_coat,
        "blade_core": blade_core,
        "blade_aura": blade_aura,
        "back_halo": back_halo,
        "ribbon_l": ribbon_l,
        "ribbon_r": ribbon_r,
        "blade_pivot": (bx, by, bz),
    }


def build_jinhsi_bones(pivots: Dict[str, List[float]], blade_pivot: Vec3) -> List[dict]:
    p = lambda k: tuple(pivots[k])
    hx, hy, hz = pivots["Head"]
    cx, cy, cz = pivots["Chest"]

    # 18 根骨骼：0..13 对应提取的人形权重，14=浮游宽刃「时和岁稔」，15=岁华光环，16/17=流光仙带
    return [
        {"name": "Root", "pivot": p("Root"),
         "trn": [(0, 0, 0, 1.5), (1000, 0, 0, 4.5), (2000, 0, 0, 1.5),
                 (2333, 0, 0, 3.0), (3166, 0, 0, 6.5), (4000, 0, 0, 3.0),
                 (4333, 0, 0, 2.0), (4833, 0, 0, 6.0), (5333, 0, 0, 2.0),
                 (8333, 0, 0, 5.0), (8900, 0, 0, 11.0), (9500, 0, 0, 5.0),
                 (9833, 0, 0, 14.0), (10833, 0, 0, 21.0), (11833, 0, 0, 14.0),
                 (12166, 0, 0, 2.0), (13666, 0, 0, -10.0), (15800, 0, 0, -32.0)],
         "rot": [(0, 0, 0, 0), (12166, 0, 0, 0), (13666, 0, -82, 0), (15800, 0, -86, 0)]},
        {"name": "Hips", "parent": 0, "pivot": p("Hips"),
         "rot": [(0, 0, 0, 0), (4333, 0, 6, 0), (5333, 0, 6, 0), (9833, 0, -6, 0)]},
        {"name": "Spine", "parent": 1, "pivot": p("Spine"),
         "rot": [(0, 0, 0, 0), (1000, 0, -2, 0), (2000, 0, 0, 0),
                 (5666, 0, 0, -12), (6166, 0, 8, 16), (6666, 0, 0, 0),
                 (7000, 0, 0, 12), (7500, 0, 8, -16), (8000, 0, 0, 0),
                 (8333, 0, -8, 0), (8900, 0, -12, 0), (9500, 0, 0, 0),
                 (9833, 0, -8, 0), (10833, 0, -12, 0), (11833, 0, -8, 0)]},
        {"name": "Chest", "parent": 2, "pivot": p("Chest"),
         "rot": [(0, 0, 0, 0), (1000, 0, -1.5, 0), (2000, 0, 0, 0)]},
        {"name": "Head", "parent": 3, "pivot": p("Head"),
         "rot": [(0, 0, 0, 0), (1000, 2.5, -1.5, 3.5), (2000, 0, 0, 0),
                 (9833, 0, -4, 0), (10833, 0, -6, 0), (11833, 0, -4, 0)]},
        {"name": "HairFlow", "parent": 4, "pivot": p("HairFlow"),
         "rot": [(0, 0, 4, 0), (1000, 4, 10, 4), (2000, 0, 4, 0),
                 (4333, 4, 14, 0), (4833, -4, 18, 0), (5333, 4, 14, 0),
                 (9833, 6, 18, 0), (10833, -6, 24, 0), (11833, 6, 18, 0)]},
        # 左臂：Stand 优雅下垂，Attack/Spell 剑诀手势，Spell Channel 轻盈浮空引诀（左臂微曲垂落、右臂前指结印，杜绝僵硬T字！）
        {"name": "UpperArmL", "parent": 3, "pivot": p("UpperArmL"),
         "rot": [(0, 0, 0, 0), (1000, 4, -3, 3), (2000, 0, 0, 0),
                 (4333, 0, -18, 0), (4833, 0, 18, 0), (5333, 0, -18, 0),
                 (5666, 10, -26, 20), (6166, 18, -44, 28), (6666, 0, 0, 0),
                 (8333, 24, -42, 22), (8900, 34, -56, 28), (9500, 0, 0, 0),
                 (9833, 18, -14, 18), (10833, 24, -18, 22), (11833, 18, -14, 18)]},
        {"name": "LowerArmL", "parent": 6, "pivot": p("LowerArmL"),
         "rot": [(0, 0, -8, 6), (5666, 0, -22, 16), (6666, 0, -8, 6),
                 (9833, 6, -18, 24), (10833, 8, -22, 28), (11833, 6, -18, 24)]},
        # 右臂：御剑剑指（Spell Channel 单手斜前引诀召唤「角」）
        {"name": "UpperArmR", "parent": 3, "pivot": p("UpperArmR"),
         "rot": [(0, 0, 0, 0), (1000, -4, -3, -3), (2000, 0, 0, 0),
                 (4333, 0, 18, 0), (4833, 0, -18, 0), (5333, 0, 18, 0),
                 (5666, -14, -46, -24), (6166, -24, -72, -34), (6666, 0, 0, 0),
                 (7000, -14, -42, -22), (7500, -26, -68, -32), (8000, 0, 0, 0),
                 (8333, -28, -58, -16), (8900, -36, -74, -22), (9500, 0, 0, 0),
                 (9833, -24, -56, -24), (10833, -30, -64, -28), (11833, -24, -56, -24)]},
        {"name": "LowerArmR", "parent": 8, "pivot": p("LowerArmR"),
         "rot": [(0, 0, -8, -6), (5666, 0, -24, -18), (6666, 0, -8, -6),
                 (8333, 0, -18, -10), (9500, 0, -8, -6),
                 (9833, -8, -14, -18), (10833, -10, -18, -22), (11833, -8, -14, -18)]},
        {"name": "UpperLegL", "parent": 1, "pivot": p("UpperLegL"),
         "rot": [(0, 0, 0, 0), (4333, 0, -22, 0), (4833, 0, 20, 0), (5333, 0, -22, 0), (9833, 0, -12, 0)]},
        {"name": "LowerLegL", "parent": 10, "pivot": p("LowerLegL"),
         "rot": [(0, 0, 0, 0), (4333, 0, 10, 0), (4833, 0, 26, 0), (5333, 0, 10, 0), (9833, 0, 22, 0)]},
        {"name": "UpperLegR", "parent": 1, "pivot": p("UpperLegR"),
         "rot": [(0, 0, 0, 0), (4333, 0, 20, 0), (4833, 0, -22, 0), (5333, 0, 20, 0), (9833, 0, 8, 0)]},
        {"name": "LowerLegR", "parent": 12, "pivot": p("LowerLegR"),
         "rot": [(0, 0, 0, 0), (4333, 0, 26, 0), (4833, 0, 10, 0), (5333, 0, 26, 0), (9833, 0, 14, 0)]},
        # 14 Broadblade 「时和岁稔」（Stand 优雅斜浮身后；Attack 凌空前劈；Spell 剑指前方；Spell Channel 侧翼悬停护法）
        {"name": "Broadblade", "parent": 0, "pivot": blade_pivot,
         "trn": [(0, 0, 0, 2), (1000, 0, 0, 7), (2000, 0, 0, 2),
                 (5666, 18, 4, 14), (6166, 36, 16, 4), (6666, 0, 0, 2),
                 (7000, 20, -4, 14), (7500, 38, -16, 4), (8000, 0, 0, 2),
                 (8333, 28, 12, 16), (8900, 44, 16, 22), (9500, 0, 0, 2),
                 (9833, 14, -22, 16), (10833, 18, -26, 22), (11833, 14, -22, 16)],
         "rot": [(0, 18, 12, -16), (1000, 20, 14, -14), (2000, 18, 12, -16),
                 (5666, 24, 68, 22), (6166, -16, 102, 58), (6666, 18, 12, -16),
                 (7000, -24, 72, -22), (7500, 16, 106, -58), (8000, 18, 12, -16),
                 (8333, 0, 88, 0), (8900, 0, 96, 0), (9500, 18, 12, -16),
                 (9833, -18, 28, -12), (10833, -22, 34, -16), (11833, -18, 28, -12)],
         "scl": [(0, 0.94), (8333, 1.15), (9833, 1.18), (11833, 1.18), (12166, 0.1)]},
        # 15 BackHalo (岁华光轮：Stand 隐约流转，Spell / Spell Channel 明亮舒展)
        {"name": "BackHalo", "parent": 3, "pivot": (hx - 17.5, hy, hz + 12.0),
         "rot": [(0, 0, 0, 0), (2000, 180, 0, 0), (4000, 360, 0, 0), (9833, 0, 0, 0), (11833, 360, 0, 0)],
         "scl": [(0, 0.68), (8333, 1.16), (9500, 0.68), (9833, 1.28), (11833, 1.28), (12166, 0.1)]},
        # 16/17 流光绸带
        {"name": "RibbonL", "parent": 3, "pivot": (cx - 4.0, cy + 12.0, cz + 6.0),
         "rot": [(0, 0, 0, 4), (1000, 6, 4, 12), (2000, 0, 0, 4), (9833, 10, 8, 22), (10833, 14, 12, 30), (11833, 10, 8, 22)],
         "scl": [(0, 0.88), (9833, 1.18), (11833, 1.18), (12166, 0.1)]},
        {"name": "RibbonR", "parent": 3, "pivot": (cx - 4.0, cy - 12.0, cz + 6.0),
         "rot": [(0, 0, 0, -4), (1000, -6, 4, -12), (2000, 0, 0, -4), (9833, -10, 8, -22), (10833, -14, 12, -30), (11833, -10, 8, -22)],
         "scl": [(0, 0.88), (9833, 1.18), (11833, 1.18), (12166, 0.1)]},
    ]


# ---------------------------------------------------------------------------
# 3. 专属高对比今汐特效贴图（月白鎏金 + 冰青衍射光辉 + 玄墨暗金衬底）
# ---------------------------------------------------------------------------
def build_jinhsi_beam_tex(size: int = 512) -> Image.Image:
    """512px 惊龙破空高精衍射龙息贴图（U 轴 100% 周期无缝，刀刻白金锐核 + 细密丝滑高能纹）。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dv = np.abs(V - 0.5) * 2.0
    core = np.exp(-((dv / 0.14) ** 2.6))
    inner_gold = np.exp(-((dv / 0.34) ** 2.2))
    outer_cyan = np.exp(-((dv / 0.72) ** 1.9))
    # 高频细腻能量丝（无粗条纹块感）
    f1 = (0.5 + 0.5 * np.sin(U * math.tau * 6.0 + V * math.tau * 4.0)) ** 3.2
    f2 = (0.5 + 0.5 * np.sin(U * math.tau * 11.0 - V * math.tau * 6.0)) ** 3.6
    f3 = (0.5 + 0.5 * np.cos(U * math.tau * 16.0 + dv * 12.0)) ** 4.0
    filaments = (f1 * 0.45 + f2 * 0.35 + f3 * 0.25) * np.exp(-((dv / 0.58) ** 2.0))
    pulse = 0.90 + 0.10 * np.sin(U * math.tau * 5.0)
    v_fade = 1.0 - np.clip((dv - 0.84) / 0.16, 0.0, 1.0)
    alpha = np.clip((core * 1.0 + inner_gold * 0.82 + outer_cyan * 0.42 + filaments * 0.65) * pulse * v_fade, 0.0, 1.0)
    gold_w = np.clip(1.0 - (dv - 0.10) / 0.42, 0.0, 1.0)
    rr = np.clip(core * 1.0 + inner_gold * (0.45 + 0.55 * gold_w) + filaments * 0.42, 0.0, 1.0)
    gg = np.clip(core * 0.99 + inner_gold * (0.86 + 0.08 * gold_w) + filaments * 0.40, 0.0, 1.0)
    bb = np.clip(core * 0.98 + outer_cyan * (0.98 - 0.50 * gold_w * 0.7) + filaments * 0.32, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_halo_tex(size: int = 512) -> Image.Image:
    """512px 发丝级精致星历日冕仪阵贴图（极细鎏金天文刻度圈 + 月牙弧 + 纤细八芒星针，拒绝粗圆环）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y)
    ang = np.arctan2(y, x)
    outer = np.exp(-(((r - 0.86) / 0.015) ** 2.0))
    mid_ring = np.exp(-(((r - 0.68) / 0.012) ** 2.0)) * 0.88
    inner = np.exp(-(((r - 0.44) / 0.011) ** 2.0)) * 0.82
    # 细腻月牙偏移弧
    r_moon = np.sqrt((x - 0.05) ** 2 + (y + 0.03) ** 2)
    crescent = np.exp(-(((r_moon - 0.55) / 0.014) ** 2.0)) * np.clip((x + 0.25) * 2.2, 0.0, 1.0)
    # 纤细刻度丝与八芒针
    ticks = (np.cos(ang * 24.0) > 0.88).astype(np.float32) * np.exp(-(((r - 0.77) / 0.028) ** 2.0)) * 0.88
    ticks = gaussian_filter(ticks, sigma=0.7)
    star4 = (np.abs(np.cos(ang * 2.0)) ** 32.0) * (1.0 - np.clip((r - 0.08) / 0.86, 0.0, 1.0))
    star8 = (np.abs(np.cos(ang * 4.0 + math.pi / 4.0)) ** 26.0) * (1.0 - np.clip((r - 0.10) / 0.66, 0.0, 1.0)) * 0.72
    core = np.exp(-((r / 0.14) ** 2.4)) * 0.75
    edge = 1.0 - np.clip((r - 0.91) / 0.08, 0.0, 1.0)
    alpha = np.clip((outer + mid_ring + inner + crescent + ticks + star4 + star8 + core) * edge, 0.0, 1.0)
    gold = np.clip(outer * 0.95 + ticks + crescent * 0.8 + mid_ring * 0.5, 0.0, 1.0)
    cyan = np.clip(inner + star4 + star8 + core, 0.0, 1.0)
    rr = np.clip(1.00 * gold + 0.56 * cyan + 0.40 * core, 0.0, 1.0)
    gg = np.clip(0.86 * gold + 0.94 * cyan + 0.38 * core, 0.0, 1.0)
    bb = np.clip(0.36 * gold + 1.00 * cyan + 0.34 * core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_plume_tex(size: int = 512) -> Image.Image:
    """512px 精致多股冲天龙焰喷焰贴图（纤细上升能量针与多层次分叉光舌，边缘丝滑羽化）。"""
    u = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    X, V = np.meshgrid(u, v)
    h_frac = 1.0 - V
    width_env = 0.44 * (1.0 - 0.52 * (h_frac ** 1.1))
    wobble = 0.08 * np.sin(h_frac * math.tau * 2.6 + X * 3.8) + 0.05 * np.cos(h_frac * math.tau * 4.4 - X * 5.6)
    d_x = np.abs(X + wobble * (0.3 + 0.7 * h_frac)) / np.maximum(0.10, width_env)
    # 细密上升光丝
    needles = (0.5 + 0.5 * np.cos(X * 28.0 + np.sin(h_frac * 9.0) * 1.4)) ** 3.0
    turb = 0.68 + 0.32 * np.sin(X * 12.0 + h_frac * 14.0) * np.cos(X * 7.5 - h_frac * 9.0)
    v_top_fade = np.clip((1.0 - h_frac) / 0.32, 0.0, 1.0)
    v_bot_fade = np.clip(h_frac / 0.08, 0.0, 1.0)
    x_edge_fade = 1.0 - np.clip((np.abs(X) - 0.76) / 0.22, 0.0, 1.0)
    core = np.exp(-((d_x / 0.34) ** 2.4)) * np.exp(-(((h_frac - 0.28) / 0.44) ** 2.0))
    plume = np.exp(-((d_x / 0.85) ** 2.0)) * (turb * 0.78 + needles * 0.45) * v_top_fade * v_bot_fade * x_edge_fade
    alpha = np.clip(plume * 0.90 + core * 0.72, 0.0, 1.0)
    rr = np.clip(core * 1.0 + plume * 0.94, 0.0, 1.0)
    gg = np.clip(core * 0.98 + plume * (0.80 + 0.16 * core), 0.0, 1.0)
    bb = np.clip(core * 0.96 + plume * (0.48 + 0.48 * (1.0 - core)), 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_crater_tex(size: int = 512) -> Image.Image:
    """512px 水墨玄金裂地痕贴图（放射状细碎玄墨泼墨飞白 + 发丝鎏金灼裂纹，彻底消除硬圆形脏斑）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    ang = np.arctan2(Y, X)
    # 放射状水墨飞白包络
    ink_rays = 0.55 + 0.45 * np.sin(ang * 9.0 + r * 5.0) * np.cos(ang * 5.0 - r * 3.5)
    soot = np.exp(-((r / 0.58) ** 2.2)) * (0.45 + 0.55 * ink_rays) * (1.0 - np.clip((r - 0.84) / 0.15, 0.0, 1.0))
    # 发丝级放射鎏金裂纹
    c1 = np.exp(-(((np.abs(np.sin(ang * 5.0 + r * 3.2))) / 0.035) ** 2.0))
    c2 = np.exp(-(((np.abs(np.cos(ang * 8.0 - r * 2.8))) / 0.025) ** 2.0)) * 0.75
    cracks = (c1 + c2) * np.exp(-((r / 0.56) ** 1.8)) * (1.0 - np.exp(-((r / 0.04) ** 2.0)))
    hot_core = np.exp(-((r / 0.18) ** 2.4)) * 0.42 + cracks * 0.72
    alpha = np.clip(soot * 0.92 + cracks * 0.40, 0.0, 0.94)
    rr = np.clip(0.05 + 0.84 * hot_core, 0.0, 1.0)
    gg = np.clip(0.06 + 0.68 * hot_core, 0.0, 1.0)
    bb = np.clip(0.10 + 0.36 * hot_core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_ripple_tex(size: int = 512) -> Image.Image:
    """512px 丝滑极细衍射气浪边缘贴图（无任何齿轮锯齿圆点！仅轻薄流光冲击气浪）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    X, Y = np.meshgrid(c, c)
    r = np.sqrt(X * X + Y * Y)
    crest = np.exp(-(((r - 0.84) / 0.032) ** 2.0))
    sheen = np.exp(-(((r - 0.74) / 0.095) ** 2.0)) * 0.36 * (r < 0.84)
    edge = 1.0 - np.clip((r - 0.91) / 0.08, 0.0, 1.0)
    alpha = np.clip((crest * 0.92 + sheen) * edge, 0.0, 1.0)
    rr = np.clip(1.00 * crest + 0.92 * sheen, 0.0, 1.0)
    gg = np.clip(0.96 * crest + 0.86 * sheen, 0.0, 1.0)
    bb = np.clip(0.84 * crest + 0.98 * sheen, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_shard_tex(size: int = 256) -> Image.Image:
    """256px 衍射晶碎与星辉菱形光片贴图（炽白棱心 -> 鎏金切面 -> 冰青流光边缘，用于放射碎裂爆发）。"""
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(c, c)
    # 细长切面菱晶（沿 Y 轴拉长 2.4x）
    d_dia = np.abs(x) * 2.2 + np.abs(y) * 0.92
    shard = np.clip((0.76 - d_dia) / 0.14, 0.0, 1.0)
    core = np.clip((0.46 - d_dia) / 0.12, 0.0, 1.0)
    glow = np.exp(-((d_dia / 0.62) ** 2.0)) * 0.65
    edge = 1.0 - np.clip((np.sqrt(x * x + y * y) - 0.88) / 0.11, 0.0, 1.0)
    alpha = np.clip((shard * 0.96 + glow) * edge, 0.0, 1.0)
    rr = np.clip(core * 1.0 + shard * 0.98 + glow * 0.45, 0.0, 1.0)
    gg = np.clip(core * 1.0 + shard * 0.90 + glow * 0.88, 0.0, 1.0)
    bb = np.clip(core * 1.0 + shard * 0.56 + glow * 1.00, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_spark_tex(size: int = 256) -> Image.Image:
    c = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(c, c)
    r = np.sqrt(x * x + y * y)
    core = np.exp(-((r / 0.15) ** 2.2))
    cross = (
        np.exp(-((np.abs(x) / 0.028) ** 2.0)) * np.exp(-((np.abs(y) / 0.78) ** 2.0))
        + np.exp(-((np.abs(y) / 0.028) ** 2.0)) * np.exp(-((np.abs(x) / 0.78) ** 2.0))
    ) * 0.95
    edge = 1.0 - np.clip((r - 0.80) / 0.18, 0, 1)
    alpha = np.clip((core + cross) * edge, 0.0, 1.0)
    rr = np.clip(0.98 + 0.02 * core, 0.0, 1.0)
    gg = np.clip(0.92 + 0.08 * core, 0.0, 1.0)
    bb = np.clip(0.68 + 0.32 * core, 0.0, 1.0)
    arr = np.stack([rr, gg, bb, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def build_jinhsi_dragon_tex(size: int = 512) -> Image.Image:
    """512px 岁主白龙「角」玉鳞鎏金贴图（细腻龙鳞明暗交界 + 鎏金背脊 + 冰青腹影，立体不发白）。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    scales = 0.5 + 0.5 * np.sin(U * math.tau * 18.0) * np.cos(V * math.tau * 14.0)
    scale_rim = (scales ** 2.2)
    spine_gold = np.exp(-(((np.abs(V - 0.5) * 2.0)) / 0.16) ** 2.0)
    belly_cyan = np.exp(-(((1.0 - np.abs(V - 0.5) * 2.0)) / 0.32) ** 2.0)
    rr = np.clip(0.76 + 0.18 * scale_rim + 0.18 * spine_gold - 0.24 * belly_cyan, 0.0, 1.0)
    gg = np.clip(0.82 + 0.14 * scale_rim + 0.08 * spine_gold - 0.04 * belly_cyan, 0.0, 1.0)
    bb = np.clip(0.88 + 0.10 * scale_rim - 0.20 * spine_gold + 0.10 * belly_cyan, 0.0, 1.0)
    arr = np.stack([rr, gg, bb], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


def build_jinhsi_portrait_bg(size: int = 256) -> Image.Image:
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dist = np.sqrt((U - 0.5) ** 2 + (V - 0.44) ** 2)
    moon_ring = np.exp(-(((dist - 0.34) / 0.04) ** 2.0)) * 0.72
    glow = np.exp(-((dist / 0.52) ** 2.0))
    cloud = np.exp(-(((V - 0.65 - 0.08 * np.sin(U * math.tau * 1.5)) / 0.18) ** 2.0)) * 0.45
    rr = np.clip(0.06 + 0.16 * glow + 0.38 * moon_ring + 0.14 * cloud, 0.0, 1.0)
    gg = np.clip(0.09 + 0.26 * glow + 0.34 * moon_ring + 0.24 * cloud, 0.0, 1.0)
    bb = np.clip(0.16 + 0.36 * glow + 0.16 * moon_ring + 0.32 * cloud, 0.0, 1.0)
    img = Image.fromarray(np.clip(np.stack([rr, gg, bb], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGB")
    draw = ImageDraw.Draw(img)
    rng = np.random.default_rng(108)
    for _ in range(48):
        sx, sy = int(rng.integers(4, size - 4)), int(rng.integers(4, size - 4))
        rad = int(rng.integers(1, 3))
        draw.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=(255, 240, 196))
    return img


# ---------------------------------------------------------------------------
# 4. 岁主白龙「角」3D 盘旋龙躯建模 + 6 套专属 VFX 模型
# ---------------------------------------------------------------------------
def build_jue_dragon_mesh(scale: float = 1.0) -> Mesh:
    """构建东方神龙「角」高精流线 3D 躯干、尖吻龙首、分叉鹿角、修长龙须与后掠三角晶鳍。"""
    spine_pts: List[Tuple[Vec3, float]] = []
    segs = 24
    for i in range(segs + 1):
        t = i / segs
        x = (142.0 - 292.0 * t) * scale
        y = math.sin(t * math.pi * 2.25) * 54.0 * scale * (0.20 + 0.80 * math.sin(t * math.pi))
        z = (84.0 + 58.0 * math.sin(t * math.pi * 1.45) - 54.0 * t) * scale
        if t < 0.05:
            rad = (6.0 + 11.0 * (t / 0.05)) * scale
        elif t < 0.14:
            rad = 17.5 * scale
        elif t < 0.42:
            rad = (17.0 - 4.0 * ((t - 0.14) / 0.28)) * scale
        else:
            rad = max(1.4, 13.0 * (1.0 - (t - 0.42) / 0.59)) * scale
        spine_pts.append(((x, y, z), rad))

    body = bam.make_curved_tube(spine_pts, (0.04, 0.08, 0.96, 0.92), segs=14)

    # 分叉晶角
    hx, hy, hz = spine_pts[2][0]
    horn_l = bam.merge_meshes([
        bam.make_curved_tube([
            ((hx - 2.0 * scale, hy + 7.5 * scale, hz + 9.0 * scale), 3.2 * scale),
            ((hx - 26.0 * scale, hy + 18.0 * scale, hz + 34.0 * scale), 2.0 * scale),
            ((hx - 54.0 * scale, hy + 22.0 * scale, hz + 56.0 * scale), 0.5 * scale),
        ], (0.05, 0.40, 0.95, 0.60), segs=6),
        bam.make_curved_tube([
            ((hx - 20.0 * scale, hy + 15.0 * scale, hz + 28.0 * scale), 1.6 * scale),
            ((hx - 14.0 * scale, hy + 25.0 * scale, hz + 44.0 * scale), 0.4 * scale),
        ], (0.05, 0.40, 0.95, 0.60), segs=5),
    ])
    horn_r = bam.merge_meshes([
        bam.make_curved_tube([
            ((hx - 2.0 * scale, hy - 7.5 * scale, hz + 9.0 * scale), 3.2 * scale),
            ((hx - 26.0 * scale, hy - 18.0 * scale, hz + 34.0 * scale), 2.0 * scale),
            ((hx - 54.0 * scale, hy - 22.0 * scale, hz + 56.0 * scale), 0.5 * scale),
        ], (0.05, 0.40, 0.95, 0.60), segs=6),
        bam.make_curved_tube([
            ((hx - 20.0 * scale, hy - 15.0 * scale, hz + 28.0 * scale), 1.6 * scale),
            ((hx - 14.0 * scale, hy - 25.0 * scale, hz + 44.0 * scale), 0.4 * scale),
        ], (0.05, 0.40, 0.95, 0.60), segs=5),
    ])

    whisker_l = bam.make_curved_tube([
        (spine_pts[0][0], 1.8 * scale),
        ((spine_pts[0][0][0] - 20 * scale, spine_pts[0][0][1] + 24 * scale, spine_pts[0][0][2] + 6 * scale), 1.1 * scale),
        ((spine_pts[0][0][0] - 48 * scale, spine_pts[0][0][1] + 34 * scale, spine_pts[0][0][2] + 18 * scale), 0.3 * scale),
    ], (0.05, 0.40, 0.95, 0.60), segs=5)
    whisker_r = bam.make_curved_tube([
        (spine_pts[0][0], 1.8 * scale),
        ((spine_pts[0][0][0] - 20 * scale, spine_pts[0][0][1] - 24 * scale, spine_pts[0][0][2] + 6 * scale), 1.1 * scale),
        ((spine_pts[0][0][0] - 48 * scale, spine_pts[0][0][1] - 34 * scale, spine_pts[0][0][2] + 18 * scale), 0.3 * scale),
    ], (0.05, 0.40, 0.95, 0.60), segs=5)

    # 后掠锐利三角晶刺背鳍（彻底替换方形板！）
    fins: List[Mesh] = []
    for idx in range(2, len(spine_pts) - 3, 2):
        p0, r0 = spine_pts[idx]
        p1, r1 = spine_pts[idx + 1]
        tip_h = (r0 * 2.1 + 14.0) * scale
        fins.append(bam.make_quad_panel(
            (p0[0], p0[1], p0[2] + r0 * 0.45),
            (p1[0], p1[1], p1[2] + r1 * 0.45),
            (p1[0] - 22.0 * scale, p1[1], p1[2] + tip_h),
            (p1[0] - 22.0 * scale, p1[1], p1[2] + tip_h),
            uv_box=(0.15, 0.35, 0.85, 0.65),
        ))

    return bam.merge_meshes([body, horn_l, horn_r, whisker_l, whisker_r, *fins])


def make_shatter_lances_mesh(count: int = 8) -> Mesh:
    """构建爆心向四面八方迸射的 3D 锐利衍射晶裂光枪（二次元爆破核心锐度）。"""
    meshes: List[Mesh] = []
    for i in range(count):
        yaw = (i / count) * math.tau + 0.18
        elev = math.radians(24.0 + (i % 3) * 16.0)
        length = 148.0 + (i % 2) * 44.0
        ca, sa = math.cos(yaw), math.sin(yaw)
        ce, se = math.cos(elev), math.sin(elev)
        dir_x, dir_y, dir_z = ca * ce, sa * ce, se
        # 水平垂直切向以扩展扁平菱形枪刃
        tx, ty = -sa, ca
        p_base = (dir_x * 16.0, dir_y * 16.0, 22.0 + dir_z * 16.0)
        p_mid_l = (dir_x * 58.0 + tx * 9.5, dir_y * 58.0 + ty * 9.5, 22.0 + dir_z * 58.0)
        p_mid_r = (dir_x * 58.0 - tx * 9.5, dir_y * 58.0 - ty * 9.5, 22.0 + dir_z * 58.0)
        p_tip = (dir_x * length, dir_y * length, 22.0 + dir_z * length)
        meshes.append(bam.make_quad_panel(p_base, p_mid_l, p_tip, p_mid_r, uv_box=(0.05, 0.05, 0.95, 0.95)))
    return bam.merge_meshes(meshes)


def make_pulse_ring_tracks(idx: int) -> Tuple[List[Tuple[int, float, float, float]], List[Tuple[int, float]], List[Tuple[int, float]]]:
    trn = [(0, 20.0, 0.0, 0.0)]
    scl = [(0, 0.15)]
    alp = [(0, 0.0)]
    for t in range(180, 1201, 140):
        frac = ((t - 180 + idx * 340) % 1020) / 1020.0
        x = 24.0 + frac * 705.0
        s = 0.30 + frac * 1.05
        a = math.sin(frac * math.pi) ** 0.7
        trn.append((t, round(x, 1), 0.0, 0.0))
        scl.append((t, round(s, 3)))
        alp.append((t, round(a, 3)))
    trn.append((1420, 740.0, 0.0, 0.0))
    scl.append((1420, 1.35))
    alp.append((1420, 0.0))
    return trn, scl, alp


def field_blades(count: int, radius: float, height: float) -> Tuple[Mesh, Mesh, Mesh]:
    """尖端在 z=0。四棱剑脊、燕尾护手和纵向辉光分别着色，转到侧面也有厚度。"""
    from sword_profiles import section, sword_parts
    steel, gilding, light = [], [], []
    for i in range(count):
        a = math.tau * i / count
        ca, sa = math.cos(a), math.sin(a)

        def point(x, y, z):
            r = radius + height * y
            return (r * ca - height * x * sa, r * sa + height * x * ca, height * z)

        blade, *fittings = sword_parts(point, .063, .215, back_swept=True)
        steel.append(blade)
        gilding.extend(fittings)
        # Keep the cyan reflection within the two bevels, even in profile.
        light.append(section([(0,0,0,0,.24),(0,.097,.009,.008,.34),
                              (0,.738,.014,.012,.62),(0,.778,0,0,.71)],point))
    return tuple(bam.merge_meshes(group) for group in (steel, gilding, light))


def coiled_dragon() -> Tuple[Mesh, Mesh, Mesh]:
    """绕阵盘旋的龙。以弧长布置躯干，鳍、鬃、角和须沿局部切线后掠。"""
    uv = (.05, .12, .95, .88)

    def spine(t, side=0, lift=0):
        a = -4.96*t
        r = 219 + 24*math.sin(9*t) + side
        return (r*math.cos(a), r*math.sin(a), 121+46*math.cos(10*t)-52*t+lift)

    def radius(t):
        return 31*(1-t**1.6)+2

    def tube(points, sides=6):
        return bam.make_curved_tube(points, uv, segs=sides)

    def oval(center, size):
        return bam.make_ellipsoid(center, size, uv, stacks=5, slices=10)

    body = [tube([(spine(i/60), radius(i/60)) for i in range(61)], 10),
            oval((220, 17, 168), (43, 49, 38)), oval((216, 61, 157), (31, 42, 22))]
    mane, gold = [], []
    for i in range(19):
        t = .047*i
        h = radius(t)
        mane.append(tube([(spine(t, 0, h*.68), h*.52), (spine(t+.02, 0, h*1.5), h*.38),
                          (spine(t+.068, 0, h*1.94), .6)], 5))
    for sign in (-1, 1):
        def head(x, y, z):
            return (220+sign*x, y, 168+z)

        mane.append(oval(head(29, 39, 7), (10, 19, 10)))
        gold.append(oval(head(36, 41, 9), (6, 13, 6)))
        for i in range(5):
            mane.append(tube([(head(27, 26-i*13, 23-i*7), 16),
                              (head(55+i*4, -10-i*10, 43-i*9), 11),
                              (head(62+i*9, -44-i*18, 58-i*11), .5)]))
        gold.extend([
            tube([(head(18, 21, 24), 9), (head(32, -19, 61), 6), (head(48, -95, 107), .6)]),
            tube([(head(30, -16, 57), 5), (head(56, -30, 84), .5)]),
            tube([(head(21, 78, -9), 4), (head(78, 74, -1), 3),
                  (head(118, 44, 28), 2), (head(130, -13, 16), .5)]),
            tube([(spine(i/40, sign*radius(i/40)*.84, radius(i/40)*.55), 3.5-i*.08)
                  for i in range(41)], 4),
        ])
    return bam.merge_meshes(body), bam.merge_meshes(mane), bam.merge_meshes(gold)


def build_sword_field(textures: list, rain: bool) -> dict:
    """R 目标端。用不循环的 Birth 完整播放一次，避免引擎在 Stand 重复落剑。"""
    end = 800 if rain else 1500
    bones = [{"name": "Root", "pivot": (0, 0, 0)}]
    geos, anims, emitters = [], [], []
    spec = {
        "name": "JinhsiSwordRain" if rain else "JinhsiJuSpiritUlt",
        "bounds_radius": 920, "sequences": [("Birth", 0, end, True), ("Death", end+10, end+110, True)],
        "textures": textures, "bones": bones, "geosets": geos, "geoset_anims": anims,
        "emitters": emitters,
        "materials": [
            {"tex_id": tex, "filter_mode": mode, "unshaded": True, "two_sided": True,
             "no_depth_set": True, "alpha": 1.0}
            for tex, mode in ((0, "Blend"), (4, "Blend"), (1, "AddAlpha"),
                              (6, "AddAlpha"), (4, "AddAlpha"), (2, "AddAlpha"), (5, "AddAlpha"))
        ],
    }

    def bone(name, **tracks):
        bones.append({"name": name, "parent": 0, "pivot": (0, 0, 0), **tracks})
        return len(bones)-1

    def add(mesh, mat, node, color, keys):
        anims.append({"geoset_id": len(geos), "color": color,
                      "alpha": [(0, 0), *keys, (end, 0), (end+10, 0), (end+110, 0)]})
        geos.append({"geo": mesh, "material_id": mat, "bone_id": node, "unselectable": True})

    def disc(r, z):
        return bam.make_quad_panel((-r, -r, z), (r, -r, z), (r, r, z), (-r, r, z))

    def swords(node, count, radius, height, keys):
        blade, guard, glow = field_blades(count, radius, height)
        add(blade, 1, node, (.34, .65, .94), keys)
        add(guard, 1, node, (1, .85, .46), keys)
        add(glow, 2, node, (.38, .84, 1), [(t, v*.48) for t, v in keys])

    if rain:
        # 内外两圈错开蓄势，落点统一在第 400ms，始终只需要一个特效句柄。
        for i, (r, h) in enumerate(((224, 216), (365, 160))):
            flight = bone(f"Rain{i}", trn=[(0, 0, 0, 335), (200+i*55, 0, 0, 395-i*60),
                                           (335, 0, 0, 230), (400, 0, 0, 0), (650, 0, 0, 0)],
                          rot=[(0, 0, 0, -60+120*i), (350, 0, 0, 30*i), (650, 0, 0, 30*i)])
            swords(flight, 6, r, h, [(90, .92), (400, 1), (510, .92), (710, 0)])
        wave = bone("RainWake", scl=[(380, .52), (470, .87), (650, 1.05)])
        add(disc(540, 13), 3, wave, (.45, .85, 1), [(380, 0), (420, 1), (560, .75), (710, 0)])
        return spec

    # 先形成留空的漩涡，阵缘和地表暗痕在亮草地上仍可分辨。
    add(disc(500, 3), 0, 0, (.21, .34, .54), [(65, .73), (450, .98), (990, .86)])
    spin = bone("TidalEye", rot=[(i*100, 0, 0, i*91) for i in range(7)],
                scl=[(0, .35), (110, 1.12), (310, .94), (450, .31)])
    arcs = [make_crescent_arc(62, 227, a, a+172, 14, 18, 36) for a in (0, 180)]
    add(bam.merge_meshes(arcs), 2, spin, (.67, .98, 1), [(35, 1), (285, .98), (500, 0)])
    edge = bone("TideLine", scl=[(0, .56), (95, 1), (420, .94), (520, 1.01), (1060, 1.03)])
    add(disc(545, 9), 3, edge, (.53, .89, 1), [(65, .53), (320, .3), (470, .65), (900, .42), (1150, 0)])
    seal = bone("StarDial", rot=[(0, 0, 0, 80), (540, 0, 0, 0), (1200, 0, 0, -42)])
    add(disc(468, 12), 5, seal, (1, .87, .55), [(75, .16), (410, .56), (850, .35), (1150, 0)])

    body, mane, horns = coiled_dragon()
    orbit = bone("Coil", rot=[(i*150, 0, 0, -165+i*64) for i in range(9)],
                 trn=[(0, 0, 0, 200), (290, 0, 0, 69), (510, 0, 0, 5), (900, 0, 0, 22), (1180, 0, 0, 125)],
                 scl=[(0, .47), (300, 1.07), (500, 1.10), (960, 1.01), (1210, .46)])
    solid = [(115, 0), (230, 1), (920, 1), (1200, 0)]
    add(body, 1, orbit, (.46, .72, .88), solid)
    add(mane, 1, orbit, (.14, .33, .54), solid)
    add(horns, 4, orbit, (1, .78, .34), [(135, 0), (275, .82), (900, .72), (1130, 0)])

    # 纵向光柱以扇形截面交叉，收尖至顶端。先出现细光，剑尖落地时展宽，再抽成细丝。
    shaft = bone("SkyRay", scl=[(160, .03, .03, .64), (410, .24, .24, 1),
                                 (450, 1.18, 1.18, 1), (620, .74, .74, 1),
                                 (850, .48, .48, .96), (1030, .045, .045, .84)])
    rays = []
    for a in (0, math.pi/3, math.pi*2/3):
        x, y = math.cos(a)*70, math.sin(a)*70
        rays.append(bam.make_quad_panel((-x, -y, 8), (-x*.38, -y*.38, 740),
                                        (x*.38, y*.38, 740), (x, y, 8)))
        rays.append(bam.make_quad_panel((-x*.38, -y*.38, 740), (-x*.01, -y*.01, 865),
                                        (x*.01, y*.01, 865), (x*.38, y*.38, 740)))
    add(bam.merge_meshes(rays), 2, shaft, (.15, .66, 1), [(155, 0), (285, .48), (450, .83),
                                                           (575, .52), (900, .42), (1090, 0)])
    plunge = bone("CrownBlade", trn=[(0, 0, 0, 448), (265, 0, 0, 410), (365, 0, 0, 315),
                                      (450, 0, 0, 0), (990, 0, 0, 0)],
                  rot=[(0, 0, 0, -65), (450, 0, 0, 60), (990, 0, 0, 115)])
    swords(plunge, 1, 0, 414, [(150, 0), (265, .95), (450, 1), (890, .98), (1130, 0)])
    wave = bone("Breaker", scl=[(425, .1), (495, .62), (630, .98), (800, 1.08)])
    add(disc(536, 20), 3, wave, (1, .92, .67), [(420, 0), (455, 1), (600, .92), (815, 0)])
    # 剑尖触地，蓝焰沿地面向外泼开。每束的高度与方向固定，不消耗玩法随机数。
    petals = []
    for i in range(15):
        a = i*math.tau/15
        ca, sa = math.cos(a), math.sin(a)
        reach = 285 + 68*math.sin(i*2.7)
        top = 135 + 86*math.cos(i*2.2)
        petals.append(bam.make_quad_panel(
            (ca*31+sa*44, sa*31-ca*44, 10), (ca*31-sa*44, sa*31+ca*44, 10),
            (ca*reach-sa*92, sa*reach+ca*92, top), (ca*reach+sa*92, sa*reach-ca*92, top)))
    splash = bone("Whitewater", scl=[(420, .16), (520, .92), (690, 1.15), (980, 1.38)])
    add(bam.merge_meshes(petals), 6, splash, (.18, .65, 1), [(415, 0), (465, .93),
                                                               (630, .74), (910, .36), (1100, 0)])
    emitters.extend([
        {"name": "Spray", "parent": 0, "pivot": (0, 0, 36), "tex_id": 9, "speed": 510,
         "lat": 78, "grav": 810, "life": .54, "l": 185, "w": 185,
         "rate": [(0, 0), (410, 0), (450, 56), (750, 44), (920, 0), (end+10, 0)],
         "c1": (1, 1, 1), "c2": (.43, .87, 1), "c3": (.2, .39, 1),
         "alpha": (85, 235, 0), "scale": (24, 19, 4)},
        {"name": "InkMist", "parent": 0, "pivot": (0, 0, 30), "tex_id": 8, "filter_mode": "Blend",
         "rows": 4, "cols": 4, "speed": 290, "lat": 85, "grav": 120, "life": .56,
         "rate": [(0, 0), (435, 0), (485, 40), (840, 36), (935, 0), (end+10, 0)],
         "l": 250, "w": 250, "c1": (.12, .29, .52), "c2": (.085, .13, .22), "c3": (.05, .08, .12),
         "alpha": (62, 175, 0), "scale": (91, 205, 300)},
    ])
    return spec


def build_jinhsi_vfx_specs() -> List[Tuple[str, dict, float]]:
    VFX_TEXS = [
        r"jinhsi\textures\JinhsiCrater.blp",       # 0 Blend dark ink-wash ground fracture
        r"jinhsi\textures\JinhsiBeamTex.blp",      # 1 AddAlpha 512px seamless U-scroll beam
        r"jinhsi\textures\JinhsiTemporalHalo.blp", # 2 AddAlpha 512px hairline astrolabe
        r"jinhsi\textures\JinhsiSpark.blp",        # 3 AddAlpha crisp 4-point starlight
        r"jinhsi\textures\JinhsiDragonScale.blp",  # 4 512px white-jade & gold dragon scales
        r"jinhsi\textures\JinhsiDragonPlume.blp",  # 5 AddAlpha 512px vertical dragonfire plume
        r"jinhsi\textures\JinhsiShockRipple.blp",  # 6 AddAlpha 512px silky shockwave sheen
        r"common\textures\CommonCloud4x4.blp",     # 7 AddAlpha 4x4 billowing dragonfire explosion cloud
        r"common\textures\CommonSmoke4x4.blp",     # 8 Blend 4x4 dark ink-indigo shock smoke
        r"jinhsi\textures\JinhsiStarShard.blp",    # 9 AddAlpha faceted diffraction diamond shards
    ]

    specs: List[Tuple[str, dict, float]] = []

    # 1) 浮游剑光沿本地 +X 飞出。剑尖和尾迹仍在原来的两个端点。
    from sword_profiles import sword_parts
    bolt = bam.merge_meshes(sword_parts(lambda x,y,z:(52-162*z,162*x,162*y),.067,.2,True))
    specs.append(("jinhsi/models/JinhsiSwordBolt.mdx", {
        "name": "JinhsiSwordBolt",
        "bounds_radius": 180.0,
        "preview_ortho": 145.0,
        "sequences": [("Birth", 0, 100, True), ("Stand", 120, 920, False), ("Death", 950, 1180, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "BoltSpin", "parent": 0, "pivot": (0, 0, 0), "rot": [(0, 0, 0, 0), (500, 180, 0, 0), (1000, 360, 0, 0)]},
        ],
        "geosets": [
            {"geo": bolt, "material_id": 0, "bone_id": 0},
            {"geo": bolt, "material_id": 1, "bone_id": 0},
            {"geo": bam.make_crossed_planes(35.0, 35.0, 0.0, planes=3), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.14, 0.18, 0.28), "alpha": [(0, 0.0), (40, 0.86), (920, 0.86), (1180, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.94, 0.72), "alpha": [(0, 0.0), (40, 1.00), (920, 1.00), (1180, 0.0)]},
            {"geoset_id": 2, "color": (0.68, 0.96, 1.00), "alpha": [(0, 0.0), (40, 1.00), (920, 1.00), (1180, 0.0)]},
        ],
        "ribbons": [
            {"name": "SwordRib", "parent": 0, "pivot": (0, 0, 0), "height_above": 14, "height_below": 14, "alpha": 0.94, "life": 0.22, "rate": 28, "material_id": 1, "color": (0.66, 0.96, 1.0), "visibility": [(0, 1), (920, 1), (960, 0)]},
        ],
        "emitters": [
            {"name": "BoltCloud4x4", "parent": 0, "pivot": (-12, 0, 0), "tex_id": 7, "rows": 4, "cols": 4, "speed": 95, "lat": 75, "grav": -20, "life": 0.36, "rate": [(0, 32), (920, 28), (960, 0)], "l": 18, "w": 18, "c1": (1.0, 0.98, 0.86), "c2": (1.0, 0.86, 0.44), "c3": (0.52, 0.92, 1.0), "alpha": (210, 150, 0), "scale": (24, 40, 52)},
            {"name": "SwordSpark", "parent": 0, "pivot": (-8, 0, 0), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.85, "speed": 100, "lat": 120, "grav": 0, "life": 0.38, "rate": [(0, 28), (920, 28), (960, 0)], "l": 16, "w": 16, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.56), "c3": (0.58, 0.94, 1.0), "alpha": (255, 220, 0), "scale": (18, 12, 4)},
        ],
    }, 450.0))

    # 2) JinhsiCrescentSlash (Q 流光剑舞：双交叉 3D 斩弧 + 飞掠浮游宽刃「时和岁稔」虚影 + 双色剑尖丝带 + 剑气爆裂云/星碎)
    phantom_blade = bam.make_lathe_z([
        (-22.0, 1.4, 1.4),
        (-6.0,  1.3, 1.3),
        (0.0,   8.0, 1.8),
        (5.0,   3.9, 1.3),
        (58.0,  3.4, 1.2),
        (82.0,  2.9, .9),
        (92.0,  .08, .08),
    ], (0.08, 0.25, 0.92, 0.75), segs=8, center_xy=(0.0, 0.0))
    # 将宽刃放平为切向横扫姿态（+Z 刀身转向 +Y 挥砍切线方向，置于弧锋 x=196, z=58）
    pb_v = [(196.0 + v[0], v[2] - 28.0, 58.0 - v[1]) for v in phantom_blade[0]]
    phantom_blade_mesh = (pb_v, phantom_blade[1], phantom_blade[2])

    specs.append(("jinhsi/models/JinhsiCrescentSlash.mdx", {
        "name": "JinhsiCrescentSlash",
        "bounds_radius": 380.0,
        "preview_ortho": 250.0,
        "sequences": [("Birth", 0, 90, True), ("Stand", 110, 560, False), ("Death", 580, 760, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.96},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "SlashArcA", "parent": 0, "pivot": (0, 0, 56),
             "rot": [(0, -22, 0, -65), (140, -20, 0, 12), (420, -16, 0, 72), (760, -12, 0, 86)],
             "scl": [(0, 0.50), (85, 1.18), (440, 1.26), (760, 1.32)]},
            {"name": "SlashArcB", "parent": 0, "pivot": (0, 0, 62),
             "rot": [(0, 24, 0, 78), (130, 24, 0, 78), (280, 22, 0, -8), (560, 16, 0, -72), (760, 12, 0, -84)],
             "scl": [(0, 0.25), (130, 0.72), (260, 1.16), (560, 1.24), (760, 1.28)]},
            {"name": "BladeTipA", "parent": 1, "pivot": (218, 0, 58)},
            {"name": "BladeTipB", "parent": 2, "pivot": (212, 0, 62)},
        ],
        "geosets": [
            {"geo": make_crescent_arc(120.0, 238.0, -98.0, 98.0, 56.0, 14.0, segs=28), "material_id": 0, "bone_id": 1},
            {"geo": make_crescent_arc(138.0, 232.0, -94.0, 94.0, 58.0, 24.0, segs=28), "material_id": 1, "bone_id": 1},
            {"geo": make_crescent_arc(118.0, 226.0, -90.0, 90.0, 62.0, 12.0, segs=28), "material_id": 0, "bone_id": 2},
            {"geo": make_crescent_arc(140.0, 224.0, -88.0, 88.0, 64.0, 20.0, segs=28), "material_id": 1, "bone_id": 2},
            {"geo": phantom_blade_mesh, "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.14, 0.16, 0.24), "alpha": [(0, 0.0), (40, 0.86), (480, 0.60), (760, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.92, 0.56), "alpha": [(0, 0.0), (40, 1.00), (480, 0.85), (760, 0.0)]},
            {"geoset_id": 2, "color": (0.14, 0.16, 0.24), "alpha": [(0, 0.0), (120, 0.0), (180, 0.84), (560, 0.62), (760, 0.0)]},
            {"geoset_id": 3, "color": (0.66, 0.96, 1.00), "alpha": [(0, 0.0), (120, 0.0), (180, 1.00), (560, 0.88), (760, 0.0)]},
            {"geoset_id": 4, "color": (1.00, 0.96, 0.84), "alpha": [(0, 0.0), (40, 0.96), (480, 0.82), (760, 0.0)]},
        ],
        "ribbons": [
            {"name": "SlashRibGold", "parent": 3, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.96, "life": 0.28, "rate": 36, "material_id": 1, "color": (1.0, 0.90, 0.46), "visibility": [(0, 1), (560, 1), (620, 0)]},
            {"name": "SlashRibCyan", "parent": 4, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.94, "life": 0.28, "rate": 36, "material_id": 1, "color": (0.58, 0.96, 1.0), "visibility": [(0, 0), (130, 1), (600, 1), (660, 0)]},
        ],
        "emitters": [
            {"name": "SlashInkMist4x4", "parent": 1, "pivot": (172, 0, 56), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 150, "lat": 72, "grav": -35, "life": 0.50, "rate": [(0, 38), (260, 22), (520, 0)], "l": 56, "w": 56, "c1": (0.20, 0.24, 0.34), "c2": (0.12, 0.14, 0.20), "c3": (0.07, 0.08, 0.12), "alpha": (190, 135, 0), "scale": (44, 78, 108)},
            {"name": "SlashBlastCloud4x4", "parent": 1, "pivot": (178, 0, 56), "tex_id": 7, "rows": 4, "cols": 4, "speed": 195, "lat": 68, "grav": -60, "life": 0.46, "rate": [(0, 48), (260, 26), (520, 0)], "l": 52, "w": 52, "c1": (1.0, 0.98, 0.86), "c2": (1.0, 0.88, 0.44), "c3": (0.56, 0.95, 1.0), "alpha": (240, 180, 0), "scale": (38, 70, 98)},
            {"name": "SlashShards", "parent": 2, "pivot": (176, 0, 62), "tex_id": 9, "head_or_tail": "Head", "speed": 380, "lat": 78, "grav": 220, "life": 0.42, "squirt": True, "rate": [(0, 0), (135, 24), (200, 0)], "l": 46, "w": 46, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.52), "c3": (0.58, 0.95, 1.0), "alpha": (255, 225, 0), "scale": (28, 18, 6)},
            {"name": "SlashSparks", "parent": 1, "pivot": (175, 0, 56), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.95, "speed": 330, "lat": 72, "grav": 40, "life": 0.42, "rate": [(0, 38), (440, 18), (540, 0)], "l": 52, "w": 52, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.88, 0.48), "c3": (0.58, 0.94, 1.0), "alpha": (255, 220, 0), "scale": (22, 15, 5)},
        ],
    }, 320.0))

    # 3) JinhsiTemporalRing (W 岁华凌空旋转月相时序法阵 & 升空爆裂灵雾晶碎)
    specs.append(("jinhsi/models/JinhsiTemporalRing.mdx", {
        "name": "JinhsiTemporalRing",
        "bounds_radius": 380.0,
        "preview_ortho": 250.0,
        "sequences": [("Birth", 0, 150, True), ("Stand", 180, 1180, False), ("Death", 1210, 1480, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.95},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "WheelSpin", "parent": 0, "pivot": (0, 0, 12), "rot": [(180, 0, 0, 0), (680, 0, 0, 180), (1180, 0, 0, 360)], "scl": [(0, 0.40), (90, 1.04), (680, 1.12), (1180, 1.04), (1480, 1.25)]},
            {"name": "OrbA", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(180, 1180, 165.0, 26.0, 60.0, turns=1.0, phase_deg=0.0)},
            {"name": "OrbB", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(180, 1180, 165.0, 26.0, 60.0, turns=1.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-200, -200, 6), (200, -200, 6), (200, 200, 6), (-200, 200, 6)), "material_id": 0, "bone_id": 0},
            {"geo": bam.make_quad_panel((-192, -192, 14), (192, -192, 14), (192, 192, 14), (-192, 192, 14)), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.20, 0.22, 0.30), "alpha": [(0, 0.0), (50, 0.80), (1180, 0.80), (1480, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.92, 0.60), "alpha": [(0, 0.0), (50, 0.96), (1180, 0.96), (1480, 0.0)]},
        ],
        "ribbons": [
            {"name": "TimeRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.94, "life": 0.28, "rate": 30, "material_id": 2, "color": (1.0, 0.90, 0.48), "visibility": [(0, 0), (120, 1), (1120, 1), (1150, 0)]},
            {"name": "TimeRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.94, "life": 0.28, "rate": 30, "material_id": 2, "color": (0.58, 0.95, 1.0), "visibility": [(0, 0), (120, 1), (1120, 1), (1150, 0)]},
        ],
        "emitters": [
            {"name": "TakeoffCloud4x4", "parent": 0, "pivot": (0, 0, 22), "tex_id": 7, "rows": 4, "cols": 4, "speed": 175, "lat": 65, "grav": -70, "life": 0.62, "rate": [(0, 48), (160, 24), (1180, 14), (1220, 0)], "l": 95, "w": 95, "c1": (1.0, 0.98, 0.88), "c2": (1.0, 0.88, 0.44), "c3": (0.58, 0.94, 1.0), "alpha": (225, 165, 0), "scale": (44, 78, 108)},
            {"name": "TakeoffShards", "parent": 0, "pivot": (0, 0, 24), "tex_id": 9, "head_or_tail": "Head", "speed": 310, "lat": 68, "grav": 180, "life": 0.48, "squirt": True, "rate": [(0, 22), (80, 0)], "l": 70, "w": 70, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.52), "c3": (0.58, 0.95, 1.0), "alpha": (255, 220, 0), "scale": (24, 16, 6)},
            {"name": "TimeSparks", "parent": 0, "pivot": (0, 0, 24), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 0.85, "speed": 220, "lat": 72, "grav": -60, "life": 0.54, "rate": [(0, 28), (1180, 24), (1220, 0)], "l": 110, "w": 110, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.52), "c3": (0.58, 0.94, 1.0), "alpha": (255, 220, 0), "scale": (20, 14, 5)},
        ],
    }, 620.0))

    # 4) JinhsiDragonBeam (E 惊龙破空 3D 一次性锐利龙息枪束！彻底去除一切圆环，保留水墨+金青三股螺旋缎带与爆炸火云！严格 +X 760.0)
    specs.append(("jinhsi/models/JinhsiDragonBeam.mdx", {
        "name": "JinhsiDragonBeam",
        "bounds_radius": 880.0,
        "preview_ortho": 430.0,
        "sequences": [("Birth", 0, 140, True), ("Stand", 160, 1180, False), ("Death", 1200, 1450, True)],
        "textures": VFX_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (160, -0.75, 0.0, 0.0), (1180, -5.6, 0.0, 0.0), (1450, -6.6, 0.0, 0.0)]],
        "materials": [
            {"tex_id": 1, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": 1.0},
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.85},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "DragonBeamCore", "parent": 0, "pivot": (0, 0, 0),
             "rot": [(160, 0, 0, 0), (680, 180, 0, 0), (1180, 360, 0, 0)],
             "scl": [(0, 0.35, 0.45, 0.45), (55, 1.0, 1.15, 1.15), (240, 1.0, 1.06, 1.06), (900, 1.0, 0.98, 0.98), (1200, 1.0, 0.65, 0.65), (1450, 0.85, 0.05, 0.05)]},
            {"name": "HelixA", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_beam_helix_keys(80, 1180, 18.0, 730.0, 56.0, turns=2.8, phase_deg=0.0)},
            {"name": "HelixB", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_beam_helix_keys(80, 1180, 18.0, 730.0, 56.0, turns=2.8, phase_deg=180.0)},
            {"name": "HelixInk", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_beam_helix_keys(80, 1180, 22.0, 725.0, 62.0, turns=2.4, phase_deg=90.0)},
        ],
        "geosets": [
            # 0: Blend 玄墨高对比护鞘（紧凑流线，绝不钝重）
            {"geo": bam.make_profiled_tube_x(0.0, 760.0, lambda t: 5+21*math.sin(math.pi*t)**0.55,
                     segs=16, twist_deg=-90.0, u_reps=2.0), "material_id": 0, "bone_id": 1},
            # 1: AddAlpha 炽白锐利核芯
            {"geo": bam.make_beam_cross_x(0.0, 760.0, 9.0, 12.0, planes=2), "material_id": 1, "bone_id": 1},
            # 2: AddAlpha 金青螺旋高能外焰
            {"geo": bam.make_profiled_tube_x(6.0, 756.0, lambda t: 4+(23+12*t)*math.sin(math.pi*t)**0.65,
                     segs=18, twist_deg=-160.0, u_reps=2.5), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.10, 0.16, 0.28), "alpha": [(0, 0.0), (40, 0.84), (1180, 0.80), (1450, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.99, 0.94), "alpha": [(0, 0.0), (40, 1.00), (1180, 1.00), (1450, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.88, 0.44), "alpha": [(0, 0.0), (40, 0.98), (1180, 0.94), (1450, 0.0)]},
        ],
        "ribbons": [
            {"name": "DragonHelixA", "parent": 2, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.96, "life": 0.25, "rate": 32, "material_id": 1, "color": (1.0, 0.90, 0.46), "visibility": [(0, 0), (80, 1), (1150, 1), (1180, 0)]},
            {"name": "DragonHelixB", "parent": 3, "pivot": (0, 0, 0), "height_above": 16, "height_below": 16, "alpha": 0.94, "life": 0.25, "rate": 32, "material_id": 1, "color": (0.58, 0.96, 1.0), "visibility": [(0, 0), (80, 1), (1150, 1), (1180, 0)]},
            {"name": "DragonHelixInk", "parent": 4, "pivot": (0, 0, 0), "height_above": 15, "height_below": 15, "alpha": 0.85, "life": 0.24, "rate": 28, "material_id": 2, "color": (0.14, 0.16, 0.26), "visibility": [(0, 0), (80, 1), (1150, 1), (1180, 0)]},
        ],
        "emitters": [
            {"name": "MuzzleInkSmoke4x4", "parent": 0, "pivot": (14, 0, 0), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 150, "lat": 140, "grav": -25, "life": 0.52, "rate": [(0, 0), (30, 48), (480, 22), (1180, 0)], "l": 36, "w": 36, "c1": (0.20, 0.24, 0.34), "c2": (0.12, 0.14, 0.20), "c3": (0.07, 0.08, 0.12), "alpha": (195, 140, 0), "scale": (48, 86, 120)},
            {"name": "MuzzleBlastCloud4x4", "parent": 0, "pivot": (18, 0, 0), "tex_id": 7, "rows": 4, "cols": 4, "speed": 200, "lat": 120, "grav": -35, "life": 0.46, "rate": [(0, 0), (30, 58), (520, 26), (1180, 0)], "l": 34, "w": 34, "c1": (1.0, 0.98, 0.86), "c2": (1.0, 0.88, 0.44), "c3": (0.58, 0.94, 1.0), "alpha": (240, 185, 0), "scale": (46, 82, 112)},
            {"name": "BeamShardSpray", "parent": 0, "pivot": (20, 0, 0), "rot": [(0, 0, 90, 0)], "tex_id": 9, "head_or_tail": "Head", "speed": 760, "lat": 24, "grav": 40, "life": 0.52, "rate": [(0, 0), (45, 32), (900, 22), (1180, 0)], "l": 28, "w": 28, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.48), "c3": (0.56, 0.95, 1.0), "alpha": (255, 220, 0), "scale": (24, 16, 6)},
            {"name": "BeamDragonSparks", "parent": 0, "pivot": (16, 0, 0), "rot": [(0, 0, 90, 0)], "tex_id": 3, "head_or_tail": "Tail", "tail_length": 1.25, "speed": 840, "lat": 20, "grav": 0, "life": 0.54, "rate": [(0, 0), (50, 44), (1180, 38), (1220, 0)], "l": 30, "w": 30, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.48), "c3": (0.56, 0.94, 1.0), "alpha": (255, 225, 0), "scale": (28, 18, 6)},
        ],
    }, 520.0))

    # 5) JinhsiDragonImpact (无光环放射状爆破核：水墨裂地痕 + 512px 多股龙焰柱 + 8向放射晶裂光枪 + 4x4龙焰火云/暗墨烟浪/菱形星碎)
    specs.append(("jinhsi/models/JinhsiDragonImpact.mdx", {
        "name": "JinhsiDragonImpact",
        "bounds_radius": 440.0,
        "preview_ortho": 300.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 140, 1080, False), ("Death", 1100, 1380, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "PlumePulse", "parent": 0, "pivot": (0, 0, 12),
             "rot": [(140, 0, 0, 0), (610, 0, 0, 180), (1080, 0, 0, 360)],
             "scl": [(0, 0.40, 0.40, 0.30), (75, 1.20, 1.20, 1.28), (560, 1.08, 1.08, 1.06), (1080, 1.15, 1.15, 1.12), (1380, 0.12, 0.12, 0.10)]},
            {"name": "ShatterLances", "parent": 0, "pivot": (0, 0, 22),
             "rot": [(0, 0, 0, 0), (1080, 0, 0, 24)],
             "scl": [(0, 0.25), (85, 1.28), (420, 1.48), (1080, 1.56), (1380, 1.65)]},
            {"name": "CoreFlare", "parent": 0, "pivot": (0, 0, 36),
             "scl": [(0, 0.35), (70, 1.28), (260, 0.80), (500, 0.08)]},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-215, -215, 6), (215, -215, 6), (215, 215, 6), (-215, 215, 6)), "material_id": 0, "bone_id": 0},
            {"geo": bam.merge_meshes([
                bam.make_crossed_planes(160.0, 220.0, 114.0, planes=2),
            ]), "material_id": 1, "bone_id": 1},
            {"geo": make_shatter_lances_mesh(8), "material_id": 2, "bone_id": 2},
            {"geo": bam.make_crossed_planes(150.0, 150.0, 40.0, planes=3), "material_id": 3, "bone_id": 3},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (45, 0.96), (1080, 0.88), (1380, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.96, 0.88), "alpha": [(0, 0.0), (45, 1.00), (1080, 0.92), (1380, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.92, 0.58), "alpha": [(0, 0.0), (45, 1.00), (420, 0.78), (920, 0.16), (1380, 0.0)]},
            {"geoset_id": 3, "color": (1.00, 0.94, 0.68), "alpha": [(0, 0.0), (45, 0.92), (240, 0.42), (500, 0.0)]},
        ],
        "emitters": [
            {"name": "ExpInkSmoke4x4", "parent": 0, "pivot": (0, 0, 28), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 225, "lat": 68, "grav": -65, "life": 0.76, "rate": [(0, 48), (220, 24), (460, 0)], "l": 100, "w": 100, "c1": (0.20, 0.22, 0.30), "c2": (0.12, 0.14, 0.18), "c3": (0.06, 0.07, 0.10), "alpha": (200, 145, 0), "scale": (64, 122, 168)},
            {"name": "ExpDragonCloud4x4", "parent": 0, "pivot": (0, 0, 26), "tex_id": 7, "rows": 4, "cols": 4, "speed": 265, "lat": 62, "grav": -115, "life": 0.64, "rate": [(0, 56), (240, 28), (480, 0)], "l": 85, "w": 85, "c1": (1.0, 0.98, 0.86), "c2": (1.0, 0.86, 0.38), "c3": (0.52, 0.92, 1.0), "alpha": (245, 195, 0), "scale": (60, 118, 162)},
            {"name": "ExpCrystalShards", "parent": 0, "pivot": (0, 0, 30), "tex_id": 9, "head_or_tail": "Head", "speed": 480, "lat": 76, "grav": 300, "life": 0.52, "squirt": True, "rate": [(0, 24), (70, 0)], "l": 65, "w": 65, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.48), "c3": (0.56, 0.95, 1.0), "alpha": (255, 225, 0), "scale": (30, 20, 8)},
            {"name": "ExpStarSparks", "parent": 0, "pivot": (0, 0, 28), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 1.25, "speed": 580, "lat": 72, "grav": 260, "life": 0.52, "rate": [(0, 44), (240, 26), (580, 0)], "l": 70, "w": 70, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.48), "c3": (0.56, 0.95, 1.0), "alpha": (255, 235, 0), "scale": (24, 16, 5)},
            {"name": "ExpShockQuad", "parent": 0, "pivot": (0, 0, 15), "tex_id": 6, "xy_quad": True, "speed": 0, "lat": 0, "grav": 0, "life": 0.36, "squirt": True, "rate": [(0, 1), (45, 0)], "l": 12, "w": 12, "c1": (1.0, 0.98, 0.90), "c2": (1.0, 0.88, 0.46), "c3": (0.58, 0.94, 1.0), "alpha": (235, 160, 0), "scale": (90, 260, 360)},
        ],
    }, 360.0))

    # 6) JinhsiDragonDive (E 惊龙破空专用：三段完整白龙演出——破云俯冲出场 0..200ms -> 龙嘴锁定喷吐 200..860ms -> 昂首腾空散华退场 860..1180ms！)
    def shift_mesh(mesh: Mesh, dx: float, dy: float, dz: float) -> Mesh:
        mv, mf, mu = mesh
        return [(v[0] + dx, v[1] + dy, v[2] + dz) for v in mv], mf, mu

    dragon_core = build_jue_dragon_mesh(scale=1.18)
    dragon_aura = build_jue_dragon_mesh(scale=1.28)
    dive_core = shift_mesh(dragon_core, 125.0 - 142.0 * 1.18, 0.0, 165.0 - 84.0 * 1.18)
    dive_aura = shift_mesh(dragon_aura, 125.0 - 142.0 * 1.28, 0.0, 165.0 - 84.0 * 1.28)
    specs.append(("jinhsi/models/JinhsiDragonDive.mdx", {
        "name": "JinhsiDragonDive",
        "bounds_radius": 520.0,
        "preview_ortho": 310.0,
        "sequences": [("Birth", 0, 200, True), ("Stand", 210, 860, False), ("Death", 880, 1180, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 4, "filter_mode": "Blend",    "unshaded": False, "two_sided": False, "no_depth_set": False, "alpha": 1.0},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True,  "two_sided": False, "no_depth_set": True,  "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "JueDive", "parent": 0, "pivot": (125.0, 0.0, 165.0),
             "trn": [(0, -195, -55, 135), (100, -75, -18, 52), (200, 0, 0, 0), (520, -4, 0, 3), (860, 0, 0, 0), (1020, 65, 22, 95), (1180, 145, 48, 220)],
             "rot": [(0, 0, 40, -28), (110, 0, 24, -10), (200, 0, 16, 0), (520, 0, 20, 0), (860, 0, 16, 0), (1020, 0, -34, 18), (1180, 0, -52, 32)],
             "scl": [(0, 0.14), (110, 0.85), (200, 1.00), (860, 1.00), (1040, 0.68), (1180, 0.08)]},
        ],
        "geosets": [
            {"geo": dive_core, "material_id": 0, "bone_id": 1},
            {"geo": dive_aura, "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.98, 0.99, 1.00), "alpha": [(0, 0.0), (90, 0.98), (860, 0.96), (1060, 0.55), (1180, 0.0)]},
            {"geoset_id": 1, "color": (0.62, 0.94, 1.00), "alpha": [(0, 0.0), (90, 0.58), (860, 0.52), (1060, 0.30), (1180, 0.0)]},
        ],
        "emitters": [
            {"name": "EntryGateCloud4x4", "parent": 0, "pivot": (-65, -45, 290), "tex_id": 7, "rows": 4, "cols": 4, "speed": 185, "lat": 72, "grav": -40, "life": 0.48, "rate": [(0, 56), (160, 0)], "l": 72, "w": 72, "c1": (1.0, 0.98, 0.88), "c2": (1.0, 0.88, 0.44), "c3": (0.58, 0.95, 1.0), "alpha": (235, 175, 0), "scale": (64, 128, 172)},
            {"name": "MouthFlare", "parent": 1, "pivot": (125.0, 0.0, 165.0), "tex_id": 3, "head_or_tail": "Head", "speed": 180, "lat": 45, "grav": 0, "life": 0.36, "rate": [(0, 0), (180, 26), (840, 22), (880, 0)], "l": 16, "w": 16, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.92, 0.56), "c3": (0.58, 0.95, 1.0), "alpha": (255, 220, 0), "scale": (32, 22, 8)},
            {"name": "DiveTrailCloud", "parent": 1, "pivot": (-118, 0, 102), "tex_id": 7, "rows": 4, "cols": 4, "speed": 140, "lat": 65, "grav": -40, "life": 0.50, "rate": [(0, 0), (60, 32), (960, 24), (1020, 0)], "l": 55, "w": 55, "c1": (1.0, 0.98, 0.88), "c2": (1.0, 0.88, 0.44), "c3": (0.58, 0.95, 1.0), "alpha": (220, 160, 0), "scale": (36, 62, 86)},
            {"name": "ExitGateCloud4x4", "parent": 1, "pivot": (40, 0, 165), "tex_id": 7, "rows": 4, "cols": 4, "speed": 210, "lat": 78, "grav": -80, "life": 0.52, "rate": [(0, 0), (850, 58), (1060, 0)], "l": 70, "w": 70, "c1": (1.0, 0.98, 0.88), "c2": (1.0, 0.88, 0.44), "c3": (0.58, 0.95, 1.0), "alpha": (235, 175, 0), "scale": (58, 122, 168)},
            {"name": "ExitShards", "parent": 1, "pivot": (60, 0, 165), "tex_id": 9, "head_or_tail": "Head", "speed": 340, "lat": 76, "grav": 180, "life": 0.46, "squirt": True, "rate": [(0, 0), (860, 26), (940, 0)], "l": 55, "w": 55, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.48), "c3": (0.58, 0.95, 1.0), "alpha": (255, 225, 0), "scale": (28, 18, 6)},
        ],
    }, 520.0))

    # R 的主阵与二级剑雨分别由技能导演调度，E 仍独占核爆。
    for rain in (False, True):
        field = build_sword_field(VFX_TEXS, rain)
        specs.append((f"jinhsi/models/{field['name']}.mdx", field, 600.0))

    # 8) E 光束收尾
    specs.append(("jinhsi/models/JinhsiNuclearBurst.mdx", {
        "name": "JinhsiNuclearBurst",
        "bounds_radius": 520.0,
        "preview_ortho": 340.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 140, 1060, False), ("Death", 1080, 1420, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 9, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 1.0},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "BurstLances", "parent": 0, "pivot": (0, 0, 22),
             "rot": [(0, 0, 0, 0), (1060, 0, 0, 28)],
             "scl": [(0, 0.20), (85, 1.48), (480, 1.72), (1060, 1.85), (1420, 1.95)]},
            {"name": "BurstPlume", "parent": 0, "pivot": (0, 0, 12),
             "rot": [(140, 0, 0, 0), (600, 0, 0, 180), (1060, 0, 0, 360)],
             "scl": [(0, 0.45, 0.45, 0.35), (85, 1.35, 1.35, 1.48), (580, 1.15, 1.15, 1.08), (1060, 1.08, 1.08, 0.96), (1420, 0.12, 0.12, 0.10)]},
            {"name": "BurstHelixA", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(40, 980, 155.0, 18.0, 260.0, turns=1.4, phase_deg=0.0)},
            {"name": "BurstHelixB", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(40, 980, 155.0, 18.0, 260.0, turns=1.4, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-260, -260, 6), (260, -260, 6), (260, 260, 6), (-260, 260, 6)), "material_id": 0, "bone_id": 0},
            {"geo": bam.merge_meshes([
                bam.make_crossed_planes(215.0, 265.0, 137.0, planes=2),
            ]), "material_id": 1, "bone_id": 2},
            {"geo": make_shatter_lances_mesh(12), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (45, 0.96), (1060, 0.86), (1420, 0.0)]},
            {"geoset_id": 1, "color": (1.00, 0.96, 0.88), "alpha": [(0, 0.0), (45, 1.00), (1060, 0.90), (1420, 0.0)]},
            {"geoset_id": 2, "color": (1.00, 0.94, 0.56), "alpha": [(0, 0.0), (45, 1.00), (520, 0.72), (1060, 0.14), (1420, 0.0)]},
        ],
        "ribbons": [
            {"name": "BurstRibGold", "parent": 3, "pivot": (0, 0, 0), "height_above": 30, "height_below": 30, "alpha": 0.96, "life": 0.36, "rate": 42, "material_id": 3, "color": (1.0, 0.90, 0.44), "visibility": [(0, 0), (40, 1), (950, 1), (980, 0)]},
            {"name": "BurstRibCyan", "parent": 4, "pivot": (0, 0, 0), "height_above": 28, "height_below": 28, "alpha": 0.94, "life": 0.36, "rate": 42, "material_id": 3, "color": (0.58, 0.96, 1.0), "visibility": [(0, 0), (40, 1), (950, 1), (980, 0)]},
        ],
        "emitters": [
            {"name": "NukeCoreFlash", "parent": 0, "pivot": (0, 0, 42), "tex_id": 7, "rows": 4, "cols": 4, "speed": 20, "lat": 12, "grav": 0, "life": 0.26, "rate": [(0, 12), (90, 0)], "l": 24, "w": 24, "c1": (1.0, 1.0, 0.95), "c2": (1.0, 0.92, 0.54), "c3": (0.62, 0.96, 1.0), "alpha": (255, 220, 0), "scale": (130, 290, 85)},
            {"name": "NukeGeyser4x4", "parent": 0, "pivot": (0, 0, 32), "tex_id": 7, "rows": 4, "cols": 4, "speed": 540, "lat": 24, "grav": -180, "life": 0.72, "rate": [(0, 50), (260, 26), (560, 0)], "l": 95, "w": 95, "c1": (1.0, 0.98, 0.88), "c2": (1.0, 0.86, 0.36), "c3": (0.54, 0.94, 1.0), "alpha": (245, 200, 0), "scale": (96, 205, 250)},
            {"name": "NukeRadialBlast4x4", "parent": 0, "pivot": (0, 0, 28), "tex_id": 7, "rows": 4, "cols": 4, "speed": 440, "lat": 84, "grav": -45, "life": 0.64, "rate": [(0, 44), (240, 22), (500, 0)], "l": 110, "w": 110, "c1": (1.0, 0.96, 0.82), "c2": (1.0, 0.84, 0.34), "c3": (0.50, 0.90, 1.0), "alpha": (240, 190, 0), "scale": (88, 185, 228)},
            {"name": "NukeInkSmoke4x4", "parent": 0, "pivot": (0, 0, 30), "tex_id": 8, "filter_mode": "Blend", "rows": 4, "cols": 4, "speed": 280, "lat": 74, "grav": -40, "life": 0.78, "rate": [(0, 24), (260, 14), (540, 0)], "l": 130, "w": 130, "c1": (0.20, 0.22, 0.30), "c2": (0.12, 0.14, 0.18), "c3": (0.06, 0.07, 0.10), "alpha": (210, 150, 0), "scale": (82, 168, 222)},
            {"name": "NukeCrystalShards", "parent": 0, "pivot": (0, 0, 32), "tex_id": 9, "head_or_tail": "Head", "speed": 680, "lat": 76, "grav": 380, "life": 0.54, "squirt": True, "rate": [(0, 30), (65, 0)], "l": 80, "w": 80, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.46), "c3": (0.56, 0.95, 1.0), "alpha": (255, 230, 0), "scale": (38, 28, 10)},
            {"name": "NukeSparks", "parent": 0, "pivot": (0, 0, 30), "tex_id": 3, "head_or_tail": "Tail", "tail_length": 1.25, "speed": 760, "lat": 68, "grav": 340, "life": 0.58, "rate": [(0, 46), (260, 24), (580, 0)], "l": 135, "w": 135, "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.92, 0.50), "c3": (0.56, 0.95, 1.0), "alpha": (255, 235, 0), "scale": (28, 18, 6)},
        ],
    }, 480.0))

    # 多张交叉片、外焰和粒子在实机 AddAlpha 下会一起饱和。保留水墨底层及金色晶裂。
    exposure = {
        "JinhsiDragonBeam": (0.72, 0.48, 0.60),
        "JinhsiDragonDive": (1.00, 0.25),
        "JinhsiDragonImpact": (0.76, 0.31, 0.72, 0.26),
        "JinhsiNuclearBurst": (0.88, 0.35, 0.78, 0.55),
    }
    for _, spec, _ in specs:
        if spec["name"] not in exposure:
            continue
        for mat, opacity in zip(spec["materials"], exposure[spec["name"]]):
            mat["alpha"] = opacity
        for emitter in spec.get("emitters", []):
            if emitter.get("filter_mode") != "Blend":
                emitter["alpha"] = tuple(round(a * 0.52) for a in emitter["alpha"])
                emitter["scale"] = tuple(s * 0.69 for s in emitter["scale"])
    return specs


# ---------------------------------------------------------------------------
# 5. 命令卡图标（Q/W/E/R/被动 + 同源 3D 头像 Hero 图标 + DISBTN）
# ---------------------------------------------------------------------------
def build_jinhsi_icons(hero_port_img: Image.Image) -> List[Path]:
    icons_dir = RES_DIR / "jinhsi" / "icons"
    dis_dir = RES_DIR / "ReplaceableTextures" / "CommandButtonsDisabled"
    icons_dir.mkdir(parents=True, exist_ok=True)
    dis_dir.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []

    def emit(name: str, base_im: Image.Image, *, passive: bool = False) -> None:
        icon = bam.draw_icon_frame(base_im, passive=passive)
        out_p = icons_dir / name
        out_p.write_bytes(art.encode_blp1_jpeg(icon.convert("RGB"), quality=92, has_alpha=False))
        dis = art.make_disabled_icon(icon)
        (dis_dir / ("DIS" + name)).write_bytes(art.encode_blp1_jpeg(dis, quality=86, has_alpha=False))
        written.append(out_p)

    emit("BTNJinhsiHero.blp", hero_port_img, passive=False)

    def make_jinhsi_canvas() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
        im = Image.new("RGBA", (128, 128), (16, 20, 32, 255))
        d = ImageDraw.Draw(im)
        for y in range(128):
            t = y / 127.0
            d.line([(0, y), (127, y)], fill=(int(18 + 18 * t), int(26 + 34 * t), int(46 + 44 * t), 255))
        return im, d

    def finalize_paint(im: Image.Image) -> Image.Image:
        glow = im.filter(ImageFilter.GaussianBlur(radius=3.5))
        return Image.blend(im, glow, alpha=0.22)

    # Q: 流光剑舞（白金宽刃 + 月白冰青双新月剑弧）
    im, d = make_jinhsi_canvas()
    d.arc([10, 12, 118, 120], start=140, end=330, fill=(138, 236, 255, 235), width=10)
    d.arc([20, 22, 108, 110], start=150, end=320, fill=(255, 244, 200, 255), width=6)
    d.polygon([(20, 106), (92, 20), (112, 16), (104, 36), (34, 112)], fill=(248, 240, 198, 255), outline=(120, 232, 255, 255))
    d.polygon([(38, 86), (52, 100), (24, 112), (16, 104)], fill=(235, 192, 86, 255))
    emit("BTNJinhsiQ.blp", finalize_paint(im), passive=False)

    # W: 岁华凌空（悬空金色月相时序法阵 + 四道浮游剑影）
    im, d = make_jinhsi_canvas()
    d.ellipse([14, 14, 114, 114], outline=(255, 220, 110, 255), width=5)
    d.ellipse([28, 28, 100, 100], outline=(122, 238, 255, 255), width=4)
    d.polygon([(64, 16), (72, 54), (112, 64), (72, 74), (64, 112), (56, 74), (16, 64), (56, 54)], fill=(255, 248, 224, 255))
    for sx, sy in [(28, 28), (100, 28), (28, 100), (100, 100)]:
        d.line([(sx, sy), (64, 64)], fill=(140, 242, 255, 220), width=4)
    emit("BTNJinhsiW.blp", finalize_paint(im), passive=False)

    # E: 惊龙破空（白龙俯冲 + 贯空炽白鎏金光束）
    im, d = make_jinhsi_canvas()
    d.polygon([(12, 108), (44, 72), (120, 14), (116, 36), (48, 108)], fill=(255, 222, 108, 255))
    d.polygon([(18, 104), (48, 74), (118, 18), (110, 32), (42, 102)], fill=(255, 255, 255, 255))
    d.arc([16, 14, 78, 76], start=180, end=20, fill=(136, 240, 255, 255), width=8)
    d.polygon([(26, 38), (48, 18), (56, 40), (38, 52)], fill=(242, 250, 255, 255))
    d.ellipse([86, 10, 122, 46], outline=(136, 242, 255, 255), width=4)
    emit("BTNJinhsiE.blp", finalize_paint(im), passive=False)

    # R: 移岁诛邪·岁主降临（金月日蚀 + 盘旋神龙「角」）
    im, d = make_jinhsi_canvas()
    d.ellipse([16, 16, 112, 112], fill=(24, 28, 44, 255), outline=(255, 220, 102, 255), width=6)
    d.arc([24, 24, 104, 104], start=210, end=70, fill=(142, 242, 255, 255), width=7)
    d.arc([34, 34, 94, 94], start=30, end=240, fill=(255, 246, 214, 255), width=6)
    d.polygon([(46, 44), (64, 22), (76, 44), (62, 56)], fill=(255, 255, 255, 255))
    d.ellipse([54, 54, 74, 74], fill=(255, 232, 148, 255))
    emit("BTNJinhsiR.blp", finalize_paint(im), passive=False)

    # Passive: 韶光积蕴（鎏金龙辉星印 + 冰青环纹）
    im, d = make_jinhsi_canvas()
    d.ellipse([20, 20, 108, 108], outline=(126, 232, 255, 220), width=4)
    for cx, cy, col in [(64, 28, (255, 224, 112, 255)), (34, 68, (132, 240, 255, 255)), (94, 68, (132, 240, 255, 255)), (64, 98, (255, 240, 192, 255))]:
        d.polygon([(cx, cy - 14), (cx + 5, cy - 5), (cx + 14, cy), (cx + 5, cy + 5), (cx, cy + 14), (cx - 5, cy + 5), (cx - 14, cy), (cx - 5, cy - 5)], fill=col)
    d.ellipse([52, 52, 76, 76], fill=(255, 246, 208, 255))
    emit("PASBTNJinhsiPassive.blp", finalize_paint(im), passive=True)

    return written


# ---------------------------------------------------------------------------
# 6. 主模型编译、双引擎校验与预览拼图
# ---------------------------------------------------------------------------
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
            "  const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);"
            "  console.log('[OK] war3-model:', p.split(/[\\\\/]/).pop(), 'tris='+tris, 'geos='+m.Geosets.length, 'bones='+m.Bones.length);"
            "}"
        )
        subprocess.run(["node", "-e", node_check, *[str(p) for p in mdx_paths]], cwd=ROOT, check=True)


def pack_dynamic_atlas(
    parts: List[dict],
    raw_tex_dir: Path,
    transform_fn,
    *,
    size: int = 512,
    fallback_rgb: Tuple[int, int, int] = (230, 234, 242),
) -> Tuple[Image.Image, Dict[str, Tuple[float, float, float, float]]]:
    """按实际出现的 (material, texture) 动态布局图集象限并重映射 UV，彻底兼容任意 VRM/GLB 源模型。"""
    unique_keys: List[Tuple[str, Optional[str]]] = []
    seen = set()
    for p in parts:
        key = (p["material"], p.get("texture"))
        if key not in seen:
            seen.add(key)
            unique_keys.append(key)

    n = max(1, len(unique_keys))
    cols = math.ceil(math.sqrt(n))
    rows = math.ceil(n / cols)
    boxes: Dict[str, Tuple[float, float, float, float]] = {}
    atlas = Image.new("RGBA", (size, size), (*fallback_rgb, 0))

    for idx, (mat_name, tex_name) in enumerate(unique_keys):
        r, c = divmod(idx, cols)
        u0, v0 = c / cols, r / rows
        u1, v1 = (c + 1) / cols, (r + 1) / rows
        boxes[mat_name] = (u0, v0, u1, v1)
        if tex_name and (raw_tex_dir / tex_name).is_file():
            im = Image.open(raw_tex_dir / tex_name).convert("RGBA")
        else:
            im = Image.new("RGBA", (128, 128), (*fallback_rgb, 255))
        styled = transform_fn(im, mat_name)
        x0, y0 = int(round(u0 * size)), int(round(v0 * size))
        x1, y1 = int(round(u1 * size)), int(round(v1 * size))
        atlas.paste(styled.resize((max(1, x1 - x0), max(1, y1 - y0)), Image.Resampling.LANCZOS), (x0, y0))

    return atlas, boxes


def remap_fuvs(fuvs: List[List[List[float]]], box: Tuple[float, float, float, float]) -> List[List[Tuple[float, float]]]:
    u0, v0, u1, v1 = box
    du, dv = u1 - u0, v1 - v0
    pad_u, pad_v = du * 0.005, dv * 0.005
    return [
        [
            (
                u0 + pad_u + (du - 2 * pad_u) * max(0.0, min(1.0, uv[0] % 1.0)),
                v0 + pad_v + (dv - 2 * pad_v) * max(0.0, min(1.0, uv[1] % 1.0)),
            )
            for uv in tri_uv
        ]
        for tri_uv in fuvs
    ]


def merge_part_group(
    parts: List[dict],
    boxes: Dict[str, Tuple[float, float, float, float]],
    *,
    z_min_filter: Optional[float] = None,
) -> Tuple[Mesh, List[int]]:
    verts: List[Vec3] = []
    vgroups: List[int] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []

    for part in parts:
        box = boxes[part["material"]]
        p_verts = part["verts"]
        p_vg = part["vgroups"]
        p_faces = part["faces"]
        p_uvs = remap_fuvs(part["fuvs"], box)

        if z_min_filter is not None:
            local_map: Dict[int, int] = {}
            for f, fu in zip(p_faces, p_uvs):
                if max(p_verts[vi][2] for vi in f) < z_min_filter:
                    continue
                nf = []
                for vi in f:
                    ni = local_map.get(vi)
                    if ni is None:
                        ni = len(verts)
                        local_map[vi] = ni
                        verts.append(tuple(p_verts[vi]))
                        vgroups.append(int(p_vg[vi]))
                    nf.append(ni)
                faces.append(tuple(nf))
                fuvs.append(fu)
        else:
            base = len(verts)
            verts.extend(tuple(v) for v in p_verts)
            vgroups.extend(int(g) for g in p_vg)
            for f, fu in zip(p_faces, p_uvs):
                faces.append(tuple(vi + base for vi in f))
                fuvs.append(fu)

    return (verts, faces, fuvs), vgroups


def emit_vfx_textures() -> None:
    save_blp(build_jinhsi_crater_tex(512), "jinhsi/textures/JinhsiCrater.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_beam_tex(512), "jinhsi/textures/JinhsiBeamTex.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_halo_tex(512), "jinhsi/textures/JinhsiTemporalHalo.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_spark_tex(256), "jinhsi/textures/JinhsiSpark.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_dragon_tex(512), "jinhsi/textures/JinhsiDragonScale.blp", opaque=True, quality=92)
    save_blp(build_jinhsi_plume_tex(512), "jinhsi/textures/JinhsiDragonPlume.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_ripple_tex(512), "jinhsi/textures/JinhsiShockRipple.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_shard_tex(256), "jinhsi/textures/JinhsiStarShard.blp", opaque=False, quality=94)
    save_blp(build_jinhsi_portrait_bg(256), "jinhsi/textures/JinhsiPortraitBg.blp", opaque=True, quality=90)


def main() -> int:
    cli_args = sys.argv[1:]
    vfx_only = "--vfx-only" in cli_args
    vfx_specs = build_jinhsi_vfx_specs()

    if "--sword-field-only" in cli_args:
        vfx_only = True
        vfx_specs = [v for v in vfx_specs if v[1]["name"] in ("JinhsiJuSpiritUlt", "JinhsiSwordRain")]
    else:
        emit_vfx_textures()

    if vfx_only:
        written: List[Path] = []
        for rel, spec, _ in vfx_specs:
            _mdl, mdx_bytes = codec.compile_model(spec)
            info = codec.parse_mdx_binary(mdx_bytes)
            assert info["format_version"] == 800
            out_p = RES_DIR / rel
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(mdx_bytes)
            written.append(out_p)
        print(f"[OK] Compiled {len(written)} Jinhsi AddAlpha VFX MDX800 models.")
        validate_with_war3_model(written)
        build_map.sync_imp_ini()
        return check_resource_imports.main()

    blender = resolve_blender_bin()
    src_model = resolve_source_model(cli_args)
    print(f"[1/4] Running Blender 3.4.1 extractor on {src_model.name}...")
    subprocess.run(
        [str(blender), "--background", "--python", str(ROOT / "docs" / "py" / "jinhsi_vrm_extract_blender.py"),
         "--", str(src_model), str(EXTRACT_DIR)],
        cwd=ROOT, check=True,
    )
    data = json.loads((EXTRACT_DIR / "jinhsi_extracted.json").read_text(encoding="utf-8"))
    raw_tex_dir = EXTRACT_DIR / "raw_tex"
    pivots = data["pivots"]

    print("[2/4] Building Jinhsi UV-isolated cel-shaded BLP1 atlases...")
    hero_parts = data["hero_parts"]
    port_parts = data["portrait_parts"]

    def tf_face_opaque(im: Image.Image, mat_name: str) -> Image.Image:
        m = mat_name.lower()
        if "face" in m and "mouth" not in m:
            return restyle_face_skin_jinhsi(im)
        return im

    def tf_face_alpha(im: Image.Image, mat_name: str) -> Image.Image:
        m = mat_name.lower()
        if "iris" in m:
            return restyle_iris_jinhsi(im)
        if any(k in m for k in ("lash", "line", "brow")):
            return restyle_face_lines_jinhsi(im)
        return im

    def tf_outfit_and_skin(im: Image.Image, mat_name: str) -> Image.Image:
        m = mat_name.lower()
        if "skin" in m and "body" in m:
            return restyle_face_skin_jinhsi(im)
        return restyle_outfit_jinhsi(im, mat_name)

    def tf_hair(im: Image.Image, _mat_name: str) -> Image.Image:
        return restyle_hair_jinhsi(im)

    face_op_parts = [p for p in hero_parts if p["group"] == "face_opaque"]
    face_al_parts = [p for p in hero_parts if p["group"] == "face_alpha"]
    outfit_parts = [p for p in hero_parts if p["group"] in ("body_skin", "outfit")]
    hair_parts = [p for p in hero_parts if p["group"] == "hair"]

    atlas_face_op, face_op_boxes = pack_dynamic_atlas(face_op_parts, raw_tex_dir, tf_face_opaque, size=512, fallback_rgb=(250, 232, 224))
    atlas_face_al, face_al_boxes = pack_dynamic_atlas(face_al_parts, raw_tex_dir, tf_face_alpha, size=512, fallback_rgb=(0, 0, 0))
    atlas_outfit, outfit_boxes = pack_dynamic_atlas(outfit_parts, raw_tex_dir, tf_outfit_and_skin, size=512, fallback_rgb=(240, 244, 248))
    atlas_hair, hair_boxes = pack_dynamic_atlas(hair_parts, raw_tex_dir, tf_hair, size=512, fallback_rgb=(235, 244, 250))

    save_blp(atlas_face_op, "jinhsi/textures/JinhsiFace.blp", opaque=True, quality=94)
    save_blp(atlas_face_al, "jinhsi/textures/JinhsiFaceDetail.blp", opaque=False, quality=94)
    save_blp(atlas_outfit, "jinhsi/textures/JinhsiOutfit.blp", opaque=False, quality=94)
    save_blp(atlas_hair, "jinhsi/textures/JinhsiHair.blp", opaque=False, quality=94)

    print("[3/4] Compiling rigged MDX800 Jinhsi.mdx, Jinhsi_Portrait.mdx, and 6 VFX...")
    acc = build_jinhsi_accessories(pivots)
    bones = build_jinhsi_bones(pivots, acc["blade_pivot"])
    matrix_groups_all = [[i] for i in range(14)]

    def build_geosets(parts_list: List[dict], *, z_min_filter: Optional[float] = None, include_weapon: bool = True) -> List[dict]:
        by_op = [p for p in parts_list if p["group"] == "face_opaque"]
        by_al = [p for p in parts_list if p["group"] == "face_alpha"]
        by_out = [p for p in parts_list if p["group"] in ("body_skin", "outfit")]
        by_hair = [p for p in parts_list if p["group"] == "hair"]

        gs: List[dict] = []
        g_out, vg_out = merge_part_group(by_out, outfit_boxes, z_min_filter=z_min_filter)
        g_op, vg_op = merge_part_group(by_op, face_op_boxes, z_min_filter=z_min_filter)
        g_al, vg_al = merge_part_group(by_al, face_al_boxes, z_min_filter=z_min_filter)
        g_hr, vg_hr = merge_part_group(by_hair, hair_boxes, z_min_filter=z_min_filter)

        if g_out[1]:
            gs.append({"geo": g_out, "material_id": 2, "vert_groups": vg_out, "matrix_groups": matrix_groups_all})
        if g_op[1]:
            gs.append({"geo": g_op, "material_id": 0, "vert_groups": vg_op, "matrix_groups": matrix_groups_all})
        if g_al[1]:
            gs.append({"geo": g_al, "material_id": 1, "vert_groups": vg_al, "matrix_groups": matrix_groups_all})
        if g_hr[1]:
            gs.append({"geo": g_hr, "material_id": 3, "vert_groups": vg_hr, "matrix_groups": matrix_groups_all})

        # 添补长发鬓角 + 背后长发与燕尾礼衣摆
        if z_min_filter is None:
            gs.append({"geo": acc["side_locks"], "material_id": 3, "bone_id": 4})
            gs.append({"geo": acc["long_hair_back"], "material_id": 3, "bone_id": 5})
            gs.append({"geo": acc["rear_coat"], "material_id": 2, "bone_id": 1})

        # 专属配饰：冰晶龙角(使用平滑冰青流光贴图 mat=6)、浮游宽刃(mat=5/6)、岁华光环(mat=4)、流光绸带(mat=6)
        gs.append({"geo": acc["horns"], "material_id": 6, "bone_id": 4})
        if include_weapon:
            gs.append({"geo": acc["blade_core"], "material_id": 5, "bone_id": 14})
            gs.append({"geo": acc["blade_aura"], "material_id": 6, "bone_id": 14})
        gs.append({"geo": acc["back_halo"], "material_id": 4, "bone_id": 15})
        gs.append({"geo": acc["ribbon_l"], "material_id": 6, "bone_id": 16})
        gs.append({"geo": acc["ribbon_r"], "material_id": 6, "bone_id": 17})
        return gs

    hero_textures = [
        r"jinhsi\textures\JinhsiFace.blp",          # 0 Opaque face skin/sclera/mouth
        r"jinhsi\textures\JinhsiFaceDetail.blp",    # 1 Blend amber-gold iris/lashes/brows
        r"jinhsi\textures\JinhsiOutfit.blp",        # 2 Transparent moon-white/obsidian-gold dress & isolated skin
        r"jinhsi\textures\JinhsiHair.blp",          # 3 Transparent silver-cyan hair
        r"jinhsi\textures\JinhsiTemporalHalo.blp",  # 4 AddAlpha temporal halo
        r"jinhsi\textures\JinhsiDragonScale.blp",   # 5 Opaque broadblade core
        r"jinhsi\textures\JinhsiBeamTex.blp",       # 6 AddAlpha smooth luminous crystal/silk (horns, ribbons, sword aura)
        r"jinhsi\textures\JinhsiSpark.blp",         # 7 Emitter starlight motes
    ]
    hero_materials = [
        {"tex_id": 0, "filter_mode": "None",        "unshaded": True,  "two_sided": True, "no_depth_set": False},
        {"tex_id": 1, "filter_mode": "Blend",       "unshaded": True,  "two_sided": True, "no_depth_set": True, "priority_plane": 2},
        {"tex_id": 2, "filter_mode": "Transparent", "unshaded": False, "two_sided": True, "no_depth_set": False},
        {"tex_id": 3, "filter_mode": "Transparent", "unshaded": False, "two_sided": True, "no_depth_set": False},
        {"tex_id": 4, "filter_mode": "AddAlpha",    "unshaded": True,  "two_sided": True, "no_depth_set": True, "alpha": 0.92},
        {"tex_id": 5, "filter_mode": "None",        "unshaded": True,  "two_sided": True, "no_depth_set": False},
        {"tex_id": 6, "filter_mode": "AddAlpha",    "unshaded": True,  "two_sided": True, "no_depth_set": True, "alpha": 0.88},
    ]

    hero_geosets = build_geosets(hero_parts, include_weapon=True)
    fade_alpha = [(0, 1.0), (13200, 1.0), (15600, 0.0)]
    hx, hy, hz = pivots["Head"]
    cx, cy, cz = pivots["Chest"]

    hero_spec = {
        "name": "Jinhsi",
        "bounds_radius": 195.0,
        "preview_ortho": 86.0,
        "sequences": [
            ("Stand",         0,     2000, False),
            ("Stand Ready",   2333,  4000, False),
            ("Walk",          4333,  5333, False, 320.0),
            ("Attack - 1",    5666,  6666, True),
            ("Attack - 2",    7000,  8000, True),
            ("Spell",         8333,  9500, True),
            ("Spell Channel", 9833,  11833, False),
            ("Death",         12166, 13666, True),
            ("Dissipate",     14000, 15800, True),
        ],
        "textures": hero_textures,
        "materials": hero_materials,
        "bones": bones,
        "geosets": hero_geosets,
        "geoset_anims": [{"geoset_id": i, "alpha": fade_alpha} for i in range(len(hero_geosets))],
        "attachments": [
            {"name": "Origin Ref",     "parent": 0, "pivot": (0, 0, 0)},
            {"name": "Chest Ref",      "parent": 3, "pivot": (cx, cy, cz)},
            {"name": "Head Ref",       "parent": 4, "pivot": (hx + 8.0, hy, hz + 12.0)},
            {"name": "Overhead Ref",   "parent": 4, "pivot": (hx, hy, hz + 28.0)},
            {"name": "Weapon Ref",     "parent": 14, "pivot": acc["blade_pivot"]},
            {"name": "Hand Left Ref",  "parent": 7, "pivot": tuple(pivots["LowerArmL"])},
            {"name": "Hand Right Ref", "parent": 9, "pivot": tuple(pivots["LowerArmR"])},
        ],
        "collisions": [
            {"name": "CollisionSphere", "parent": 0, "pivot": (0.0, 0.0, 58.0), "shape_type": 2, "verts": ((0.0, 0.0, 58.0),), "radius": 44.0},
        ],
        "emitters": [
            {"name": "JinhsiMotes", "parent": 3, "pivot": (cx, cy, cz + 8.0), "tex_id": 7, "speed": 24, "lat": 120, "grav": -16, "life": 0.85,
             "rate": [(0, 6), (9833, 18), (12166, 0)], "l": 44, "w": 44,
             "c1": (1.0, 1.0, 1.0), "c2": (1.0, 0.90, 0.50), "c3": (0.58, 0.95, 1.0), "alpha": (210, 150, 0), "scale": (7, 5, 2)},
        ],
    }

    # 3D 特写头像（胸口以上高面数 + 冰晶龙角 + 脑后时序光轮 + 月华星云背景，隐藏左侧宽刃防遮挡面部）
    port_geosets = build_geosets(port_parts, z_min_filter=cz - 10.0, include_weapon=False)
    bg_quad = bam.make_quad_panel(
        (hx - 46.0, -115.0, hz - 95.0), (hx - 46.0, 115.0, hz - 95.0),
        (hx - 46.0, 115.0, hz + 115.0), (hx - 46.0, -115.0, hz + 115.0),
    )
    port_geosets.append({"geo": bg_quad, "material_id": 7, "bone_id": 0})
    port_textures = hero_textures[:7] + [r"jinhsi\textures\JinhsiPortraitBg.blp"]
    port_materials = hero_materials + [
        {"tex_id": 7, "filter_mode": "None", "unshaded": True, "two_sided": True, "no_depth_set": False},
    ]
    port_bones = [dict(b) for b in bones]
    for b in port_bones:
        b.pop("trn", None)
        b.pop("rot", None)
        b.pop("scl", None)
    port_bones[4]["rot"] = [(0, 0, 0, 0), (1100, 2, -2, 4), (2200, 0, 0, 0), (2500, -2, -3, -3), (3450, 2, 2, 4), (4400, -2, -3, -3)]
    port_bones[5]["rot"] = [(0, 0, -3, 0), (1100, 4, -7, 4), (2200, 0, -3, 0)]
    port_bones[15]["rot"] = [(0, 0, 0, 0), (2200, 180, 0, 0), (4400, 360, 0, 0)]
    port_bones[15]["scl"] = [(0, 0.92)]

    port_cam_pos = (hx + 58.0, hy - 6.0, hz + 8.5)
    port_cam_tgt = (hx + 2.0, hy, hz + 7.2)
    port_cam_fov = 0.52

    portrait_spec = {
        "name": "Jinhsi_Portrait",
        "bounds_radius": 140.0,
        "preview_ortho": 18.0,
        "sequences": [("Portrait", 0, 2200, False), ("Portrait Talk", 2500, 4400, False)],
        "textures": port_textures,
        "materials": port_materials,
        "bones": port_bones,
        "geosets": port_geosets,
        "cameras": [
            {"name": "PortraitCam", "position": port_cam_pos, "target": port_cam_tgt,
             "fov": port_cam_fov, "near_clip": 4.0, "far_clip": 500.0},
        ],
    }

    written: List[Path] = []
    all_specs = [
        ("jinhsi/models/Jinhsi.mdx", hero_spec),
        ("jinhsi/models/Jinhsi_Portrait.mdx", portrait_spec),
        *[(r, s) for r, s, _ in vfx_specs],
    ]
    for rel, spec in all_specs:
        _mdl, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        out_p = RES_DIR / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(mdx_bytes)
        written.append(out_p)
        print(f"  -> {rel}: {len(mdx_bytes)/1024:.1f} KB, geosets={info['geosets']}, bones={info['bones']}")

    validate_with_war3_model(written)

    print("[4/4] Rendering multi-angle Jinhsi preview & portrait-derived icons...")
    hero_tex = load_tex_map(hero_spec["textures"])
    port_tex = load_tex_map(portrait_spec["textures"])

    tile = 280
    f_front = codec.render_character_frame(hero_spec, hero_tex, 600.0, (185.0, -72.0, 82.0, 0.0, 0.0, 58.0), size=tile, ortho_half=78.0)
    f_iso   = codec.render_character_frame(hero_spec, hero_tex, 600.0, (125.0, -145.0, 155.0, 0.0, 0.0, 54.0), size=tile, ortho_half=80.0)
    f_ult   = codec.render_character_frame(hero_spec, hero_tex, 10800.0, (175.0, -165.0, 145.0, 0.0, 0.0, 68.0), size=tile, ortho_half=96.0)
    f_port  = codec.render_character_frame(portrait_spec, port_tex, 400.0, (*port_cam_pos, *port_cam_tgt), size=tile, perspective_fov=port_cam_fov)

    icons = build_jinhsi_icons(f_port)
    print(f"[OK] Generated {len(icons)} Jinhsi icons + matching DISBTN.")

    pad, lh = 12, 26
    sheet = Image.new("RGB", (tile * 2 + pad * 3, (tile + lh) * 2 + pad * 3), (16, 20, 30))
    draw = ImageDraw.Draw(sheet)
    panels = [
        ("Jinhsi (Front 3/4 Stand + Broadblade)", f_front),
        ("Jinhsi (WC3 Isometric View)", f_iso),
        ("Jinhsi (Incarnation / Ult Channel)", f_ult),
        ("Jinhsi (3D Portrait Close-up)", f_port),
    ]
    for idx, (lbl, im) in enumerate(panels):
        r, c = divmod(idx, 2)
        x0 = pad + c * (tile + pad)
        y0 = pad + r * (tile + lh + pad)
        sheet.paste(im, (x0, y0))
        draw.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(82, 102, 138), width=1)
        draw.text((x0 + 6, y0 + tile + 5), lbl, fill=(242, 226, 174))
    out_png = ART_DIR / "jinhsi_preview.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)
    print(f"[OK] Saved preview sheet: {out_png}")

    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    return check_resource_imports.main()


if __name__ == "__main__":
    raise SystemExit(main())
