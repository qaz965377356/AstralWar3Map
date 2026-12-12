#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》H010《深海蓝鲸 · 大肥鱼》全套生产美术资产工坊。

产出与双引擎验证（mdx800_codec + Node war3-model）：
  1. 英雄与 3D 头像 MDX800（map/resource/dafeiyu/models/）：
     - DeepSeekWhale.mdx (2.0头身 Q版蓝鲸女仆主模型：21骨骼/9动画/ATCH/CLID/PRE2深海气泡/AddAlpha大招环)
     - DeepSeekWhale_Portrait.mdx (独立特写 3D 头像 + 深海光束气泡背板)
  2. 6 套高冲击水系/蓝鲸专属技能 VFX（全发光层严格 AddAlpha(4) + 暗色 Blend(2) 对比底衬）：
     - WhaleBubbleBolt.mdx  (普攻 2.5x 尖头流线深海彗星水弹)
     - WhaleHydroJet.mdx    (Q 涌泉激流：沿 +X 620 码无缝滚动高压水柱矛 + 暗蓝对比底鞘 + 螺旋水带)
     - WhaleVortexRing.mdx  (W 思维漩涡 / R 召唤法阵：暗海深渊底盘 + 旋转青光蓝鲸符文环 + 轨道水带)
     - WhaleGeyserPlume.mdx (W 引爆 / R 砸地：专用竖向冲天沸腾水柱喷发 + 双相地面扩张潮汐波纹)
     - WhaleTideSplash.mdx  (E 鲸尾潜跃 / Q 溅射：清脆水平扩张潮汐环 + 飞溅水珠冠)
     - WhaleSpiritUlt.mdx   (R 巨鲸吞海：3D 立体发光深海巨鲸破浪跃起俯冲砸地 + 潮汐爆裂)
  3. 6 套 64x64 命令卡图标 + 自动补齐 DISBTN/DISPASBTN（map/resource/dafeiyu/icons/）。
  4. 渲染两张视觉验收图：docs/art/dafeiyu_hero_preview.png 与 docs/art/dafeiyu_vfx_preview.png。
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import build_astral_maiden as bam
import build_map
import check_resource_imports
import mdx800_codec as codec
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"
ART_DIR = ROOT / "docs" / "art"
CACHE_DIR = ROOT / "tools" / "vfx_toolkit" / "cache" / "dafeiyu_build"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

Vec3 = Tuple[float, float, float]
Mesh = Tuple[List[Vec3], List[Tuple[int, ...]], List[List[Tuple[float, float]]]]


def save_blp(img: Image.Image, rel_path: str, *, opaque: bool = True, quality: int = 94) -> Path:
    out = RES_DIR / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = art.encode_blp1_jpeg(img.convert("RGB" if opaque else "RGBA"), quality=quality, has_alpha=not opaque)
    out.write_bytes(raw)
    art.decode_blp1_to_rgba(out)
    return out


# ===========================================================================
# 1. 角色 4x 超采样手绘赛璐璐贴图（与 V5 验收定稿一致）
# ===========================================================================
def paint_face_texture(size: int = 512) -> Image.Image:
    S = size * 4
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)

    r = np.full((S, S), 247.0, dtype=np.float32)
    g = np.full((S, S), 230.0, dtype=np.float32)
    b = np.full((S, S), 221.0, dtype=np.float32)

    bang_sh = np.clip((0.43 - yy) / 0.14, 0.0, 1.0)
    r -= bang_sh * 16.0
    g -= bang_sh * 19.0
    b -= bang_sh * 9.0

    chin_sh = np.clip((yy - 0.78) / 0.18, 0.0, 1.0)
    r -= chin_sh * 12.0
    g -= chin_sh * 22.0
    b -= chin_sh * 20.0
    edge_sh = np.clip((np.abs(xx - 0.5) - 0.36) / 0.14, 0.0, 1.0)
    r -= edge_sh * 8.0
    g -= edge_sh * 14.0
    b -= edge_sh * 12.0

    for sign in (-1.0, 1.0):
        bx = 0.5 + sign * 0.285
        by = 0.695
        d2 = ((xx - bx) / 0.088) ** 2 + ((yy - by) / 0.048) ** 2
        bl = np.exp(-d2 * 1.35) * 0.78
        r = r * (1.0 - bl) + 246.0 * bl
        g = g * (1.0 - bl) + 164.0 * bl
        b = b * (1.0 - bl) + 162.0 * bl

    base = Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    eye_layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ed = ImageDraw.Draw(eye_layer)

    for sign in (-1.0, 1.0):
        ex = int(round((0.5 + sign * 0.195) * S))
        ey = int(round(0.580 * S))
        ew = int(round(0.122 * S))
        eh = int(round(0.118 * S))
        tilt = sign * 0.13

        x0, x1 = max(0, ex - ew - 60), min(S, ex + ew + 60)
        y0, y1 = max(0, ey - eh - 80), min(S, ey + eh + 60)
        py_g, px_g = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = px_g - ex, py_g - ey
        ct, st = math.cos(tilt), math.sin(tilt)
        lx = (dx * ct + dy * st) / float(ew)
        ly = (-dx * st + dy * ct) / float(eh)

        squircle_r = (np.abs(lx) ** 2.25 + np.abs(ly * 1.03) ** 2.25) ** (1.0 / 2.25)
        lid_y = -0.46 + 0.10 * (lx * lx)
        inside_eye = (squircle_r <= 1.0) & (ly >= lid_y)

        er = np.full_like(lx, 248.0)
        eg = np.full_like(lx, 251.0)
        eb = np.full_like(lx, 255.0)
        ea = np.where(inside_eye, 255.0, 0.0)

        ix = (lx + sign * 0.06) / 0.84
        iy = (ly - 0.03) / 0.87
        ir = np.sqrt(ix * ix + iy * iy)
        in_iris = inside_eye & (ir <= 1.0)

        lid_shadow = np.clip(((-0.08) - iy) / 0.35, 0.0, 1.0)
        ir_r = 62.0 * (1.0 - lid_shadow * 0.45) + 28.0 * (lid_shadow * 0.45)
        ir_g = 98.0 * (1.0 - lid_shadow * 0.45) + 46.0 * (lid_shadow * 0.45)
        ir_b = 162.0 * (1.0 - lid_shadow * 0.35) + 96.0 * (lid_shadow * 0.35)

        pr = np.sqrt((ix / 0.46) ** 2 + ((iy + 0.06) / 0.42) ** 2)
        pupil_w = np.clip((1.0 - pr) / 0.18, 0.0, 1.0)
        ir_r = ir_r * (1.0 - pupil_w * 0.55) + 28.0 * (pupil_w * 0.55)
        ir_g = ir_g * (1.0 - pupil_w * 0.55) + 48.0 * (pupil_w * 0.55)
        ir_b = ir_b * (1.0 - pupil_w * 0.55) + 104.0 * (pupil_w * 0.55)

        pool_r = np.sqrt((ix / 0.78) ** 2 + ((iy - 0.46) / 0.48) ** 2)
        pool_w = np.clip((1.0 - pool_r) / 0.14, 0.0, 1.0)
        ir_r = ir_r * (1.0 - pool_w * 0.85) + 178.0 * (pool_w * 0.85)
        ir_g = ir_g * (1.0 - pool_w * 0.85) + 224.0 * (pool_w * 0.85)
        ir_b = ir_b * (1.0 - pool_w * 0.85) + 252.0 * (pool_w * 0.85)

        glow_r = np.sqrt((ix / 0.52) ** 2 + ((iy - 0.56) / 0.28) ** 2)
        glow_w = np.clip((1.0 - glow_r) / 0.18, 0.0, 1.0)
        ir_r = ir_r * (1.0 - glow_w * 0.75) + 242.0 * (glow_w * 0.75)
        ir_g = ir_g * (1.0 - glow_w * 0.75) + 250.0 * (glow_w * 0.75)
        ir_b = ir_b * (1.0 - glow_w * 0.75) + 255.0 * (glow_w * 0.75)

        iris_rim = in_iris & (ir > 0.86)
        ir_r = np.where(iris_rim, 32.0, ir_r)
        ir_g = np.where(iris_rim, 48.0, ir_g)
        ir_b = np.where(iris_rim, 92.0, ir_b)

        er = np.where(in_iris, ir_r, er)
        eg = np.where(in_iris, ir_g, eg)
        eb = np.where(in_iris, ir_b, eb)

        hi1 = np.sqrt(((ix + 0.34) / 0.23) ** 2 + ((iy + 0.12) / 0.20) ** 2)
        hi1_w = np.clip((1.0 - hi1) / 0.16, 0.0, 1.0)
        hi2 = np.sqrt(((ix - 0.44) / 0.12) ** 2 + ((iy - 0.26) / 0.12) ** 2)
        hi2_w = np.clip((1.0 - hi2) / 0.18, 0.0, 1.0)
        hi_w = np.maximum(hi1_w, hi2_w * 0.9)
        er = np.where(inside_eye, er * (1.0 - hi_w) + 255.0 * hi_w, er)
        eg = np.where(inside_eye, eg * (1.0 - hi_w) + 255.0 * hi_w, eg)
        eb = np.where(inside_eye, eb * (1.0 - hi_w) + 255.0 * hi_w, eb)

        bot_rim = (squircle_r >= 0.91) & (squircle_r <= 1.05) & (ly >= lid_y)
        er = np.where(bot_rim, 34.0, er)
        eg = np.where(bot_rim, 44.0, eg)
        eb = np.where(bot_rim, 80.0, eb)
        ea = np.where(bot_rim, 250.0, ea)

        lid_thick = 0.28 * np.clip(1.0 - (np.abs(lx) / 1.15) ** 4.0, 0.35, 1.0)
        lid_bar = (np.abs(lx) <= 1.12) & (ly >= lid_y - lid_thick) & (ly <= lid_y + 0.06)
        er = np.where(lid_bar, 26.0, er)
        eg = np.where(lid_bar, 36.0, eg)
        eb = np.where(lid_bar, 72.0, eb)
        ea = np.where(lid_bar, 255.0, ea)

        crease = (np.abs(lx) <= 0.78) & (ly >= lid_y - 0.41) & (ly <= lid_y - 0.35)
        er = np.where(crease, 178.0, er)
        eg = np.where(crease, 146.0, eg)
        eb = np.where(crease, 142.0, eb)
        ea = np.where(crease, 170.0, ea)

        arr_p = np.clip(np.stack([er, eg, eb, ea], axis=-1), 0, 255).astype(np.uint8)
        eye_layer.alpha_composite(Image.fromarray(arr_p, "RGBA"), dest=(x0, y0))

        bx0 = int(round((0.5 + sign * 0.130) * S))
        by0 = int(round(0.412 * S))
        bx1 = int(round((0.5 + sign * 0.255) * S))
        by1 = int(round(0.448 * S))
        bw = max(14, S // 80)
        ed.line([(bx0, by0), (bx1, by1)], fill=(40, 62, 114, 240), width=bw)
        rb = bw // 2
        ed.ellipse([bx0 - rb, by0 - rb, bx0 + rb, by0 + rb], fill=(40, 62, 114, 240))
        ed.ellipse([bx1 - rb, by1 - rb, bx1 + rb, by1 + rb], fill=(40, 62, 114, 240))

        cx_b = int(round((0.5 + sign * 0.285) * S))
        cy_b = int(round(0.695 * S))
        for off in (-34, 0, 34):
            ed.line([(cx_b + off - 10, cy_b + 18), (cx_b + off + 10, cy_b - 14)], fill=(238, 134, 138, 155), width=6)

    base.alpha_composite(eye_layer)
    return base.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)


def paint_hair_texture(size: int = 512) -> Image.Image:
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)
    r = np.full((S, S), 44.0, dtype=np.float32)
    g = np.full((S, S), 76.0, dtype=np.float32)
    b = np.full((S, S), 146.0, dtype=np.float32)

    m_hair = xx <= 0.57
    v = yy
    u_local = np.clip(xx / 0.56, 0.0, 1.0)
    hr = np.where(v < 0.56, 30.0 + 26.0 * (v / 0.56), 56.0 + 44.0 * ((v - 0.56) / 0.44))
    hg = np.where(v < 0.56, 54.0 + 50.0 * (v / 0.56), 104.0 + 76.0 * ((v - 0.56) / 0.44))
    hb = np.where(v < 0.56, 114.0 + 68.0 * (v / 0.56), 182.0 + 56.0 * ((v - 0.56) / 0.44))

    halo_v = 0.22 + 0.018 * np.sin(u_local * math.pi * 2.0)
    halo = np.exp(-((v - halo_v) / 0.044) ** 2) * (0.72 + 0.28 * np.cos((u_local - 0.5) * math.pi * 2.0))
    cel_hi = np.clip((halo - 0.22) / 0.34, 0.0, 1.0)
    hr = hr * (1.0 - cel_hi * 0.48) + 114.0 * (cel_hi * 0.48)
    hg = hg * (1.0 - cel_hi * 0.54) + 188.0 * (cel_hi * 0.54)
    hb = hb * (1.0 - cel_hi * 0.48) + 242.0 * (cel_hi * 0.48)

    silky = 0.65 * np.sin(u_local * math.pi * 6.0) + 0.35 * np.cos(u_local * math.pi * 12.0)
    hr += silky * 3.0
    hg += silky * 4.5
    hb += silky * 6.0

    edge_d = np.clip((np.abs(u_local - 0.5) - 0.40) / 0.09, 0.0, 1.0)
    hr = hr * (1.0 - edge_d * 0.42) + 20.0 * (edge_d * 0.42)
    hg = hg * (1.0 - edge_d * 0.40) + 32.0 * (edge_d * 0.40)
    hb = hb * (1.0 - edge_d * 0.32) + 68.0 * (edge_d * 0.32)

    r = np.where(m_hair, hr, r)
    g = np.where(m_hair, hg, g)
    b = np.where(m_hair, hb, b)

    m_fin = (xx > 0.57) & (yy <= 0.54)
    fu = np.clip((xx - 0.58) / 0.39, 0.0, 1.0)
    fv = np.clip((yy - 0.04) / 0.46, 0.0, 1.0)
    split = 0.58 + 0.055 * np.sin(fu * math.pi * 6.0)
    is_pale = np.clip((fv - split) / 0.06, 0.0, 1.0)
    fr_top = 34.0 + 28.0 * np.exp(-((fv - 0.28) / 0.18) ** 2)
    fg_top = 58.0 + 46.0 * np.exp(-((fv - 0.28) / 0.18) ** 2)
    fb_top = 116.0 + 58.0 * np.exp(-((fv - 0.28) / 0.18) ** 2)
    ribs = 0.5 + 0.5 * np.sin(fu * math.pi * 12.0)
    fr = fr_top * (1.0 - is_pale) + (186.0 + 24.0 * ribs) * is_pale
    fg = fg_top * (1.0 - is_pale) + (218.0 + 22.0 * ribs) * is_pale
    fb = fb_top * (1.0 - is_pale) + (240.0 + 14.0 * ribs) * is_pale
    rim_b = np.clip((fv - 0.90) / 0.06, 0.0, 1.0)
    fr = fr * (1.0 - rim_b * 0.78) + 24.0 * (rim_b * 0.78)
    fg = fg * (1.0 - rim_b * 0.78) + 34.0 * (rim_b * 0.78)
    fb = fb * (1.0 - rim_b * 0.78) + 70.0 * (rim_b * 0.78)
    r, g, b = np.where(m_fin, fr, r), np.where(m_fin, fg, g), np.where(m_fin, fb, b)

    m_gem = (xx > 0.57) & (yy > 0.54)
    gx, gy = (xx - 0.77) / 0.15, (yy - 0.73) / 0.15
    gr = np.sqrt(gx * gx + gy * gy)
    spec = np.exp(-((gx + 0.26) ** 2 + (gy + 0.28) ** 2) / 0.13)
    r = np.where(m_gem, np.where(gr > 0.84, 26.0, 62.0 + 193.0 * spec), r)
    g = np.where(m_gem, np.where(gr > 0.84, 40.0, 204.0 + 51.0 * spec), g)
    b = np.where(m_gem, np.where(gr > 0.84, 76.0, 236.0 + 19.0 * spec), b)
    return Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), "RGB")


def paint_outfit_texture(size: int = 512) -> Image.Image:
    S = size * 2
    im = Image.new("RGB", (S, S), (28, 38, 72))
    d = ImageDraw.Draw(im)

    yy, xx = np.mgrid[0:int(0.72 * S), 0:int(0.51 * S)].astype(np.float32) / float(S)
    u_d, v_d = (xx - 0.02) / 0.48, (yy - 0.02) / 0.68
    pleat = 0.5 + 0.5 * np.cos(u_d * math.pi * 24.0)
    pleat_w = np.clip((v_d - 0.30) / 0.40, 0.0, 1.0)
    dr = 26.0 + 12.0 * pleat * pleat_w + 8.0 * (1.0 - v_d)
    dg = 36.0 + 16.0 * pleat * pleat_w + 10.0 * (1.0 - v_d)
    db = 72.0 + 26.0 * pleat * pleat_w + 16.0 * (1.0 - v_d)
    im.paste(Image.fromarray(np.clip(np.stack([dr, dg, db], axis=-1), 0, 255).astype(np.uint8), "RGB"), (0, 0))

    fx = int(0.26 * S)
    d.rectangle([fx - 34, int(0.05 * S), fx + 34, int(0.27 * S)], fill=(238, 240, 245))
    d.rectangle([fx - 20, int(0.14 * S), fx + 20, int(0.26 * S)], fill=(30, 42, 82))
    for gy in (int(0.17 * S), int(0.21 * S), int(0.245 * S)):
        for gx in range(fx - 14, fx + 18, 8):
            d.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=(242, 244, 248))

    y_hem = int(0.675 * S)
    d.rectangle([0, y_hem, int(0.51 * S), int(0.715 * S)], fill=(240, 240, 244))
    d.line([(0, y_hem - 4), (int(0.51 * S), y_hem - 4)], fill=(214, 178, 108), width=4)

    y_emb = int(0.605 * S)
    pts_w1, pts_w2 = [], []
    for px in range(int(0.02 * S), int(0.50 * S), 4):
        ang = (px / float(S)) * math.pi * 24.0
        pts_w1.append((px, int(y_emb + 11 * math.sin(ang))))
        pts_w2.append((px, int(y_emb + 20 + 8 * math.cos(ang * 1.3))))
    d.line(pts_w1, fill=(242, 206, 126), width=5)
    d.line(pts_w2, fill=(216, 178, 102), width=4)
    for px in range(int(0.06 * S), int(0.48 * S), int(0.055 * S)):
        d.ellipse([px - 12, y_emb - 24, px + 12, y_emb - 8], fill=(244, 212, 134))
        d.polygon([(px + 10, y_emb - 16), (px + 22, y_emb - 24), (px + 22, y_emb - 8)], fill=(244, 212, 134))

    d.polygon([(int(0.02 * S), int(0.36 * S)), (int(0.09 * S), int(0.69 * S)), (int(0.075 * S), int(0.69 * S)), (int(0.02 * S), int(0.42 * S))], fill=(240, 240, 246))
    d.polygon([(int(0.50 * S), int(0.36 * S)), (int(0.43 * S), int(0.69 * S)), (int(0.445 * S), int(0.69 * S)), (int(0.50 * S), int(0.42 * S))], fill=(240, 240, 246))

    # Crisp White Ruffled Apron + DeepSeek Spouting Whale Emblem
    ax0, ay0, ax1, ay1 = int(0.52 * S), int(0.02 * S), int(0.98 * S), int(0.54 * S)
    aw, ah = ax1 - ax0, ay1 - ay0
    d.rectangle([ax0 - 8, ay0 - 8, ax1 + 8, ay1 + 8], fill=(246, 244, 242))
    for i in range(16):
        lx = ax0 + int(aw * i / 16.0)
        d.line([(lx, ay0), (lx, ay1)], fill=(230, 232, 238), width=3)
    border_w = int(aw * 0.11)
    d.rounded_rectangle([ax0 + border_w, ay0 + 18, ax1 - border_w, ay1 - border_w], radius=44, fill=(248, 247, 246), outline=(188, 194, 212), width=5)
    for s_i in range(11):
        sc_x, sc_y = ax0 + border_w // 2 + int((aw - border_w) * s_i / 10.0), ay1 - border_w // 2
        d.ellipse([sc_x - 24, sc_y - 22, sc_x + 24, sc_y + 22], fill=(248, 248, 250), outline=(168, 176, 198), width=3)
    for s_i in range(8):
        sc_y = ay0 + 36 + int((ah - border_w - 40) * s_i / 7.0)
        for sx_e in (ax0 + border_w // 2, ax1 - border_w // 2):
            d.ellipse([sx_e - 22, sc_y - 24, sx_e + 22, sc_y + 24], fill=(248, 248, 250), outline=(168, 176, 198), width=3)
    d.rounded_rectangle([ax0 + border_w + 10, ay0 + 26, ax1 - border_w - 10, ay1 - border_w - 10], radius=36, outline=(214, 190, 146), width=3)

    wcx, wcy = (ax0 + ax1) // 2 - 4, ay0 + int(ah * 0.56)
    w_col, w_hi, w_out = (68, 114, 188), (114, 166, 230), (38, 66, 124)
    d.ellipse([wcx - 88, wcy - 54, wcx + 52, wcy + 62], fill=w_col, outline=w_out, width=5)
    d.chord([wcx - 78, wcy - 4, wcx + 36, wcy + 56], start=12, end=172, fill=(182, 216, 246))
    d.polygon([(wcx + 32, wcy + 24), (wcx + 76, wcy + 2), (wcx + 94, wcy - 28), (wcx + 64, wcy - 16), (wcx + 30, wcy - 4)], fill=w_col)
    d.ellipse([wcx + 62, wcy - 50, wcx + 98, wcy - 18], fill=w_col, outline=w_out, width=4)
    d.ellipse([wcx + 80, wcy - 30, wcx + 116, wcy - 2], fill=w_col, outline=w_out, width=4)
    d.ellipse([wcx - 24, wcy + 18, wcx + 16, wcy + 42], fill=w_hi, outline=w_out, width=4)
    d.ellipse([wcx - 56, wcy - 12, wcx - 42, wcy + 2], fill=(22, 36, 74))
    d.ellipse([wcx - 54, wcy - 10, wcx - 49, wcy - 5], fill=(255, 255, 255))
    d.arc([wcx - 78, wcy - 2, wcx - 40, wcy + 30], start=10, end=140, fill=(22, 36, 74), width=5)
    d.ellipse([wcx - 28, wcy - 94, wcx - 10, wcy - 66], fill=(86, 150, 226))
    d.ellipse([wcx - 52, wcy - 88, wcx - 32, wcy - 64], fill=(104, 174, 240))
    d.ellipse([wcx - 6,  wcy - 86, wcx + 12, wcy - 64], fill=(104, 174, 240))

    # Bottom-left: Fluffy Cloud Lace
    ry0 = int(0.72 * S)
    yy_l, xx_l = np.mgrid[0:(S - ry0), 0:int(0.50 * S)].astype(np.float32)
    vl = yy_l / float(max(1, S - ry0 - 1))
    ul = xx_l / float(max(1, int(0.50 * S) - 1))
    soft_fold = 0.5 + 0.5 * np.sin(ul * math.pi * 22.0)
    lr = 250.0 - 24.0 * (vl ** 1.35) - 8.0 * soft_fold * vl
    lg = 249.0 - 20.0 * (vl ** 1.35) - 6.0 * soft_fold * vl
    lb = 248.0 - 10.0 * (vl ** 1.35) - 3.0 * soft_fold * vl
    rim_l = np.clip((vl - 0.93) / 0.07, 0.0, 1.0)
    lr = lr * (1.0 - rim_l * 0.55) + 52.0 * (rim_l * 0.55)
    lg = lg * (1.0 - rim_l * 0.55) + 64.0 * (rim_l * 0.55)
    lb = lb * (1.0 - rim_l * 0.45) + 108.0 * (rim_l * 0.45)
    im.paste(Image.fromarray(np.clip(np.stack([lr, lg, lb], axis=-1), 0, 255).astype(np.uint8), "RGB"), (0, ry0))

    # Bottom-right swatches
    d.rectangle([int(0.52 * S), int(0.56 * S), int(0.73 * S), int(0.75 * S)], fill=(238, 240, 245))
    gx0, gy0, gx1, gy1 = int(0.74 * S), int(0.56 * S), int(0.98 * S), int(0.80 * S)
    d.rectangle([gx0, gy0, gx1, gy1], fill=(56, 178, 232))
    d.polygon([(int(0.86 * S), gy0 + 18), (gx1 - 18, int(0.68 * S)), (int(0.86 * S), gy1 - 18), (gx0 + 18, int(0.68 * S))],
              fill=(132, 234, 255), outline=(235, 252, 255), width=6)
    d.ellipse([int(0.82 * S), int(0.64 * S), int(0.88 * S), int(0.70 * S)], fill=(245, 255, 255))
    d.rectangle([int(0.73 * S), int(0.82 * S), int(0.84 * S), S], fill=(238, 202, 122))
    d.rectangle([int(0.85 * S), int(0.82 * S), S, S], fill=(242, 218, 206))
    d.rectangle([int(0.52 * S), int(0.76 * S), int(0.72 * S), S], fill=(22, 30, 58))
    d.ellipse([int(0.56 * S), int(0.80 * S), int(0.68 * S), int(0.86 * S)], fill=(66, 90, 148))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def paint_tail_texture(size: int = 512) -> Image.Image:
    S = size
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S)
    dorsal = 0.5 + 0.5 * np.cos(xx * 2.0 * math.pi)
    v_t = np.clip(yy / 0.70, 0.0, 1.0)
    row_f = v_t * 16.0
    col_f = xx * 14.0 + 0.5 * (np.floor(row_f) % 2.0)
    lu, lv = (col_f % 1.0) - 0.5, (row_f % 1.0)
    d_cur = np.sqrt((lu * 1.12) ** 2 + ((lv - 0.25) * 0.95) ** 2)
    rim = np.clip(1.0 - np.abs(d_cur - 0.54) / 0.09, 0.0, 1.0)
    shimmer = np.exp(-((d_cur - 0.36) / 0.16) ** 2) * (0.45 + 0.55 * dorsal)
    sr = 18.0 + 36.0 * dorsal + 44.0 * shimmer + 22.0 * v_t
    sg = 44.0 + 82.0 * dorsal + 88.0 * shimmer + 34.0 * v_t
    sb = 98.0 + 96.0 * dorsal + 62.0 * shimmer + 30.0 * v_t
    sr = sr * (1.0 - rim * 0.55) + 14.0 * (rim * 0.55)
    sg = sg * (1.0 - rim * 0.55) + 28.0 * (rim * 0.55)
    sb = sb * (1.0 - rim * 0.55) + 66.0 * (rim * 0.55)

    m_fluke = yy >= 0.70
    fu, fv = xx, np.clip((yy - 0.70) / 0.30, 0.0, 1.0)
    rays = 0.5 + 0.5 * np.sin((fv * 9.0 - fu * 3.5) * math.pi)
    glow_c = np.exp(-((fu - 0.55) / 0.38) ** 2) * (1.0 - 0.35 * fv)
    fr = 28.0 + 52.0 * glow_c + 18.0 * rays
    fg = 84.0 + 98.0 * glow_c + 26.0 * rays
    fb = 158.0 + 82.0 * glow_c + 22.0 * rays
    f_edge = np.clip((np.maximum(1.0 - fv, fv) - 0.88) / 0.12, 0.0, 1.0)
    fr = fr * (1.0 - f_edge * 0.60) + 18.0 * (f_edge * 0.60)
    fg = fg * (1.0 - f_edge * 0.60) + 34.0 * (f_edge * 0.60)
    fb = fb * (1.0 - f_edge * 0.60) + 74.0 * (f_edge * 0.60)
    return Image.fromarray(np.clip(np.stack([np.where(m_fluke, fr, sr), np.where(m_fluke, fg, sg), np.where(m_fluke, fb, sb)], axis=-1), 0, 255).astype(np.uint8), "RGB")


# ===========================================================================
# 2. 高冲击深海/蓝鲸技能 VFX 贴图（全无缝 U 轴滚动 + 专用竖向水柱 + 暗海对比底）
# ===========================================================================
def paint_spell_ring_tex(size: int = 256) -> Image.Image:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    ring_core = np.exp(-((yy - 0.50) / 0.16) ** 2)
    outer_rim = np.exp(-((yy - 0.24) / 0.065) ** 2)
    inner_rim = np.exp(-((yy - 0.76) / 0.065) ** 2)
    wave_glyph = (0.58 + 0.42 * np.sin(xx * math.tau * 8.0)) * np.exp(-((yy - 0.50) / 0.20) ** 2)
    alpha = np.clip(ring_core * 0.68 + outer_rim * 0.82 + inner_rim * 0.78 + wave_glyph * 0.42, 0.0, 1.0)
    v_fade = np.clip(yy / 0.18, 0.0, 1.0) ** 1.4 * np.clip((1.0 - yy) / 0.18, 0.0, 1.0) ** 1.4
    alpha *= v_fade
    r = np.clip(0.24 + 0.56 * outer_rim + 0.30 * ring_core, 0.0, 1.0)
    g = np.clip(0.80 + 0.20 * outer_rim + 0.16 * ring_core, 0.0, 1.0)
    b = np.full_like(r, 1.0)
    return Image.fromarray(np.clip(np.stack([r * alpha, g * alpha, b * alpha, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_bubble_tex(size: int = 128) -> Image.Image:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    dx, dy = (xx - 0.5) * 2.0, (yy - 0.5) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    rim = np.exp(-((rad - 0.68) / 0.15) ** 2)
    core = np.exp(-(rad / 0.46) ** 2) * 0.62
    spec = np.exp(-(((dx + 0.26) ** 2 + (dy + 0.26) ** 2) / 0.05)) * 0.95
    a = np.clip((rim + core + spec) * np.clip((1.0 - rad) / 0.16, 0.0, 1.0), 0.0, 1.0)
    r = np.clip(0.45 + 0.55 * spec, 0.0, 1.0)
    g = np.clip(0.90 + 0.10 * spec, 0.0, 1.0)
    b = np.full_like(r, 1.0)
    return Image.fromarray(np.clip(np.stack([r * a, g * a, b * a, a], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_hydro_stream_tex(size: int = 256) -> Image.Image:
    """100% U-axis seamless scrolling ocean torrent texture (ZERO u_fade!)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size)
    # Periodic along X (U axis) so TXAN scrolling has ZERO dark seam!
    v_dist = np.abs(yy - 0.5) * 2.0
    core = np.exp(-(v_dist / 0.28) ** 2)
    sheath = np.exp(-(v_dist / 0.68) ** 2)
    foam = (
        0.50
        + 0.28 * np.sin(xx * math.tau * 3.0 + yy * math.tau * 2.0)
        + 0.22 * np.cos(xx * math.tau * 6.0 - yy * math.tau * 4.0)
    )
    v_fade = np.clip((1.0 - v_dist) / 0.22, 0.0, 1.0)
    alpha = np.clip((core * 0.95 + sheath * foam * 0.78) * v_fade, 0.0, 1.0)
    r = np.clip(0.20 + 0.80 * core + 0.25 * foam * sheath, 0.0, 1.0)
    g = np.clip(0.76 + 0.24 * core + 0.18 * foam * sheath, 0.0, 1.0)
    b = np.full_like(r, 1.0)
    return Image.fromarray(np.clip(np.stack([r * alpha, g * alpha, b * alpha, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_geyser_plume_tex(size: int = 256) -> Image.Image:
    """Dedicated vertical erupting ocean geyser plume (bottom dense boiling spray -> tapered rising foam crest)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    # v=0 top -> v=1 bottom!
    h_frac = 1.0 - yy  # 0 at ground base -> 1 at top tip
    u_abs = np.abs(xx - 0.5) * 2.0
    # Narrower near top, wider spray skirt at bottom!
    half_w = 0.28 + 0.54 * ((1.0 - h_frac) ** 1.35) + 0.10 * np.sin(h_frac * math.pi * 5.0)
    col_mask = np.clip((half_w - u_abs) / 0.22, 0.0, 1.0)
    streak = 0.62 + 0.38 * np.sin(xx * math.pi * 10.0 + h_frac * 5.0) * np.cos(h_frac * math.pi * 4.0)
    top_fade = np.clip((1.0 - h_frac) / 0.26, 0.0, 1.0)
    bot_fade = np.clip(h_frac / 0.10, 0.0, 1.0)
    core = np.exp(-(u_abs / 0.22) ** 2) * (1.0 - 0.5 * h_frac)
    alpha = np.clip(col_mask * top_fade * bot_fade * (0.65 * streak + 0.55 * core), 0.0, 1.0)
    r = np.clip(0.30 + 0.70 * core + 0.25 * (1.0 - h_frac), 0.0, 1.0)
    g = np.clip(0.82 + 0.18 * core + 0.12 * streak, 0.0, 1.0)
    b = np.full_like(r, 1.0)
    return Image.fromarray(np.clip(np.stack([r * alpha, g * alpha, b * alpha, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_whale_flow_tube_tex(size: int = 512) -> Image.Image:
    """双轴(U/V) 100% 周期无缝深海激流泡沫管体贴图（0 V-边黑缝 / 0 斜条纹，专供 H010 3D 水流管体）。"""
    h = max(128, size // 2)
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, h, endpoint=False, dtype=np.float32)
    U, V = np.meshgrid(u, v)

    rng = np.random.default_rng(7071)
    fbm_sq = np.zeros((h, h), dtype=np.float32)
    amp, tot = 1.0, 0.0
    for oi in range(4):
        sig = max(1.4, (h / 16.0) / (2.0 ** oi))
        lay = gaussian_filter(rng.standard_normal((h, h)).astype(np.float32), sigma=sig, mode="wrap")
        lay = (lay - float(lay.mean())) / (float(lay.std()) or 1.0)
        fbm_sq += lay * amp
        tot += amp
        amp *= 0.55
    fbm_sq = (fbm_sq - float(fbm_sq.min())) / max(1e-6, float(fbm_sq.max() - fbm_sq.min()))
    fbm = np.concatenate([fbm_sq, fbm_sq], axis=1)

    foam1 = 0.5 + 0.5 * np.sin(U * math.tau * 2.0 + V * math.tau * 1.0 + fbm * 3.0)
    foam2 = 0.5 + 0.5 * np.cos(U * math.tau * 4.0 - V * math.tau * 2.0 + fbm * 2.4)
    streak = (foam1 * 0.60 + foam2 * 0.40) ** 1.5
    alpha = np.clip(0.54 + 0.40 * streak + 0.14 * fbm, 0.0, 1.0)
    r = np.clip(0.18 + 0.56 * streak + 0.14 * fbm, 0.0, 1.0)
    g = np.clip(0.74 + 0.24 * streak + 0.12 * foam1, 0.0, 1.0)
    b = np.full_like(U, 1.0)
    arr = np.stack([r, g, b, alpha], axis=-1)
    return Image.fromarray(np.clip(arr * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGBA")


def paint_vortex_pit_tex(size: int = 256) -> Image.Image:
    """Dark abyssal ocean whirlpool pit (Blend 2 contrast under-layer) with strict 0-alpha margin before rad=0.88."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    dx, dy = (xx - 0.5) * 2.0, (yy - 0.5) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    # Smooth spiral dampening at dead center (rad < 0.16) to eliminate center pinch!
    c_smooth = np.clip(rad / 0.18, 0.0, 1.0)
    spiral = 0.5 + 0.5 * np.sin(ang * 4.0 - rad * 10.5) * c_smooth
    # Strictly reaches alpha=0 by rad=0.88 -> ZERO clipped square rim!
    edge = np.clip((0.88 - rad) / 0.24, 0.0, 1.0) ** 1.4
    alpha = np.clip((0.88 * np.exp(-(rad / 0.58) ** 2) + 0.52 * spiral) * edge, 0.0, 0.94)
    r = np.clip(0.03 + 0.10 * spiral * (1.0 - rad * 0.7), 0.0, 1.0)
    g = np.clip(0.11 + 0.30 * spiral * (1.0 - rad * 0.7), 0.0, 1.0)
    b = np.clip(0.30 + 0.46 * spiral * (1.0 - rad * 0.7), 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([r, g, b, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_tide_ripple_tex(size: int = 256) -> Image.Image:
    """Crisp concentric expanding ocean shock-wave ripples with silky zero-alpha outer feather before rad=0.84."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    dx, dy = (xx - 0.5) * 2.0, (yy - 0.5) * 2.0
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    w1 = np.exp(-((rad - 0.60) / 0.072) ** 2)
    w2 = np.exp(-((rad - 0.36) / 0.068) ** 2) * 0.82
    eye = np.exp(-(rad / 0.15) ** 2) * 0.55
    foam = 0.80 + 0.20 * np.sin(ang * 10.0 + rad * 5.0) * np.clip(rad / 0.18, 0.0, 1.0)
    edge = np.clip((0.84 - rad) / 0.22, 0.0, 1.0) ** 1.8
    alpha = np.clip((w1 + w2 + eye) * foam * edge, 0.0, 1.0)
    r = np.clip(0.36 + 0.52 * np.maximum(w1, eye), 0.0, 1.0)
    g = np.clip(0.86 + 0.14 * np.maximum(w1, eye), 0.0, 1.0)
    b = np.full_like(r, 1.0)
    return Image.fromarray(np.clip(np.stack([r * alpha, g * alpha, b * alpha, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def paint_spirit_whale_tex(size: int = 256) -> Image.Image:
    """DeepSeek Blue Whale 3D body texture: rich royal sapphire dorsal back -> cyan rune band -> icy sky-blue belly."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / float(size - 1)
    # yy=0 dorsal back, yy=1 ventral belly
    belly = np.clip((yy - 0.50) / 0.34, 0.0, 1.0)
    dorsal = 1.0 - belly
    pleats = (0.5 + 0.5 * np.sin(xx * math.tau * 7.0)) * belly * 0.14
    rune = np.exp(-((yy - 0.48) / 0.055) ** 2) * (0.55 + 0.45 * np.cos(xx * math.tau * 5.0))
    dorsal_wave = np.exp(-((yy - 0.22) / 0.12) ** 2) * (0.5 + 0.5 * np.sin(xx * math.tau * 4.0)) * 0.18
    r = np.clip(0.07 + 0.44 * belly + 0.34 * rune + 0.10 * dorsal_wave, 0.0, 0.88)
    g = np.clip(0.28 + 0.54 * belly + 0.44 * rune + 0.22 * dorsal_wave + pleats, 0.0, 0.96)
    b = np.clip(0.76 + 0.24 * belly + 0.20 * rune + 0.14 * dorsal, 0.0, 1.00)
    alpha = np.clip(0.92 + 0.08 * rune, 0.0, 1.0)
    return Image.fromarray(np.clip(np.stack([r, g, b, alpha], axis=-1) * 255.0, 0, 255).astype(np.uint8), "RGBA")


def make_strip_ring_xy(r_in: float, r_out: float, z_in: float, z_out: float, segs: int = 36, u_reps: float = 2.0) -> Mesh:
    """Annular/flared ring with seamless circumferential U and radial/vertical V (0..1) so strip textures never clip or stripe."""
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for i in range(segs + 1):
        a = (i / float(segs)) * math.tau
        ca, sa = math.cos(a), math.sin(a)
        verts.append((ca * r_in, sa * r_in, z_in))
        verts.append((ca * r_out, sa * r_out, z_out))
    for i in range(segs):
        i0 = i * 2
        u0 = (i / float(segs)) * u_reps
        u1 = ((i + 1) / float(segs)) * u_reps
        faces.append((i0, i0 + 1, i0 + 3, i0 + 2))
        fuvs.append([(u0, 0.98), (u0, 0.02), (u1, 0.02), (u1, 0.98)])
    return verts, faces, fuvs


def paint_portrait_bg(size: int = 256) -> Image.Image:
    """2x supersampled dreamy deep-ocean backdrop with silky anti-aliased bokeh bubbles."""
    S = size * 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / float(S - 1)
    r = 16.0 + 52.0 * ((1.0 - yy) ** 1.4)
    g = 46.0 + 122.0 * ((1.0 - yy) ** 1.2)
    b = 108.0 + 126.0 * ((1.0 - yy) ** 0.9)
    ray = (0.5 + 0.5 * np.sin((xx * 3.8 + yy * 1.4) * math.pi)) ** 3.0 * (1.0 - yy * 0.7)
    im = Image.fromarray(np.clip(np.stack([r + ray * 26, g + ray * 42, b + ray * 44], axis=-1), 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im, "RGBA")
    for bx, by, br in [(72, 96, 24), (424, 124, 30), (380, 396, 20), (108, 368, 26), (256, 64, 16), (448, 268, 18)]:
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=(175, 236, 255, 44), outline=(218, 248, 255, 130), width=4)
        d.ellipse([bx - br // 2, by - br // 2, bx - br // 6, by - br // 6], fill=(245, 255, 255, 140))
    return im.filter(ImageFilter.GaussianBlur(radius=0.8)).resize((size, size), Image.Resampling.LANCZOS)


# ===========================================================================
# 3. 3D 巨型幻影蓝鲸几何体（圆润跃浪弧脊 + 流畅弯曲 3D 胸鳍与双叶鲸尾，零直角面片！）
# ===========================================================================
def _make_curved_fin_blade(
    spine_pts: Sequence[Vec3],
    chord_vecs: Sequence[Vec3],
    thick_vals: Sequence[float],
    *,
    u_span: Tuple[float, float] = (0.20, 0.92),
    v_span: Tuple[float, float] = (0.25, 0.85),
) -> Mesh:
    """Build a smooth multi-station tapered 3D airfoil fin blade (zero flat rectangular slabs!)."""
    n_s = len(spine_pts) - 1
    n_c = 4
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    u0, u1 = u_span
    v0, v1 = v_span

    # Build top & bottom curved airfoil surfaces sharing leading/trailing edges
    top_idx: List[List[int]] = []
    bot_idx: List[List[int]] = []
    for i in range(n_s + 1):
        p = spine_pts[i]
        cv = chord_vecs[i]
        th = thick_vals[i]
        # Approximate normal perpendicular to span & chord
        sp_next = spine_pts[min(n_s, i + 1)]
        sp_prev = spine_pts[max(0, i - 1)]
        tx, ty, tz = sp_next[0] - sp_prev[0], sp_next[1] - sp_prev[1], sp_next[2] - sp_prev[2]
        nx = ty * cv[2] - tz * cv[1]
        ny = tz * cv[0] - tx * cv[2]
        nz = tx * cv[1] - ty * cv[0]
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / ln, ny / ln, nz / ln

        t_row, b_row = [], []
        for j in range(n_c + 1):
            w = j / float(n_c)
            arch = math.sin(w * math.pi) ** 0.65
            bx = p[0] + cv[0] * w
            by = p[1] + cv[1] * w
            bz = p[2] + cv[2] * w
            if j == 0 or j == n_c:
                idx = len(verts)
                verts.append((bx, by, bz))
                t_row.append(idx)
                b_row.append(idx)
            else:
                it = len(verts)
                verts.append((bx + nx * th * arch, by + ny * th * arch, bz + nz * th * arch))
                ib = len(verts)
                verts.append((bx - nx * th * arch, by - ny * th * arch, bz - nz * th * arch))
                t_row.append(it)
                b_row.append(ib)
        top_idx.append(t_row)
        bot_idx.append(b_row)

    for i in range(n_s):
        ua = u0 + (u1 - u0) * (i / float(n_s))
        ub = u0 + (u1 - u0) * ((i + 1) / float(n_s))
        for j in range(n_c):
            va = v0 + (v1 - v0) * (j / float(n_c))
            vb = v0 + (v1 - v0) * ((j + 1) / float(n_c))
            faces.append((top_idx[i][j], top_idx[i + 1][j], top_idx[i + 1][j + 1], top_idx[i][j + 1]))
            fuvs.append([(ua, va), (ub, va), (ub, vb), (ua, vb)])
            faces.append((bot_idx[i][j], bot_idx[i][j + 1], bot_idx[i + 1][j + 1], bot_idx[i + 1][j]))
            fuvs.append([(ua, va), (ua, vb), (ub, vb), (ub, va)])
    return verts, faces, fuvs


def make_spirit_whale_mesh(scale: float = 1.0) -> Mesh:
    """Build a silky smooth, dynamically arched breaching 3D DeepSeek Blue Whale (12 smooth body stations
    + sculpted curved pectoral flippers + organic twin-lobed curved whale tail flukes!)."""
    # 12 smooth arched spine stations forming a graceful breaching leap curve!
    spine = [
        ( 156.0, -34.0,  6.0,  7.0),   # Smooth rounded whale snout tip
        ( 142.0, -14.0, 32.0, 34.0),   # Cute plump DeepSeek whale brow
        ( 116.0,  10.0, 52.0, 54.0),   # Broad forehead
        (  80.0,  30.0, 60.0, 58.0),   # Full chest arch
        (  38.0,  42.0, 58.0, 55.0),   # Upper breaching arch peak!
        (  -6.0,  44.0, 52.0, 48.0),   # Mid back
        ( -48.0,  36.0, 42.0, 38.0),   # Tapering rear torso
        ( -86.0,  20.0, 30.0, 27.0),   # Rear slope
        (-118.0,  -2.0, 20.0, 18.0),   # Tail peduncle upper
        (-146.0, -26.0, 12.0, 11.0),   # Tail peduncle narrow
        (-168.0, -48.0,  7.5,  6.5),   # Fluke root
    ]
    n_seg = 18
    verts: List[Vec3] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []

    for i, (sx, sz, ry, rz) in enumerate(spine):
        # Compute spine tangent tilt so cross-sections stay perpendicular to the breaching arch!
        s_prev = spine[max(0, i - 1)]
        s_next = spine[min(len(spine) - 1, i + 1)]
        dx_s, dz_s = s_next[0] - s_prev[0], s_next[1] - s_prev[1]
        pitch = math.atan2(dz_s, dx_s)  # tangent angle in X-Z
        # Normal perpendicular to spine in X-Z plane pointing dorsal (+Z when pitch=0)
        nx_d, nz_d = -math.sin(pitch), math.cos(pitch)
        for j in range(n_seg + 1):
            a = j / float(n_seg) * math.tau
            ca, sa = math.cos(a), math.sin(a)
            vx = (sx + nx_d * ca * rz) * scale
            vy = (sa * ry) * scale
            vz = (sz + nz_d * ca * rz) * scale
            verts.append((vx, vy, vz))
    stride = n_seg + 1
    for i in range(len(spine) - 1):
        u0, u1 = i / float(len(spine) - 1), (i + 1) / float(len(spine) - 1)
        for j in range(n_seg):
            vt0 = 1.0 - abs(j / float(n_seg) - 0.5) * 2.0
            vt1 = 1.0 - abs((j + 1) / float(n_seg) - 0.5) * 2.0
            i0 = i * stride + j
            faces.append((i0, i0 + stride, i0 + stride + 1, i0 + 1))
            fuvs.append([(u0, vt0), (u1, vt0), (u1, vt1), (u0, vt1)])

    nose_i = len(verts)
    verts.append((162.0 * scale, 0.0, -40.0 * scale))
    for j in range(n_seg):
        faces.append((nose_i, j, j + 1))
        fuvs.append([(0.0, 0.5), (0.04, 0.3), (0.04, 0.7)])

    parts: List[Mesh] = [(verts, faces, fuvs)]

    # Sculpted curved swept 3D pectoral flippers (Left & Right, ZERO rectangular slabs!)
    for side in (-1.0, 1.0):
        f_spine = [
            ( 68.0 * scale, side * 42.0 * scale,  6.0 * scale),
            ( 46.0 * scale, side * 78.0 * scale, -8.0 * scale),
            ( 16.0 * scale, side * 112.0 * scale,-22.0 * scale),
            (-14.0 * scale, side * 130.0 * scale,-30.0 * scale),
            (-32.0 * scale, side * 124.0 * scale,-32.0 * scale),
        ]
        f_chords = [
            (-48.0 * scale, side *  2.0 * scale,  2.0 * scale),
            (-42.0 * scale, side * -6.0 * scale,  0.0 * scale),
            (-30.0 * scale, side * -12.0 * scale, -2.0 * scale),
            (-16.0 * scale, side * -10.0 * scale, -2.0 * scale),
            ( -4.0 * scale, side * -4.0 * scale, -1.0 * scale),
        ]
        f_thick = [6.5 * scale, 5.2 * scale, 3.6 * scale, 2.0 * scale, 0.6 * scale]
        parts.append(_make_curved_fin_blade(f_spine, f_chords, f_thick, u_span=(0.25, 0.65), v_span=(0.35, 0.90)))

    # Sculpted curved twin-lobed whale tail flukes (organic crescent dolphin/whale silhouette!)
    for side in (-1.0, 1.0):
        t_spine = [
            (-164.0 * scale, side *  5.0 * scale, -45.0 * scale),
            (-176.0 * scale, side * 34.0 * scale, -54.0 * scale),
            (-192.0 * scale, side * 68.0 * scale, -64.0 * scale),
            (-212.0 * scale, side * 94.0 * scale, -74.0 * scale),
            (-224.0 * scale, side * 102.0 * scale,-78.0 * scale),
        ]
        t_chords = [
            (-22.0 * scale, side * -2.0 * scale, -16.0 * scale),
            (-28.0 * scale, side * -10.0 * scale,-18.0 * scale),
            (-24.0 * scale, side * -18.0 * scale,-15.0 * scale),
            (-14.0 * scale, side * -14.0 * scale, -8.0 * scale),
            ( -4.0 * scale, side * -4.0 * scale,  -2.0 * scale),
        ]
        t_thick = [5.0 * scale, 4.2 * scale, 3.0 * scale, 1.8 * scale, 0.5 * scale]
        parts.append(_make_curved_fin_blade(t_spine, t_chords, t_thick, u_span=(0.68, 0.98), v_span=(0.22, 0.85)))

    return bam.merge_meshes(parts)


# ===========================================================================
# 4. 6 套高冲击深海/蓝鲸技能 VFX（全 AddAlpha 4 + 暗海 Blend 2 对比底）
# ===========================================================================
VFX_TEXS = [
    r"dafeiyu\textures\WhaleVortexPit.blp",   # 0 Blend 暗海深渊漩涡底盘
    r"dafeiyu\textures\WhaleStreamTex.blp",   # 1 AddAlpha 无缝滚动高压水流
    r"dafeiyu\textures\DafeiyuSpellFx.blp",   # 2 AddAlpha 深海蓝鲸符文光环
    r"dafeiyu\textures\DafeiyuBubble.blp",    # 3 AddAlpha 深海气泡水珠粒子
    r"dafeiyu\textures\WhalePlumeTex.blp",    # 4 AddAlpha 专用竖向冲天沸腾水柱
    r"dafeiyu\textures\WhaleTideRipple.blp",  # 5 AddAlpha 水平同心扩张潮汐波纹
    r"dafeiyu\textures\WhaleSpiritTex.blp",   # 6 AddAlpha 发光巨鲸幻影贴图
    r"dafeiyu\textures\WhaleFlowTube.blp",    # 7 Dual-axis seamless hydro tube flow
]


def build_dafeiyu_vfx_specs() -> List[Tuple[str, dict, float]]:
    specs: List[Tuple[str, dict, float]] = []

    # 1) WhaleBubbleBolt (普攻：2.5x 圆润发光水泡彗星 + 暗蓝对比核心 + 柔羽水尾，零尖针/零硬三角)
    specs.append(("dafeiyu/models/WhaleBubbleBolt.mdx", {
        "name": "WhaleBubbleBolt",
        "bounds_radius": 180.0,
        "preview_ortho": 150.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 150, 950, False), ("Death", 980, 1220, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 0.86), (950, 0.86), (1220, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 1.00), (950, 1.00), (1220, 0.0)]},
            {"tex_id": 7, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 0.94), (950, 0.94), (1220, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.92},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "OrbSpin", "parent": 0, "pivot": (0, 0, 0), "rot": bam.make_spin_keys_x(0, 1100, 1.0)},
            {"name": "TailBob", "parent": 0, "pivot": (-10, 0, 0), "trn": [(0, 0, 0, 0), (300, -4, 6, 4), (600, 0, -6, -4), (950, 0, 0, 0)]},
        ],
        "geosets": [
            # 0: Blend 深海蓝对比圆核，确保白昼草地高对比清晰可见！
            {"geo": bam.make_ellipsoid((6.0, 0.0, 0.0), (32.0, 26.0, 26.0), (0.15, 0.15, 0.85, 0.85), stacks=10, slices=14), "material_id": 0, "bone_id": 0},
            # 1: AddAlpha 饱满晶莹发光水泡球 + 外晕
            {"geo": bam.merge_meshes([
                bam.make_ellipsoid((10.0, 0.0, 0.0), (36.0, 30.0, 30.0), (0.08, 0.08, 0.92, 0.92), stacks=10, slices=14),
                bam.make_ellipsoid((-36.0, 10.0, 8.0), (16.0, 16.0, 16.0), (0.08, 0.08, 0.92, 0.92), stacks=8, slices=10),
                bam.make_ellipsoid((-62.0, -8.0, -6.0), (12.0, 12.0, 12.0), (0.08, 0.08, 0.92, 0.92), stacks=8, slices=10),
            ]), "material_id": 1, "bone_id": 0},
            # 2: AddAlpha 连续曲线无缝流线水滴尾迹（16 段细分平滑收圆，0 台阶/0 黑缝！）
            {"geo": bam.make_profiled_tube_x(-102.0, 42.0, lambda u: 1.5 + 22.5 * (math.sin(u * math.pi) ** 0.56), segs=22, length_segs=16, twist_deg=65.0, u_reps=1.4), "material_id": 2, "bone_id": 0},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.10, 0.32, 0.80), "alpha": [(0, 0.0), (100, 0.86), (950, 0.86), (1220, 0.0)]},
            {"geoset_id": 1, "color": (0.38, 0.86, 1.00), "alpha": [(0, 0.0), (100, 0.78), (950, 0.78), (1220, 0.0)]},
            {"geoset_id": 2, "color": (0.32, 0.86, 1.00), "alpha": [(0, 0.0), (100, 0.86), (950, 0.86), (1220, 0.0)]},
        ],
        "ribbons": [
            {"name": "HydroTail", "parent": 2, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.92, "life": 0.26, "rate": 28, "material_id": 3, "color": (0.38, 0.90, 1.0), "visibility": [(0, 1), (950, 1), (980, 0)]},
        ],
        "emitters": [
            {"name": "BoltBubbles", "parent": 0, "pivot": (-14, 0, 0), "tex_id": 3, "head_or_tail": "Head", "speed": 75, "lat": 120, "grav": 0, "life": 0.42, "rate": [(0, 26), (950, 26), (980, 0)], "l": 20, "w": 20, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.94, 1.0), "c3": (0.18, 0.58, 1.0), "alpha": (255, 200, 0), "scale": (18, 14, 5)},
        ],
    }, 500.0))

    # 2) WhaleHydroJet (Q 涌泉激流：沿 +X 620 码，两端圆滑水花封口 + 饱满深蓝对比底鞘 + 粗壮螺旋水带)
    specs.append(("dafeiyu/models/WhaleHydroJet.mdx", {
        "name": "WhaleHydroJet",
        "bounds_radius": 680.0,
        "preview_ortho": 350.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 150, 480, False), ("Death", 510, 760, True)],
        "textures": VFX_TEXS,
        "tex_anims": [[(0, 0.0, 0.0, 0.0), (760, -3.6, 0.0, 0.0)]],
        "materials": [
            {"tex_id": 7, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": [(0, 0.0), (80, 0.62), (460, 0.52), (760, 0.0)]},
            {"tex_id": 7, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "tex_anim_id": 0, "alpha": [(0, 0.0), (80, 0.96), (460, 0.86), (760, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 0.98), (460, 0.85), (760, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.94},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "JetAxis", "parent": 0, "pivot": (0, 0, 0), "scl": [(0, 0.25, 1.25, 1.25), (110, 1.0, 1.0, 1.0), (480, 1.04, 0.85, 0.85), (760, 1.08, 0.12, 0.12)]},
            {"name": "JetHelixA", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_beam_helix_keys(0, 280, 26.0, 585.0, 36.0, turns=1.8, phase_deg=0.0)},
            {"name": "JetHelixB", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_beam_helix_keys(0, 280, 26.0, 585.0, 36.0, turns=1.8, phase_deg=180.0)},
        ],
        "geosets": [
            # 0: Blend 一体成形流线深海对比底鞘（严格 0..620，24 环向 x 16 轴向无缝！）
            {"geo": bam.make_profiled_tube_x(0.0, 620.0, lambda u: 2.0 + 48.0 * (math.sin(u * math.pi) ** 0.44), segs=24, length_segs=16, twist_deg=-90.0, u_reps=2.0), "material_id": 0, "bone_id": 1},
            # 1: AddAlpha 炽亮高压激流柱核心
            {"geo": bam.make_profiled_tube_x(4.0, 618.0, lambda u: 1.5 + 32.0 * (math.sin(u * math.pi) ** 0.44), segs=24, length_segs=16, twist_deg=120.0, u_reps=2.5), "material_id": 1, "bone_id": 1},
            # 2: AddAlpha 炮口与矛尖柔和发光气泡团封口
            {"geo": bam.merge_meshes([
                bam.make_ellipsoid((26.0, 0.0, 0.0), (34.0, 42.0, 42.0), (0.08, 0.08, 0.92, 0.92), stacks=8, slices=12),
                bam.make_ellipsoid((585.0, 0.0, 0.0), (42.0, 34.0, 34.0), (0.08, 0.08, 0.92, 0.92), stacks=8, slices=12),
            ]), "material_id": 2, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (0.06, 0.22, 0.68), "alpha": [(0, 0.0), (80, 0.68), (480, 0.56), (760, 0.0)]},
            {"geoset_id": 1, "color": (0.32, 0.88, 1.00), "alpha": [(0, 0.0), (80, 0.94), (480, 0.86), (760, 0.0)]},
            {"geoset_id": 2, "color": (0.50, 0.94, 1.00), "alpha": [(0, 0.0), (80, 0.90), (480, 0.78), (760, 0.0)]},
        ],
        "ribbons": [
            {"name": "JetRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 22, "height_below": 22, "alpha": 0.94, "life": 0.24, "rate": 32, "material_id": 3, "color": (0.48, 0.94, 1.0), "visibility": [(0, 1), (260, 1), (290, 0)]},
            {"name": "JetRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 20, "height_below": 20, "alpha": 0.90, "life": 0.24, "rate": 32, "material_id": 3, "color": (0.85, 0.98, 1.0), "visibility": [(0, 1), (260, 1), (290, 0)]},
        ],
        "emitters": [
            {"name": "JetSpray", "parent": 2, "pivot": (0, 0, 0), "tex_id": 3, "head_or_tail": "Head", "speed": 180, "lat": 75, "grav": 60, "life": 0.44, "rate": [(0, 44), (240, 24), (300, 0)], "l": 24, "w": 24, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.94, 1.0), "c3": (0.18, 0.58, 1.0), "alpha": (255, 210, 0), "scale": (22, 16, 6)},
        ],
    }, 240.0))

    # 3) WhaleVortexRing (W 思维漩涡：白昼高对比暗海漩涡底 + 无裁边发光同心波纹与深海符文环)
    specs.append(("dafeiyu/models/WhaleVortexRing.mdx", {
        "name": "WhaleVortexRing",
        "bounds_radius": 400.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 180, True), ("Stand", 200, 1000, False), ("Death", 1040, 1340, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.92), (1000, 0.92), (1340, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.98), (1000, 0.98), (1340, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (140, 0.98), (1000, 0.98), (1340, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": 0.94},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "VortexSpin", "parent": 0, "pivot": (0, 0, 12), "rot": bam.make_spin_keys_z(200, 1000, -1.0), "scl": [(0, 0.25), (180, 1.0), (200, 1.0), (600, 1.06), (1000, 1.0), (1340, 1.22)]},
            {"name": "OrbA", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(200, 1000, 165.0, 18.0, 56.0, turns=1.0, phase_deg=0.0)},
            {"name": "OrbB", "parent": 0, "pivot": (0, 0, 0), "trn": bam.make_orbit_keys(200, 1000, 165.0, 18.0, 56.0, turns=1.0, phase_deg=180.0)},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-220, -220, 6), (220, -220, 6), (220, 220, 6), (-220, 220, 6)), "material_id": 0, "bone_id": 1},
            {"geo": bam.make_quad_panel((-212, -212, 13), (212, -212, 13), (212, 212, 13), (-212, 212, 13)), "material_id": 2, "bone_id": 1},
            {"geo": make_strip_ring_xy(98.0, 182.0, 16.0, 44.0, segs=36, u_reps=2.0), "material_id": 1, "bone_id": 1},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (140, 0.92), (1000, 0.92), (1340, 0.0)]},
            {"geoset_id": 1, "color": (0.52, 0.95, 1.00), "alpha": [(0, 0.0), (140, 0.98), (1000, 0.98), (1340, 0.0)]},
            {"geoset_id": 2, "color": (0.68, 0.97, 1.00), "alpha": [(0, 0.0), (140, 0.98), (1000, 0.98), (1340, 0.0)]},
        ],
        "ribbons": [
            {"name": "VortexRibA", "parent": 2, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.92, "life": 0.28, "rate": 32, "material_id": 3, "color": (0.42, 0.92, 1.0), "visibility": [(0, 0), (220, 1), (920, 1), (940, 0)]},
            {"name": "VortexRibB", "parent": 3, "pivot": (0, 0, 0), "height_above": 18, "height_below": 18, "alpha": 0.92, "life": 0.28, "rate": 32, "material_id": 3, "color": (0.80, 0.98, 1.0), "visibility": [(0, 0), (220, 1), (920, 1), (940, 0)]},
        ],
        "emitters": [
            {"name": "VortexBubbles", "parent": 0, "pivot": (0, 0, 22), "tex_id": 3, "head_or_tail": "Head", "speed": 200, "lat": 65, "grav": -65, "life": 0.62, "rate": [(0, 42), (1000, 38), (1060, 0)], "l": 140, "w": 140, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.94, 1.0), "c3": (0.18, 0.56, 1.0), "alpha": (250, 200, 0), "scale": (20, 15, 6)},
        ],
    }, 520.0))

    # 4) WhaleGeyserPlume (W 引爆 / R 砸地：暗蓝底衬 + 冲天沸腾水柱 + 柔和圆润飞溅水泡，彻底消除细针碎刺！)
    specs.append(("dafeiyu/models/WhaleGeyserPlume.mdx", {
        "name": "WhaleGeyserPlume",
        "bounds_radius": 420.0,
        "preview_ortho": 295.0,
        "sequences": [("Birth", 0, 120, True), ("Stand", 150, 900, False), ("Death", 930, 1200, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (100, 0.94), (900, 0.80), (1200, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (90, 1.00), (880, 0.94), (1200, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (90, 0.98), (900, 0.35), (1200, 0.0)]},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "GeyserCol", "parent": 0, "pivot": (0, 0, 10),
             "rot": [(150, 0, 0, 0), (525, 0, 0, 120), (900, 0, 0, 240)],
             "scl": [(0, 0.35, 0.35, 0.15), (140, 1.15, 1.15, 1.25), (520, 1.08, 1.08, 1.08), (900, 0.95, 0.95, 0.80), (1200, 0.25, 0.25, 0.12)]},
            {"name": "RippleA", "parent": 0, "pivot": (0, 0, 12), "scl": [(0, 0.30), (150, 0.58), (900, 1.85), (1200, 2.05)]},
            {"name": "RippleB", "parent": 0, "pivot": (0, 0, 13), "scl": [(0, 0.20), (420, 0.45), (1050, 1.80), (1200, 2.00)]},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-210, -210, 6), (210, -210, 6), (210, 210, 6), (-210, 210, 6)), "material_id": 0, "bone_id": 0},
            {"geo": bam.merge_meshes([
                bam.make_crossed_planes(235.0, 265.0, 130.0, planes=4),
                bam.make_crossed_planes(185.0, 175.0, 76.0, planes=3),
            ]), "material_id": 1, "bone_id": 1},
            {"geo": bam.make_quad_panel((-185, -185, 12), (185, -185, 12), (185, 185, 12), (-185, 185, 12)), "material_id": 2, "bone_id": 2},
            {"geo": bam.make_quad_panel((-185, -185, 14), (185, -185, 14), (185, 185, 14), (-185, 185, 14)), "material_id": 2, "bone_id": 3},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (100, 0.94), (900, 0.80), (1200, 0.0)]},
            {"geoset_id": 1, "color": (0.76, 0.97, 1.00), "alpha": [(0, 0.0), (90, 1.00), (880, 0.94), (1200, 0.0)]},
            {"geoset_id": 2, "color": (0.50, 0.95, 1.00), "alpha": [(0, 0.0), (120, 0.98), (850, 0.25), (1200, 0.0)]},
            {"geoset_id": 3, "color": (0.82, 0.98, 1.00), "alpha": [(0, 0.0), (420, 0.96), (1050, 0.22), (1200, 0.0)]},
        ],
        "emitters": [
            {"name": "GeyserWaveQuad", "parent": 0, "pivot": (0, 0, 15), "tex_id": 5, "xy_quad": True, "speed": 10, "lat": 20, "grav": 0, "life": 0.55, "rate": [(0, 0), (80, 6), (820, 6), (880, 0)], "l": 16, "w": 16, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.94, 1.0), "c3": (0.16, 0.56, 1.0), "alpha": (250, 185, 0), "scale": (105, 250, 345)},
            {"name": "GeyserDroplets", "parent": 0, "pivot": (0, 0, 36), "tex_id": 3, "head_or_tail": "Head", "speed": 360, "lat": 62, "grav": 340, "life": 0.58, "rate": [(0, 0), (80, 48), (820, 36), (880, 0)], "l": 70, "w": 70, "c1": (1.0, 1.0, 1.0), "c2": (0.48, 0.95, 1.0), "c3": (0.18, 0.58, 1.0), "alpha": (255, 220, 0), "scale": (24, 18, 8)},
        ],
    }, 360.0))

    # 5) WhaleTideSplash (E 潜跃 / Q 溅射：高对比暗海浪底 + 饱满沸腾水冠 + 清亮双层潮汐浪环，白昼清晰夺目！)
    specs.append(("dafeiyu/models/WhaleTideSplash.mdx", {
        "name": "WhaleTideSplash",
        "bounds_radius": 320.0,
        "preview_ortho": 245.0,
        "sequences": [("Birth", 0, 100, True), ("Stand", 120, 480, False), ("Death", 500, 740, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (80, 0.94), (480, 0.78), (740, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (70, 1.00), (460, 0.65), (740, 0.0)]},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (70, 1.00), (440, 0.72), (740, 0.0)]},
            {"tex_id": 3, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (70, 0.92), (440, 0.58), (740, 0.0)]},
            {"tex_id": 1, "filter_mode": "AddAlpha", "unshaded": True, "two_sided": True, "no_depth_set": True, "alpha": [(0, 0.0), (70, 0.88), (440, 0.56), (740, 0.0)]},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "SplashRing", "parent": 0, "pivot": (0, 0, 10), "scl": [(0, 0.35), (140, 1.08), (500, 1.55), (740, 1.78)]},
            {"name": "SplashCrown", "parent": 0, "pivot": (0, 0, 10), "scl": [(0, 0.40, 0.40, 0.25), (140, 1.18, 1.18, 1.22), (480, 1.32, 1.32, 0.78), (740, 1.42, 1.42, 0.16)]},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-195, -195, 5), (195, -195, 5), (195, 195, 5), (-195, 195, 5)), "material_id": 0, "bone_id": 0},
            {"geo": bam.make_quad_panel((-185, -185, 12), (185, -185, 12), (185, 185, 12), (-185, 185, 12)), "material_id": 1, "bone_id": 1},
            # 饱满多层水花冠（纯竖向贴图）
            {"geo": bam.make_crossed_planes(190.0, 165.0, 76.0, planes=4), "material_id": 2, "bone_id": 2},
            # 6 颗环绕跃起晶莹大水珠
            {"geo": bam.merge_meshes([
                bam.make_ellipsoid((math.cos(a) * 115.0, math.sin(a) * 115.0, 58.0 + (idx % 2) * 24.0), (16.0, 16.0, 18.0), (0.08, 0.08, 0.92, 0.92), stacks=6, slices=8)
                for idx, a in enumerate([k * math.tau / 6.0 for k in range(6)])
            ]), "material_id": 3, "bone_id": 2},
            # 外翻浪裙改用无缝带状 UV（v=0 顶边与 v=1 底边均严格羽化归零，零硬切顶边！）
            {"geo": make_strip_ring_xy(60.0, 148.0, 12.0, 74.0, segs=32, u_reps=3.0), "material_id": 4, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (80, 0.94), (480, 0.78), (740, 0.0)]},
            {"geoset_id": 1, "color": (0.48, 0.94, 1.00), "alpha": [(0, 0.0), (70, 0.96), (480, 0.60), (740, 0.0)]},
            {"geoset_id": 2, "color": (0.72, 0.96, 1.00), "alpha": [(0, 0.0), (70, 0.96), (440, 0.66), (740, 0.0)]},
            {"geoset_id": 3, "color": (0.64, 0.94, 1.00), "alpha": [(0, 0.0), (70, 0.90), (440, 0.56), (740, 0.0)]},
            {"geoset_id": 4, "color": (0.44, 0.90, 1.00), "alpha": [(0, 0.0), (70, 0.84), (440, 0.52), (740, 0.0)]},
        ],
        "emitters": [
            {"name": "SplashDrops", "parent": 0, "pivot": (0, 0, 26), "tex_id": 3, "head_or_tail": "Head", "speed": 260, "lat": 72, "grav": 260, "life": 0.48, "squirt": True, "rate": [(0, 28), (70, 0)], "l": 65, "w": 65, "c1": (1.0, 1.0, 1.0), "c2": (0.52, 0.96, 1.0), "c3": (0.18, 0.58, 1.0), "alpha": (255, 210, 0), "scale": (22, 16, 6)},
        ],
    }, 220.0))

    # 6) WhaleSpiritUlt (R 巨鲸吞海：12段弧形跃浪 3D 发光蓝鲸 + 流线弧形胸鳍/尾鳍 + 暗海对比漩涡，零直角板/零杂刺！)
    whale_core_mesh = make_spirit_whale_mesh(scale=1.08)
    whale_glow_mesh = make_spirit_whale_mesh(scale=1.16)
    specs.append(("dafeiyu/models/WhaleSpiritUlt.mdx", {
        "name": "WhaleSpiritUlt",
        "bounds_radius": 520.0,
        "preview_ortho": 320.0,
        "sequences": [("Birth", 0, 180, True), ("Stand", 200, 1650, False), ("Death", 1680, 2050, True)],
        "textures": VFX_TEXS,
        "materials": [
            {"tex_id": 0, "filter_mode": "Blend",    "unshaded": True,  "two_sided": True,  "no_depth_set": True,  "alpha": [(0, 0.0), (150, 0.94), (1650, 0.90), (2050, 0.0)]},
            {"tex_id": 6, "filter_mode": "Blend",    "unshaded": False, "two_sided": False, "no_depth_set": False, "alpha": [(0, 0.0), (160, 0.94), (1650, 0.94), (2050, 0.0)]},
            {"tex_id": 6, "filter_mode": "AddAlpha", "unshaded": True,  "two_sided": False, "no_depth_set": True,  "alpha": [(0, 0.0), (160, 0.32), (1650, 0.32), (2050, 0.0)]},
            {"tex_id": 5, "filter_mode": "AddAlpha", "unshaded": True,  "two_sided": True,  "no_depth_set": True,  "alpha": [(0, 0.0), (160, 0.95), (1650, 0.88), (2050, 0.0)]},
            {"tex_id": 2, "filter_mode": "AddAlpha", "unshaded": True,  "two_sided": True,  "no_depth_set": True,  "alpha": [(0, 0.0), (160, 0.88), (1650, 0.82), (2050, 0.0)]},
        ],
        "bones": [
            {"name": "Root", "pivot": (0, 0, 0)},
            {"name": "SpiritWhale", "parent": 0, "pivot": (0, 0, 0),
             "trn": [(0, -135, 0, -55), (200, -90, 0, 90), (650, -5, 0, 178), (1050, 58, 0, 152), (1450, 98, 0, 42), (1680, 118, 0, -40), (2050, 130, 0, -90)],
             "rot": [(0, 0, -38, 0), (200, 0, -28, 0), (650, 0, -4, 0), (1050, 0, 22, 0), (1450, 0, 40, 0), (2050, 0, 48, 0)],
             "scl": [(0, 0.45), (200, 1.02), (900, 1.15), (1500, 1.08), (2050, 0.25)]},
            {"name": "UltVortex", "parent": 0, "pivot": (0, 0, 10),
             "rot": bam.make_spin_keys_z(0, 2050, -1.0),
             "scl": [(0, 0.35), (180, 1.12), (1650, 1.22), (2050, 1.40)]},
        ],
        "geosets": [
            {"geo": bam.make_quad_panel((-285, -285, 6), (285, -285, 6), (285, 285, 6), (-285, 285, 6)), "material_id": 0, "bone_id": 2},
            {"geo": whale_core_mesh, "material_id": 1, "bone_id": 1},
            {"geo": whale_glow_mesh, "material_id": 2, "bone_id": 1},
            {"geo": bam.make_quad_panel((-270, -270, 14), (270, -270, 14), (270, 270, 14), (-270, 270, 14)), "material_id": 3, "bone_id": 2},
            {"geo": make_strip_ring_xy(130.0, 235.0, 16.0, 42.0, segs=36, u_reps=2.0), "material_id": 4, "bone_id": 2},
        ],
        "geoset_anims": [
            {"geoset_id": 0, "color": (1.00, 1.00, 1.00), "alpha": [(0, 0.0), (150, 0.94), (1650, 0.90), (2050, 0.0)]},
            {"geoset_id": 1, "color": (0.86, 0.94, 1.00), "alpha": [(0, 0.0), (160, 0.94), (1650, 0.94), (2050, 0.0)]},
            {"geoset_id": 2, "color": (0.18, 0.66, 1.00), "alpha": [(0, 0.0), (160, 0.32), (1650, 0.32), (2050, 0.0)]},
            {"geoset_id": 3, "color": (0.45, 0.92, 1.00), "alpha": [(0, 0.0), (160, 0.95), (1650, 0.88), (2050, 0.0)]},
            {"geoset_id": 4, "color": (0.50, 0.94, 1.00), "alpha": [(0, 0.0), (160, 0.88), (1650, 0.82), (2050, 0.0)]},
        ],
        "emitters": [
            {"name": "WhaleSpray", "parent": 1, "pivot": (-110, 0, -20), "tex_id": 3, "head_or_tail": "Head", "speed": 210, "lat": 78, "grav": 180, "life": 0.56, "rate": [(0, 0), (160, 52), (1620, 52), (1680, 0)], "l": 70, "w": 70, "c1": (1.0, 1.0, 1.0), "c2": (0.50, 0.95, 1.0), "c3": (0.18, 0.56, 1.0), "alpha": (255, 215, 0), "scale": (28, 20, 8)},
        ],
    }, 760.0))

    return specs


# ===========================================================================
# 5. 6 张自定义命令卡图标（Hero 同源 3D 头像 + Q/W/E/R/Passive 手绘深海风）+ DISBTN
# ===========================================================================
def build_skill_icons(hero_port_img: Image.Image) -> List[Path]:
    icons_dir = RES_DIR / "dafeiyu" / "icons"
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

    # 1) Hero Icon (100% derived from V5 3D Portrait render!)
    emit("BTNDeepSeekWhaleHero.blp", hero_port_img, passive=False)

    def make_ocean_canvas() -> Tuple[Image.Image, ImageDraw.ImageDraw]:
        im = Image.new("RGBA", (128, 128), (12, 24, 58, 255))
        d = ImageDraw.Draw(im)
        for y in range(128):
            t = y / 127.0
            d.line([(0, y), (127, y)], fill=(int(10 + 18 * t), int(34 + 54 * t), int(86 + 96 * t), 255))
        return im, d

    def finalize_paint(im: Image.Image) -> Image.Image:
        glow = im.filter(ImageFilter.GaussianBlur(radius=3.5))
        return Image.blend(im, glow, alpha=0.22)

    # 2) Q: 涌泉激流（多层次涡旋高压水矛 + 浪花冠 + 晶莹水珠）
    im, d = make_ocean_canvas()
    # 外圈潮汐流光弧
    d.arc([10, 10, 118, 118], start=130, end=310, fill=(46, 152, 238, 220), width=7)
    d.arc([20, 20, 108, 108], start=320, end=120, fill=(104, 218, 255, 220), width=5)
    # 宽大深蓝外焰水矛
    d.polygon([(12, 114), (72, 42), (114, 14), (86, 56), (26, 116)], fill=(42, 148, 240, 255))
    # 炽亮青白高压核心水柱
    d.polygon([(18, 110), (78, 44), (114, 14), (84, 50), (26, 112)], fill=(214, 248, 255, 255))
    # 矛尖爆发水花环与水珠
    d.ellipse([80, 10, 116, 46], fill=(168, 238, 255, 220), outline=(240, 254, 255, 255), width=4)
    d.ellipse([90, 20, 108, 38], fill=(255, 255, 255, 255))
    for bx, by, br in [(36, 44, 10), (62, 92, 11), (98, 76, 9), (48, 66, 7)]:
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=(96, 214, 255, 230), outline=(235, 252, 255, 255), width=2)
    emit("BTNDeepSeekQ.blp", finalize_paint(im), passive=False)

    # 3) W: 思维漩涡（旋转深海法阵）
    im, d = make_ocean_canvas()
    d.ellipse([14, 14, 114, 114], fill=(16, 46, 112, 255), outline=(86, 212, 255, 255), width=5)
    d.ellipse([28, 28, 100, 100], outline=(170, 240, 255, 255), width=4)
    d.ellipse([44, 44, 84, 84], fill=(44, 140, 232, 255), outline=(232, 252, 255, 255), width=3)
    for a in range(0, 360, 60):
        rad = math.radians(a)
        x1, y1 = 64 + int(math.cos(rad) * 20), 64 + int(math.sin(rad) * 20)
        x2, y2 = 64 + int(math.cos(rad + 0.55) * 48), 64 + int(math.sin(rad + 0.55) * 48)
        d.line([(x1, y1), (x2, y2)], fill=(140, 232, 255, 255), width=4)
    emit("BTNDeepSeekW.blp", finalize_paint(im), passive=False)

    # 4) E: 鲸尾潜跃（清澈大浪峰 + 晶莹深海泡盾 + 跃起海浪喷沫，辨识度拉满！）
    im, d = make_ocean_canvas()
    # 晶莹青光气泡护盾外圈
    d.ellipse([12, 12, 116, 116], fill=(20, 68, 142, 210), outline=(128, 240, 255, 255), width=6)
    d.arc([20, 20, 108, 108], start=200, end=310, fill=(242, 254, 255, 255), width=6)
    # 底部澎湃海浪卷峰（清晰的“浪+盾”潜跃剪影）
    d.chord([14, 58, 114, 120], start=180, end=360, fill=(44, 152, 242, 255))
    d.arc([22, 42, 92, 102], start=190, end=355, fill=(214, 248, 255, 255), width=8)
    # 破浪而出的双叶宽鲸尾剪影（对称清晰）
    d.polygon([(52, 86), (64, 56), (76, 86)], fill=(72, 186, 252, 255))
    d.polygon([(64, 58), (34, 34), (48, 56), (64, 66)], fill=(142, 234, 255, 255), outline=(240, 254, 255, 255))
    d.polygon([(64, 58), (94, 34), (80, 56), (64, 66)], fill=(142, 234, 255, 255), outline=(240, 254, 255, 255))
    emit("BTNDeepSeekE.blp", finalize_paint(im), passive=False)

    # 5) R: 巨鲸吞海（璀璨跃浪蓝鲸大招）
    im, d = make_ocean_canvas()
    # 金蓝大招光环
    d.ellipse([10, 10, 118, 118], outline=(255, 218, 98, 255), width=4)
    d.ellipse([16, 16, 112, 112], outline=(98, 232, 255, 255), width=3)
    # 跃起可爱蓝鲸
    d.ellipse([24, 38, 90, 90], fill=(74, 152, 238, 255), outline=(228, 250, 255, 255), width=4)
    d.chord([28, 56, 86, 88], start=10, end=170, fill=(188, 236, 255, 255))
    d.polygon([(78, 72), (104, 54), (112, 34), (94, 44), (76, 58)], fill=(74, 152, 238, 255))
    d.ellipse([96, 22, 116, 40], fill=(122, 222, 255, 255))
    d.ellipse([40, 56, 48, 64], fill=(18, 32, 74, 255))
    # 喷水星芒
    for sx, sy in [(52, 24), (40, 28), (64, 28)]:
        d.ellipse([sx - 5, sy - 7, sx + 5, sy + 7], fill=(215, 248, 255, 255))
    emit("BTNDeepSeekR.blp", finalize_paint(im), passive=False)

    # 6) Passive: 深度思考·思维链（4 枚青光 Token 符文珠串联）
    im, d = make_ocean_canvas()
    pts_tok = [(30, 82), (52, 46), (76, 82), (98, 46)]
    d.line(pts_tok, fill=(108, 224, 255, 255), width=5)
    for tx, ty in pts_tok:
        d.ellipse([tx - 13, ty - 13, tx + 13, ty + 13], fill=(64, 188, 252, 255), outline=(232, 252, 255, 255), width=3)
        d.ellipse([tx - 5, ty - 5, tx + 3, ty + 3], fill=(255, 255, 255, 255))
    emit("PASBTNDeepSeekPassive.blp", finalize_paint(im), passive=True)
    return written


# ===========================================================================
# 6. 骨骼动画、主模型与头像组装、双引擎校验与预览拼图
# ===========================================================================
def build_bones(pivots: Dict[str, List[float]]) -> List[dict]:
    p = lambda k: tuple(pivots[k])
    return [
        {"name": "Root", "pivot": p("Root"),
         "trn": [(0, 0, 0, 0), (1000, 0, 0, 1.8), (2000, 0, 0, 0),
                 (2333, 0, 0, 1.0), (3166, 0, 0, 3.2), (4000, 0, 0, 1.0),
                 (4333, 0, 0, 0), (4583, 0, 0, 3.6), (4833, 0, 0, 0), (5083, 0, 0, 3.6), (5333, 0, 0, 0),
                 (8333, 0, 0, 0), (8900, 0, 0, 5.5), (9500, 0, 0, 0),
                 (9833, 0, 0, 8.0), (10833, 0, 0, 13.5), (11833, 0, 0, 8.0),
                 (12166, 0, 0, 0), (13666, 0, 0, -6.0), (15800, 0, 0, -24.0)],
         "rot": [(0, 0, 0, 0), (12166, 0, 0, 0), (13666, 0, -82, 0), (15800, 0, -86, 0)]},
        {"name": "Hips", "parent": 0, "pivot": p("Hips"),
         "rot": [(0, 0, 0, 0), (4333, 4, 5, 0), (4833, -4, 5, 0), (5333, 4, 5, 0), (9833, 0, -5, 0)]},
        {"name": "Spine", "parent": 1, "pivot": p("Spine"),
         "rot": [(0, 0, 0, 0), (1000, 0, -2, 0), (2000, 0, 0, 0),
                 (5666, 0, -4, -10), (6166, 0, 8, 12), (6666, 0, 0, 0),
                 (7000, 0, -4, 10), (7500, 0, 8, -12), (8000, 0, 0, 0),
                 (8333, 0, -6, 0), (8900, 0, -10, 0), (9500, 0, 0, 0),
                 (9833, 0, -6, 0), (10833, 0, -10, 0), (11833, 0, -6, 0)]},
        {"name": "Chest", "parent": 2, "pivot": p("Chest"),
         "rot": [(0, 0, 0, 0), (1000, 0, -1.5, 0), (2000, 0, 0, 0)]},
        {"name": "Head", "parent": 3, "pivot": p("Head"),
         "rot": [(0, 0, 0, 0), (1000, 2.5, -1.5, 3.0), (2000, 0, 0, 0),
                 (4333, 4, 2, 0), (4833, -4, 2, 0), (5333, 4, 2, 0),
                 (9833, 4, -5, 0), (10833, -4, -8, 0), (11833, 4, -5, 0)]},
        {"name": "HairBackL", "parent": 4, "pivot": p("HairBackL"),
         "rot": [(0, 0, -2, 0), (1000, 4, -6, 4), (2000, 0, -2, 0),
                 (4333, 5, -14, 0), (4833, -5, -18, 0), (5333, 5, -14, 0),
                 (9833, 8, -16, 6), (10833, 12, -22, 10), (11833, 8, -16, 6)]},
        {"name": "HairBackC", "parent": 4, "pivot": p("HairBackC"),
         "rot": [(0, 0, -2, 0), (1000, 0, -7, 0), (2000, 0, -2, 0),
                 (4333, 0, -16, 0), (4833, 0, -22, 0), (5333, 0, -16, 0),
                 (9833, 0, -18, 0), (10833, 0, -24, 0), (11833, 0, -18, 0)]},
        {"name": "HairBackR", "parent": 4, "pivot": p("HairBackR"),
         "rot": [(0, 0, -2, 0), (1000, -4, -6, -4), (2000, 0, -2, 0),
                 (4333, -5, -14, 0), (4833, 5, -18, 0), (5333, -5, -14, 0),
                 (9833, -8, -16, -6), (10833, -12, -22, -10), (11833, -8, -16, -6)]},
        {"name": "FinEarL", "parent": 4, "pivot": p("FinEarL"),
         "rot": [(0, 0, 0, 0), (1000, 6, 0, -4), (2000, 0, 0, 0),
                 (4333, 8, 0, -6), (4833, -5, 0, 3), (5333, 8, 0, -6),
                 (9833, 14, 0, -6), (10833, 20, 0, -10), (11833, 14, 0, -6)]},
        {"name": "FinEarR", "parent": 4, "pivot": p("FinEarR"),
         "rot": [(0, 0, 0, 0), (1000, -6, 0, 4), (2000, 0, 0, 0),
                 (4333, -8, 0, 6), (4833, 5, 0, -3), (5333, -8, 0, 6),
                 (9833, -14, 0, 6), (10833, -20, 0, 10), (11833, -14, 0, 6)]},
        {"name": "Ahoge", "parent": 4, "pivot": p("Ahoge"),
         "rot": [(0, 0, 0, 0), (1000, 8, -4, 0), (2000, 0, 0, 0),
                 (4333, 12, -8, 0), (4833, -10, 6, 0), (5333, 12, -8, 0),
                 (9833, 14, -10, 0), (10833, -12, -14, 0), (11833, 14, -10, 0)]},
        {"name": "UpperArmL", "parent": 3, "pivot": p("UpperArmL"),
         "rot": [(0, 0, 0, 0), (1000, 4, -2, 2), (2000, 0, 0, 0),
                 (4333, 0, -18, 0), (4833, 0, 18, 0), (5333, 0, -18, 0),
                 (5666, 18, -32, 24), (6166, 26, -54, 34), (6666, 0, 0, 0),
                 (8333, 36, -24, 18), (8900, 48, -30, 26), (9500, 0, 0, 0),
                 (9833, 44, -26, 28), (10833, 52, -32, 34), (11833, 44, -26, 28)]},
        {"name": "LowerArmL", "parent": 11, "pivot": p("LowerArmL"),
         "rot": [(0, 0, 0, 0), (5666, 0, -18, 16), (6666, 0, 0, 0),
                 (9833, 8, -10, 12), (10833, 12, -14, 16), (11833, 8, -10, 12)]},
        {"name": "UpperArmR", "parent": 3, "pivot": p("UpperArmR"),
         "rot": [(0, 0, 0, 0), (1000, -4, -2, -2), (2000, 0, 0, 0),
                 (4333, 0, 18, 0), (4833, 0, -18, 0), (5333, 0, 18, 0),
                 (7000, -18, -32, -24), (7500, -26, -54, -34), (8000, 0, 0, 0),
                 (8333, -36, -24, -18), (8900, -48, -30, -26), (9500, 0, 0, 0),
                 (9833, -44, -26, -28), (10833, -52, -32, -34), (11833, -44, -26, -28)]},
        {"name": "LowerArmR", "parent": 13, "pivot": p("LowerArmR"),
         "rot": [(0, 0, 0, 0), (7000, 0, -18, -16), (8000, 0, 0, 0),
                 (9833, -8, -10, -12), (10833, -12, -14, -16), (11833, -8, -10, -12)]},
        {"name": "LegL", "parent": 1, "pivot": p("LegL"),
         "rot": [(0, 0, 0, 0), (4333, 0, -24, 0), (4833, 0, 24, 0), (5333, 0, -24, 0), (9833, 0, -14, 0)]},
        {"name": "LegR", "parent": 1, "pivot": p("LegR"),
         "rot": [(0, 0, 0, 0), (4333, 0, 24, 0), (4833, 0, -24, 0), (5333, 0, 24, 0), (9833, 0, 10, 0)]},
        {"name": "TailBase", "parent": 1, "pivot": p("TailBase"),
         "rot": [(0, 0, 0, 0), (1000, 0, -4, 6), (2000, 0, 0, 0),
                 (4333, 0, -5, 12), (4833, 0, -5, -10), (5333, 0, -5, 12),
                 (9833, 0, -6, 8), (10833, 0, -10, -6), (11833, 0, -6, 8)]},
        {"name": "TailMid", "parent": 17, "pivot": p("TailMid"),
         "rot": [(0, 0, 0, 0), (1000, 0, -5, 8), (2000, 0, 0, 0),
                 (4333, 0, -4, 14), (4833, 0, -4, -14), (5333, 0, -4, 14),
                 (9833, 0, -5, 10), (10833, 0, -8, -8), (11833, 0, -5, 10)]},
        {"name": "TailTip", "parent": 18, "pivot": p("TailTip"),
         "rot": [(0, 0, 0, 0), (1000, 3, -4, 8), (2000, 0, 0, 0),
                 (4333, 4, -4, 14), (4833, -4, -4, -14), (5333, 4, -4, 14),
                 (9833, 2, -4, 12), (10833, -2, -6, -10), (11833, 2, -4, 12)]},
        {"name": "SpellAura", "parent": 3, "pivot": p("SpellAura"),
         "rot": [(0, 0, 0, 0), (9833, 0, 0, 0), (10833, 180, 0, 0), (11833, 360, 0, 0)],
         "scl": [(0, 0.001), (8200, 0.001), (8600, 0.92), (9500, 0.001),
                 (9833, 1.08), (10833, 1.18), (11833, 1.08), (12166, 0.001)]},
    ]


def merge_parts(parts: List[dict], mat_key: str, *, z_min_filter: float | None = None) -> Tuple[Mesh, List[int]]:
    verts: List[Vec3] = []
    vgroups: List[int] = []
    faces: List[Tuple[int, ...]] = []
    fuvs: List[List[Tuple[float, float]]] = []
    for pt in parts:
        if pt["material"] != mat_key:
            continue
        pv, pg, pf, pu = pt["verts"], pt["vgroups"], pt["faces"], pt["fuvs"]
        is_hand = pt["name"].startswith("Hand_")
        if z_min_filter is not None:
            lmap: Dict[int, int] = {}
            for f, fu in zip(pf, pu):
                if max(pv[vi][2] for vi in f) < z_min_filter:
                    continue
                nf = []
                for vi in f:
                    ni = lmap.get(vi)
                    if ni is None:
                        ni = len(verts)
                        lmap[vi] = ni
                        verts.append(tuple(pv[vi]))
                        vgroups.append(int(pg[vi]))
                    nf.append(ni)
                faces.append(tuple(nf))
                fuvs.append([(0.92, 0.90)] * len(fu) if is_hand else [tuple(uv) for uv in fu])
        else:
            base = len(verts)
            verts.extend(tuple(v) for v in pv)
            vgroups.extend(int(g) for g in pg)
            for f, fu in zip(pf, pu):
                faces.append(tuple(vi + base for vi in f))
                fuvs.append([(0.92, 0.90)] * len(fu) if is_hand else [tuple(uv) for uv in fu])
    return (verts, faces, fuvs), vgroups


def validate_all_mdx(mdx_paths: List[Path]) -> None:
    node_check = (
        "const fs=require('fs'),{parseMDX}=require('./tools/vfx_toolkit/node_modules/war3-model');"
        "for (const p of process.argv.slice(1)) {"
        "  const b=fs.readFileSync(p);"
        "  const m=parseMDX(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));"
        "  if (m.Version!==800) throw new Error('Bad ver '+p);"
        "  for (const mat of m.Materials||[]) {"
        "    for (const l of mat.Layers||[]) {"
        "      if (l.FilterMode===3) throw new Error('Forbidden Additive(3) in '+p);"
        "    }"
        "  }"
        "  const tris=m.Geosets.reduce((s,g)=>s+g.Faces.length/3,0);"
        "  console.log('[OK] war3-model:', p.split(/[\\\\/]/).pop(), 'ver=800', 'tris='+tris, 'geos='+m.Geosets.length, 'bones='+m.Bones.length);"
        "}"
    )
    subprocess.run(["node", "-e", node_check, *[str(p) for p in mdx_paths]], cwd=ROOT, check=True)


def main() -> int:
    vfx_only = "--vfx-only" in sys.argv[1:]
    vfx_specs = build_dafeiyu_vfx_specs()

    # 1) 生成全部 VFX 贴图（全无缝/AddAlpha/Blend）
    save_blp(paint_spell_ring_tex(256),  "dafeiyu/textures/DafeiyuSpellFx.blp",  opaque=False, quality=92)
    save_blp(paint_bubble_tex(128),      "dafeiyu/textures/DafeiyuBubble.blp",   opaque=False, quality=92)
    save_blp(paint_hydro_stream_tex(256),"dafeiyu/textures/WhaleStreamTex.blp",  opaque=False, quality=94)
    save_blp(paint_geyser_plume_tex(256),"dafeiyu/textures/WhalePlumeTex.blp",   opaque=False, quality=94)
    save_blp(paint_vortex_pit_tex(256),  "dafeiyu/textures/WhaleVortexPit.blp",  opaque=False, quality=92)
    save_blp(paint_tide_ripple_tex(256), "dafeiyu/textures/WhaleTideRipple.blp", opaque=False, quality=94)
    save_blp(paint_spirit_whale_tex(256),"dafeiyu/textures/WhaleSpiritTex.blp",  opaque=False, quality=94)
    save_blp(paint_whale_flow_tube_tex(512), "dafeiyu/textures/WhaleFlowTube.blp", opaque=False, quality=94)

    written: List[Path] = []
    if not vfx_only:
        blender = art.find_blender()
        mesh_json = CACHE_DIR / "dafeiyu_mesh.json"
        print("[1/5] Running Blender 3.4.1 sculptor for H010 DeepSeekWhale...")
        subprocess.run(
            [str(blender), "--background", "--python", str(ROOT / "docs" / "py" / "dafeiyu_blender_mesh.py"),
             "--", str(mesh_json)],
            cwd=ROOT, check=True,
        )
        data = json.loads(mesh_json.read_text(encoding="utf-8"))
        parts, pivots, mgroups = data["parts"], data["pivots"], data["matrix_groups"]

        print("[2/5] Painting 4x-supersampled cel-shaded BLP1 hero textures...")
        save_blp(paint_face_texture(512),   "dafeiyu/textures/DafeiyuFace.blp",       opaque=True, quality=95)
        save_blp(paint_hair_texture(512),   "dafeiyu/textures/DafeiyuHair.blp",       opaque=True, quality=94)
        save_blp(paint_outfit_texture(512), "dafeiyu/textures/DafeiyuOutfit.blp",     opaque=True, quality=95)
        save_blp(paint_tail_texture(512),   "dafeiyu/textures/DafeiyuTail.blp",       opaque=True, quality=94)
        save_blp(paint_portrait_bg(256),    "dafeiyu/textures/DafeiyuPortraitBg.blp", opaque=True, quality=92)

        bones = build_bones(pivots)
        hero_textures = [
            r"dafeiyu\textures\DafeiyuFace.blp",
            r"dafeiyu\textures\DafeiyuHair.blp",
            r"dafeiyu\textures\DafeiyuOutfit.blp",
            r"dafeiyu\textures\DafeiyuTail.blp",
            r"dafeiyu\textures\DafeiyuSpellFx.blp",
            r"dafeiyu\textures\DafeiyuBubble.blp",
        ]
        hero_materials = [
            {"tex_id": 0, "filter_mode": "None",     "unshaded": True,  "two_sided": False, "no_depth_set": False},
            {"tex_id": 1, "filter_mode": "None",     "unshaded": False, "two_sided": True,  "no_depth_set": False},
            {"tex_id": 2, "filter_mode": "None",     "unshaded": False, "two_sided": True,  "no_depth_set": False},
            {"tex_id": 3, "filter_mode": "None",     "unshaded": False, "two_sided": True,  "no_depth_set": False},
            {"tex_id": 4, "filter_mode": "AddAlpha", "unshaded": True,  "two_sided": True,  "no_depth_set": True, "alpha": 0.92},
        ]

        def assemble(source_parts, z_min: float | None = None, with_fx: bool = True) -> List[dict]:
            out = []
            items = [("face", 0), ("hair", 1), ("outfit", 2), ("tail", 3)] + ([("fx", 4)] if with_fx else [])
            for mk, mid in items:
                geo, vgs = merge_parts(source_parts, mk, z_min_filter=z_min)
                if geo[1]:
                    out.append({"geo": geo, "material_id": mid, "vert_groups": vgs, "matrix_groups": mgroups})
            return out

        # 头像继续使用完整素体，游戏模型只降低远景细节，骨骼和 UV 布局不变。
        game_json = CACHE_DIR / "dafeiyu_game.json"
        subprocess.run([str(blender), "--background", "--python",
                        str(ROOT / "docs/py/dafeiyu_blender_mesh.py"), "--", str(game_json), "--game-mesh"],
                       cwd=ROOT, check=True)
        game = json.loads(game_json.read_text(encoding="utf-8"))
        assert game["matrix_groups"] == mgroups and game["pivots"] == pivots
        hero_geosets = assemble(game["parts"], with_fx=True)
        fade_alpha = [(0, 1.0), (13200, 1.0), (15600, 0.0)]
        hx, hy, hz = pivots["Head"]
        cx, cy, cz = pivots["Chest"]

        hero_spec = {
            "name": "DeepSeekWhale",
            "bounds_radius": 155.0,
            "preview_ortho": 72.0,
            "sequences": [
                ("Stand",         0,     2000, False),
                ("Stand Ready",   2333,  4000, False),
                ("Walk",          4333,  5333, False, 290.0),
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
                {"name": "Origin Ref",     "parent": 0,  "pivot": (0.0, 0.0, 0.0)},
                {"name": "Chest Ref",      "parent": 3,  "pivot": (cx, cy, cz)},
                {"name": "Head Ref",       "parent": 4,  "pivot": (hx + 16.0, hy, hz + 20.0)},
                {"name": "Overhead Ref",   "parent": 4,  "pivot": (hx, hy, 114.0)},
                {"name": "Weapon Ref",     "parent": 14, "pivot": (5.0, -23.0, 27.5)},
                {"name": "Hand Left Ref",  "parent": 12, "pivot": (5.0,  23.0, 27.5)},
                {"name": "Hand Right Ref", "parent": 14, "pivot": (5.0, -23.0, 27.5)},
            ],
            "collisions": [
                {"name": "CollisionSphere", "parent": 0, "pivot": (0.0, 0.0, 52.0), "shape_type": 2, "verts": ((0.0, 0.0, 52.0),), "radius": 44.0},
            ],
            "emitters": [
                {"name": "DeepSeaBubbles", "parent": 3, "pivot": (cx, cy, cz + 6.0), "tex_id": 5, "speed": 22, "lat": 110, "grav": -16, "life": 0.90,
                 "rate": [(0, 4), (9833, 18), (12166, 0)], "l": 44, "w": 44,
                 "c1": (0.85, 0.98, 1.0), "c2": (0.35, 0.85, 1.0), "c3": (0.18, 0.52, 0.98), "alpha": (190, 140, 0), "scale": (6.5, 5.0, 2.0)},
            ],
        }

        port_geosets = assemble(parts, z_min=28.0, with_fx=False)
        bg_quad = bam.make_quad_panel((-48.0, -120.0, 8.0), (-48.0, 120.0, 8.0),
                                      (-48.0, 120.0, 175.0), (-48.0, -120.0, 175.0))
        port_geosets.append({"geo": bg_quad, "material_id": 4, "bone_id": 0})
        port_textures = hero_textures[:4] + [r"dafeiyu\textures\DafeiyuPortraitBg.blp"]
        port_materials = hero_materials[:4] + [{"tex_id": 4, "filter_mode": "None", "unshaded": True, "two_sided": True, "no_depth_set": False}]
        port_bones = [dict(b) for b in bones]
        for b in port_bones:
            b.pop("trn", None); b.pop("rot", None); b.pop("scl", None)
        port_bones[4]["rot"]  = [(0, 0, 0, 0), (1100, 2.5, -2, 3.5), (2200, 0, 0, 0), (2500, -2, -3, -3), (3450, 2.5, 2, 4), (4400, -2, -3, -3)]
        port_bones[8]["rot"]  = [(0, 0, 0, 0), (1100, 7, 0, -4), (2200, 0, 0, 0)]
        port_bones[9]["rot"]  = [(0, 0, 0, 0), (1100, -7, 0, 4), (2200, 0, 0, 0)]
        port_bones[10]["rot"] = [(0, 0, 0, 0), (1100, 9, -4, 0), (2200, 0, 0, 0)]
        port_cam_pos, port_cam_tgt, port_cam_fov = (162.0, -12.0, 79.0), (2.0, 0.0, 74.5), 0.60
        portrait_spec = {
            "name": "DeepSeekWhale_Portrait",
            "bounds_radius": 120.0,
            "preview_ortho": 38.0,
            "sequences": [("Portrait", 0, 2200, False), ("Portrait Talk", 2500, 4400, False)],
            "textures": port_textures,
            "materials": port_materials,
            "bones": port_bones,
            "geosets": port_geosets,
            "cameras": [{"name": "PortraitCam", "position": port_cam_pos, "target": port_cam_tgt, "fov": port_cam_fov, "near_clip": 4.0, "far_clip": 500.0}],
        }

        print("[3/5] Compiling Hero, Portrait & 6 VFX MDX800 models...")
        for rel, spec in [
            ("dafeiyu/models/DeepSeekWhale.mdx", hero_spec),
            ("dafeiyu/models/DeepSeekWhale_Portrait.mdx", portrait_spec),
        ]:
            _mdl, mdx_bytes = codec.compile_model(spec)
            info = codec.parse_mdx_binary(mdx_bytes)
            assert info["format_version"] == 800
            out_p = RES_DIR / rel
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(mdx_bytes)
            written.append(out_p)
            print(f"  -> {rel}: {len(mdx_bytes)/1024:.1f} KB, geosets={info['geosets']}, bones={info['bones']}")

        # 渲染 3D 头像并同步生成 6 套命令卡图标 + DISBTN
        port_tex = bam.load_tex_map(portrait_spec["textures"])
        hero_tex = bam.load_tex_map(hero_spec["textures"])
        f_port = codec.render_character_frame(portrait_spec, port_tex, 400.0, (*port_cam_pos, *port_cam_tgt), size=320, perspective_fov=port_cam_fov)
        icons = build_skill_icons(f_port)
        print(f"[OK] Generated {len(icons)} H010 command-card icons + matching DISBTN/DISPASBTN.")

        # 渲染英雄 4 视角 + 6 图标总览图 docs/art/dafeiyu_hero_preview.png
        tile, pad, lh = 300, 12, 26
        f_front = codec.render_character_frame(hero_spec, hero_tex, 500.0, (195.0, -76.0, 74.0, 0.0, -2.0, 54.0), size=tile, ortho_half=66.0)
        f_iso   = codec.render_character_frame(hero_spec, hero_tex, 500.0, (130.0, -145.0, 155.0, 0.0, -2.0, 50.0), size=tile, ortho_half=72.0)
        f_ult   = codec.render_character_frame(hero_spec, hero_tex, 10833.0, (185.0, -115.0, 105.0, 0.0, -2.0, 62.0), size=tile, ortho_half=82.0)
        f_p300  = f_port.resize((tile, tile), Image.Resampling.LANCZOS)
        # 在右下角贴 6 张 44x44 图标条
        icon_strip = ["BTNDeepSeekWhaleHero.blp", "BTNDeepSeekQ.blp", "BTNDeepSeekW.blp", "BTNDeepSeekE.blp", "BTNDeepSeekR.blp", "PASBTNDeepSeekPassive.blp"]
        for ii, nm in enumerate(icon_strip):
            ic = art.decode_blp1_to_rgba(RES_DIR / "dafeiyu" / "icons" / nm).resize((46, 46), Image.Resampling.LANCZOS).convert("RGB")
            f_p300.paste(ic, (6 + ii * 48, tile - 52))

        sheet = Image.new("RGB", (tile * 2 + pad * 3, (tile + lh) * 2 + pad * 3), (16, 20, 30))
        sd = ImageDraw.Draw(sheet)
        for idx, (lbl, im_p) in enumerate([
            ("H010 DeepSeekWhale (Front 3/4 Stand)", f_front),
            ("H010 DeepSeekWhale (WC3 Isometric View)", f_iso),
            ("H010 DeepSeekWhale (Ult Spell Channel)", f_ult),
            ("H010 3D Portrait + 6 Custom Icons", f_p300),
        ]):
            rr, cc = divmod(idx, 2)
            x0, y0 = pad + cc * (tile + pad), pad + rr * (tile + lh + pad)
            sheet.paste(im_p, (x0, y0))
            sd.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(82, 108, 146), width=1)
            sd.text((x0 + 6, y0 + tile + 5), lbl, fill=(238, 226, 182))
        ART_DIR.mkdir(parents=True, exist_ok=True)
        sheet.save(ART_DIR / "dafeiyu_hero_preview.png")
        print(f"[OK] Saved hero preview: {ART_DIR / 'dafeiyu_hero_preview.png'}")

    # 编译全部 6 个专属 VFX MDX800
    for rel, spec, _ in vfx_specs:
        _mdl, mdx_bytes = codec.compile_model(spec)
        info = codec.parse_mdx_binary(mdx_bytes)
        assert info["format_version"] == 800
        out_p = RES_DIR / rel
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_bytes(mdx_bytes)
        written.append(out_p)
        print(f"  -> {rel}: {len(mdx_bytes)/1024:.1f} KB, geosets={info['geosets']}")

    print("[4/5] Running Node.js war3-model strict MDX800 + AddAlpha(4) check...")
    validate_all_mdx(written)

    # 渲染 6 格专属水系/巨鲸 VFX 验收拼图（真实白昼草石地面背景 (96, 118, 86)，检验暗海 Blend(2) 底衬与 AddAlpha(4) 实机对比度！）
    print("[5/5] Rendering 6-panel Daylight VFX QA contact sheet & syncing imp.ini...")
    tile, pad, lh = 280, 12, 26
    daylight_bg = (98.0, 118.0, 86.0)
    vsheet = Image.new("RGB", (tile * 3 + pad * 4, (tile + lh) * 2 + pad * 3), (32, 40, 36))
    vd = ImageDraw.Draw(vsheet)
    for idx, (rel, spec, peak_ms) in enumerate(vfx_specs[:6]):
        tx_map = bam.load_tex_map(spec["textures"])
        if "HydroJet" in rel:
            cam6 = (300.0, -480.0, 290.0, 300.0, 0.0, 15.0)
            oh = 365.0
        elif "SpiritUlt" in rel:
            cam6 = (85.0, -520.0, 310.0, 10.0, 0.0, 95.0)
            oh = 330.0
        elif "BubbleBolt" in rel:
            cam6 = (10.0, -240.0, 130.0, -15.0, 0.0, 0.0)
            oh = 130.0
        else:
            cam6 = (0.0, -370.0, 360.0, 0.0, 0.0, 55.0)
            oh = float(spec.get("preview_ortho", 260.0))
        fr = codec.render_character_frame(spec, tx_map, peak_ms, cam6, size=tile, ortho_half=oh, bg_color=daylight_bg)
        rr, cc = divmod(idx, 3)
        x0, y0 = pad + cc * (tile + pad), pad + rr * (tile + lh + pad)
        vsheet.paste(fr, (x0, y0))
        vd.rectangle([x0, y0, x0 + tile - 1, y0 + tile - 1], outline=(102, 134, 168), width=1)
        vd.text((x0 + 6, y0 + tile + 5), Path(rel).stem + " (Daylight AddAlpha)", fill=(242, 234, 198))
    vsheet.save(ART_DIR / "dafeiyu_vfx_preview.png")
    print(f"[OK] Saved Daylight VFX preview: {ART_DIR / 'dafeiyu_vfx_preview.png'}")

    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")
    return check_resource_imports.main()


if __name__ == "__main__":
    raise SystemExit(main())
