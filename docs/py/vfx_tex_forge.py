#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》War3 1.27a 高精度程序化 VFX 贴图锻造器。

基于 numpy + scipy 向量化多倍频 FBM 湍流、几何符文法阵、晶体折射、4x4 动态序列帧与
Blend 暗底对比贴图，全面升级：
  - common/textures/ (6 张 128px->256px 升级 + 4 张新增 256px 4x4/焦痕/条带贴图)
  - elements/textures/ (7 张 128px->256px 升级 + 2 张新增 256px 4x4/条带贴图)
  - swordimmortal/textures/ (5 张 128px->256px 高清重绘，严格保留原 UV 与灰度/青莲色域)
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
from typing import Tuple

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"


# ---------------------------------------------------------------------------
# 向量化数学与程序化噪声基元
# ---------------------------------------------------------------------------
def grid_xy(size: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    lin = np.linspace(-1.0, 1.0, size, dtype=np.float32)
    x, y = np.meshgrid(lin, lin)
    r = np.sqrt(x * x + y * y)
    ang = np.arctan2(y, x)
    return x, y, r, ang


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def tileable_fbm(size: int, seed: int = 1, octaves: int = 4, base_sigma: float = 16.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    total_amp = 0.0
    for oct_i in range(octaves):
        sigma = max(1.2, base_sigma / (2.0 ** oct_i))
        noise = rng.standard_normal((size, size)).astype(np.float32)
        layer = gaussian_filter(noise, sigma=sigma, mode="wrap")
        std = float(layer.std()) or 1.0
        layer = (layer - float(layer.mean())) / std
        acc += layer * amp
        total_amp += amp
        amp *= 0.55
    acc = acc / max(1e-6, total_amp)
    mn, mx = float(acc.min()), float(acc.max())
    return np.clip((acc - mn) / max(1e-6, mx - mn), 0.0, 1.0)


def rgba_from_arrays(r: np.ndarray, g: np.ndarray, b: np.ndarray, a: np.ndarray) -> Image.Image:
    arr = np.stack(
        [
            np.clip(r * 255.0, 0, 255).astype(np.uint8),
            np.clip(g * 255.0, 0, 255).astype(np.uint8),
            np.clip(b * 255.0, 0, 255).astype(np.uint8),
            np.clip(a * 255.0, 0, 255).astype(np.uint8),
        ],
        axis=-1,
    )
    return Image.fromarray(arr, mode="RGBA")


def save_blp(img: Image.Image, rel_path: str, *, additive: bool = True) -> Path:
    out = RES_DIR / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    processed = art.premultiply_additive(img) if additive else img.convert("RGBA")
    quantized = art.quantize_rgb_keep_alpha(processed, zero_transparent_rgb=True)
    data = art.encode_blp1_paletted(quantized, include_alpha=True)
    # 立即反解自检
    check = art.decode_blp1_to_rgba(data)
    assert check.size == img.size, f"BLP roundtrip size mismatch: {rel_path}"
    out.write_bytes(data)
    return out


# ---------------------------------------------------------------------------
# 1. Common 高清通用贴图（保持高对比中性亮白，完美兼容 GEOA 染色与商店/装备复用）
# ---------------------------------------------------------------------------
def make_common_flame_wave(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm1 = tileable_fbm(size, seed=101, octaves=4, base_sigma=14.0)
    fbm2 = tileable_fbm(size, seed=202, octaves=4, base_sigma=7.0)
    # 螺旋火焰波纹 + 中心炽核
    swirl = 0.5 + 0.5 * np.sin(ang * 5.0 - r * 9.5 + fbm1 * 5.2)
    wisps = np.clip((fbm1 * 0.65 + fbm2 * 0.35) * 1.35 - 0.18, 0.0, 1.0)
    radial = (1.0 - smoothstep(0.18, 0.96, r)) ** 1.35
    core = np.exp(-((r / 0.34) ** 2.2))
    ring_energy = np.exp(-(((r - 0.52) / 0.22) ** 2.0)) * (0.55 + 0.45 * swirl)
    intensity = np.clip(core * 0.95 + (ring_energy * 0.85 + radial * 0.65) * (0.45 + 0.75 * wisps), 0.0, 1.0)
    edge_fade = 1.0 - smoothstep(0.76, 0.98, r)
    alpha = np.clip(intensity * edge_fade * 1.15, 0.0, 1.0)
    # 高对比热核微暖白，兼顾 GEOA 任意染色（火焰/圣光/紫奥术）
    rr = np.clip(0.86 + 0.14 * core + 0.10 * wisps, 0.0, 1.0)
    gg = np.clip(0.82 + 0.18 * core + 0.08 * swirl, 0.0, 1.0)
    bb = np.clip(0.80 + 0.20 * core, 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_common_frost_shard(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=303, octaves=4, base_sigma=10.0)
    # 六角冰晶星芒 + 锐利晶体刻面
    a6 = np.abs(np.cos(ang * 3.0)) ** 5.0
    a12 = np.abs(np.cos(ang * 6.0)) ** 8.0
    hex_r = r / (0.68 + 0.32 * a6)
    crystal = (1.0 - smoothstep(0.10, 0.95, hex_r)) * (0.62 + 0.38 * fbm)
    facets = np.exp(-(((r - 0.48) / 0.09) ** 2.0)) * (0.45 + 0.55 * a6)
    spikes = (a6 * 0.85 + a12 * 0.45) * np.exp(-((r / 0.68) ** 2.0))
    core = np.exp(-((r / 0.25) ** 2.4))
    edge = 1.0 - smoothstep(0.78, 0.98, r)
    alpha = np.clip((crystal * 0.65 + facets * 0.75 + spikes * 0.85 + core * 0.95) * edge, 0.0, 1.0)
    # 冰晶清透白蓝高光（仍接近中性，GEOA 可自由染紫/青/白）
    rr = np.clip(0.82 + 0.18 * (core + spikes * 0.5), 0.0, 1.0)
    gg = np.clip(0.92 + 0.08 * (core + facets), 0.0, 1.0)
    bb = np.ones_like(r)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_common_shock_ring(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=404, octaves=4, base_sigma=9.0)
    fbm2 = tileable_fbm(size, seed=414, octaves=3, base_sigma=4.5)
    # 细腻外主冲击波 + 柔光辉晕 + 流纹能量放射
    main_ring = np.exp(-(((r - 0.72) / 0.055) ** 2.0))
    inner_ring = np.exp(-(((r - 0.48) / 0.036) ** 2.0)) * 0.56
    soft_halo = np.exp(-(((r - 0.64) / 0.22) ** 2.0)) * 0.52
    rays = (0.5 + 0.5 * np.sin(ang * 14.0 + fbm * 4.8)) ** 2.2
    streaks = (0.55 + 0.45 * fbm2) * np.exp(-(((r - 0.66) / 0.16) ** 2.0))
    edge = 1.0 - smoothstep(0.84, 0.99, r)
    intensity = (main_ring * (0.76 + 0.34 * fbm) + inner_ring * (0.68 + 0.32 * rays) + soft_halo * (0.50 + 0.50 * rays) + streaks * 0.38) * edge
    alpha = np.clip(intensity, 0.0, 1.0)
    hi = np.clip(main_ring * 0.52 + streaks * 0.25 + 0.56, 0.0, 1.0)
    return rgba_from_arrays(hi, np.clip(hi * 1.02, 0, 1), np.clip(hi * 1.05, 0, 1), alpha)


def make_common_slash_arc(size: int = 256) -> Image.Image:
    # UV 语义：U 沿弧长(0..1), V 沿径向宽度(0..1)，同时兼顾圆形斩击 UV
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    fbm = tileable_fbm(size, seed=505, octaves=4, base_sigma=10.0)
    fbm2 = tileable_fbm(size, seed=515, octaves=3, base_sigma=5.0)
    # 锐利刀锋前缘 + 多倍频气旋尾流 + 丝滑双端收尖
    along = smoothstep(0.02, 0.24, U) * (1.0 - smoothstep(0.72, 0.98, U))
    blade_spine = np.exp(-(((V - 0.25) / 0.072) ** 2.0))
    plasma_wake = np.exp(-(((V - 0.48) / 0.28) ** 2.0)) * (0.42 + 0.58 * (fbm * 0.65 + fbm2 * 0.35))
    speed_lines = (0.5 + 0.5 * np.sin(V * 32.0 + fbm * 5.2)) ** 2.6 * np.exp(-(((V - 0.42) / 0.24) ** 2.0))
    v_edge = smoothstep(0.03, 0.16, V) * (1.0 - smoothstep(0.76, 0.98, V))
    alpha = np.clip(along * v_edge * (blade_spine * 1.05 + plasma_wake * 0.78 + speed_lines * 0.42), 0.0, 1.0)
    hot = np.clip(0.74 + 0.26 * blade_spine, 0.0, 1.0)
    return rgba_from_arrays(hot, hot, np.clip(hot * 1.03, 0, 1), alpha)


def make_common_spell_rune(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=606, octaves=3, base_sigma=12.0)
    # 精密同心奥术/圣光符文法阵：外双环 + 符文刻度 + 六芒星 + 中心光轮
    outer_r = np.exp(-(((r - 0.84) / 0.032) ** 2.0))
    mid_r = np.exp(-(((r - 0.66) / 0.026) ** 2.0))
    inner_r = np.exp(-(((r - 0.34) / 0.028) ** 2.0))
    # 符文刻字带（0.69..0.81 之间 18 组节奏脉冲）
    band = smoothstep(0.67, 0.70, r) * (1.0 - smoothstep(0.80, 0.83, r))
    glyphs = (np.sin(ang * 18.0) * np.cos(ang * 6.0 + r * 28.0) > 0.15).astype(np.float32)
    glyphs = gaussian_filter(glyphs * band, sigma=1.0) * 0.9
    # 六芒星几何线（两个相反等边三角形）
    def tri_edge(theta_off: float, rad: float) -> np.ndarray:
        best = np.zeros_like(r)
        for k in range(3):
            a0 = theta_off + k * (2.0 * math.pi / 3.0)
            nx, ny = math.cos(a0), math.sin(a0)
            # 距边距离 + 边界裁剪
            d = np.abs(x * nx + y * ny - rad * 0.5)
            inside = (x * math.cos(a0 + 2.0944) + y * math.sin(a0 + 2.0944) <= rad * 0.52) & (
                x * math.cos(a0 - 2.0944) + y * math.sin(a0 - 2.0944) <= rad * 0.52
            )
            line = np.exp(-((d / 0.022) ** 2.0)) * inside.astype(np.float32)
            best = np.maximum(best, line)
        return best

    star = np.maximum(tri_edge(0.0, 0.65), tri_edge(math.pi / 3.0, 0.65)) * 0.85
    core_glow = np.exp(-((r / 0.28) ** 2.0)) * (0.65 + 0.35 * fbm)
    edge = 1.0 - smoothstep(0.90, 0.99, r)
    alpha = np.clip((outer_r + mid_r * 0.9 + inner_r * 0.85 + glyphs + star + core_glow * 0.65) * edge, 0.0, 1.0)
    lum = np.clip(0.82 + 0.18 * np.maximum(outer_r, core_glow), 0.0, 1.0)
    return rgba_from_arrays(lum, lum, np.clip(lum * 1.04, 0, 1), alpha)


def make_spark(size: int = 256, tint: Tuple[float, float, float] = (1.0, 1.0, 1.0)) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    core = np.exp(-((r / 0.18) ** 2.2))
    soft_orb = np.exp(-((r / 0.36) ** 1.8)) * 0.55
    halo = np.exp(-((r / 0.54) ** 1.8)) * 0.36
    cross = (np.exp(-((np.abs(x) / 0.038) ** 2.0)) * np.exp(-((np.abs(y) / 0.70) ** 2.0))
             + np.exp(-((np.abs(y) / 0.038) ** 2.0)) * np.exp(-((np.abs(x) / 0.70) ** 2.0))) * 0.85
    edge = 1.0 - smoothstep(0.72, 0.98, r)
    alpha = np.clip((core + soft_orb + halo + cross) * edge, 0.0, 1.0)
    hot = np.clip(core * 0.78 + soft_orb * 0.35 + 0.20, 0.0, 1.0)
    rr = np.clip(tint[0] * (1.0 - 0.5 * hot) + hot, 0.0, 1.0)
    gg = np.clip(tint[1] * (1.0 - 0.5 * hot) + hot, 0.0, 1.0)
    bb = np.clip(tint[2] * (1.0 - 0.5 * hot) + hot, 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_cloud_4x4(size: int = 256, *, dark_smoke: bool = False, seed_base: int = 700) -> Image.Image:
    """生成 4x4 (16 帧) 演进式 FBM 云火/浓烟序列帧贴图（PRE2 rows=4, cols=4 专用）。"""
    cell = size // 4
    out = np.zeros((size, size, 4), dtype=np.float32)
    x, y, r, ang = grid_xy(cell)
    for idx in range(16):
        row, col = divmod(idx, 4)
        u_t = idx / 15.0  # 0..1 随帧展开并消散
        fbm = tileable_fbm(cell, seed=seed_base + idx * 13, octaves=4, base_sigma=max(4.0, 8.5 - u_t * 2.5))
        # 随生命周期微微膨胀并逐渐撕裂成缕状
        rad_scale = 0.52 + 0.34 * math.sin(u_t * math.pi * 0.85)
        r_warp = r + (fbm - 0.5) * (0.28 + 0.22 * u_t)
        blob = 1.0 - smoothstep(rad_scale * 0.35, min(0.96, rad_scale + 0.22), r_warp)
        fade_life = math.sin(min(1.0, (idx + 0.6) / 16.0) * math.pi) ** 0.55
        edge = 1.0 - smoothstep(0.76, 0.96, r)
        wispy = np.clip(blob * (0.45 + 0.78 * fbm) * fade_life * edge, 0.0, 1.0)
        if dark_smoke:
            # Blend 暗黑浓烟：暗炭灰带微弱边缘立体感
            shade = 0.14 + 0.18 * (1.0 - r * 0.5) * fbm
            cell_rgba = np.stack([shade, shade * 0.96, shade * 0.94, np.clip(wispy * 0.92, 0.0, 1.0)], axis=-1)
        else:
            # Additive 亮白中性云火（支持任意 PRE2 SegmentColor 染色！）
            hot = np.clip(0.68 + 0.32 * (1.0 - r) + 0.15 * fbm, 0.0, 1.0)
            cell_rgba = np.stack([hot, hot, hot, np.clip(wispy * 1.15, 0.0, 1.0)], axis=-1)
        out[row * cell : (row + 1) * cell, col * cell : (col + 1) * cell] = cell_rgba
    return rgba_from_arrays(out[..., 0], out[..., 1], out[..., 2], out[..., 3])


def make_scorch_decal(size: int = 256) -> Image.Image:
    """Blend 地面暗黑焦痕/冲击对比底盘：让亮色 Additive 特效在亮地砖上极具层次感！"""
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=808, octaves=4, base_sigma=10.0)
    crater = (1.0 - smoothstep(0.15, 0.88, r + (fbm - 0.5) * 0.18))
    cracks = (np.abs(np.sin(ang * 7.0 + fbm * 4.0)) < 0.09).astype(np.float32) * (1.0 - smoothstep(0.25, 0.84, r))
    cracks = gaussian_filter(cracks, sigma=1.2)
    edge = 1.0 - smoothstep(0.78, 0.96, r)
    alpha = np.clip((crater * 0.72 + cracks * 0.35) * edge, 0.0, 0.85)
    # 极暗黑曜炭灰（Blend 模式压暗地面）
    c = 0.07 + 0.06 * fbm
    return rgba_from_arrays(c, c * 0.92, c * 0.90, alpha)


def make_ribbon_trail(size: int = 256, tint: Tuple[float, float, float] = (1.0, 1.0, 1.0)) -> Image.Image:
    """丝滑世界空间 RIBB 条带贴图：U=生命周期(0尾->1头), V=横向宽度(中心炽白双边柔和羽化)。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    fbm1 = tileable_fbm(size, seed=909, octaves=4, base_sigma=12.0)
    fbm2 = tileable_fbm(size, seed=919, octaves=3, base_sigma=5.5)
    silk = fbm1 * 0.65 + fbm2 * 0.35
    dv = np.abs(V - 0.5) * 2.0
    spine = np.exp(-((dv / 0.20) ** 2.0))
    body = np.exp(-((dv / 0.56) ** 2.0)) * (0.58 + 0.42 * silk)
    aura = np.exp(-((dv / 0.82) ** 1.8)) * 0.32 * (0.65 + 0.35 * silk)
    u_fade = smoothstep(0.0, 0.24, U) * (1.0 - smoothstep(0.84, 1.0, U))
    v_fade = 1.0 - smoothstep(0.70, 0.98, dv)
    alpha = np.clip((spine * 0.96 + body * 0.72 + aura) * u_fade * v_fade, 0.0, 1.0)
    hot = np.clip(spine * 0.68 + 0.32, 0.0, 1.0)
    rr = np.clip(tint[0] * (1.0 - 0.45 * hot) + hot * 0.45, 0.0, 1.0)
    gg = np.clip(tint[1] * (1.0 - 0.45 * hot) + hot * 0.45, 0.0, 1.0)
    bb = np.clip(tint[2] * (1.0 - 0.45 * hot) + hot * 0.45, 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


# ---------------------------------------------------------------------------
# 2. 五大元素 512px 高清柔光贴图（细腻流纹 + 柔和径向辉光，告别生硬粗圆圈）
# ---------------------------------------------------------------------------
def make_elem_fire(size: int = 512) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1101, octaves=4, base_sigma=max(6.0, size / 24.0))
    petals = 0.5 + 0.5 * np.sin(ang * 3.0 - r * 7.5 + fbm * 4.4)
    flame = (1.0 - smoothstep(0.14, 0.88, r - 0.14 * petals)) * (0.48 + 0.52 * fbm)
    core = np.exp(-((r / 0.26) ** 2.2))
    soft_bloom = np.exp(-((r / 0.58) ** 1.8)) * 0.42
    ring = np.exp(-(((r - 0.68) / 0.026) ** 2.0)) * (0.45 + 0.55 * petals)
    edge = 1.0 - smoothstep(0.78, 0.98, r)
    alpha = np.clip((core + soft_bloom + flame * 0.78 + ring * 0.72) * edge, 0.0, 1.0)
    rr = np.clip(0.96 + 0.04 * core, 0.0, 1.0)
    gg = np.clip(0.30 + 0.66 * core + 0.26 * flame, 0.0, 1.0)
    bb = np.clip(0.06 + 0.78 * (core ** 1.6), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_common_danger_ring(size: int = 256) -> Image.Image:
    """猩红危险预警圆环（清晰刻度 + 半透红色警告填充，无五芒星干扰）。"""
    x, y, r, ang = grid_xy(size)
    outer = np.exp(-(((r - 0.84) / 0.048) ** 2.0))
    inner = np.exp(-(((r - 0.64) / 0.026) ** 2.0)) * 0.62
    ticks = (np.cos(ang * 16.0) > 0.72).astype(np.float32) * np.exp(-(((r - 0.74) / 0.085) ** 2.0)) * 0.78
    ticks = gaussian_filter(ticks, sigma=0.9)
    fill = (1.0 - smoothstep(0.15, 0.84, r)) * (0.20 + 0.16 * (r ** 1.4))
    edge = 1.0 - smoothstep(0.90, 0.99, r)
    alpha = np.clip((outer * 0.98 + inner + ticks + fill) * edge, 0.0, 1.0)
    hot = np.clip(outer * 0.75 + ticks * 0.35, 0.0, 1.0)
    rr = np.ones_like(r)
    gg = np.clip(0.10 + 0.34 * hot, 0.0, 1.0)
    bb = np.clip(0.05 + 0.14 * (hot ** 2.0), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_common_fire_burst(size: int = 256) -> Image.Image:
    """深熔岩橙红火焰纹理（多色阶热核->橙焰->暗红边，杜绝纯白过曝）。"""
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=612, octaves=4, base_sigma=9.0)
    swirl = 0.5 + 0.5 * np.sin(ang * 5.0 - r * 9.0 + fbm * 4.5)
    body = (1.0 - smoothstep(0.10, 0.90, r - 0.12 * swirl)) * (0.50 + 0.50 * fbm)
    veins = (swirl ** 2.4) * (1.0 - smoothstep(0.12, 0.88, r)) * 0.75
    edge = 1.0 - smoothstep(0.78, 0.98, r)
    alpha = np.clip((body * 0.85 + veins * 0.70) * edge, 0.0, 1.0)
    hot = np.clip(veins * 0.75 + (1.0 - r) * 0.35, 0.0, 1.0)
    rr = np.clip(0.96 + 0.04 * hot, 0.0, 1.0)
    gg = np.clip(0.20 + 0.58 * hot, 0.0, 1.0)
    bb = np.clip(0.04 + 0.24 * (hot ** 2.2), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_beam_shaft(
    size: int = 256,
    c_body: Tuple[float, float, float] = (1.0, 0.78, 0.24),
    c_core: Tuple[float, float, float] = (1.0, 0.96, 0.78),
    seed: int = 920,
) -> Image.Image:
    """顶部/底部双端丝滑渐隐的垂直能量光柱贴图（V=0 顶部完全透明，彻底消除生硬顶边截断）。"""
    u = np.linspace(0.0, 1.0, size, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    fbm = tileable_fbm(size, seed=seed, octaves=3, base_sigma=9.0)
    # 纵向多股丝状能量纹
    streaks = (0.5 + 0.5 * np.cos(U * math.tau * 4.0 + fbm * 2.2)) ** 2.0
    fine = (0.5 + 0.5 * np.cos(U * math.tau * 8.0 - V * 5.0 + fbm * 3.0)) ** 3.0
    # 顶部 (V->0) 超长柔和渐隐；底部 (V->1) 轻微收底贴地
    v_top = smoothstep(0.04, 0.58, V) ** 1.25
    v_bot = 1.0 - smoothstep(0.86, 1.0, V)
    alpha = np.clip((0.32 + 0.48 * streaks + 0.30 * fine) * v_top * v_bot * 0.88, 0.0, 1.0)
    hot = np.clip(fine * 0.65 + streaks * 0.25, 0.0, 1.0) * v_top
    rr = np.clip(c_body[0] * (1.0 - hot * 0.55) + c_core[0] * (hot * 0.55), 0.0, 1.0)
    gg = np.clip(c_body[1] * (1.0 - hot * 0.55) + c_core[1] * (hot * 0.55), 0.0, 1.0)
    bb = np.clip(c_body[2] * (1.0 - hot * 0.55) + c_core[2] * (hot * 0.55), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_elem_frost(size: int = 512) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1102, octaves=3, base_sigma=max(5.0, size / 30.0))
    spoke = (np.abs(np.cos(ang * 3.0)) ** 18.0) * (1.0 - smoothstep(0.06, 0.90, r))
    branch = (np.abs(np.cos(ang * 6.0)) ** 14.0) * np.exp(-(((r - 0.54) / 0.14) ** 2.0))
    hex_ring = np.exp(-(((r - (0.64 + 0.05 * np.cos(ang * 6.0))) / 0.022) ** 2.0))
    soft_bloom = np.exp(-((r / 0.52) ** 1.8)) * 0.36
    core = np.exp(-((r / 0.20) ** 2.4))
    edge = 1.0 - smoothstep(0.80, 0.98, r)
    alpha = np.clip((core + soft_bloom + spoke * 0.95 + branch * 0.75 + hex_ring * 0.80 + 0.14 * fbm * (1.0 - r)) * edge, 0.0, 1.0)
    rr = np.clip(0.76 + 0.24 * core + 0.16 * spoke, 0.0, 1.0)
    gg = np.clip(0.93 + 0.07 * core, 0.0, 1.0)
    bb = np.ones_like(r)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_elem_water(size: int = 512) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1103, octaves=4, base_sigma=max(6.0, size / 22.0))
    spiral = (0.5 + 0.5 * np.sin(ang * 2.0 - r * 11.5 + fbm * 3.2)) ** 2.0
    ripple = np.exp(-(((r - 0.74) / 0.028) ** 2.0)) + np.exp(-(((r - 0.48) / 0.024) ** 2.0)) * 0.76
    soft_bloom = np.exp(-((r / 0.56) ** 1.8)) * 0.40
    core = np.exp(-((r / 0.22) ** 2.0))
    edge = 1.0 - smoothstep(0.78, 0.98, r)
    alpha = np.clip((core * 0.88 + soft_bloom + spiral * (1.0 - smoothstep(0.16, 0.88, r)) * 0.82 + ripple * 0.70) * edge, 0.0, 1.0)
    rr = np.clip(0.06 + 0.24 * core + 0.08 * ripple, 0.0, 1.0)
    gg = np.clip(0.58 + 0.34 * core + 0.22 * spiral, 0.0, 1.0)
    bb = np.clip(0.92 + 0.08 * core, 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_elem_thunder(size: int = 512) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1104, octaves=4, base_sigma=max(4.0, size / 44.0))
    zig1 = (np.abs(np.sin(ang * 3.0 + (fbm - 0.5) * 9.0)) < 0.14).astype(np.float32)
    zig2 = (np.abs(np.sin(ang * 5.0 - (fbm - 0.5) * 8.0)) < 0.10).astype(np.float32)
    arcs = gaussian_filter(zig1 + zig2 * 0.85, sigma=max(1.2, size / 200.0)) * (1.0 - smoothstep(0.12, 0.90, r)) * 1.65
    ring = np.exp(-(((r - 0.72) / 0.024) ** 2.0)) * (0.55 + 0.45 * fbm)
    soft_bloom = np.exp(-((r / 0.54) ** 1.8)) * 0.40
    core = np.exp(-((r / 0.22) ** 2.0))
    edge = 1.0 - smoothstep(0.80, 0.98, r)
    alpha = np.clip((core + soft_bloom + arcs + ring * 0.86) * edge, 0.0, 1.0)
    hot = np.clip(core + arcs * 0.55, 0.0, 1.0)
    rr = np.clip(0.48 + 0.52 * hot, 0.0, 1.0)
    gg = np.clip(0.70 + 0.30 * hot, 0.0, 1.0)
    bb = np.ones_like(r)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_elem_light(size: int = 512) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1105, octaves=3, base_sigma=max(5.0, size / 28.0))
    # 圣耀纤细星芒 + 柔和光晕 + 纤细金色星轨双环（彻底消除粗糙厚圆盘）
    ray4 = (np.abs(np.cos(ang * 2.0)) ** 24.0) * (1.0 - smoothstep(0.05, 0.92, r))
    ray8 = (np.abs(np.cos(ang * 4.0 + math.pi / 4.0)) ** 20.0) * (1.0 - smoothstep(0.08, 0.70, r)) * 0.80
    halo_outer = np.exp(-(((r - 0.76) / 0.018) ** 2.0)) * (0.72 + 0.28 * fbm)
    halo_inner = np.exp(-(((r - 0.52) / 0.014) ** 2.0)) * 0.78
    soft_bloom = np.exp(-((r / 0.54) ** 1.8)) * 0.44
    core = np.exp(-((r / 0.20) ** 2.2))
    edge = 1.0 - smoothstep(0.80, 0.99, r)
    alpha = np.clip((core + soft_bloom + ray4 * 0.95 + ray8 + halo_outer + halo_inner) * edge, 0.0, 1.0)
    hot = np.clip(core + ray4 * 0.45, 0.0, 1.0)
    rr = np.ones_like(r)
    gg = np.clip(0.82 + 0.18 * hot, 0.0, 1.0)
    bb = np.clip(0.36 + 0.64 * (hot ** 1.4), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def make_elem_react_ring(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    fbm = tileable_fbm(size, seed=1106, octaves=4, base_sigma=8.0)
    r1 = np.exp(-(((r - 0.74) / 0.075) ** 2.0))
    r2 = np.exp(-(((r - 0.50) / 0.050) ** 2.0)) * 0.80
    burst = (np.abs(np.cos(ang * 6.0 + fbm * 2.2)) ** 6.0) * (1.0 - smoothstep(0.18, 0.90, r))
    core = np.exp(-((r / 0.26) ** 2.0))
    edge = 1.0 - smoothstep(0.86, 0.99, r)
    alpha = np.clip((r1 + r2 + burst * 0.75 + core * 0.85) * edge, 0.0, 1.0)
    # 虹光金白高爆发环
    rr = np.clip(0.92 + 0.08 * core, 0.0, 1.0)
    gg = np.clip(0.84 + 0.16 * (core + r1 * 0.4), 0.0, 1.0)
    bb = np.clip(0.62 + 0.38 * (core + burst * 0.5), 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


# ---------------------------------------------------------------------------
# 3. 青莲剑仙 256px 高清特效贴图升级（严格保持原色调与 UV）
# ---------------------------------------------------------------------------
def make_si_halo(size: int = 256) -> Image.Image:
    x, y, r, ang = grid_xy(size)
    # 青莲剑诀旋转光环（清透翡翠青金）
    lotus = 0.5 + 0.5 * np.cos(ang * 8.0)
    ring1 = np.exp(-(((r - 0.76) / 0.055) ** 2.0)) * (0.75 + 0.25 * lotus)
    ring2 = np.exp(-(((r - 0.52) / 0.045) ** 2.0)) * (0.65 + 0.35 * np.cos(ang * 8.0 + math.pi / 8.0))
    petals = (lotus ** 4.0) * np.exp(-(((r - 0.64) / 0.14) ** 2.0)) * 0.70
    core = np.exp(-((r / 0.24) ** 2.2)) * 0.65
    edge = 1.0 - smoothstep(0.86, 0.99, r)
    alpha = np.clip((ring1 + ring2 + petals + core) * edge, 0.0, 1.0)
    rr = np.clip(0.32 + 0.55 * core + 0.20 * ring1, 0.0, 1.0)
    gg = np.clip(0.92 + 0.08 * core, 0.0, 1.0)
    bb = np.clip(0.76 + 0.24 * core, 0.0, 1.0)
    return rgba_from_arrays(rr, gg, bb, alpha)


def main() -> int:
    built = []
    # Common textures
    built.append(save_blp(make_common_flame_wave(256), "common/textures/CommonFlameWave.blp", additive=True))
    built.append(save_blp(make_common_frost_shard(256), "common/textures/CommonFrostShard.blp", additive=True))
    built.append(save_blp(make_common_shock_ring(256), "common/textures/CommonShockRing.blp", additive=True))
    built.append(save_blp(make_common_slash_arc(256), "common/textures/CommonSlashArc.blp", additive=True))
    built.append(save_blp(make_common_spell_rune(256), "common/textures/CommonSpellRune.blp", additive=True))
    built.append(save_blp(make_spark(256, (1.0, 1.0, 1.0)), "common/textures/CommonSpark.blp", additive=True))
    built.append(save_blp(make_cloud_4x4(256, dark_smoke=False, seed_base=700), "common/textures/CommonCloud4x4.blp", additive=True))
    built.append(save_blp(make_cloud_4x4(256, dark_smoke=True, seed_base=750), "common/textures/CommonSmoke4x4.blp", additive=False))
    built.append(save_blp(make_scorch_decal(256), "common/textures/CommonScorch.blp", additive=False))
    built.append(save_blp(make_ribbon_trail(256, (1.0, 1.0, 1.0)), "common/textures/CommonRibbonTrail.blp", additive=True))
    built.append(save_blp(make_common_danger_ring(256), "common/textures/CommonDangerRing.blp", additive=True))
    built.append(save_blp(make_common_fire_burst(256), "common/textures/CommonFireBurst.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (1.0, 0.78, 0.22), (1.0, 0.96, 0.76), seed=920), "common/textures/CommonBeamShaft.blp", additive=True))

    # Loot beam saturated rarity upgrades (R1..R6 smooth top fade, zero white washout)
    built.append(save_blp(make_beam_shaft(256, (0.76, 0.84, 0.96), (0.96, 0.98, 1.0), seed=931), "loot/textures/LootBeamR1.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (0.08, 0.88, 0.34), (0.58, 1.0, 0.72), seed=932), "loot/textures/LootBeamR2.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (0.12, 0.52, 1.0), (0.54, 0.88, 1.0), seed=933), "loot/textures/LootBeamR3.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (0.70, 0.26, 1.0), (0.94, 0.68, 1.0), seed=934), "loot/textures/LootBeamR4.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (1.0, 0.66, 0.12), (1.0, 0.94, 0.62), seed=935), "loot/textures/LootBeamR5.blp", additive=True))
    built.append(save_blp(make_beam_shaft(256, (1.0, 0.20, 0.24), (1.0, 0.76, 0.68), seed=936), "loot/textures/LootBeamR6.blp", additive=True))

    # Element 512px textures (soft bloom + delicate sigils)
    built.append(save_blp(make_elem_fire(512), "elements/textures/ElemFire.blp", additive=True))
    built.append(save_blp(make_elem_frost(512), "elements/textures/ElemFrost.blp", additive=True))
    built.append(save_blp(make_elem_water(512), "elements/textures/ElemWater.blp", additive=True))
    built.append(save_blp(make_elem_thunder(512), "elements/textures/ElemThunder.blp", additive=True))
    built.append(save_blp(make_elem_light(512), "elements/textures/ElemLight.blp", additive=True))
    built.append(save_blp(make_elem_react_ring(512), "elements/textures/ElemReactRing.blp", additive=True))
    built.append(save_blp(make_spark(256, (1.0, 1.0, 1.0)), "elements/textures/ElemSpark.blp", additive=True))
    built.append(save_blp(make_cloud_4x4(256, dark_smoke=False, seed_base=1200), "elements/textures/ElemCloud4x4.blp", additive=True))
    built.append(save_blp(make_ribbon_trail(256, (1.0, 1.0, 1.0)), "elements/textures/ElemRibbon.blp", additive=True))

    # SwordImmortal HD upgrades
    built.append(save_blp(make_cloud_4x4(256, dark_smoke=False, seed_base=1500), "swordimmortal/textures/SwordImmortalCloud4x4.blp", additive=True))
    built.append(save_blp(make_si_halo(256), "swordimmortal/textures/SwordImmortalHalo.blp", additive=True))
    built.append(save_blp(make_common_shock_ring(256), "swordimmortal/textures/SwordImmortalShockRing.blp", additive=True))
    built.append(save_blp(make_ribbon_trail(256, (0.78, 0.98, 0.95)), "swordimmortal/textures/SwordImmortalTrail.blp", additive=True))
    built.append(save_blp(make_spark(256, (0.90, 0.98, 1.0)), "swordimmortal/textures/SwordImmortalSpark.blp", additive=True))

    print(f"[OK] vfx_tex_forge: built & roundtrip-verified {len(built)} high-definition BLP1 textures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
