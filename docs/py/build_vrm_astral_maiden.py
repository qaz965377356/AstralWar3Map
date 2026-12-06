#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》H009《星穹圣女 · 露米娜》高精度二次元角色重建工坊（基于 CC0 Victoria_Rubin.vrm + Blender 3.4.1）。

流程：
  1. 调用 Blender 3.4.1 运行 vrm_extract_blender.py，将 CC0 Victoria_Rubin.vrm 烘焙为自然 A-Pose 并分部位减面提取骨骼权重与手绘贴图。
  2. 将原始手绘贴图精炼合图并调色为露米娜专属「星穹银青 + 圣洁白金 + 星夜蓝」二次元配色（仅 4 张精炼 BLP1，高画质且轻量）。
  3. 挂接额心鎏金星冠、星光天使双翼与脑后八芒星环，编写自然流畅的 9 段 War3 1.27a 骨骼动画（含大招展翼升空姿态）。
  4. 编译并双引擎校验（mdx800_codec + war3-model）AstralMaiden.mdx 与 AstralMaiden_Portrait.mdx，并同步生成高精实机头像图标 BTNAstralMaidenHero.blp。
  5. 输出多角度高清验收图 docs/art/astral_maiden_v2_preview.png。
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import build_astral_maiden as bam
import build_map
import check_resource_imports
import mdx800_codec as codec
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"
ART_DIR = ROOT / "docs" / "art"
CACHE_DIR = ROOT / "tools" / "vfx_toolkit" / "cache"
VRM_FILE = CACHE_DIR / "Victoria_Rubin.vrm"
EXTRACT_DIR = CACHE_DIR / "victoria_extract"

Vec3 = Tuple[float, float, float]
Mesh = Tuple[List[Vec3], List[Tuple[int, ...]], List[List[Tuple[float, float]]]]


# ---------------------------------------------------------------------------
# 1. 手绘二次元贴图调色与 2x2 图集合并（保留 VRoid 全部手绘阴影、衣褶与发丝！）
# ---------------------------------------------------------------------------
def shift_hair_to_astral_silver_blue(img: Image.Image) -> Image.Image:
    """将淡金粉发丝调色为层次分明的星穹银白 + 冰蓝赛璐璐阴影（完美保留 VRoid 手绘发丝纹理）。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    lum = np.clip(0.30 * r + 0.58 * g + 0.12 * b, 0.0, 1.0)
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    # 识别原发带/发饰（蓝绿高饱和区），保留高饱和星穹蓝金
    is_ribbon = (b > r * 1.08) & (sat > 0.14)
    # 拉伸亮度层次：暗部呈清透冰蓝/淡矢车菊紫阴影，亮部呈纯净银白高光
    t = np.clip((lum - 0.38) / 0.60, 0.0, 1.0)
    h_r = np.clip(0.36 + 0.60 * (t ** 1.35), 0.0, 1.0)
    h_g = np.clip(0.56 + 0.42 * (t ** 1.05), 0.0, 1.0)
    h_b = np.clip(0.84 + 0.16 * (t ** 0.72), 0.0, 1.0)
    out_r = np.where(is_ribbon, np.clip(r * 0.42 + 0.06, 0, 1), h_r)
    out_g = np.where(is_ribbon, np.clip(g * 0.92 + 0.14, 0, 1), h_g)
    out_b = np.where(is_ribbon, np.clip(b * 1.20 + 0.18, 0, 1), h_b)
    out = np.stack([out_r, out_g, out_b, a], axis=-1)
    return Image.fromarray(np.clip(out * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def enhance_outfit_astral(img: Image.Image) -> Image.Image:
    """将粉红/玫红/米白连衣礼裙与短靴彻底重染为「星穹皇家蓝 + 圣洁珍珠白 + 鎏金点缀」，保留全部手绘褶皱与蕾丝细节。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]

    cmax = np.maximum(np.maximum(r, g), b)
    cmin = np.minimum(np.minimum(r, g), b)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-5, delta / np.maximum(cmax, 1e-5), 0.0)

    # 计算 Hue in [0, 1)
    hue = np.zeros_like(cmax)
    m_r = (delta > 1e-5) & (cmax == r)
    m_g = (delta > 1e-5) & (cmax == g) & (~m_r)
    m_b = (delta > 1e-5) & (~m_r) & (~m_g)
    hue = np.where(m_r, ((g - b) / np.maximum(delta, 1e-5)) % 6.0 / 6.0, hue)
    hue = np.where(m_g, ((b - r) / np.maximum(delta, 1e-5) + 2.0) / 6.0, hue)
    hue = np.where(m_b, ((r - g) / np.maximum(delta, 1e-5) + 4.0) / 6.0, hue)

    # 识别粉红/玫红/珊瑚红/暖红衣料（蝴蝶结、裙摆、袖口、鞋面）-> 重染为星穹宝蓝/天青蓝
    is_pink = (hue < 0.11) | (hue > 0.74)
    # 强粉/玫红区域（蝴蝶结、下摆、短靴、深粉褶皱）：高饱和皇家星蓝
    pink_w = np.where(is_pink, np.clip((sat - 0.10) / 0.16, 0.0, 1.0), 0.0)
    # 深玫红更偏深海皇家蓝，浅粉偏清澈星辉天蓝
    v = cmax
    blue_r = np.clip(v * (0.14 + 0.18 * (1.0 - sat)), 0.0, 1.0)
    blue_g = np.clip(v * (0.44 + 0.24 * (1.0 - sat * 0.6)) + 0.03, 0.0, 1.0)
    blue_b = np.clip(v * 0.96 + 0.08, 0.0, 1.0)

    # 暖米白/奶油浅布料 -> 提纯为清冷圣洁珍珠白（带极淡冰蓝暗影）
    lum = 0.30 * r + 0.58 * g + 0.12 * b
    pearl_r = np.clip(lum * 0.95 + 0.02, 0.0, 1.0)
    pearl_g = np.clip(lum * 0.98 + 0.02, 0.0, 1.0)
    pearl_b = np.clip(lum * 1.04 + 0.04, 0.0, 1.0)

    # 保留少量金黄/暖金饰边并提升光泽
    is_gold = (hue >= 0.11) & (hue <= 0.19) & (sat > 0.22)
    gold_r = np.clip(r * 1.06 + 0.04, 0.0, 1.0)
    gold_g = np.clip(g * 1.02 + 0.02, 0.0, 1.0)
    gold_b = np.clip(b * 0.78, 0.0, 1.0)

    nr = pearl_r * (1.0 - pink_w) + blue_r * pink_w
    ng = pearl_g * (1.0 - pink_w) + blue_g * pink_w
    nb = pearl_b * (1.0 - pink_w) + blue_b * pink_w

    nr = np.where(is_gold, gold_r, nr)
    ng = np.where(is_gold, gold_g, ng)
    nb = np.where(is_gold, gold_b, nb)

    out = Image.fromarray(np.clip(np.stack([nr, ng, nb, a], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")
    out = ImageEnhance.Contrast(out).enhance(1.12)
    return out


def enhance_iris_astral(img: Image.Image) -> Image.Image:
    """强化二次元星青宝石瞳孔的深蓝上影与青白高光，让缩远视角与 64x64 头像图标双眼璀璨传神。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    lum = 0.30 * r + 0.58 * g + 0.12 * b
    # 上暗深蓝宝石影 + 下亮星青璀璨高光
    nr = np.clip((r ** 1.25) * 0.52 + np.maximum(0.0, lum - 0.75) * 1.4, 0.0, 1.0)
    ng = np.clip((g ** 1.05) * 1.04 + 0.03, 0.0, 1.0)
    nb = np.clip((b ** 0.85) * 1.22 + 0.08, 0.0, 1.0)
    na = np.clip(a * 1.12, 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([nr, ng, nb, na], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def enhance_face_detail_lines(img: Image.Image, darken: float = 0.78, alpha_boost: float = 1.28) -> Image.Image:
    """增强睫毛、眼线与眉毛的轮廓清晰度与清冷靛蓝调，避免在明亮银发与白皙肤色下过淡。"""
    rgba = img.convert("RGBA")
    arr = np.asarray(rgba, dtype=np.float32) / 255.0
    r = np.clip(arr[..., 0] * darken * 0.90, 0.0, 1.0)
    g = np.clip(arr[..., 1] * darken * 0.96, 0.0, 1.0)
    b = np.clip(arr[..., 2] * darken * 1.12 + 0.04 * arr[..., 3], 0.0, 1.0)
    a = np.clip(arr[..., 3] * alpha_boost, 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([r, g, b, a], axis=-1) * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def enhance_face_skin(img: Image.Image) -> Image.Image:
    """轻度提升脸部肤色立体感、双颊红晕与唇线对比度。"""
    rgba = img.convert("RGBA")
    out = ImageEnhance.Contrast(rgba).enhance(1.08)
    out = ImageEnhance.Color(out).enhance(1.16)
    return out


def build_silky_starlight_wings_tex(size: int = 256) -> Image.Image:
    """生成丝滑柔光星穹光翼贴图（天青 -> 淡星紫 -> 珍珠白羽翎柔化渐变，无生硬黑白条纹）。"""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / max(1, size - 1)  # 0=翼根 -> 1=翼尖
    v = yy / max(1, size - 1)  # 0=上缘 -> 1=下缘
    # 柔美天使羽翼轮廓弧线
    upper_edge = 0.08 + 0.14 * (u ** 1.4)
    lower_edge = 0.92 - 0.36 * (u ** 1.15) - 0.06 * np.sin(u * math.pi * 5.0) * (u ** 0.7)
    in_h = np.clip((v - upper_edge) / 0.10, 0.0, 1.0) * np.clip((lower_edge - v) / 0.16, 0.0, 1.0)
    root_fade = np.clip(u / 0.12, 0.0, 1.0) * np.clip((1.0 - u) / 0.14, 0.0, 1.0)
    # 细腻丝绸羽脉（柔和低对比，不产生硬条纹）
    feather_wave = 0.80 + 0.20 * np.sin((v * 11.0 - u * 4.5) * math.pi)
    core_spine = np.exp(-((v - (upper_edge + 0.12)) ** 2) / 0.018) * (1.0 - 0.35 * u)
    alpha = np.clip(in_h * root_fade * (0.72 * feather_wave + 0.45 * core_spine), 0.0, 1.0)
    # 柔光星辉配色：翼根珍珠白 -> 中段星穹天青 -> 翼尖淡星紫
    r = np.clip(0.55 * (1.0 - u) + 0.42 * (u ** 1.2) + 0.45 * core_spine, 0.0, 1.0)
    g = np.clip(0.86 * (1.0 - 0.25 * u) + 0.25 * core_spine, 0.0, 1.0)
    b = np.clip(0.98 + 0.02 * core_spine, 0.0, 1.0)
    arr = np.stack([r * alpha, g * alpha, b * alpha, alpha], axis=-1)
    img = Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")
    return img.filter(ImageFilter.GaussianBlur(radius=1.2))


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


def pack_quad_atlas(quads: Dict[str, Tuple[Image.Image, Tuple[float, float, float, float]]], size: int = 512) -> Image.Image:
    """把 4 张子贴图合成一张 512x512 透明/不透明图集，减少 War3 材质与贴图数。"""
    atlas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    for _k, (im, (u0, v0, u1, v1)) in quads.items():
        x0, y0 = int(round(u0 * size)), int(round(v0 * size))
        x1, y1 = int(round(u1 * size)), int(round(v1 * size))
        w, h = max(1, x1 - x0), max(1, y1 - y0)
        atlas.paste(im.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS), (x0, y0))
    return atlas


def remap_fuvs(fuvs: List[List[List[float]]], box: Tuple[float, float, float, float]) -> List[List[Tuple[float, float]]]:
    u0, v0, u1, v1 = box
    du, dv = u1 - u0, v1 - v0
    # 留 1px 安全内缩避免双线性采样跨象限渗色
    pad_u, pad_v = du * 0.004, dv * 0.004
    out = []
    for tri_uv in fuvs:
        out.append([
            (u0 + pad_u + (du - 2 * pad_u) * max(0.0, min(1.0, uv[0] % 1.0)),
             v0 + pad_v + (dv - 2 * pad_v) * max(0.0, min(1.0, uv[1] % 1.0)))
            for uv in tri_uv
        ])
    return out


# ---------------------------------------------------------------------------
# 2. 星穹专属饰品（额心星冠、星光天使双翼、脑后八芒星环）——按真实骨骼坐标精准挂接
# ---------------------------------------------------------------------------
def build_astral_accessories(pivots: Dict[str, List[float]]) -> Dict[str, Mesh]:
    hx, hy, hz = pivots["Head"]
    cx, cy, cz = pivots["Chest"]

    # 精致鎏金额心星冠（精准外移至刘海前缘 x=8.2 与头顶 z=114.2 之外，清晰璀璨且不遮眼！）
    tiara_band = bam.make_ring_xy(8.2, 9.8, hz + 13.8, hz + 15.6, segs=24)
    tb_v = [(v[0] + hx + 0.6, v[1] + hy, v[2]) for v in tiara_band[0]]
    tiara_band = (tb_v, tiara_band[1], tiara_band[2])
    tiara_star = bam.make_crossed_planes(8.4, 9.6, hz + 16.4, planes=2)
    ts_v = [(v[0] + hx + 9.4, v[1] + hy, v[2]) for v in tiara_star[0]]
    tiara_star = (ts_v, tiara_star[1], tiara_star[2])
    tiara_wing_l = bam.make_quad_panel(
        (hx + 8.6, hy + 2.6, hz + 14.2), (hx + 5.2, hy + 10.8, hz + 18.2),
        (hx + 4.4, hy + 9.8, hz + 16.0), (hx + 8.2, hy + 2.8, hz + 13.4),
    )
    tiara_wing_r = bam.make_quad_panel(
        (hx + 8.6, hy - 2.6, hz + 14.2), (hx + 5.2, hy - 10.8, hz + 18.2),
        (hx + 4.4, hy - 9.8, hz + 16.0), (hx + 8.2, hy - 2.8, hz + 13.4),
    )
    tiara = bam.merge_meshes([tiara_band, tiara_star, tiara_wing_l, tiara_wing_r])

    # 星光双翼（精准挂在背后肩胛骨处，大招时 1.42x 华丽展开！）
    wx = cx - 7.8
    wz = cz + 6.5
    wing_l = bam.merge_meshes([
        bam.make_quad_panel((wx, 5.5, wz + 5.0), (wx - 24.0, 52.0, wz + 36.0), (wx - 18.0, 56.0, wz + 8.0), (wx, 7.0, wz - 8.0)),
        bam.make_quad_panel((wx - 2.0, 6.0, wz - 2.0), (wx - 22.0, 42.0, wz - 14.0), (wx - 16.0, 34.0, wz - 30.0), (wx - 1.0, 5.5, wz - 12.0)),
    ])
    wing_r = bam.merge_meshes([
        bam.make_quad_panel((wx, -5.5, wz + 5.0), (wx - 24.0, -52.0, wz + 36.0), (wx - 18.0, -56.0, wz + 8.0), (wx, -7.0, wz - 8.0)),
        bam.make_quad_panel((wx - 2.0, -6.0, wz - 2.0), (wx - 22.0, -42.0, wz - 14.0), (wx - 16.0, -34.0, wz - 30.0), (wx - 1.0, -5.5, wz - 12.0)),
    ])

    # 脑后悬浮八芒星穹光环（后移至 x=hx-18.5、上抬至 hz+13.5，彻底避开侧马尾发梢！）
    back_halo = bam.make_ring_yz(hx - 18.5, 13.5, 27.0, segs=24)
    bh_v = [(v[0], v[1] + hy, v[2] + hz + 13.5) for v in back_halo[0]]
    back_halo = (bh_v, back_halo[1], back_halo[2])

    return {"tiara": tiara, "wing_l": wing_l, "wing_r": wing_r, "back_halo": back_halo}


# ---------------------------------------------------------------------------
# 3. 构建完整骨骼动画 + 组装 MDX800 主模型与 3D 特写头像
# ---------------------------------------------------------------------------
def build_bones(pivots: Dict[str, List[float]]) -> List[dict]:
    p = lambda k: tuple(pivots[k])
    cx, cy, cz = pivots["Chest"]
    hx, hy, hz = pivots["Head"]

    # 17 根完整英雄骨骼（0..13 对应提取的人形权重，14..16 为星光双翼与星环）
    return [
        # 0 Root (轻盈漂浮呼吸 + 死亡倾倒)
        {"name": "Root", "pivot": p("Root"),
         "trn": [(0, 0, 0, 2), (1000, 0, 0, 6), (2000, 0, 0, 2),
                 (2333, 0, 0, 5), (3166, 0, 0, 10), (4000, 0, 0, 5),
                 (4333, 0, 0, 4), (4833, 0, 0, 8), (5333, 0, 0, 4),
                 (9833, 0, 0, 10), (10833, 0, 0, 18), (11833, 0, 0, 10),
                 (12166, 0, 0, 2), (13666, 0, 0, -10), (15800, 0, 0, -32)],
         "rot": [(0, 0, 0, 0), (12166, 0, 0, 0), (13666, 0, -82, 0), (15800, 0, -86, 0)]},
        # 1 Hips
        {"name": "Hips", "parent": 0, "pivot": p("Hips"),
         "rot": [(0, 0, 0, 0), (4333, 0, 6, 0), (5333, 0, 6, 0), (9833, 0, -6, 0)]},
        # 2 Spine
        {"name": "Spine", "parent": 1, "pivot": p("Spine"),
         "rot": [(0, 0, 0, 0), (1000, 0, -2, 0), (2000, 0, 0, 0),
                 (5666, 0, 0, -10), (6166, 0, 6, 14), (6666, 0, 0, 0),
                 (7000, 0, 0, 10), (7500, 0, 6, -14), (8000, 0, 0, 0),
                 (8333, 0, -6, 0), (8900, 0, -10, 0), (9500, 0, 0, 0),
                 (9833, 0, -8, 0), (10833, 0, -12, 0), (11833, 0, -8, 0)]},
        # 3 Chest
        {"name": "Chest", "parent": 2, "pivot": p("Chest"),
         "rot": [(0, 0, 0, 0), (1000, 0, -2, 0), (2000, 0, 0, 0)]},
        # 4 Head
        {"name": "Head", "parent": 3, "pivot": p("Head"),
         "rot": [(0, 0, 0, 0), (1000, 3, -2, 4), (2000, 0, 0, 0),
                 (9833, 0, 4, 0), (10833, 0, 2, 0), (11833, 0, 4, 0)]},
        # 5 HairFlow (飘逸长发/侧马尾微风摆动)
        {"name": "HairFlow", "parent": 4, "pivot": p("HairFlow"),
         "rot": [(0, 0, -4, 0), (1000, 6, -10, 5), (2000, 0, -4, 0),
                 (4333, 4, -18, 0), (4833, -4, -24, 0), (5333, 4, -18, 0),
                 (9833, 8, -22, 0), (10833, -8, -28, 0), (11833, 8, -22, 0)]},
        # 6 UpperArmL (基于已烘焙的自然 A-Pose 做优雅幅度旋转；大招双臂严格镜像抬升约 +20° 展翼咏唱！)
        {"name": "UpperArmL", "parent": 3, "pivot": p("UpperArmL"),
         "rot": [(0, 0, 0, 0), (1000, 4, -3, 3), (2000, 0, 0, 0),
                 (4333, 0, -18, 0), (4833, 0, 18, 0), (5333, 0, -18, 0),
                 (5666, 12, -28, 22), (6166, 22, -52, 34), (6666, 0, 0, 0),
                 (8333, 28, -36, 18), (8900, 40, -48, 26), (9500, 0, 0, 0),
                 (9833, 66, 0, -14), (10833, 74, 0, -18), (11833, 66, 0, -14)]},
        # 7 LowerArmL
        {"name": "LowerArmL", "parent": 6, "pivot": p("LowerArmL"),
         "rot": [(0, 0, -8, 6), (5666, 0, -24, 18), (6666, 0, -8, 6),
                 (9833, 12, 0, -12), (10833, 16, 0, -14), (11833, 12, 0, -12)]},
        # 8 UpperArmR
        {"name": "UpperArmR", "parent": 3, "pivot": p("UpperArmR"),
         "rot": [(0, 0, 0, 0), (1000, -4, -3, -3), (2000, 0, 0, 0),
                 (4333, 0, 18, 0), (4833, 0, -18, 0), (5333, 0, 18, 0),
                 (7000, -12, -28, -22), (7500, -22, -52, -34), (8000, 0, 0, 0),
                 (8333, -28, -36, -18), (8900, -40, -48, -26), (9500, 0, 0, 0),
                 (9833, -66, 0, 14), (10833, -74, 0, 18), (11833, -66, 0, 14)]},
        # 9 LowerArmR
        {"name": "LowerArmR", "parent": 8, "pivot": p("LowerArmR"),
         "rot": [(0, 0, -8, -6), (7000, 0, -24, -18), (8000, 0, -8, -6),
                 (9833, -12, 0, 12), (10833, -16, 0, 14), (11833, -12, 0, 12)]},
        # 10 UpperLegL
        {"name": "UpperLegL", "parent": 1, "pivot": p("UpperLegL"),
         "rot": [(0, 0, 0, 0), (4333, 0, -22, 0), (4833, 0, 20, 0), (5333, 0, -22, 0), (9833, 0, -12, 0)]},
        # 11 LowerLegL
        {"name": "LowerLegL", "parent": 10, "pivot": p("LowerLegL"),
         "rot": [(0, 0, 0, 0), (4333, 0, 10, 0), (4833, 0, 26, 0), (5333, 0, 10, 0), (9833, 0, 22, 0)]},
        # 12 UpperLegR
        {"name": "UpperLegR", "parent": 1, "pivot": p("UpperLegR"),
         "rot": [(0, 0, 0, 0), (4333, 0, 20, 0), (4833, 0, -22, 0), (5333, 0, 20, 0), (9833, 0, 8, 0)]},
        # 13 LowerLegR
        {"name": "LowerLegR", "parent": 12, "pivot": p("LowerLegR"),
         "rot": [(0, 0, 0, 0), (4333, 0, 26, 0), (4833, 0, 10, 0), (5333, 0, 26, 0), (9833, 0, 14, 0)]},
        # 14 WingL
        {"name": "WingL", "parent": 3, "pivot": (cx - 7.5, 5.5, cz + 4.0),
         "rot": [(0, 0, 0, 8), (1000, 0, 0, 20), (2000, 0, 0, 8),
                 (8333, 0, 0, 28), (9500, 0, 0, 8),
                 (9833, 0, 0, 34), (10833, 0, 0, 44), (11833, 0, 0, 34)],
         "scl": [(0, 0.92), (8333, 1.22), (9500, 0.92), (9833, 1.42), (11833, 1.42), (12166, 0.1)]},
        # 15 WingR
        {"name": "WingR", "parent": 3, "pivot": (cx - 7.5, -5.5, cz + 4.0),
         "rot": [(0, 0, 0, -8), (1000, 0, 0, -20), (2000, 0, 0, -8),
                 (8333, 0, 0, -28), (9500, 0, 0, -8),
                 (9833, 0, 0, -34), (10833, 0, 0, -44), (11833, 0, 0, -34)],
         "scl": [(0, 0.92), (8333, 1.22), (9500, 0.92), (9833, 1.42), (11833, 1.42), (12166, 0.1)]},
        # 16 BackHalo
        {"name": "BackHalo", "parent": 3, "pivot": (hx - 18.5, hy, hz + 13.5),
         "rot": [(0, 0, 0, 0), (2000, 180, 0, 0), (4000, 360, 0, 0), (9833, 0, 0, 0), (11833, 360, 0, 0)],
         "scl": [(0, 0.92), (9833, 1.22), (11833, 1.22), (12166, 0.1)]},
    ]


def merge_part_group(
    parts: List[dict],
    uv_boxes: Dict[str, Tuple[float, float, float, float]],
    *,
    z_min_filter: float | None = None,
) -> Tuple[Mesh, List[int]]:
    """合并同一材质通道的多个子网格，重映射至 2x2 图集象限，并保留每个顶点的真实骨骼 ID。"""
    verts: List[Vec3] = []
    vgroups: List[int] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []

    for part in parts:
        mname = part["material"]
        box = uv_boxes[mname]
        p_verts = part["verts"]
        p_vg = part["vgroups"]
        p_faces = part["faces"]
        p_uvs = remap_fuvs(part["fuvs"], box)

        if z_min_filter is not None:
            # 头像裁剪：仅保留胸口以上三角面，大幅减小头像 MDX 体积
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
            for v in p_verts:
                verts.append(tuple(v))
            for g in p_vg:
                vgroups.append(int(g))
            for f, fu in zip(p_faces, p_uvs):
                faces.append(tuple(vi + base for vi in f))
                fuvs.append(fu)

    return (verts, faces, fuvs), vgroups


def main() -> int:
    blender = art.find_blender()
    assert blender is not None, "Blender 3.4.1 not found!"
    assert VRM_FILE.is_file(), f"Missing CC0 VRM base: {VRM_FILE}"

    # Stage 1: Blender 3.4.1 提取 A-Pose 减面网格、骨骼权重与原始手绘贴图
    print("[1/4] Running Blender 3.4.1 VRM extractor on CC0 Victoria_Rubin.vrm...")
    subprocess.run(
        [str(blender), "--background", "--python", str(ROOT / "docs" / "py" / "vrm_extract_blender.py"),
         "--", str(VRM_FILE), str(EXTRACT_DIR)],
        cwd=ROOT, check=True,
    )
    data = json.loads((EXTRACT_DIR / "victoria_extracted.json").read_text(encoding="utf-8"))
    raw_tex_dir = EXTRACT_DIR / "raw_tex"
    pivots = data["pivots"]

    def load_raw(name: str) -> Image.Image:
        return Image.open(raw_tex_dir / name).convert("RGBA")

    # Stage 2: 精炼合图 + 星穹二次元配色调色（保留 100% 手绘细节）
    print("[2/4] Building Astral Starlight cel-shaded BLP1 atlases from real VRoid textures...")
    # A) 脸部基础皮肤 + 嘴 + 眼白（Opaque 512x512）
    face_skin = enhance_face_skin(load_raw("F00_000_Face_00.png"))
    face_mouth = enhance_face_skin(load_raw("F00_000_FaceMouth_00.png"))
    eye_white = load_raw("F00_000_EyeWhite_00.png")
    # 脸部皮肤占上半宽大图、眼白/嘴占左下/右下，保证面容超高清晰度！
    face_boxes = {
        "F00_000_00_Face_00_SKIN":  (0.00, 0.00, 0.70, 0.70),
        "F00_000_00_EyeWhite_00_EYE": (0.70, 0.00, 1.00, 0.50),
        "F00_000_00_FaceMouth_00_FACE": (0.70, 0.50, 1.00, 1.00),
    }
    atlas_face_opaque = pack_quad_atlas({
        "skin": (face_skin, face_boxes["F00_000_00_Face_00_SKIN"]),
        "eyew": (eye_white, face_boxes["F00_000_00_EyeWhite_00_EYE"]),
        "mouth": (face_mouth, face_boxes["F00_000_00_FaceMouth_00_FACE"]),
    }, size=512)
    save_blp(atlas_face_opaque, "astral/textures/AstralVrmFace.blp", opaque=True, quality=94)

    # B) 五官透明细节（虹膜/睫毛/眼线/眉毛/眼高光，Blend 512x512）
    face_alpha_boxes = {
        "F00_000_00_EyeIris_00_EYE":      (0.00, 0.00, 0.50, 0.50),
        "F00_000_00_EyeHighlight_00_EYE": (0.50, 0.00, 1.00, 0.50),
        "F00_000_00_FaceEyelash_00_FACE": (0.00, 0.50, 0.50, 0.75),
        "F00_000_00_FaceEyeline_00_FACE": (0.50, 0.50, 1.00, 0.75),
        "F00_000_00_FaceBrow_00_FACE":    (0.00, 0.75, 0.50, 1.00),
        "F00_000_00_EyeExtra_01_EYE":     (0.50, 0.75, 1.00, 1.00),
    }
    atlas_face_alpha = pack_quad_atlas({
        "iris":  (enhance_iris_astral(load_raw("F00_000_EyeIris_00.png")), face_alpha_boxes["F00_000_00_EyeIris_00_EYE"]),
        "hi":    (load_raw("F00_000_EyeHighlight_00.png"), face_alpha_boxes["F00_000_00_EyeHighlight_00_EYE"]),
        "lash":  (enhance_face_detail_lines(load_raw("F00_000_FaceEyelash_00.png"), 0.72, 1.32), face_alpha_boxes["F00_000_00_FaceEyelash_00_FACE"]),
        "line":  (enhance_face_detail_lines(load_raw("F00_000_FaceEyeline_00.png"), 0.70, 1.30), face_alpha_boxes["F00_000_00_FaceEyeline_00_FACE"]),
        "brow":  (enhance_face_detail_lines(load_raw("F00_000_FaceBrow_00.png"), 0.76, 1.35), face_alpha_boxes["F00_000_00_FaceBrow_00_FACE"]),
        "extra": (load_raw("F00_000_00_EyeExtra_01.png"), face_alpha_boxes["F00_000_00_EyeExtra_01_EYE"]),
    }, size=512)
    save_blp(atlas_face_alpha, "astral/textures/AstralVrmFaceDetail.blp", opaque=False, quality=94)

    # C) 身体肤色 + 星穹皇家蓝/珍珠白连衣礼裙 + 星蓝短靴（Transparent 512x512）
    outfit_boxes = {
        "F00_002_01_Tops_01_CLOTH":  (0.00, 0.00, 0.65, 0.65),
        "F00_002_02_Body_00_SKIN":   (0.65, 0.00, 1.00, 0.65),
        "F00_002_01_Shoes_01_CLOTH": (0.00, 0.65, 0.50, 1.00),
    }
    atlas_outfit = pack_quad_atlas({
        "dress": (enhance_outfit_astral(load_raw("F00_002_Onepiece_01.png")), outfit_boxes["F00_002_01_Tops_01_CLOTH"]),
        "body":  (load_raw("F00_002_Body_00.png"), outfit_boxes["F00_002_02_Body_00_SKIN"]),
        "shoes": (enhance_outfit_astral(load_raw("F00_002_Shoes_01.png")), outfit_boxes["F00_002_01_Shoes_01_CLOTH"]),
    }, size=512)
    save_blp(atlas_outfit, "astral/textures/AstralVrmOutfit.blp", opaque=False, quality=94)

    # D) 飘逸银蓝二次元长发 + 发带（Transparent 512x512）+ 柔光星穹光翼更新
    hair_boxes = {
        "F00_000_Hair_00_HAIR_01":  (0.00, 0.00, 0.50, 0.50),
        "F00_000_Hair_00_HAIR_02":  (0.50, 0.00, 1.00, 0.50),
        "F00_000_Hair_00_HAIR_03":  (0.00, 0.50, 0.50, 1.00),
        "F00_000_HairBack_00_HAIR": (0.50, 0.50, 1.00, 1.00),
    }
    atlas_hair = pack_quad_atlas({
        "h1": (shift_hair_to_astral_silver_blue(load_raw("F00_000_Hair_00_01.png")), hair_boxes["F00_000_Hair_00_HAIR_01"]),
        "h2": (shift_hair_to_astral_silver_blue(load_raw("F00_000_Hair_00_02.png")), hair_boxes["F00_000_Hair_00_HAIR_02"]),
        "h3": (shift_hair_to_astral_silver_blue(load_raw("F00_000_Hair_00_03.png")), hair_boxes["F00_000_Hair_00_HAIR_03"]),
        "hb": (shift_hair_to_astral_silver_blue(load_raw("F00_000_HairBack_00.png")), hair_boxes["F00_000_HairBack_00_HAIR"]),
    }, size=512)
    save_blp(atlas_hair, "astral/textures/AstralVrmHair.blp", opaque=False, quality=94)
    save_blp(build_silky_starlight_wings_tex(256), "astral/textures/AstralMaidenWings.blp", opaque=False, quality=92)

    # 清理 V1 废弃贴图（避免冗余资源进入 .w3x 与 imp.ini）
    legacy_body = RES_DIR / "astral" / "textures" / "AstralMaidenBody.blp"
    if legacy_body.is_file():
        legacy_body.unlink()
        print("  -> Removed legacy V1 texture: astral/textures/AstralMaidenBody.blp")

    # Stage 3: 组装高精度主模型 AstralMaiden.mdx 与 3D 特写头像 AstralMaiden_Portrait.mdx
    print("[3/4] Compiling rigged MDX800 AstralMaiden.mdx & AstralMaiden_Portrait.mdx...")
    bones = build_bones(pivots)
    acc = build_astral_accessories(pivots)
    matrix_groups_all = [[i] for i in range(14)]

    def build_geosets_from_parts(parts_list: List[dict], *, z_min_filter: float | None = None) -> List[dict]:
        by_group = {"face_op": [], "face_al": [], "outfit": [], "hair": []}
        for pt in parts_list:
            mn = pt["material"]
            if mn in face_boxes:
                by_group["face_op"].append(pt)
            elif mn in face_alpha_boxes:
                by_group["face_al"].append(pt)
            elif mn in outfit_boxes:
                by_group["outfit"].append(pt)
            elif mn in hair_boxes:
                by_group["hair"].append(pt)

        gs_list: List[dict] = []
        g_face_op, vg_face_op = merge_part_group(by_group["face_op"], face_boxes, z_min_filter=z_min_filter)
        g_outfit, vg_outfit = merge_part_group(by_group["outfit"], outfit_boxes, z_min_filter=z_min_filter)
        g_hair, vg_hair = merge_part_group(by_group["hair"], hair_boxes, z_min_filter=z_min_filter)
        g_face_al, vg_face_al = merge_part_group(by_group["face_al"], face_alpha_boxes, z_min_filter=z_min_filter)

        if g_outfit[1]:
            gs_list.append({"geo": g_outfit, "material_id": 2, "vert_groups": vg_outfit, "matrix_groups": matrix_groups_all})
        if g_face_op[1]:
            gs_list.append({"geo": g_face_op, "material_id": 0, "vert_groups": vg_face_op, "matrix_groups": matrix_groups_all})
        if g_face_al[1]:
            gs_list.append({"geo": g_face_al, "material_id": 1, "vert_groups": vg_face_al, "matrix_groups": matrix_groups_all})
        if g_hair[1]:
            gs_list.append({"geo": g_hair, "material_id": 3, "vert_groups": vg_hair, "matrix_groups": matrix_groups_all})
        # 星穹专属饰品：鎏金额心星冠（Head=4）、星光双翼（WingL=14, WingR=15）、脑后八芒星环（BackHalo=16）
        gs_list.append({"geo": acc["tiara"], "material_id": 5, "bone_id": 4})
        gs_list.append({"geo": acc["wing_l"], "material_id": 4, "bone_id": 14})
        gs_list.append({"geo": acc["wing_r"], "material_id": 4, "bone_id": 15})
        gs_list.append({"geo": acc["back_halo"], "material_id": 5, "bone_id": 16})
        return gs_list

    hero_textures = [
        r"astral\textures\AstralVrmFace.blp",        # 0 Opaque face/eyewhite/mouth
        r"astral\textures\AstralVrmFaceDetail.blp",  # 1 Blend iris/lashes/brows/highlights
        r"astral\textures\AstralVrmOutfit.blp",      # 2 Transparent dress/body/shoes
        r"astral\textures\AstralVrmHair.blp",        # 3 Transparent silver-blue hair
        r"astral\textures\AstralMaidenWings.blp",    # 4 Additive starlight wings
        r"astral\textures\AstralMaidenHalo.blp",     # 5 Additive halo & tiara glow
        r"astral\textures\AstralSpark.blp",          # 6 Subtle aura sparks
    ]
    hero_materials = [
        {"tex_id": 0, "filter_mode": "None",        "unshaded": True, "two_sided": True, "no_depth_set": False},
        {"tex_id": 1, "filter_mode": "Blend",       "unshaded": True, "two_sided": True, "no_depth_set": True, "priority_plane": 2},
        {"tex_id": 2, "filter_mode": "Transparent", "unshaded": False, "two_sided": True, "no_depth_set": False},
        {"tex_id": 3, "filter_mode": "Transparent", "unshaded": False, "two_sided": True, "no_depth_set": False},
        {"tex_id": 4, "filter_mode": "AddAlpha",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
        {"tex_id": 5, "filter_mode": "AddAlpha",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
    ]

    hero_geosets = build_geosets_from_parts(data["hero_parts"])
    fade_alpha = [(0, 1.0), (13200, 1.0), (15600, 0.0)]
    hx, hy, hz = pivots["Head"]
    cx, cy, cz = pivots["Chest"]

    hero_spec = {
        "name": "AstralMaiden",
        "bounds_radius": 185.0,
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
            {"name": "Overhead Ref",   "parent": 4, "pivot": (hx, hy, hz + 26.0)},
            {"name": "Weapon Ref",     "parent": 9, "pivot": tuple(pivots["LowerArmR"])},
            {"name": "Hand Left Ref",  "parent": 7, "pivot": tuple(pivots["LowerArmL"])},
            {"name": "Hand Right Ref", "parent": 9, "pivot": tuple(pivots["LowerArmR"])},
        ],
        "collisions": [
            {"name": "CollisionSphere", "parent": 0, "pivot": (0.0, 0.0, 58.0), "shape_type": 2, "verts": ((0.0, 0.0, 58.0),), "radius": 44.0},
        ],
        "emitters": [
            {"name": "AuraStars", "parent": 3, "pivot": (cx, cy, cz + 8.0), "tex_id": 6, "speed": 26, "lat": 120, "grav": -18, "life": 0.85,
             "rate": [(0, 7), (9833, 18), (12166, 0)], "l": 44, "w": 44,
             "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.92, 1.0), "c3": (0.76, 0.58, 1.0), "alpha": (210, 150, 0), "scale": (7, 5, 2)},
        ],
    }

    # 3D 特写头像（高面数保留面部与发丝，仅取 z >= cz-10 以上半身 + 铺满视野的超大星空星云背板）
    port_geosets = build_geosets_from_parts(data["portrait_parts"], z_min_filter=cz - 10.0)
    bg_quad = bam.make_quad_panel((hx - 46.0, -115.0, hz - 95.0), (hx - 46.0, 115.0, hz - 95.0),
                                  (hx - 46.0, 115.0, hz + 115.0), (hx - 46.0, -115.0, hz + 115.0))
    port_geosets.append({"geo": bg_quad, "material_id": 6, "bone_id": 0})

    port_textures = hero_textures[:6] + [r"astral\textures\AstralPortraitBg.blp"]
    port_materials = hero_materials + [
        {"tex_id": 6, "filter_mode": "None", "unshaded": True, "two_sided": True, "no_depth_set": False},
    ]
    # 头像精简骨骼动画（柔和呼吸 + 说话微点头）
    port_bones = [dict(b) for b in bones]
    for b in port_bones:
        b.pop("trn", None)
        b.pop("rot", None)
        b.pop("scl", None)
    port_bones[4]["rot"] = [(0, 0, 0, 0), (1100, 2, -2, 4), (2200, 0, 0, 0), (2500, -2, -3, -3), (3450, 2, 2, 4), (4400, -2, -3, -3)]
    port_bones[5]["rot"] = [(0, 0, -4, 0), (1100, 4, -8, 4), (2200, 0, -4, 0)]
    port_bones[16]["rot"] = [(0, 0, 0, 0), (2200, 180, 0, 0), (4400, 360, 0, 0)]

    port_cam_pos = (hx + 56.0, hy - 7.0, hz + 8.0)
    port_cam_tgt = (hx + 2.0, hy, hz + 6.8)
    port_cam_fov = 0.52

    portrait_spec = {
        "name": "AstralMaiden_Portrait",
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
    for rel, spec in [
        ("astral/models/AstralMaiden.mdx", hero_spec),
        ("astral/models/AstralMaiden_Portrait.mdx", portrait_spec),
    ]:
        _mdl, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        out_p = RES_DIR / rel
        out_p.write_bytes(mdx_bytes)
        written.append(out_p)
        print(f"  -> {rel}: {len(mdx_bytes)/1024:.1f} KB, geosets={info['geosets']}, bones={info['bones']}")

    # 双引擎 war3-model 严格校验
    node_check = (
        "const fs=require('fs'),{parseMDX}=require('./tools/vfx_toolkit/node_modules/war3-model');"
        "for (const p of process.argv.slice(1)) {"
        "  const b=fs.readFileSync(p);"
        "  const m=parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));"
        "  if (m.Version!==800) throw new Error('Bad ver '+p);"
        "  const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);"
        "  console.log('[OK] war3-model:', p.split(/[\\\\/]/).pop(), 'tris='+tris, 'geos='+m.Geosets.length, 'bones='+m.Bones.length);"
        "}"
    )
    subprocess.run(["node", "-e", node_check, *[str(p) for p in written]], cwd=ROOT, check=True)

    # Stage 4: 渲染 4 视角高清验收图 + 自动同步高精英雄实机头像图标 BTNAstralMaidenHero.blp
    print("[4/4] Rendering 4-angle HD preview sheet & syncing hero icon...")
    hero_tex = bam.load_tex_map(hero_spec["textures"])
    port_tex = bam.load_tex_map(portrait_spec["textures"])

    tile = 300
    f_front = codec.render_character_frame(hero_spec, hero_tex, 600.0, (185.0, -72.0, 82.0, 0.0, 0.0, 58.0), size=tile, ortho_half=76.0)
    f_iso   = codec.render_character_frame(hero_spec, hero_tex, 600.0, (125.0, -145.0, 155.0, 0.0, 0.0, 54.0), size=tile, ortho_half=78.0)
    f_ult   = codec.render_character_frame(hero_spec, hero_tex, 10800.0, (175.0, -165.0, 145.0, 0.0, 0.0, 68.0), size=tile, ortho_half=98.0)
    f_port  = codec.render_character_frame(portrait_spec, port_tex, 400.0, (*port_cam_pos, *port_cam_tgt), size=tile, perspective_fov=port_cam_fov)

    # 用真实 3D 头像渲染图直接生成 BTNAstralMaidenHero.blp + DISBTNAstralMaidenHero.blp（图标与实机 100% 统一！）
    hero_icon = bam.draw_icon_frame(f_port, passive=False)
    icon_out = RES_DIR / "astral" / "icons" / "BTNAstralMaidenHero.blp"
    icon_out.write_bytes(art.encode_blp1_jpeg(hero_icon.convert("RGB"), quality=92, has_alpha=False))
    dis_icon = art.make_disabled_icon(hero_icon)
    (RES_DIR / "ReplaceableTextures" / "CommandButtonsDisabled" / "DISBTNAstralMaidenHero.blp").write_bytes(
        art.encode_blp1_jpeg(dis_icon, quality=86, has_alpha=False)
    )

    pad, lh = 12, 26
    sheet = Image.new("RGB", (tile * 2 + pad * 3, (tile + lh) * 2 + pad * 3), (16, 20, 30))
    draw = ImageDraw.Draw(sheet)
    panels = [
        ("AstralMaiden V2 (Front 3/4 Stand)", f_front),
        ("AstralMaiden V2 (WC3 Isometric View)", f_iso),
        ("AstralMaiden V2 (Ult Wings Channel)", f_ult),
        ("AstralMaiden V2 (3D Portrait Close-up)", f_port),
    ]
    for idx, (lbl, im) in enumerate(panels):
        r, c = divmod(idx, 2)
        x0 = pad + c * (tile + pad)
        y0 = pad + r * (tile + lh + pad)
        sheet.paste(im, (x0, y0))
        draw.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(82, 102, 138), width=1)
        draw.text((x0 + 6, y0 + tile + 5), lbl, fill=(238, 226, 182))
    out_png = ART_DIR / "astral_maiden_v2_preview.png"
    sheet.save(out_png)
    print(f"[OK] Saved HD multi-angle preview: {out_png}")

    # 同步 imp.ini 并校验全图闭合
    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    return check_resource_imports.main()


if __name__ == "__main__":
    raise SystemExit(main())
