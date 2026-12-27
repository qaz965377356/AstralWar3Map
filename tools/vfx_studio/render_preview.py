"""Headless DX9-faithful NumPy + Pillow offscreen renderer for War3 VFX & Hero Model inspection sheets."""
from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_DIR.parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_cache import BlpCache  # noqa: E402
from mdx_parser import parse_mdx_file  # noqa: E402
from software_eval import (  # noqa: E402
    eval_node_matrices,
    eval_particles_pre2,
    eval_ribbons,
    sample_scalar,
    sample_vec3,
    skin_geoset,
)
from vfx_audit import audit_parsed_model  # noqa: E402

FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
)


def _load_font(px: int) -> ImageFont.ImageFont:
    for cand in FONT_CANDIDATES:
        if Path(cand).is_file():
            try:
                return ImageFont.truetype(cand, max(10, px))
            except Exception:
                pass
    return ImageFont.load_default()


def _make_ground_backdrop(w: int, h: int, ground: str) -> np.ndarray:
    """Create a float32 [H, W, 3] (0..1) War3 terrain backdrop for visual contrast testing."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = xx / max(1.0, float(w))
    ny = yy / max(1.0, float(h))
    vig = 1.0 - 0.22 * ((nx - 0.5) ** 2 + (ny - 0.5) ** 2) * 2.0

    if ground == "black":
        return np.zeros((h, w, 3), dtype=np.float32)

    if ground == "grass":
        # Bright War3 Lordaeron grass: exposes pure-additive washout immediately
        mottle = (
            np.sin(xx * 0.055 + np.cos(yy * 0.04)) * 0.5
            + np.cos(yy * 0.07 - xx * 0.03) * 0.5
        ) * 0.055
        grid = ((xx.astype(np.int32) % 48 == 0) | (yy.astype(np.int32) % 48 == 0)).astype(np.float32) * -0.025
        base = np.zeros((h, w, 3), dtype=np.float32)
        base[..., 0] = np.clip((0.39 + mottle + grid) * vig, 0.0, 1.0)
        base[..., 1] = np.clip((0.52 + mottle * 1.15 + grid) * vig, 0.0, 1.0)
        base[..., 2] = np.clip((0.25 + mottle * 0.65 + grid) * vig, 0.0, 1.0)
        return base

    if ground == "stone":
        # Light stone pavement
        tile = ((xx.astype(np.int32) % 40 == 0) | (yy.astype(np.int32) % 40 == 0)).astype(np.float32) * -0.045
        grain = np.sin(xx * 0.13) * np.cos(yy * 0.11) * 0.02
        base = np.zeros((h, w, 3), dtype=np.float32)
        base[..., 0] = np.clip((0.56 + grain + tile) * vig, 0.0, 1.0)
        base[..., 1] = np.clip((0.58 + grain + tile) * vig, 0.0, 1.0)
        base[..., 2] = np.clip((0.61 + grain + tile) * vig, 0.0, 1.0)
        return base

    # Default "slate": dark astral stone arena
    tile = ((xx.astype(np.int32) % 44 == 0) | (yy.astype(np.int32) % 44 == 0)).astype(np.float32) * -0.022
    radial = np.exp(-(((nx - 0.5) ** 2 + (ny - 0.5) ** 2) * 5.0)) * 0.045
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[..., 0] = np.clip((0.105 + radial + tile) * vig, 0.0, 1.0)
    base[..., 1] = np.clip((0.125 + radial + tile) * vig, 0.0, 1.0)
    base[..., 2] = np.clip((0.165 + radial * 1.2 + tile) * vig, 0.0, 1.0)
    return base


def _terrain_rays(cam, terrain):
    # Inverse of _project_points. Each terrain cell is 128 units in world space.
    h, w = cam["height"], cam["width"]
    v, u = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = (2*(u+.5)/max(w-1, 1)-1)*cam["tanHalf"]*cam["aspect"]
    dy = (1-2*(v+.5)/max(h-1, 1))*cam["tanHalf"]
    rays = cam["fwd"] + dx[..., None]*cam["right"] + dy[..., None]*cam["up"]
    eye = cam["eye"]
    depth = -eye[2]/rays[..., 2]
    if terrain == "slope":
        # Same clamped plane as lua_vfx_sandbox. Also used by the depth test on each terrain.
        dz = .09*rays[..., 0]+.04*rays[..., 1]
        depth = (.09*(eye[0]-120)+.04*eye[1]-eye[2])/(rays[..., 2]-dz)
        depth = (np.clip(eye[2]+depth*rays[..., 2], -48, 64)-eye[2])/rays[..., 2]
    return rays, depth


def _court_backdrop(cam, root: Path, cache: BlpCache, terrain: str) -> np.ndarray:
    """Project the map's Yblm variants onto the replay plane, without lighting or scenery."""
    from court_tiles import load_court
    ox, oy, variants, atlas = load_court(root, cache)
    ny, nx = variants.shape
    rays, depth = _terrain_rays(cam, terrain)
    eye = cam["eye"]
    x = (eye[0]+rays[..., 0]*depth-ox)/128
    y = (eye[1]+rays[..., 1]*depth-oy)/128
    idx = variants[np.floor(y).astype(int) % ny, np.floor(x).astype(int) % nx]
    size = atlas.shape[0]//4
    tx = (idx%4 + x%1)*size
    ty = (idx//4 + (-y)%1)*size
    return atlas[ty.astype(int), tx.astype(int), :3].copy()


def _build_camera(
    eye: Tuple[float, float, float],
    target: Tuple[float, float, float],
    fov_deg: float,
    width: int,
    height: int,
    near_clip: float = 4.0,
    far_clip: float = 5000.0,
) -> Dict[str, Any]:
    e = np.array(eye, dtype=np.float32)
    t = np.array(target, dtype=np.float32)
    fwd = t - e
    fl = float(np.linalg.norm(fwd)) or 1.0
    fwd = fwd / fl
    world_up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    if abs(float(np.dot(fwd, world_up))) > 0.995:
        world_up = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    right = np.cross(fwd, world_up)
    right = right / (float(np.linalg.norm(right)) or 1.0)
    up = np.cross(right, fwd)
    up = up / (float(np.linalg.norm(up)) or 1.0)

    aspect = float(width) / max(1.0, float(height))
    tan_half = math.tan(math.radians(max(5.0, min(140.0, fov_deg))) * 0.5)
    return {
        "eye": e,
        "target": t,
        "fwd": fwd,
        "right": right,
        "up": up,
        "tanHalf": tan_half,
        "aspect": aspect,
        "near": near_clip,
        "far": far_clip,
        "width": width,
        "height": height,
    }


def _project_points(pts: np.ndarray, cam: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Project (N,3) world points to pixel (sx, sy, depth_z)."""
    pts64 = np.nan_to_num(pts.astype(np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    rel = pts64 - cam["eye"].astype(np.float64)[None, :]
    r64 = cam["right"].astype(np.float64)
    u64 = cam["up"].astype(np.float64)
    f64 = cam["fwd"].astype(np.float64)
    vx = np.sum(rel * r64[None, :], axis=1)
    vy = np.sum(rel * u64[None, :], axis=1)
    vz = np.sum(rel * f64[None, :], axis=1)
    safe_z = np.where(vz > cam["near"], vz, cam["near"])
    ndc_x = vx / (safe_z * cam["tanHalf"] * cam["aspect"])
    ndc_y = vy / (safe_z * cam["tanHalf"])
    sx = (ndc_x * 0.5 + 0.5) * (cam["width"] - 1)
    sy = (0.5 - ndc_y * 0.5) * (cam["height"] - 1)
    return sx.astype(np.float32), sy.astype(np.float32), vz.astype(np.float32)


def blend_dx9_pixels(
    dst: np.ndarray,
    src_rgb: np.ndarray,
    src_alpha: np.ndarray,
    filter_mode: int,
    *,
    simulate_addalpha: bool = False,
) -> np.ndarray:
    """Exact War3 1.27a DX9 pixel blend equations (exported for unit tests too)."""
    fm = 4 if (simulate_addalpha and filter_mode == 3) else filter_mode
    if fm == 0:  # None (Opaque)
        return src_rgb
    if fm == 1:  # Transparent (alpha tested beforehand)
        return src_rgb
    if fm == 2:  # Blend: SRC_ALPHA, ONE_MINUS_SRC_ALPHA
        a = src_alpha[..., None]
        return dst * (1.0 - a) + src_rgb * a
    if fm == 3:  # Additive: SRC_COLOR, ONE -> dst + src * src (ignores alpha fade!)
        return dst + src_rgb * src_rgb
    if fm == 4:  # AddAlpha: SRC_ALPHA, ONE -> dst + src * alpha
        return dst + src_rgb * src_alpha[..., None]
    if fm == 5:  # Modulate: ZERO, SRC_COLOR -> dst * src
        return dst * src_rgb
    if fm == 6:  # Modulate2x: DST_COLOR, SRC_COLOR -> dst * src * 2
        return dst * src_rgb * 2.0
    return dst


def _bilinear(tex, u, v, wrap):
    def axis(coord, size, tiled):
        px = coord*size - .5
        lo = np.floor(px).astype(np.int32)
        weight = (px-lo).astype(np.float32)[:,None]
        if tiled:
            return lo % size, (lo+1) % size, weight
        return lo.clip(0,size-1), (lo+1).clip(0,size-1), weight
    x0,x1,fx = axis(u,tex.shape[1],wrap[0])
    y0,y1,fy = axis(v,tex.shape[0],wrap[1])
    return ((1-fy)*((1-fx)*tex[y0,x0]+fx*tex[y0,x1])
            + fy*((1-fx)*tex[y1,x0]+fx*tex[y1,x1]))


def _sample_texture(texture, u, v, footprint_x, footprint_y):
    # Affine screen gradients per triangle approximate GPU derivatives. The RGB and
    # alpha channels are filtered independently, including for AddAlpha brushes.
    levels, wrap = texture
    h,w = levels[0].shape[:2]
    rho = max(1., math.hypot(w*footprint_x[0],h*footprint_x[1]),
              math.hypot(w*footprint_y[0],h*footprint_y[1]))
    lod = min(len(levels)-1, math.log2(rho))
    i = int(lod)
    color = _bilinear(levels[i],u,v,wrap)
    if lod > i:
        color += (lod-i)*(_bilinear(levels[i+1],u,v,wrap)-color)
    return color


def _rasterize_triangle(
    fb: np.ndarray,
    zbuf: np.ndarray,
    p0: Tuple[float, float, float],
    p1: Tuple[float, float, float],
    p2: Tuple[float, float, float],
    uv0: Tuple[float, float],
    uv1: Tuple[float, float],
    uv2: Tuple[float, float],
    tex_arr: np.ndarray,
    filter_mode: int,
    tint_rgb: np.ndarray,
    alpha_mul: float,
    shade_factor: float,
    *,
    two_sided: bool,
    no_depth_test: bool,
    no_depth_set: bool,
    simulate_addalpha: bool,
    wrap_uv: bool = True,
) -> None:
    h, w, _ = fb.shape
    x0, y0, z0 = p0
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    if z0 <= 1.0 or z1 <= 1.0 or z2 <= 1.0:
        return

    area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
    if abs(area) < 0.25:
        return
    # Backface check (screen Y is flipped downward, so CCW in world = negative screen area)
    if not two_sided and area > 0.0:
        return

    min_x = max(0, int(math.floor(min(x0, x1, x2))))
    max_x = min(w - 1, int(math.ceil(max(x0, x1, x2))))
    min_y = max(0, int(math.floor(min(y0, y1, y2))))
    max_y = min(h - 1, int(math.ceil(max(y0, y1, y2))))
    if min_x > max_x or min_y > max_y:
        return

    inv_a = 1.0 / area
    xs = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
    ys = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
    gx, gy = np.meshgrid(xs, ys)

    w0 = ((x1 - gx) * (y2 - gy) - (y1 - gy) * (x2 - gx)) * inv_a
    w1 = ((x2 - gx) * (y0 - gy) - (y2 - gy) * (x0 - gx)) * inv_a
    w2 = 1.0 - w0 - w1
    mask = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
    if not np.any(mask):
        return

    # Perspective-correct depth & UV interpolation
    iz0, iz1, iz2 = 1.0 / z0, 1.0 / z1, 1.0 / z2
    iz = w0 * iz0 + w1 * iz1 + w2 * iz2
    z = 1.0 / np.maximum(iz, 1e-6)

    sub_z = zbuf[min_y : max_y + 1, min_x : max_x + 1]
    if not no_depth_test:
        mask &= z < sub_z
        if not np.any(mask):
            return

    u = (w0 * (uv0[0] * iz0) + w1 * (uv1[0] * iz1) + w2 * (uv2[0] * iz2)) * z
    v = (w0 * (uv0[1] * iz0) + w1 * (uv1[1] * iz1) + w2 * (uv2[1] * iz2)) * z

    def gradient(i):
        a, b = uv1[i]-uv0[i], uv2[i]-uv0[i]
        return ((a*(y2-y0)-b*(y1-y0))*inv_a, (b*(x1-x0)-a*(x2-x0))*inv_a)
    du, dv = gradient(0), gradient(1)
    if isinstance(tex_arr, np.ndarray):
        tex_arr = ((tex_arr,), (wrap_uv, wrap_uv))
    sampled = _sample_texture(tex_arr, u[mask], v[mask], (du[0],dv[0]), (du[1],dv[1]))

    src_a = sampled[:, 3] * alpha_mul
    if filter_mode == 1:
        keep = src_a >= 0.75
        if not np.any(keep):
            return
        my, mx = np.where(mask)
        my = my[keep] + min_y
        mx = mx[keep] + min_x
        z_sel = z[mask][keep]
        src_rgb = sampled[keep, :3] * tint_rgb[None, :] * shade_factor
        src_a_sel = src_a[keep]
    else:
        if filter_mode in (0,5,6):
            keep = np.ones_like(src_a, dtype=bool)
        elif filter_mode == 3:
            # FilterMode 3 ignores alpha fade (SRC_COLOR, ONE), skip only when fully hidden
            if alpha_mul <= 0.004:
                return
            keep = (sampled[:, 0] + sampled[:, 1] + sampled[:, 2]) > 0.015
        else:
            keep = src_a > 0.008
        if not np.any(keep):
            return
        my, mx = np.where(mask)
        my = my[keep] + min_y
        mx = mx[keep] + min_x
        z_sel = z[mask][keep]
        src_rgb = sampled[keep, :3] * tint_rgb[None, :] * shade_factor
        src_a_sel = src_a[keep]

    dst = fb[my, mx]
    out_rgb = blend_dx9_pixels(dst, src_rgb, src_a_sel, filter_mode, simulate_addalpha=simulate_addalpha)
    fb[my, mx] = np.minimum(1., out_rgb)

    writes_depth = (filter_mode in (0, 1)) and (not no_depth_set)
    if writes_depth:
        zbuf[my, mx] = z_sel


def _auto_camera_for_model(parsed: Dict[str, Any], preset: str, width: int, height: int) -> Dict[str, Any]:
    stats = parsed["stats"]
    gmin = stats["geomMin"]
    gmax = stats["geomMax"]
    cx = (gmin[0] + gmax[0]) * 0.5
    cy = (gmin[1] + gmax[1]) * 0.5
    cz = (gmin[2] + gmax[2]) * 0.5
    span = max(80.0, float(stats["xSpan"]), float(stats["ySpan"]), float(stats["zSpan"]))
    dist = max(210.0, span * 2.15)

    if preset == "cams" and parsed.get("cameras"):
        c0 = parsed["cameras"][0]
        return _build_camera(
            tuple(c0["position"]),
            tuple(c0["target"]),
            float(c0["fovDeg"]),
            width,
            height,
            near_clip=max(0.5, float(c0["nearClip"])),
            far_clip=max(500.0, float(c0["farClip"])),
        )
    if preset == "front":
        return _build_camera((cx + dist, cy, cz + span * 0.06), (cx, cy, cz), 34.0, width, height)
    if preset == "side":
        return _build_camera((cx, cy - dist, cz + span * 0.06), (cx, cy, cz), 34.0, width, height)
    if preset == "back":
        return _build_camera((cx - dist, cy + dist * 0.25, cz + span * 0.15), (cx, cy, cz), 34.0, width, height)
    if preset == "top":
        return _build_camera((cx, cy - dist * 0.12, cz + dist * 1.1), (cx, cy, cz), 36.0, width, height)

    # Default: War3 56-degree combat camera
    pitch = math.radians(56.0)
    d_combat = max(240.0, span * 2.25)
    eye = (cx - d_combat * math.cos(pitch) * 0.35, cy - d_combat * math.cos(pitch) * 0.94, cz + d_combat * math.sin(pitch))
    return _build_camera(eye, (cx, cy, cz), 34.0, width, height)


def _draw_overlays_on_image(
    img: Image.Image,
    parsed: Dict[str, Any],
    node_mats: Dict[int, np.ndarray],
    cam: Dict[str, Any],
    *,
    show_atch: bool = False,
    show_clid: bool = False,
    show_ruler: bool = False,
) -> None:
    draw = ImageDraw.Draw(img, "RGBA")
    font = _load_font(11)
    w, h = img.size

    def proj1(pt: np.ndarray) -> Optional[Tuple[float, float]]:
        sx, sy, vz = _project_points(pt.reshape(1, 3), cam)
        if vz[0] <= cam["near"]:
            return None
        return float(sx[0]), float(sy[0])

    if show_ruler:
        # 90-unit War3 standard hero height ruler beside model
        gmax = parsed["stats"]["geomMax"]
        rx = float(gmax[0]) + 18.0
        p_bot = proj1(np.array([rx, 0.0, 0.0], dtype=np.float32))
        p_top = proj1(np.array([rx, 0.0, 90.0], dtype=np.float32))
        if p_bot and p_top:
            bx = min(w - 30.0, p_bot[0])
            tx = min(w - 30.0, p_top[0])
            draw.line([(bx, p_bot[1]), (tx, p_top[1])], fill=(255, 212, 92, 230), width=2)
            draw.line([(bx - 5, p_bot[1]), (bx + 5, p_bot[1])], fill=(255, 212, 92, 230), width=2)
            draw.line([(tx - 5, p_top[1]), (tx + 5, p_top[1])], fill=(255, 212, 92, 230), width=2)
            draw.text((min(w - 26, tx + 4), max(2, p_top[1] - 6)), "90u", fill=(255, 224, 128, 255), font=font)

    if show_clid:
        for cl in parsed.get("collisions", []):
            m = node_mats.get(cl["objectId"], np.eye(4, dtype=np.float32))
            stype = int(cl["shapeType"])
            cverts = [np.array(v, dtype=np.float32) for v in cl.get("verts", [])]
            rad = float(cl.get("radius", 24.0))
            if stype == 3 and len(cverts) >= 2:
                # Cylinder: bottom & top circles + 4 verticals
                v0 = (m[:3, :3] @ cverts[0]) + m[:3, 3]
                v1 = (m[:3, :3] @ cverts[1]) + m[:3, 3]
                segs = 20
                ring0, ring1 = [], []
                for k in range(segs + 1):
                    ang = 2.0 * math.pi * k / segs
                    off = np.array([math.cos(ang) * rad, math.sin(ang) * rad, 0.0], dtype=np.float32)
                    p0 = proj1(v0 + off)
                    p1 = proj1(v1 + off)
                    if p0:
                        ring0.append(p0)
                    if p1:
                        ring1.append(p1)
                if len(ring0) >= 2:
                    draw.line(ring0, fill=(56, 224, 255, 215), width=2)
                if len(ring1) >= 2:
                    draw.line(ring1, fill=(56, 224, 255, 215), width=2)
                for k in range(0, min(len(ring0), len(ring1)), 5):
                    draw.line([ring0[k], ring1[k]], fill=(56, 224, 255, 180), width=1)
            elif stype == 2 and len(cverts) >= 1:
                vc = (m[:3, :3] @ cverts[0]) + m[:3, 3]
                for axis in (0, 1, 2):
                    ring = []
                    for k in range(21):
                        ang = 2.0 * math.pi * k / 20
                        c, s = math.cos(ang) * rad, math.sin(ang) * rad
                        off = np.array(
                            [c, s, 0.0] if axis == 2 else ([c, 0.0, s] if axis == 1 else [0.0, c, s]),
                            dtype=np.float32,
                        )
                        pp = proj1(vc + off)
                        if pp:
                            ring.append(pp)
                    if len(ring) >= 2:
                        draw.line(ring, fill=(56, 224, 255, 195), width=1)
            elif stype == 0 and len(cverts) >= 2:
                # Box collision wireframe
                va = (m[:3, :3] @ cverts[0]) + m[:3, 3]
                vb = (m[:3, :3] @ cverts[1]) + m[:3, 3]
                corners = [
                    np.array([va[0], va[1], va[2]], dtype=np.float32),
                    np.array([vb[0], va[1], va[2]], dtype=np.float32),
                    np.array([vb[0], vb[1], va[2]], dtype=np.float32),
                    np.array([va[0], vb[1], va[2]], dtype=np.float32),
                    np.array([va[0], va[1], vb[2]], dtype=np.float32),
                    np.array([vb[0], va[1], vb[2]], dtype=np.float32),
                    np.array([vb[0], vb[1], vb[2]], dtype=np.float32),
                    np.array([va[0], vb[1], vb[2]], dtype=np.float32),
                ]
                pc = [proj1(c) for c in corners]
                edges = ((0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7))
                for e0, e1 in edges:
                    if pc[e0] and pc[e1]:
                        draw.line([pc[e0], pc[e1]], fill=(56, 224, 255, 210), width=1)

    if show_atch:
        placed_boxes: List[Tuple[float, float, float, float]] = []
        for at in parsed.get("attachments", []):
            m = node_mats.get(at["objectId"], np.eye(4, dtype=np.float32))
            piv = np.array(at.get("pivot", [0.0, 0.0, 0.0]), dtype=np.float32)
            wp = (m[:3, :3] @ piv) + m[:3, 3]
            pp = proj1(wp)
            if pp and 0 <= pp[0] < w and 0 <= pp[1] < h:
                px, py = pp
                draw.ellipse([px - 3.5, py - 3.5, px + 3.5, py + 3.5], fill=(255, 108, 180, 235), outline=(255, 255, 255, 255))
                short = str(at["name"]).replace(" Ref", "")
                label = f"{short}({int(round(wp[2]))})"
                bb = draw.textbbox((0, 0), label, font=font)
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                # Place left of center on left side, right of center on right side, and nudge vertically if overlapping
                lx = (px - tw - 6) if (px < w * 0.46) else (px + 6)
                lx = max(3.0, min(w - tw - 3.0, lx))
                ly = max(3.0, min(h - th - 3.0, py - th * 0.5))
                for _ in range(8):
                    hit = any(not (lx + tw + 2 < ox0 or lx > ox1 + 2 or ly + th + 2 < oy0 or ly > oy1 + 2) for ox0, oy0, ox1, oy1 in placed_boxes)
                    if not hit:
                        break
                    ly = min(h - th - 3.0, ly + th + 3.0)
                placed_boxes.append((lx, ly, lx + tw, ly + th))
                draw.rectangle([lx - 2, ly - 1, lx + tw + 2, ly + th + 1], fill=(12, 16, 24, 175))
                draw.text((lx, ly), label, fill=(255, 226, 242, 255), font=font)


def render_model_frame(
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    t_ms: float,
    *,
    seq_range: Tuple[int, int],
    width: int = 320,
    height: int = 320,
    ground: str = "slate",
    camera_preset: str = "combat",
    simulate_addalpha: bool = False,
    show_atch: bool = False,
    show_clid: bool = False,
    show_ruler: bool = False,
) -> Image.Image:
    """Render one frame of a parsed MDX800 model using exact War3 1.27a DX9 blending."""
    cam = _auto_camera_for_model(parsed, camera_preset, width, height)
    fb = _make_ground_backdrop(width, height, ground)
    zbuf = np.full((height, width), 1e9, dtype=np.float32)

    global_seqs = parsed.get("globalSeqs", [])
    node_mats = eval_node_matrices(parsed, t_ms, seq_range)
    materials = parsed.get("materials", [])
    textures = parsed.get("textures", [])
    tex_anims = parsed.get("texAnims", [])
    geoa_by_gid = {int(ga["geosetId"]): ga for ga in parsed.get("geosetAnims", [])}

    # Pre-resolve textures
    tex_arrs: Dict[int, tuple] = {}
    for tex in textures:
        levels = blp_cache.mipmaps(tex.get("path", ""), int(tex.get("replaceableId", 0)))
        tex_arrs[int(tex["id"])] = levels, (tex["wrapWidth"],tex["wrapHeight"])

    # Sun light direction (War3 front-top-left directional light)
    light_dir = np.array([0.48, -0.42, 0.77], dtype=np.float32)
    light_dir /= float(np.linalg.norm(light_dir))

    # Draw buckets: (pass_order, depth_sort_key, draw_fn_args)
    # pass 0: opaque/alphatest (0,1); pass 1: blend/modulate (2,5,6); pass 2: additive/addalpha (3,4)
    draw_items: List[Tuple[int, float, tuple]] = []

    for gs in parsed.get("geosets", []):
        gid = int(gs["id"])
        mid = int(gs["materialId"])
        if not (0 <= mid < len(materials)):
            continue
        mat = materials[mid]
        ga = geoa_by_gid.get(gid)
        ga_alpha = 1.0
        ga_color = np.array([1.0, 1.0, 1.0], dtype=np.float32)
        if ga is not None:
            ga_alpha = sample_scalar(ga.get("kgao"), t_ms, float(ga.get("alpha", 1.0)), global_seqs, seq_range)
            if ga.get("kgac"):
                c = sample_vec3(ga["kgac"], t_ms, tuple(ga.get("color", [1.0, 1.0, 1.0])), global_seqs, seq_range)
                ga_color = np.array(c, dtype=np.float32)
            elif ga.get("useColor"):
                ga_color = np.array(ga.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
        if ga_alpha <= 0.005:
            continue

        verts_w, norms_w = skin_geoset(gs, node_mats)
        if len(verts_w) == 0:
            continue
        sx, sy, vz = _project_points(verts_w, cam)
        uvs = (
            np.frombuffer(gs["_uvsBytes"], dtype="<f4").reshape(gs["vertexCount"], 2)
            if len(gs["_uvsBytes"]) == gs["vertexCount"] * 8
            else np.zeros((gs["vertexCount"], 2), dtype=np.float32)
        )
        indices = np.frombuffer(gs["_indicesBytes"], dtype="<u2")

        for lyr in mat.get("layers", []):
            fm = int(lyr["filterMode"])
            sflags = int(lyr["shadingFlags"])
            unshaded = bool(sflags & 0x01)
            two_sided = bool(sflags & 0x10)
            no_dtest = bool(sflags & 0x40)
            no_dset = bool(sflags & 0x80)
            l_alpha = sample_scalar(lyr.get("kmta"), t_ms, float(lyr.get("alpha", 1.0)), global_seqs, seq_range)
            tot_alpha = ga_alpha * l_alpha
            if tot_alpha <= 0.005:
                continue

            tid = int(round(sample_scalar(lyr.get("kmtf"), t_ms, float(lyr.get("textureId", 0)), global_seqs, seq_range)))
            tex_arr = tex_arrs.get(tid)
            if tex_arr is None:
                continue

            du, dv = 0.0, 0.0
            tva_id = int(lyr.get("tvertexAnimId", -1))
            if 0 <= tva_id < len(tex_anims):
                du, dv, _ = sample_vec3(tex_anims[tva_id].get("ktat"), t_ms, (0.0, 0.0, 0.0), global_seqs, seq_range)

            pass_ord = 0 if fm in (0, 1) else (1 if fm in (2, 5, 6) else 2)
            tint = ga_color if mat.get("constantColor") or ga is not None else np.array([1.0, 1.0, 1.0], dtype=np.float32)

            for ti in range(0, len(indices) - 2, 3):
                i0, i1, i2 = int(indices[ti]), int(indices[ti + 1]), int(indices[ti + 2])
                z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
                if z_avg <= cam["near"]:
                    continue
                if unshaded:
                    shade = 1.0
                else:
                    fn = norms_w[i0] + norms_w[i1] + norms_w[i2]
                    fl = float(np.linalg.norm(fn)) or 1.0
                    ndotl = max(0.0, float(np.dot(fn / fl, light_dir)))
                    shade = min(1.15, 0.44 + 0.68 * ndotl)
                draw_items.append(
                    (
                        pass_ord,
                        -z_avg if pass_ord > 0 else z_avg,
                        (
                            (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                            (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                            (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                            (float(uvs[i0, 0]) + du, float(uvs[i0, 1]) + dv),
                            (float(uvs[i1, 0]) + du, float(uvs[i1, 1]) + dv),
                            (float(uvs[i2, 0]) + du, float(uvs[i2, 1]) + dv),
                            tex_arr,
                            fm,
                            tint,
                            tot_alpha,
                            shade,
                            two_sided,
                            no_dtest,
                            no_dset,
                            True,
                        ),
                    )
                )

    # Ribbons
    for strip in eval_ribbons(parsed, t_ms, seq_range):
        mid = strip["materialId"]
        if not (0 <= mid < len(materials)):
            continue
        mat = materials[mid]
        sx, sy, vz = _project_points(strip["verts"], cam)
        uvs = strip["uvs"]
        indices = strip["indices"]
        tint = np.array(strip["color"], dtype=np.float32)
        for lyr in mat.get("layers", []):
            fm = int(lyr["filterMode"])
            tid = int(lyr.get("textureId", 0))
            tex_arr = tex_arrs.get(tid)
            if tex_arr is None:
                continue
            pass_ord = 1 if fm in (2, 5, 6) else 2
            for ti in range(0, len(indices) - 2, 3):
                i0, i1, i2 = int(indices[ti]), int(indices[ti + 1]), int(indices[ti + 2])
                z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
                if z_avg <= cam["near"]:
                    continue
                draw_items.append(
                    (
                        pass_ord,
                        -z_avg,
                        (
                            (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                            (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                            (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                            (float(uvs[i0, 0]), float(uvs[i0, 1])),
                            (float(uvs[i1, 0]), float(uvs[i1, 1])),
                            (float(uvs[i2, 0]), float(uvs[i2, 1])),
                            tex_arr,
                            fm,
                            tint,
                            strip["alpha"],
                            1.0,
                            True,
                            False,
                            True,
                            False,
                        ),
                    )
                )

    # PRE2 Particles (note: PRE2 FilterMode 1 Additive maps to AddAlpha / SRC_ALPHA, ONE!)
    pre2_to_mtls = {0: 2, 1: 4, 2: 5, 3: 6, 4: 1}
    for quad in eval_particles_pre2(parsed, t_ms, seq_range, cam["right"], cam["up"]):
        tex_arr = tex_arrs.get(quad["textureId"])
        if tex_arr is None:
            continue
        fm = pre2_to_mtls.get(quad["pre2FilterMode"], 4)
        sx, sy, vz = _project_points(quad["verts"], cam)
        uvs = quad["uvs"]
        tint = np.array(quad["color"], dtype=np.float32)
        pass_ord = 1 if fm in (2, 5, 6) else 2
        for tri in ((0, 1, 2), (0, 2, 3)):
            i0, i1, i2 = tri
            z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
            if z_avg <= cam["near"]:
                continue
            draw_items.append(
                (
                    pass_ord,
                    -z_avg,
                    (
                        (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                        (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                        (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                        (float(uvs[i0, 0]), float(uvs[i0, 1])),
                        (float(uvs[i1, 0]), float(uvs[i1, 1])),
                        (float(uvs[i2, 0]), float(uvs[i2, 1])),
                        tex_arr,
                        fm,
                        tint,
                        quad["alpha"],
                        1.0,
                        True,
                        False,
                        True,
                        False,
                    ),
                )
            )

    draw_items.sort(key=lambda item: (item[0], item[1]))
    for _po, _z, args in draw_items:
        (
            p0, p1, p2, uv0, uv1, uv2,
            tex_arr, fm, tint, alpha_mul, shade,
            two_sided, no_dtest, no_dset, wrap_uv,
        ) = args
        _rasterize_triangle(
            fb, zbuf, p0, p1, p2, uv0, uv1, uv2,
            tex_arr, fm, tint, alpha_mul, shade,
            two_sided=two_sided,
            no_depth_test=no_dtest,
            no_depth_set=no_dset,
            simulate_addalpha=simulate_addalpha,
            wrap_uv=wrap_uv,
        )

    out_u8 = np.clip(fb * 255.0, 0.0, 255.0).astype(np.uint8)
    img = Image.fromarray(out_u8)
    if show_atch or show_clid or show_ruler:
        _draw_overlays_on_image(img, parsed, node_mats, cam, show_atch=show_atch, show_clid=show_clid, show_ruler=show_ruler)
    return img


def _pick_seq(parsed: Dict[str, Any], prefixes: Tuple[str, ...]) -> Dict[str, Any]:
    seqs = parsed.get("seqs", [])
    for pref in prefixes:
        for sq in seqs:
            if str(sq["name"]).lower().startswith(pref):
                return sq
    return seqs[0] if seqs else {"name": "Default", "start": 0, "end": 1000}


def render_vfx_sheet(
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    audit_rep: Dict[str, Any],
    *,
    cell: int = 256,
    ab_addalpha: bool = False,
) -> Image.Image:
    """Render a 4-frame VFX filmstrip across Dark Slate (top) and Bright Grass (bottom), or DX9 A/B compare."""
    # Prefer the longest primary active sequence (Stand over short Birth ramp-up) so peak beams/ribbons/particles show clearly
    seqs = parsed.get("seqs", [])
    stand_sq = next((s for s in seqs if str(s["name"]).lower().startswith("stand")), None)
    birth_sq = next((s for s in seqs if str(s["name"]).lower().startswith("birth")), None)
    if stand_sq is not None and int(stand_sq["duration"]) >= 120:
        sq = stand_sq
        fracs = (0.12, 0.36, 0.62, 0.86)
    elif birth_sq is not None:
        sq = birth_sq
        fracs = (0.15, 0.40, 0.65, 0.85)
    else:
        sq = seqs[0] if seqs else {"name": "Default", "start": 0, "end": 1000}
        fracs = (0.15, 0.40, 0.65, 0.85)
    s0, s1 = int(sq["start"]), int(sq["end"])
    dur = max(1, s1 - s0)
    # Full active span for particle/ribbon continuity when Stand follows Birth
    eval_range = (int(birth_sq["start"]) if birth_sq else s0, s1)
    header_h = 44
    pad = 8
    cols = 4
    rows = 2
    sheet_w = cols * cell + (cols + 1) * pad
    sheet_h = header_h + rows * (cell + 22) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(15)
    f_lbl = _load_font(12)

    st = parsed["stats"]
    fm_txt = " ".join(f"FM{k}:{v}" for k, v in sorted(st["filterModes"].items()))
    title = f"{parsed['sourcePath']}  |  Tris:{st['triangles']}  PRE2:{st['emitters']}  RIBB:{st['ribbons']}  [{fm_txt}]  Err:{audit_rep['errors']} Warn:{audit_rep['warnings']}"
    draw.text((12, 12), title, fill=(242, 214, 138), font=f_title)

    row_specs = (
        [("原材质 (暗石板)", "slate", False), ("模拟 AddAlpha(4) (暗石板)", "slate", True)]
        if ab_addalpha
        else [("War3 DX9 · 暗色星渊石板", "slate", False), ("War3 DX9 · 明亮青草地", "grass", False)]
    )

    for r_idx, (row_title, gnd, sim_aa) in enumerate(row_specs):
        y0 = header_h + pad + r_idx * (cell + 22 + pad)
        for c_idx, frac in enumerate(fracs):
            x0 = pad + c_idx * (cell + pad)
            tms = s0 + dur * frac
            frame = render_model_frame(
                parsed, blp_cache, tms,
                seq_range=eval_range, width=cell, height=cell,
                ground=gnd, camera_preset="combat", simulate_addalpha=sim_aa,
            )
            canvas.paste(frame, (x0, y0))
            draw.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], outline=(58, 68, 88), width=1)
            lbl = f"{row_title if c_idx == 0 else sq['name']}  t={int(tms)}ms ({int(frac * 100)}%)"
            draw.text((x0 + 4, y0 + cell + 4), lbl, fill=(198, 210, 228), font=f_lbl)

    return canvas


def render_hero_sheet(
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    audit_rep: Dict[str, Any],
    *,
    resource_root: Path,
    cell: int = 256,
) -> Image.Image:
    """Render an 8-panel Hero inspection sheet: 4 angles (with ATCH/CLID/Ruler) + 3 sequences + 3D Portrait CAMS."""
    header_h = 44
    pad = 8
    cols, rows = 4, 2
    sheet_w = cols * cell + (cols + 1) * pad
    sheet_h = header_h + rows * (cell + 22) + (rows + 1) * pad
    canvas = Image.new("RGB", (sheet_w, sheet_h), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(15)
    f_lbl = _load_font(12)

    st = parsed["stats"]
    title = (
        f"[HERO] {parsed['sourcePath']}  |  Tris:{st['triangles']}  Size:{st['fileSize'] // 1024}KB  "
        f"SEQS:{len(parsed['seqs'])}  ATCH:{st['attachments']}  CLID:{st['collisions']}  "
        f"Err:{audit_rep['errors']} Warn:{audit_rep['warnings']}"
    )
    draw.text((12, 12), title, fill=(242, 214, 138), font=f_title)

    sq_stand = _pick_seq(parsed, ("stand",))
    sq_atk = _pick_seq(parsed, ("attack",))
    sq_spell = _pick_seq(parsed, ("spell channel", "spell"))

    top_views = [
        ("War3 56° 战斗视角", "combat", False, False, False),
        ("正视图 + ATCH/CLID", "front", True, True, False),
        ("侧视图 + 90u 身高尺", "side", False, True, True),
        ("背视图 (检查背面穿模)", "back", False, False, False),
    ]
    for ci, (lbl, preset, s_atch, s_clid, s_ruler) in enumerate(top_views):
        x0 = pad + ci * (cell + pad)
        y0 = header_h + pad
        s0, s1 = int(sq_stand["start"]), int(sq_stand["end"])
        im = render_model_frame(
            parsed, blp_cache, s0 + (s1 - s0) * 0.25,
            seq_range=(s0, s1), width=cell, height=cell,
            ground="slate", camera_preset=preset,
            show_atch=s_atch, show_clid=s_clid, show_ruler=s_ruler,
        )
        canvas.paste(im, (x0, y0))
        draw.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], outline=(58, 68, 88), width=1)
        draw.text((x0 + 4, y0 + cell + 4), lbl, fill=(198, 210, 228), font=f_lbl)

    # Bottom row: Stand, Attack, Spell/Channel, and paired *_Portrait.mdx via CAMS
    bot_seqs = [
        (f"动作: {sq_stand['name']} (50%)", sq_stand, 0.50),
        (f"动作: {sq_atk['name']} (45%)", sq_atk, 0.45),
        (f"动作: {sq_spell['name']} (50%)", sq_spell, 0.50),
    ]
    y_bot = header_h + pad + (cell + 22 + pad)
    for ci, (lbl, sq, frac) in enumerate(bot_seqs):
        x0 = pad + ci * (cell + pad)
        s0, s1 = int(sq["start"]), int(sq["end"])
        im = render_model_frame(
            parsed, blp_cache, s0 + (s1 - s0) * frac,
            seq_range=(s0, s1), width=cell, height=cell,
            ground="grass" if ci == 0 else "slate", camera_preset="combat",
        )
        canvas.paste(im, (x0, y_bot))
        draw.rectangle([x0, y_bot, x0 + cell - 1, y_bot + cell - 1], outline=(58, 68, 88), width=1)
        draw.text((x0 + 4, y_bot + cell + 4), lbl, fill=(198, 210, 228), font=f_lbl)

    # 4th bottom slot: Paired 3D Portrait rendered with exact CAMS camera!
    x_port = pad + 3 * (cell + pad)
    src_file = resource_root / parsed["sourcePath"]
    port_file = src_file.with_name(src_file.stem + "_Portrait.mdx")
    port_parsed = parse_mdx_file(port_file, resource_root) if port_file.is_file() else (parsed if parsed.get("cameras") else None)
    if port_parsed and port_parsed.get("cameras"):
        psq = _pick_seq(port_parsed, ("portrait", "stand"))
        ps0, ps1 = int(psq["start"]), int(psq["end"])
        pw = int(cell * 0.82)
        pim = render_model_frame(
            port_parsed, blp_cache, ps0 + (ps1 - ps0) * 0.25,
            seq_range=(ps0, ps1), width=pw, height=cell,
            ground="black", camera_preset="cams",
        )
        frame_bg = Image.new("RGB", (cell, cell), (10, 12, 18))
        ox = (cell - pw) // 2
        frame_bg.paste(pim, (ox, 0))
        fd = ImageDraw.Draw(frame_bg)
        fd.rectangle([ox, 0, ox + pw - 1, cell - 1], outline=(212, 175, 85), width=2)
        canvas.paste(frame_bg, (x_port, y_bot))
        p_lbl = f"3D头像 CAMS ({Path(port_parsed['sourcePath']).name})"
    else:
        draw.rectangle([x_port, y_bot, x_port + cell - 1, y_bot + cell - 1], fill=(22, 24, 34), outline=(180, 70, 70))
        draw.text((x_port + 28, y_bot + cell // 2 - 8), "无 *_Portrait / CAMS", fill=(240, 110, 110), font=f_lbl)
        p_lbl = "3D头像 (缺失)"
    draw.text((x_port + 4, y_bot + cell + 4), p_lbl, fill=(242, 214, 138), font=f_lbl)

    return canvas


def render_portrait_sheet(
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    audit_rep: Dict[str, Any],
    *,
    cell: int = 320,
) -> Image.Image:
    """Render a 2-panel 3D Portrait inspection sheet: exact CAMS framing + Front overview."""
    sq = _pick_seq(parsed, ("portrait", "stand"))
    s0, s1 = int(sq["start"]), int(sq["end"])
    header_h = 44
    pad = 10
    w = cell * 2 + pad * 3
    h = header_h + cell + 24 + pad * 2
    canvas = Image.new("RGB", (w, h), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(15)
    f_lbl = _load_font(12)
    draw.text(
        (12, 12),
        f"[PORTRAIT] {parsed['sourcePath']} | CAMS:{len(parsed['cameras'])} | Err:{audit_rep['errors']} Warn:{audit_rep['warnings']}",
        fill=(242, 214, 138),
        font=f_title,
    )
    pw = int(cell * 0.80)
    im_cam = render_model_frame(
        parsed, blp_cache, s0 + (s1 - s0) * 0.25,
        seq_range=(s0, s1), width=pw, height=cell,
        ground="black", camera_preset="cams" if parsed.get("cameras") else "front",
    )
    ox = pad + (cell - pw) // 2
    canvas.paste(im_cam, (ox, header_h + pad))
    draw.rectangle([ox, header_h + pad, ox + pw - 1, header_h + pad + cell - 1], outline=(212, 175, 85), width=2)
    draw.text((pad + 4, header_h + pad + cell + 4), "CAMS 实机头像取景 (4:5)", fill=(242, 214, 138), font=f_lbl)

    im_front = render_model_frame(
        parsed, blp_cache, s0 + (s1 - s0) * 0.25,
        seq_range=(s0, s1), width=cell, height=cell,
        ground="slate", camera_preset="front",
    )
    x2 = pad * 2 + cell
    canvas.paste(im_front, (x2, header_h + pad))
    draw.rectangle([x2, header_h + pad, x2 + cell - 1, header_h + pad + cell - 1], outline=(58, 68, 88), width=1)
    draw.text((x2 + 4, header_h + pad + cell + 4), "正面全览 (检查头饰/刘海层级)", fill=(198, 210, 228), font=f_lbl)
    return canvas


def _transform_points_mat4(pts: np.ndarray, m4_col: Optional[List[float]]) -> np.ndarray:
    if m4_col is None or len(pts) == 0:
        return pts
    m = np.array(m4_col, dtype=np.float32).reshape(4, 4).T  # column-major -> row-major
    return (pts @ m[:3, :3].T) + m[:3, 3][None, :]


def _transform_normals_mat4(norms: np.ndarray, m4_col: Optional[List[float]]) -> np.ndarray:
    if m4_col is None or len(norms) == 0:
        return norms
    m = np.array(m4_col, dtype=np.float32).reshape(4, 4).T
    out = norms @ m[:3, :3].T
    nlen = np.linalg.norm(out, axis=1, keepdims=True)
    return np.where(nlen > 1e-6, out / np.maximum(nlen, 1e-6), norms)


def _unit_world_mat4(x: float, y: float, z: float, facing_deg: float, scale: float = 1.0) -> List[float]:
    r = math.radians(facing_deg)
    c, s = math.cos(r) * scale, math.sin(r) * scale
    return [
        c, s, 0.0, 0.0,
        -s, c, 0.0, 0.0,
        0.0, 0.0, scale, 0.0,
        float(x), float(y), float(z), 1.0,
    ]


def _pick_seq_for_anim(parsed: Dict[str, Any], anim_name: str, age_sec: float) -> Tuple[float, Tuple[int, int]]:
    seqs = parsed.get("seqs", [])
    if not seqs:
        return 0.0, (0, 1000)
    want = (anim_name or "").strip().lower()
    sq = None
    if want:
        sq = next((s for s in seqs if str(s["name"]).lower() == want), None)
        if sq is None:
            sq = next((s for s in seqs if str(s["name"]).lower().startswith(want)), None)
    if sq is None:
        sq = next((s for s in seqs if str(s["name"]).lower().startswith("stand")), None) or seqs[0]
    s0, s1 = int(sq["start"]), int(sq["end"])
    dur = max(1, s1 - s0)
    age_ms = max(0.0, age_sec * 1000.0)
    if sq.get("nonLooping"):
        t_ms = min(float(s1), float(s0) + age_ms)
    else:
        t_ms = float(s0) + (age_ms % float(dur))
    return t_ms, (s0, s1)


def _pick_vfx_time(parsed: Dict[str, Any], age_sec: float) -> Tuple[float, Tuple[int, int]]:
    seqs = parsed.get("seqs", [])
    if not seqs:
        return 0.0, (0, 1000)
    birth = next((s for s in seqs if str(s["name"]).lower().startswith("birth")), None)
    stand = next((s for s in seqs if str(s["name"]).lower().startswith("stand")), None)
    age_ms = max(0.0, age_sec * 1000.0)
    if birth and stand:
        bdur = max(1, int(birth["end"]) - int(birth["start"]))
        sdur = max(1, int(stand["end"]) - int(stand["start"]))
        if age_ms <= bdur:
            return float(birth["start"]) + age_ms, (int(birth["start"]), int(stand["end"]))
        return float(stand["start"]) + ((age_ms - bdur) % float(sdur)), (int(birth["start"]), int(stand["end"]))
    sq = stand or birth or seqs[0]
    s0, s1 = int(sq["start"]), int(sq["end"])
    dur = max(1, s1 - s0)
    if sq.get("nonLooping"):
        return min(float(s1), float(s0) + age_ms), (s0, s1)
    return float(s0) + (age_ms % float(dur)), (s0, s1)


def _collect_instance_draw_items(
    draw_items: List[Tuple[int, float, tuple]],
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    cam: Dict[str, Any],
    light_dir: np.ndarray,
    t_ms: float,
    seq_range: Tuple[int, int],
    world_mat4: Optional[List[float]] = None,
) -> None:
    global_seqs = parsed.get("globalSeqs", [])
    node_mats = eval_node_matrices(parsed, t_ms, seq_range)
    materials = parsed.get("materials", [])
    textures = parsed.get("textures", [])
    tex_anims = parsed.get("texAnims", [])
    geoa_by_gid = {int(ga["geosetId"]): ga for ga in parsed.get("geosetAnims", [])}

    tex_arrs: Dict[int, tuple] = {}
    for tex in textures:
        levels = blp_cache.mipmaps(tex.get("path", ""), int(tex.get("replaceableId", 0)))
        tex_arrs[int(tex["id"])] = levels, (tex["wrapWidth"],tex["wrapHeight"])

    for gs in parsed.get("geosets", []):
        gid = int(gs["id"])
        mid = int(gs["materialId"])
        if not (0 <= mid < len(materials)):
            continue
        mat = materials[mid]
        ga = geoa_by_gid.get(gid)
        ga_alpha = 1.0
        ga_color = np.array([1.0, 1.0, 1.0], dtype=np.float32)
        if ga is not None:
            ga_alpha = sample_scalar(ga.get("kgao"), t_ms, float(ga.get("alpha", 1.0)), global_seqs, seq_range)
            if ga.get("kgac"):
                c = sample_vec3(ga["kgac"], t_ms, tuple(ga.get("color", [1.0, 1.0, 1.0])), global_seqs, seq_range)
                ga_color = np.array(c, dtype=np.float32)
            elif ga.get("useColor"):
                ga_color = np.array(ga.get("color", [1.0, 1.0, 1.0]), dtype=np.float32)
        if ga_alpha <= 0.005:
            continue

        verts_w, norms_w = skin_geoset(gs, node_mats)
        if len(verts_w) == 0:
            continue
        verts_w = _transform_points_mat4(verts_w, world_mat4)
        norms_w = _transform_normals_mat4(norms_w, world_mat4)
        sx, sy, vz = _project_points(verts_w, cam)
        uvs = (
            np.frombuffer(gs["_uvsBytes"], dtype="<f4").reshape(gs["vertexCount"], 2)
            if len(gs["_uvsBytes"]) == gs["vertexCount"] * 8
            else np.zeros((gs["vertexCount"], 2), dtype=np.float32)
        )
        indices = np.frombuffer(gs["_indicesBytes"], dtype="<u2")

        for lyr in mat.get("layers", []):
            fm = int(lyr["filterMode"])
            sflags = int(lyr["shadingFlags"])
            unshaded = bool(sflags & 0x01)
            two_sided = bool(sflags & 0x10)
            no_dtest = bool(sflags & 0x40)
            no_dset = bool(sflags & 0x80)
            l_alpha = sample_scalar(lyr.get("kmta"), t_ms, float(lyr.get("alpha", 1.0)), global_seqs, seq_range)
            tot_alpha = ga_alpha * l_alpha
            if tot_alpha <= 0.005:
                continue
            tid = int(round(sample_scalar(lyr.get("kmtf"), t_ms, float(lyr.get("textureId", 0)), global_seqs, seq_range)))
            tex_arr = tex_arrs.get(tid)
            if tex_arr is None:
                continue
            du, dv = 0.0, 0.0
            tva_id = int(lyr.get("tvertexAnimId", -1))
            if 0 <= tva_id < len(tex_anims):
                du, dv, _ = sample_vec3(tex_anims[tva_id].get("ktat"), t_ms, (0.0, 0.0, 0.0), global_seqs, seq_range)
            pass_ord = 0 if fm in (0, 1) else (1 if fm in (2, 5, 6) else 2)
            tint = ga_color if mat.get("constantColor") or ga is not None else np.array([1.0, 1.0, 1.0], dtype=np.float32)
            for ti in range(0, len(indices) - 2, 3):
                i0, i1, i2 = int(indices[ti]), int(indices[ti + 1]), int(indices[ti + 2])
                z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
                if z_avg <= cam["near"]:
                    continue
                if unshaded:
                    shade = 1.0
                else:
                    fn = norms_w[i0] + norms_w[i1] + norms_w[i2]
                    fl = float(np.linalg.norm(fn)) or 1.0
                    ndotl = max(0.0, float(np.dot(fn / fl, light_dir)))
                    shade = min(1.15, 0.44 + 0.68 * ndotl)
                draw_items.append(
                    (
                        pass_ord,
                        -z_avg if pass_ord > 0 else z_avg,
                        (
                            (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                            (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                            (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                            (float(uvs[i0, 0]) + du, float(uvs[i0, 1]) + dv),
                            (float(uvs[i1, 0]) + du, float(uvs[i1, 1]) + dv),
                            (float(uvs[i2, 0]) + du, float(uvs[i2, 1]) + dv),
                            tex_arr, fm, tint, tot_alpha, shade,
                            two_sided, no_dtest, no_dset, True,
                        ),
                    )
                )

    for strip in eval_ribbons(parsed, t_ms, seq_range):
        mid = strip["materialId"]
        if not (0 <= mid < len(materials)):
            continue
        mat = materials[mid]
        sv = _transform_points_mat4(strip["verts"], world_mat4)
        sx, sy, vz = _project_points(sv, cam)
        uvs = strip["uvs"]
        indices = strip["indices"]
        tint = np.array(strip["color"], dtype=np.float32)
        for lyr in mat.get("layers", []):
            fm = int(lyr["filterMode"])
            tex_arr = tex_arrs.get(int(lyr.get("textureId", 0)))
            if tex_arr is None:
                continue
            pass_ord = 1 if fm in (2, 5, 6) else 2
            for ti in range(0, len(indices) - 2, 3):
                i0, i1, i2 = int(indices[ti]), int(indices[ti + 1]), int(indices[ti + 2])
                z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
                if z_avg <= cam["near"]:
                    continue
                draw_items.append(
                    (
                        pass_ord,
                        -z_avg,
                        (
                            (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                            (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                            (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                            (float(uvs[i0, 0]), float(uvs[i0, 1])),
                            (float(uvs[i1, 0]), float(uvs[i1, 1])),
                            (float(uvs[i2, 0]), float(uvs[i2, 1])),
                            tex_arr, fm, tint, strip["alpha"], 1.0,
                            True, False, True, False,
                        ),
                    )
                )

    pre2_to_mtls = {0: 2, 1: 4, 2: 5, 3: 6, 4: 1}
    for quad in eval_particles_pre2(parsed, t_ms, seq_range, cam["right"], cam["up"]):
        tex_arr = tex_arrs.get(quad["textureId"])
        if tex_arr is None:
            continue
        fm = pre2_to_mtls.get(quad["pre2FilterMode"], 4)
        qv = _transform_points_mat4(quad["verts"], world_mat4)
        sx, sy, vz = _project_points(qv, cam)
        uvs = quad["uvs"]
        tint = np.array(quad["color"], dtype=np.float32)
        pass_ord = 1 if fm in (2, 5, 6) else 2
        for i0, i1, i2 in ((0, 1, 2), (0, 2, 3)):
            z_avg = float((vz[i0] + vz[i1] + vz[i2]) / 3.0)
            if z_avg <= cam["near"]:
                continue
            draw_items.append(
                (
                    pass_ord,
                    -z_avg,
                    (
                        (float(sx[i0]), float(sy[i0]), float(vz[i0])),
                        (float(sx[i1]), float(sy[i1]), float(vz[i1])),
                        (float(sx[i2]), float(sy[i2]), float(vz[i2])),
                        (float(uvs[i0, 0]), float(uvs[i0, 1])),
                        (float(uvs[i1, 0]), float(uvs[i1, 1])),
                        (float(uvs[i2, 0]), float(uvs[i2, 1])),
                        tex_arr, fm, tint, quad["alpha"], 1.0,
                        True, False, True, False,
                    ),
                )
            )


def render_skill_storyboard(
    recording: Dict[str, Any],
    resource_root: Path,
    blp_cache: BlpCache,
    *,
    cell: int = 280,
    ground: str = "slate",
    frame_indices: Optional[List[int]] = None,
    framing: Optional[Tuple[float, float, float]] = None,
    guides: bool = True,
    arena_camera: bool = False,
    effect_filter=None,
) -> Image.Image:
    """Render a 3D Arena Storyboard from a Live-Lua skill replay recording."""
    frames = recording.get("frames", [])
    if not frames:
        raise ValueError("Recording contains no frames")

    # Pick 5 timestamps covering the active VFX window
    # Persistent wing/lamp anchors and elemental status marks outlive the cast.
    # Pick the actual contacts rather than five evenly spaced idle frames.
    highlights = {
        ("H004", "q"): (.00, .05, .15, .30, .50),
        ("H004", "w"): (.00, .10, .20, .40, .65),
        ("H004", "e"): (.00, .10, .20, .35, .55),
        ("H004", "r"): (.10, .35, .85, 1.10, 1.60, 1.95),
        ("H004", "eq"): (.10, .30, .65, .75, .95, 1.20),
        ("H001", "q"): (.00, .05, .13, .23, .44),
        ("H001", "w"): (.00, .08, .17, .31, .51),
        ("H001", "e"): (.00, .10, .23, .48, .85),
        ("H001", "r"): (.00, .06, .16, .35, .57, .98),
        ("H001", "ewqr"): (.13, .74, 1.40, 1.75, 2.09, 2.40, 2.95),

        ("H007", "wq"): (.04, .25, .49, .66, .82),
        ("H008","q"): (0, .10, .25, .46, 2.75, 3.15),
        ("H008","w"): (0, .12, .25, .37, 2.75, 3.15),
        ("H008","e"): (0, .15, .26, 1.8, 2.75, 3.15),
        ("H008","r"): (.10, .25, .53, 1.13, 1.40, 3.15),
        ("H008","wqer"): (.12,.70,1.35,1.92,2.36,2.98,3.32,3.84),
        ("H009", "q"): (.00, .08, .15, .24, .36, .56),
        ("H009", "r"): (.05, .40, 1.25, 3.90, 4.60, 4.90),
        ("H010", "w"): (.10, .40, .50, .65, .85, 1.15),
        ("H011", "q"): (.025,.10,.20,.30,.44),
        ("H011", "w"): (.10,.25,.40,.60,.80),
        ("H011", "e"): (.025,.10,.25,.40,.55),
        ("H011", "r"): (.15,.40,.55,.65,.76,.95),
        ("H011", "qwe"): (.12,.86,1.07,1.36,1.60,1.86),
        ("H011", "re"): (.35,.56,.65,.75,1.05,1.30),
        ("H012", "re"): (.40, 1.0, 1.90, 2.07, 2.35),
        ("H013", "wq"): (.07, .30, .59, .68, .87),
        ("H013", "r"): (.18, .72, .86, 1.08, 1.22),
        ("H014", "w"): (.03, .15, .25, .36, .46),
        ("H014", "r"): (.10, .28, .49, 1.39, 2.32),
        ("H014", "qwr"): (.15, .90, 1.70, 2.60, 3.50),
        ("H014", "qre"): (.18, 1.10, 1.30, 2.00, 2.90),
        ("H018", "qwer"): (.19, .53, .83, 1.62, 2.02, 2.61, 3.30, 3.77),
        ("H018", "r"): (.12, .42, .64, .83, 1.05, 1.21, 1.44, 1.93),
        ("H018", "e"): (.12, .36, .59, .76, .91, 1.09),
        ("H020", "q"): (.07,.15,.20,.25,.34,.44,.60),
        ("H020", "w"): (.10,.32,.52,.65,.76,.93,1.12),
        ("H020", "e"): (.06,.17,.31,.55,1.5,3.85,4.15),
        ("H020", "r"): (.12,.30,.65,.90,1.18,1.52,1.88,2.16,2.37,2.58,2.86),
        ("H020", "eq"): (.08,.19,.39,.53,.60,.66,.71,.76,.85,.98),
        ("H020", "wa"): (.06,.18,.26,.35,.45,.55,.75),
        ("H020", "rw"): (.30,.63,.94,1.12,1.43,1.68,1.88,2.13,2.36,2.55,2.87),
        ("H020", "eqrwq"): (.16,.45,.67,.78,1.21,1.69,2.17,2.50,2.85,3.13,3.32,3.46,3.71),
        ("H019", "qwer"): (.05, .22, .46, .88, 1.28, 1.68, 2.06, 2.48, 3.16, 3.34, 4.10),
        ("H019", "q"): (.05, .20, .42, .55, .74),
        ("H019", "w"): (.05, .18, .33, .44, .62),
        ("H019", "e"): (.08, .22, .38, .48, .62, .86),
        ("H019", "r"): (.10, .42, .68, .80, .90, 1.12, 1.46),
        ("H017", "qwer"): (.16, .70, .97, 1.54, 1.83, 2.73, 3.32, 3.94),
        ("H017", "r"): (.12, .34, .76, 1.00, 1.32, 1.56),
        ("H016", "wqer"): (.57, 1.00, 1.50, 2.32, 3.01, 5.21, 5.78, 6.18),
        ("H016", "q"): (.20, .32, .40, .50, .64),
        ("H016", "w"): (.20, .65, .92, 1.03, 1.32),
        ("H016", "e"): (.08, .30, .44, .79, .99),
        ("H016", "r"): (.55, 1.55, 2.25, 2.48, 2.67, 2.92, 3.38),
        ("H015", "wqr"): (.16, .77, 1.31, 1.73, 2.56, 3.02),
        ("H015", "r"): (.12, .32, .50, .90, 1.38, 1.84),
        ("H015", "q"): (.05, .15, .35, 1.10, 2.10),
        ("H015", "w"): (.05, .15, .25, .40, .55),
        ("H015", "e"): (.10, .20, .35, .50, .65),
    }
    kit = (recording.get("heroId"), recording.get("slot"))
    if kit == ("H007","ea"):
        areas = recording["telemetry"]["castAreas"]
        hit = next((a["time"] for a in areas if a["slot"]=="a"),1.3)
        highlights[kit] = (.10, .83, (.885+hit)/2, hit+.02, hit+.11, hit+.21, hit+.35)
    active_idxs = [i for i, f in enumerate(frames) if f.get("effects")]
    if frame_indices:
        pick_idxs = frame_indices
    elif kit in highlights:
        pick_idxs = [min(len(frames)-1, round(t / recording["dt"])) for t in highlights[kit]]
    elif recording.get("heroId") == "H012" and recording.get("slot") == "qwe":
        pick_idxs = [min(len(frames)-1, round(t / recording["dt"])) for t in (.15, 1.00, 1.40, 1.65, 1.95)]
    elif len(active_idxs) >= 5:
        lo, hi = active_idxs[0], active_idxs[-1]
        pick_idxs = [int(round(lo + (hi - lo) * p)) for p in (0.04, 0.22, 0.45, 0.70, 0.90)]
    else:
        hi = max(0, len(frames) - 1)
        pick_idxs = [int(round(hi * p)) for p in (0.0, 0.2, 0.45, 0.7, 0.92)]

    # Pre-parse all unique existing custom MDX models referenced in recording
    parsed_cache: Dict[str, Optional[Dict[str, Any]]] = {}
    for mp in recording.get("modelsUsed", []):
        norm = str(mp).replace("\\", "/").lstrip("/")
        full = resource_root / norm
        if full.is_file():
            try:
                parsed_cache[norm] = parse_mdx_file(full, resource_root)
            except Exception:
                parsed_cache[norm] = None
        else:
            parsed_cache[norm] = None

    # Review passes may isolate parts of an effect. Keep unit models and camera unchanged.
    effects_cache = parsed_cache if effect_filter is None else {
        path: effect_filter(path, model) for path, model in parsed_cache.items() if model is not None
    }

    # Compute arena camera framing caster (0,0) and target (tx,ty)
    tgt = recording.get("target", {"x": 480.0, "y": 220.0, "z": 0.0})
    cx = float(tgt["x"]) * 0.48
    cy = float(tgt["y"]) * 0.48
    cz = float(tgt.get("z", 0.0)) * 0.5 + 48.0
    span = max(460.0, math.hypot(float(tgt["x"]), float(tgt["y"])) * 1.35)
    if kit == ("H001", "e"):
        cx, cy, cz, span = 0., 0., 60., 830.
    elif kit[0] == "H001":
        # Keep the caster, the whole impact footprint and the raised guard in frame.
        reach = math.hypot(tgt["x"], tgt["y"])
        cx, cy = tgt["x"]*.70, tgt["y"]*.70
        cz = 118. if kit[1] in ("r", "ewqr") else 65.
        span = max(1080., reach+690.)
        if kit[1] == "ewqr":
            cx, cy, span = tgt["x"]*.51, tgt["y"]*.51, max(1280., reach+920.)
    elif kit[0] == "H007" and kit[1] in ("q", "wq", "ea"):
        direction = math.atan2(tgt["y"], tgt["x"])
        cx, cy = 404 * math.cos(direction), 404 * math.sin(direction)
        span = max(span, 1170.)
    elif kit[0] == "H007" and kit[1] in ("w","r"):
        cx, cy, span = tgt["x"]*.74, tgt["y"]*.74, 1310.
    elif kit == ("H009", "q"):
        direction = math.atan2(tgt["y"], tgt["x"])
        cx, cy, span = 320*math.cos(direction), 320*math.sin(direction), 980.
    elif kit == ("H009", "r"):
        cx, cy, span = 62., 0., 1270.
    elif kit == ("H010", "w"):
        cx, cy, span = float(tgt["x"]), float(tgt["y"]), 980.
    elif kit[0] == "H011":
        reach = math.hypot(tgt["x"], tgt["y"])
        if kit[1] == "w":
            cx, cy, cz, span = 0., 0., 88., 810.
        elif kit[1] == "q":
            span = max(610., reach + 410.)
        elif kit[1] == "e":
            cx, cy, cz, span = tgt["x"]*.2, tgt["y"]*.2, 135., max(1130., reach+860.)
        else:
            cx, cy, cz, span = tgt["x"]*.7, tgt["y"]*.7, 192., max(1400., reach+910.)
    elif kit[0] == "H004":
        if kit[1] in ("q", "eq"):
            cx, cy = tgt["x"]*.64, tgt["y"]*.64
            span = max(968., math.hypot(tgt["x"],tgt["y"])+685.)
        else:
            cx, cy = 0., 0.
            span = {"w": 860., "e": 1030., "r": 1360.}.get(kit[1],span)
    elif kit[0] == "H008":
        radius = {"r":430, "wqer":430, "w":300, "q":320}.get(kit[1],100)
        reach = math.hypot(tgt["x"],tgt["y"])
        cx, cy, cz = tgt["x"]*.69, tgt["y"]*.69, 95.
        span = max(780., reach + radius + 230, radius * 2.87)
    elif kit == ("H013", "r"):
        cx, cy, span = 0., 0., 1220.
    elif kit[0] == "H014" and kit[1] in ("w", "r", "qwr", "qre"):
        cx, cy, span = (float(tgt["x"]), float(tgt["y"]), 1240.) if kit[1].startswith("q") else (0., 0., 1240.)
    elif kit[0] == "H018":
        ratio = .53 if kit[1] == "w" else .80
        cx, cy, cz = tgt["x"]*ratio, tgt["y"]*ratio, 122.
        span = max(930., math.hypot(tgt["x"],tgt["y"])+500.)
        if kit[1] in ("qwer", "r"):
            span = max(span, 1420.)
    elif kit[0] == "H020":
        key = kit[1]
        reach = math.hypot(tgt["x"], tgt["y"])
        if key in ("w","wa"):
            cx,cy,cz,span=0.,0.,84.,915.
        elif key in ("r","rw","eqrwq"):
            cx,cy,cz = tgt["x"]*.78,tgt["y"]*.78,184.
            span = max(1370. if key != "eqrwq" else 1590.,reach+816.)
        else:
            cx,cy,cz=tgt["x"]*.57,tgt["y"]*.57,83.
            span=max(1110. if key != "eq" else 1400., reach+615.)
    elif kit[0] == "H019":
        reach = math.hypot(tgt["x"], tgt["y"])
        step = kit[1]
        if step in ("q", "qwer"):
            direction = math.atan2(tgt["y"], tgt["x"])
            cx, cy, cz = 330 * math.cos(direction), 330 * math.sin(direction), 88.
            span = max(1480., reach + 900.)
        elif step == "w":
            direction = math.atan2(tgt["y"], tgt["x"])
            cx, cy, cz = 190 * math.cos(direction), 190 * math.sin(direction), 84.
            span = max(1040., reach + 560.)
        elif step == "e":
            cx, cy, cz = tgt["x"]*.78, tgt["y"]*.78, 110.
            span = max(1120., reach + 610.)
        else:
            cx, cy, cz = tgt["x"]*.78, tgt["y"]*.78, 178.
            span = max(1500., reach + 910.)
    elif kit[0] == "H017":
        radius = {"e":235, "w":85, "q":210}.get(kit[1],330)
        reach = 0. if kit[1] == "e" else math.hypot(tgt["x"], tgt["y"])
        factor = .70 if reach else 0.
        cx, cy, cz = tgt["x"]*factor, tgt["y"]*factor, 78.
        span = max(780., reach+radius*2+135)
    elif kit[0] == "H016":
        direction = math.atan2(tgt["y"], tgt["x"])
        landing = min(560., math.hypot(tgt["x"], tgt["y"]) * (.65 if kit[1] == "wqer" else 1))
        distance, span = {"q": (145., 730.), "w": (landing, 790.), "e": (380., 1090.),
                          "r": (540., 1510.), "wqer": (landing+390., 1620.)}[kit[1]]
        cx, cy, cz = distance*math.cos(direction), distance*math.sin(direction), 70.
    elif kit[0] == "H015" and kit[1] in ("wqr", "w", "r", "q", "e"):
        direction = math.atan2(tgt["y"], tgt["x"])
        distance = 145. if kit[1] == "q" else (370. if kit[1] == "e" else 295.)
        cx, cy = distance * math.cos(direction), distance * math.sin(direction)
        span = 640. if kit[1] == "q" else (1120. if kit[1] == "e" else 1010.)
    if recording.get("heroId") == "H012" and recording.get("slot") == "qwe":
        cx, cy = float(tgt["x"]) * .75, float(tgt["y"]) * .75
        span = max(990.0, span * 1.45)
    if framing is not None:
        cx, cy, span = framing
    pitch = math.radians(46.0)
    dist = span * 1.48
    eye = (cx - dist * math.cos(pitch) * 0.18, cy - dist * math.cos(pitch) * 0.98, cz + dist * math.sin(pitch))
    if arena_camera:
        cx, cy, cz = tgt["x"]*.48, tgt["y"]*.48, 45.
        dist, pitch = recording["cameraDistance"], math.radians(56.)
        eye = (cx,cy-dist*math.cos(pitch),cz+dist*math.sin(pitch))
    cam = _build_camera(eye, (cx, cy, cz), 34. if arena_camera else 38., cell, cell, near_clip=8.0, far_clip=8000.0)
    light_dir = np.array([0.48, -0.42, 0.77], dtype=np.float32)
    light_dir /= float(np.linalg.norm(light_dir))

    cols = len(pick_idxs)
    header_h = 46
    pad = 8
    sheet_w = cols * cell + (cols + 1) * pad
    sheet_h = header_h + cell + 26 + pad * 2
    canvas = Image.new("RGB", (sheet_w, sheet_h), (14, 17, 24))
    draw = ImageDraw.Draw(canvas)
    f_title = _load_font(15)
    f_lbl = _load_font(12)
    f_small = _load_font(10)

    au = recording.get("audit", {})
    bm = au.get("beamMetrics", {})
    tel = recording.get("telemetry", {})
    beam_txt = f"  BeamErr:{bm.get('maxTipErr', 0):.2f}u" if bm.get("samples", 0) > 0 else ""
    hdr = (
        f"[SKILL REPLAY] {recording['heroId']}:{recording['slot'].upper()} {recording['skillName']}  |  "
        f"地形:{recording['terrainMode']}  靶:{recording['dummyMode']}({int(tgt['x'])},{int(tgt['y'])})  "
        f"FX:{tel.get('totalEffectsCreated', 0)}/{tel.get('totalEffectsDestroyed', 0)}{beam_txt}  "
        f"Err:{au.get('errors', 0)} Warn:{au.get('warnings', 0)}"
    )
    draw.text((12, 13), hdr, fill=(242, 214, 138), font=f_title)

    def proj1(pt: Tuple[float, float, float]) -> Optional[Tuple[float, float]]:
        sx, sy, vz = _project_points(np.array([pt], dtype=np.float32), cam)
        if vz[0] <= cam["near"]:
            return None
        return float(sx[0]), float(sy[0])

    backdrop = (_court_backdrop(cam, resource_root, blp_cache, recording["terrainMode"])
                if ground == "court" else _make_ground_backdrop(cell, cell, ground))
    _, terrain_depth = _terrain_rays(cam, recording.get("terrainMode","flat"))
    for ci, fidx in enumerate(pick_idxs):
        fr = frames[fidx]
        fb = backdrop.copy()
        zbuf = terrain_depth.copy()
        draw_items: List[Tuple[int, float, tuple]] = []

        # Collect caster hero model
        for u in fr.get("units", []):
            mp = str(u.get("modelPath", "")).replace("\\", "/").lstrip("/")
            pm = parsed_cache.get(mp)
            if pm is not None:
                tms, srange = _pick_seq_for_anim(pm, u.get("anim", "stand"), float(u.get("animAgeSec", fr["t"])))
                wm = _unit_world_mat4(u["x"], u["y"], u["z"], u.get("facingDeg", 0.0), u.get("modelScale", 1.0))
                _collect_instance_draw_items(draw_items, pm, blp_cache, cam, light_dir, tms, srange, wm)

        # Collect all active custom VFX models
        for e in fr.get("effects", []):
            mp = str(e.get("modelPath", "")).replace("\\", "/").lstrip("/")
            pm = effects_cache.get(mp)
            if pm is not None:
                tms, srange = _pick_vfx_time(pm, float(e.get("ageSec", 0.0)) * float(e.get("speed", 1.0)))
                _collect_instance_draw_items(draw_items, pm, blp_cache, cam, light_dir, tms, srange, e.get("mat4"))

        draw_items.sort(key=lambda item: (item[0], item[1]))
        for _po, _z, dargs in draw_items:
            (
                p0, p1, p2, uv0, uv1, uv2,
                tex_arr, fm, tint, alpha_mul, shade,
                two_sided, no_dtest, no_dset, wrap_uv,
            ) = dargs
            _rasterize_triangle(
                fb, zbuf, p0, p1, p2, uv0, uv1, uv2,
                tex_arr, fm, tint, alpha_mul, shade,
                two_sided=two_sided, no_depth_test=no_dtest, no_depth_set=no_dset,
                simulate_addalpha=False, wrap_uv=wrap_uv,
            )

        tile = Image.fromarray(np.clip(fb * 255.0, 0.0, 255.0).astype(np.uint8))
        td = ImageDraw.Draw(tile, "RGBA")

        # Draw terrain reference rings for caster, dummies, and beam aim alignment vectors
        for u in fr.get("units", []) if guides else ():
            ux, uy, uz, tz = float(u["x"]), float(u["y"]), float(u["z"]), float(u.get("terrainZ", 0.0))
            ring_pts = []
            rad = 34.0 if u.get("role") == "caster" else 28.0
            for k in range(17):
                ang = 2.0 * math.pi * k / 16
                p = proj1((ux + math.cos(ang) * rad, uy + math.sin(ang) * rad, tz + 2.0))
                if p:
                    ring_pts.append(p)
            col_ring = (72, 240, 128, 220) if u.get("role") == "caster" else (248, 86, 86, 230)
            if len(ring_pts) >= 2:
                td.line(ring_pts, fill=col_ring, width=2)
            if u.get("role") == "dummy":
                p0, p1 = proj1((ux, uy, tz)), proj1((ux, uy, tz + 78.0))
                if p0 and p1:
                    td.line([p0, p1], fill=(248, 96, 96, 220), width=3)
                    td.ellipse([p1[0] - 5, p1[1] - 5, p1[0] + 5, p1[1] + 5], fill=(255, 110, 110, 235))
            elif float(u.get("flyHeight", 0.0)) > 8.0:
                p0, p1 = proj1((ux, uy, tz)), proj1((ux, uy, uz))
                if p0 and p1:
                    td.line([p0, p1], fill=(120, 220, 255, 175), width=1)

        for al in fr.get("aimLines", []) if guides else ():
            pa = proj1(tuple(al["origin"]))
            pb = proj1(tuple(al["tip"]))
            if pa and pb:
                td.line([pa, pb], fill=(56, 232, 255, 170), width=1)
                td.ellipse([pb[0] - 4, pb[1] - 4, pb[0] + 4, pb[1] + 4], outline=(56, 232, 255, 240), width=2)

        for tt in fr.get("floatTexts", [])[:4] if guides else ():
            pt = proj1((float(tt["x"]), float(tt["y"]), float(tt["z"])))
            if pt and 0 <= pt[0] < cell and 0 <= pt[1] < cell:
                clean = str(tt["text"])
                # Strip War3 |cAARRGGBB and |r color codes for crisp overlay
                import re
                clean = re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", clean)
                td.text((max(4, pt[0] - 24), max(4, pt[1] - 6)), clean[:16], fill=(255, 226, 122, 240), font=f_small)

        x0 = pad + ci * (cell + pad)
        y0 = header_h + pad
        canvas.paste(tile, (x0, y0))
        draw.rectangle([x0, y0, x0 + cell - 1, y0 + cell - 1], outline=(58, 68, 88), width=1)
        caster_u = next((u for u in fr.get("units", []) if u.get("role") == "caster"), None)
        fly_s = f" Z+{int(caster_u['flyHeight'])}" if caster_u and caster_u.get("flyHeight", 0) > 1 else ""
        lbl = f"t={fr['t']:.2f}s | FX:{len(fr['effects'])}{fly_s}"
        draw.text((x0 + 4, y0 + cell + 4), lbl, fill=(198, 210, 228), font=f_lbl)

    return canvas


def render_asset_sheet(
    model_path: Path,
    resource_root: Path,
    blp_cache: BlpCache,
    *,
    ab_addalpha: bool = False,
    cell: int = 256,
) -> Tuple[Image.Image, Dict[str, Any]]:
    parsed = parse_mdx_file(model_path, resource_root)
    audit_rep = audit_parsed_model(parsed, blp_cache, resource_root=resource_root)
    atype = parsed["assetType"]
    if atype in ("hero", "boss_unit"):
        img = render_hero_sheet(parsed, blp_cache, audit_rep, resource_root=resource_root, cell=cell)
    elif atype == "portrait":
        img = render_portrait_sheet(parsed, blp_cache, audit_rep, cell=max(256, cell))
    else:
        img = render_vfx_sheet(parsed, blp_cache, audit_rep, cell=cell, ab_addalpha=ab_addalpha)
    return img, audit_rep


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Offscreen DX9 preview renderer for War3 MDX800 VFX, Hero models, and Live-Lua Skill Replay")
    parser.add_argument("--resource-dir", default=str(REPO_ROOT / "map" / "resource"))
    parser.add_argument("--model", default="", help="Relative .mdx path inside map/resource (comma-separated allowed)")
    parser.add_argument("--dir", default="", help="Render all .mdx inside relative subdirectory")
    parser.add_argument("--all-heroes", action="store_true", help="Render all detected hero models")
    parser.add_argument("--ab-addalpha", action="store_true", help="Render Real DX9 vs Simulated AddAlpha(4) A/B compare")
    parser.add_argument("--skill", default="", help="Live-Lua skill replay storyboard, e.g. H009:r or H009:r,H010:r")
    parser.add_argument("--target", default="480,220", help="Target x,y for --skill replay")
    parser.add_argument("--terrain", default="slope", choices=("flat", "slope"), help="Terrain mode for --skill replay")
    parser.add_argument("--dummy", default="single", choices=("single", "pack", "none"), help="Target dummy setup for --skill")
    parser.add_argument("--ground", default="slate", choices=("slate", "grass", "stone", "black", "court"))
    parser.add_argument("--arena-camera", action="store_true", help="Use the configured arena distance and WebGL battle view")
    parser.add_argument("--no-guides", action="store_true", help="Hide replay aim lines, dummy markers and text")
    parser.add_argument("--cell", type=int, default=256, help="Cell resolution per frame (default 256)")
    parser.add_argument("--out", default="/tmp/vfx_preview", help="Output directory for PNG inspection sheets")
    args = parser.parse_args(argv)

    root = Path(args.resource_dir).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    blp_cache = BlpCache(root)

    if args.skill:
        from skill_replay import SkillReplayClient  # noqa: E402
        tx_s, ty_s = args.target.split(",", 1)
        tx, ty = float(tx_s), float(ty_s)
        client = SkillReplayClient(root)
        total_err = 0
        total_warn = 0
        try:
            specs = [s.strip() for s in args.skill.split(",") if s.strip()]
            for sp in specs:
                hero_id, slot = sp.split(":", 1)
                rec = client.record_skill(
                    hero_id.strip(), slot.strip().lower(),
                    target_x=tx, target_y=ty, terrain_mode=args.terrain, dummy_mode=args.dummy,
                )
                img = render_skill_storyboard(rec, root, blp_cache, cell=args.cell, ground=args.ground,
                                              guides=not args.no_guides, arena_camera=args.arena_camera)
                out_name = f"skill__{hero_id.strip()}_{slot.strip().lower()}_{args.terrain}.png"
                img.save(out_dir / out_name)
                au = rec["audit"]
                total_err += au["errors"]
                total_warn += au["warnings"]
                print(
                    f"[skill] {hero_id}:{slot} ({rec['skillName']}) -> {out_name} "
                    f"err={au['errors']} warn={au['warnings']} maxTipErr={au['beamMetrics']['maxTipErr']}u"
                )
        finally:
            client.close()
        print(f"[summary] rendered {len(specs)} skill storyboards -> {out_dir} (errors={total_err}, warnings={total_warn})")
        return 1 if total_err > 0 else 0

    targets: List[Path] = []
    if args.model:
        for item in args.model.split(","):
            item = item.strip()
            if item:
                targets.append(root / item)
    elif args.dir:
        targets = sorted((root / args.dir).rglob("*.mdx"))
    elif args.all_heroes:
        for p in sorted(root.rglob("*.mdx")):
            if parse_mdx_file(p, root)["assetType"] in ("hero", "boss_unit"):
                targets.append(p)
    else:
        defaults = [
            "astral/models/AstralBeamRay.mdx",
            "astral/models/AstralMaiden.mdx",
            "dafeiyu/models/DeepSeekWhale.mdx",
            "jinhsi/models/Jinhsi.mdx",
            "shunguang/models/YeShunguang.mdx",
            "dragonknight/models/DragonBreathCone.mdx",
        ]
        targets = [root / d for d in defaults if (root / d).is_file()]

    total_err = 0
    total_warn = 0
    for mp in targets:
        img, rep = render_asset_sheet(mp, root, blp_cache, ab_addalpha=args.ab_addalpha, cell=args.cell)
        suffix = "_ab" if args.ab_addalpha else ""
        out_name = mp.relative_to(root).as_posix().replace("/", "__").replace(".mdx", f"{suffix}.png")
        out_path = out_dir / out_name
        img.save(out_path)
        total_err += rep["errors"]
        total_warn += rep["warnings"]
        print(
            f"[render] {rep['sourcePath']:44s} ({rep['assetType']:8s}) -> {out_name} "
            f"err={rep['errors']} warn={rep['warnings']}"
        )

    print(f"[summary] rendered {len(targets)} sheets -> {out_dir} (errors={total_err}, warnings={total_warn})")
    return 1 if total_err > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
