"""Millimetre authoring space and procedural PBR material library for NineTail (九尾狐仙).
Units: millimetres during authoring, scaled to metres on finish().
Blender space: Z up, front faces -Y. GLB export: Y up, front faces +Z.
"""
import sys
from pathlib import Path
from math import *
from random import Random
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / 'Atelier'))

from studio import (
    bpy, V, scene, palette, pieces, mat, ball, sweep, grid, loft,
    sheet, finish, curve, path, gauss, interp, beads
)

OUT = ROOT / 'Review' / 'NineTail'
OUT.mkdir(parents=True, exist_ok=True)
FAST = 'draft' in sys.argv or 'head' in sys.argv or 'skull' in sys.argv
rng = Random(2026)

# Isolate NineTail materials cleanly from Atelier's default material pool.
for image in list(bpy.data.images):
    bpy.data.images.remove(image)
for material in list(bpy.data.materials):
    bpy.data.materials.remove(material)
palette.clear()
pieces.clear()


def pigment(k, hex_color, rough=0.54, glow=0.0, metal=0.0, spec=0.14):
    """Register a solid PBR material with clean specular settings."""
    mat(k, hex_color, metal, rough, glow)
    m = palette[k]
    m.use_backface_culling = False
    bs = m.node_tree.nodes['Principled BSDF']
    bs.inputs['Specular'].default_value = spec
    return m


def paint(k, rgb, roughness=0.56, emit=0.0, spec=0.16, metal=0.0):
    """Bake an sRGB float/0..255 colour field into an embedded PNG texture."""
    h, w, _ = rgb.shape
    im = bpy.data.images.new('NineTail_' + k, width=w, height=h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb / 255.0, 0.0, 1.0)
    im.pixels.foreach_set(rgba.ravel())
    im.pack()
    mat(k, 'ffffff', metal, roughness)
    m = palette[k]
    m.use_backface_culling = False
    tree = m.node_tree
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = im
    node.location = (-440, 260)
    bs = tree.nodes['Principled BSDF']
    bs.inputs['Specular'].default_value = spec
    tree.links.new(node.outputs[0], bs.inputs['Base Color'])
    if emit:
        tree.links.new(node.outputs[0], bs.inputs['Emission'])
        bs.inputs['Emission Strength'].default_value = emit
    return m


def embedded_noncolor(material, name, rgb01, pos):
    """Pack a non-color data image (normal/roughness) directly into the material."""
    h, w = rgb01.shape[:2]
    im = bpy.data.images.new('NineTail_' + name, width=w, height=h, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    buf = np.ones((h, w, 4), dtype=np.float32)
    buf[:, :, :3] = np.clip(rgb01, 0.0, 1.0)
    im.pixels.foreach_set(buf.ravel())
    im.pack()
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.location = pos
    node.image = im
    return node.outputs[0]


def ramp(k, stops, gloss=0.52, glow=0.06, metal=0.0, weave=0.0, spec=0.14):
    """Smooth directional shading ramp across U with optional fabric micro-weave."""
    v, u = np.mgrid[0:1:512j, 0:1:256j]
    ns = np.array([[t, *bytes.fromhex(c)] for t, c in stops], dtype=np.float32)
    rgb = np.stack([np.interp(u, ns[:, 0], ch) for ch in ns.T[1:]], axis=-1)
    if weave:
        grain = (
            np.sin(220 * u + 340 * v) * np.cos(370 * u - 260 * v)
            + np.random.default_rng(3117).normal(0, 0.45, u.shape)
        )
        rgb = rgb + weave * grain[..., None]
    paint(k, rgb, gloss, glow, spec=0.40 if metal else spec, metal=metal)


def closed(k, pts, r, n=8):
    sweep(k, list(pts) + [pts[0]], r, n, ref=(0, 0, 1))


def trace(k, pts, width=0.36, steps=6):
    if isinstance(width, list):
        sweep(k, pts, [max(0.01, x) for x in width], steps)
    else:
        sweep(k, pts, width, steps)


def strip(k, rows, flip=False, reverse=False):
    nv = len(rows) - 1
    nu = len(rows[0]) - 1
    uv = [
        [
            (0.996 * (nu - j if reverse else j) / nu + 0.002, 0.996 * i / nv + 0.002)
            for j in range(nu + 1)
        ]
        for i in range(nv + 1)
    ]
    sheet(k, rows, uv, False, flip)


def linepair(k, left, right, divisions=14, bulge=0.0, ink=None, reverse=False, flip=False):
    """Interpolate two spatial border curves into a cambered ribbon/panel."""
    rows = []
    for a, b in zip(left, right):
        a = V(a)
        b = V(b)
        row = []
        for j in range(divisions + 1):
            t = j / divisions
            off = sin(pi * t) * min(1.0, (b - a).length / 10.0)
            row.append(a.lerp(b, t) - V((0, bulge * off, 0)))
        rows.append(row)
    strip(k, rows, flip=flip, reverse=reverse)
    if ink:
        trace(ink, left, 0.28)
        trace(ink, right, 0.28)
    return rows


def section(fn, key, rings, slices=96, flip=False):
    """Sweep a closed lofted section with clean seam UV continuity."""
    rows = []
    for r in rings:
        rows.append([fn(tau * (i / slices - 0.5), r) for i in range(slices + 1)])
    strip(key, rows, flip=flip)
    return rows


def petal(k, at, w, bulge=0.0, steps=22, flip=False):
    """Tapered organic petal ribbon with optional central ridge."""
    rows = []
    for i in range(steps + 1):
        t = i / steps
        width = w * (0.01 + sin(pi * t) ** 0.72) * (0.54 + 0.85 * t)
        rows.append([at(t, u * width, bulge * (1.0 - abs(u)) * sin(pi * t)) for u in (-1, -0.5, 0, 0.5, 1)])
    grid(k, rows, False, flip)


def sakura_flower(center, normal, up_hint, radius, layers=2,
                  outer_k='sakura_mid', inner_k='sakura_light', core_k='gold_bright'):
    """Construct a layered 3D five-petal sakura blossom oriented onto any surface."""
    c = V(center)
    n = V(normal).normalized()
    u = V(up_hint)
    u = (u - n * u.dot(n))
    if u.length < 1e-4:
        u = n.orthogonal()
    u.normalize()
    r_axis = n.cross(u).normalized()

    for layer in range(layers):
        sc = 1.0 if layer == 0 else 0.64
        lift_base = 0.0 if layer == 0 else radius * 0.14
        rot_off = 0.0 if layer == 0 else pi / 5.0
        k = outer_k if layer == 0 else inner_k
        for i in range(5):
            ang = rot_off + tau * i / 5.0
            d_rad = r_axis * cos(ang) + u * sin(ang)
            d_tan = -r_axis * sin(ang) + u * cos(ang)
            L = radius * sc
            W = L * 0.44
            rows = []
            for st in range(13):
                t = st / 12.0
                # Classic sakura notched tip.
                width = W * (0.14 + 0.86 * sin(pi * t ** 0.78) ** 0.75)
                cup = (0.14 + 0.22 * layer) * L * (t ** 1.25) + lift_base
                row = []
                for j in range(9):
                    s = j / 4.0 - 1.0
                    notch = 1.0 - 0.14 * (t ** 4) * exp(-(s / 0.24) ** 2)
                    bulge = L * 0.06 * sin(pi * t) * (1.0 - s * s)
                    pt = c + d_rad * (L * t * notch) + d_tan * (s * width) + n * (cup + bulge)
                    row.append(pt)
                rows.append(row)
            strip(k, rows)
    # Golden stamen cluster at the centre.
    beads(core_k, c + n * (radius * 0.16), radius * 0.16)
    for i in range(6):
        ang = tau * i / 6.0
        d = r_axis * cos(ang) + u * sin(ang)
        tip = c + d * (radius * 0.26) + n * (radius * 0.26)
        path(core_k, [c + n * (radius * 0.10), tip], [radius * 0.025, radius * 0.016], 5)
        beads('ivory_glow', tip, radius * 0.036)


def golden_bell(center, radius, axis=(0, 0, -1), mount_dir=(0, 0, 1)):
    """Antique gold shrine bell (suzu) with raised equatorial rib, top loop and slit."""
    c = V(center)
    ax = V(axis).normalized()
    up = V(mount_dir).normalized()
    t1 = ax.orthogonal().normalized()
    t2 = ax.cross(t1).normalized()

    # Main spherical bronze-gold bell body
    rows = []
    for i in range(25):
        th = pi * (i / 24.0 - 0.5) * 0.985
        r_ring = radius * cos(th)
        z_off = radius * sin(th)
        # Subtle equatorial double flange
        flange = radius * 0.095 * exp(-(th / 0.11) ** 2)
        rows.append([
            c + ax * z_off + (r_ring + flange) * (t1 * cos(tau * j / 32) + t2 * sin(tau * j / 32))
            for j in range(33)
        ])
    strip('gold_bell', rows)
    # Dark lower acoustic slot & gold equatorial ring
    ring_pts = [c + (radius * 1.08) * (t1 * cos(tau * j / 36) + t2 * sin(tau * j / 36)) for j in range(36)]
    closed('gold_bright', ring_pts, radius * 0.065, 8)
    slot_pts = [
        c + ax * (radius * 0.88 * cos(a)) + t1 * (radius * 0.88 * sin(a))
        for a in [(-0.55 + 1.1 * j / 16) for j in range(17)]
    ]
    trace('ink_dark', slot_pts, radius * 0.095, 6)
    # Top mounting ring & pearl bead
    cap_c = c + up * (radius * 1.06)
    beads('gold_bright', cap_c, radius * 0.24)
    loop_pts = [
        cap_c + up * (radius * 0.28 + radius * 0.22 * cos(tau * j / 24))
        + t1 * (radius * 0.22 * sin(tau * j / 24))
        for j in range(24)
    ]
    closed('gold_dark', loop_pts, radius * 0.065, 6)


def chinese_knot(center, normal, up_hint, scale=18.0, cord_r=2.3, k='crimson_cord'):
    """Layered four-ear auspicious Chinese knot (同心盘长结) for hair & waist."""
    c = V(center)
    n = V(normal).normalized()
    u = V(up_hint)
    u = (u - n * u.dot(n))
    if u.length < 1e-4:
        u = n.orthogonal()
    u.normalize()
    r = n.cross(u).normalized()

    def P(x, y, z=0.0):
        return c + r * (x * scale) + u * (y * scale) + n * (z * scale)

    # Central woven diamond
    for ang in (0.0, pi * 0.5):
        ca, sa = cos(ang), sin(ang)
        loop = []
        for i in range(41):
            t = tau * i / 40.0
            lx = 0.44 * cos(t)
            ly = 0.26 * sin(t)
            x = lx * ca - ly * sa
            y = lx * sa + ly * ca
            z = 0.08 * sin(2 * t) + 0.09
            loop.append(P(x, y, z))
        trace(k, loop, cord_r, 8)
    # Four symmetrical outer ears (clover/butterfly loops)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ear = []
            for i in range(29):
                t = i / 28.0
                a = pi * t
                lx = sx * (0.28 + 0.78 * sin(a) ** 0.85)
                ly = sy * (0.24 + 0.56 * sin(a) ** 0.9 + 0.16 * cos(tau * t))
                lz = 0.05 + 0.06 * sin(a)
                ear.append(P(lx, ly, lz))
            trace(k, ear, cord_r * 0.95, 8)
    beads('gold_bright', P(0, 0, 0.14), cord_r * 1.15)


def tassel(top, length=68.0, spread=12.0, axis=(0, 0, -1), k='crimson_tassel'):
    """Silky multi-strand red/pink tassel with golden cap."""
    p0 = V(top)
    ax = V(axis).normalized()
    t1 = ax.orthogonal().normalized()
    t2 = ax.cross(t1).normalized()
    beads('gold_bright', p0, spread * 0.34)
    sweep('gold_dark', [p0 + ax * (spread * 0.15), p0 + ax * (spread * 0.72)],
          [spread * 0.36, spread * 0.46], 16)
    # Outer silky strands
    for ring_i, (count, r_scale) in enumerate([(14, 1.0), (8, 0.52)]):
        for i in range(count):
            a = tau * (i + 0.35 * ring_i) / count
            d = t1 * cos(a) + t2 * sin(a)
            pts = []
            for j in range(7):
                t = j / 6.0
                rad = spread * r_scale * (0.34 + 0.66 * (t ** 0.78))
                wobble = spread * 0.06 * sin(t * pi + i)
                pts.append(p0 + ax * (spread * 0.65 + length * t) + d * (rad + wobble))
            path(k, pts, [spread * w for w in (0.14, 0.14, 0.13, 0.12, 0.10, 0.08, 0.04)], 6, steps=4)


# ---------------------------------------------------------------------------
# Core solid & ramp materials for NineTail
# ---------------------------------------------------------------------------
pigment('ink_dark', '2a1828', rough=0.62, glow=0.08)
pigment('liner_plum', '3c1f36', rough=0.58, glow=0.10)
pigment('brow_pink', '9f6d82', rough=0.62, glow=0.12)
pigment('lip_rose', 'd9788e', rough=0.40, glow=0.14, spec=0.28)
pigment('lip_line', '9e465c', rough=0.55, glow=0.10)
pigment('eye_white_glint', 'fffbff', rough=0.18, glow=0.82, spec=0.45)
pigment('skin_warm', 'fae0da', rough=0.62, glow=0.13, spec=0.12)
pigment('skin_blush', 'f0b4bc', rough=0.64, glow=0.11, spec=0.12)
pigment('nail_pink', 'ffdfe3', rough=0.28, glow=0.14, spec=0.35)

# Hair accent strands & shadows
pigment('hair_shadow', 'b284a6', rough=0.52, glow=0.09, spec=0.16)
pigment('hair_tip_dark', '231826', rough=0.58, glow=0.04, spec=0.12)

# Fur (fox ears & giant tail)
pigment('fur_white', 'f8f5fc', rough=0.68, glow=0.14, spec=0.10)
pigment('fur_silver', 'd4cfe0', rough=0.70, glow=0.09, spec=0.09)
pigment('ear_inner_pink', 'e8b4c4', rough=0.66, glow=0.11, spec=0.10)

# Garments & ribbons
pigment('silk_white', 'fcf8fb', rough=0.48, glow=0.13, spec=0.18)
pigment('silk_cream', 'f4ecee', rough=0.52, glow=0.11, spec=0.16)
pigment('silk_lilac', 'd9d1ec', rough=0.46, glow=0.12, spec=0.20)
pigment('silk_blush', 'f2cedb', rough=0.48, glow=0.12, spec=0.18)
pigment('sakura_light', 'ffdbe8', rough=0.46, glow=0.16, spec=0.18)
pigment('sakura_mid', 'f2a4be', rough=0.48, glow=0.14, spec=0.18)
pigment('sakura_deep', 'd96f93', rough=0.50, glow=0.12, spec=0.16)
pigment('crimson_silk', '8c1a27', rough=0.44, glow=0.10, spec=0.22)
pigment('crimson_deep', '580e1a', rough=0.50, glow=0.07, spec=0.18)
pigment('crimson_cord', 'a81d2c', rough=0.48, glow=0.11, spec=0.18)
pigment('crimson_tassel', 'b82334', rough=0.44, glow=0.13, spec=0.20)
pigment('tassel_pink', 'd48ca4', rough=0.46, glow=0.14, spec=0.18)
pigment('jade_bead', '68c6e8', rough=0.18, glow=0.28, metal=0.08, spec=0.55)

# Metals & lacquer shoes
pigment('gold_bright', 'f5cf84', rough=0.24, metal=0.72, glow=0.16, spec=0.52)
pigment('gold_bell', 'c99a58', rough=0.28, metal=0.78, glow=0.10, spec=0.52)
pigment('gold_dark', '8a6337', rough=0.34, metal=0.70, glow=0.06, spec=0.46)
pigment('ivory_glow', 'fff5da', rough=0.32, metal=0.20, glow=0.26, spec=0.38)
pigment('shoe_lacquer', '17141e', rough=0.22, metal=0.18, glow=0.04, spec=0.42)
pigment('shoe_lining', '2c1c28', rough=0.54, metal=0.04, glow=0.04, spec=0.18)
pigment('shoe_sole', '120f17', rough=0.58, metal=0.05, glow=0.02, spec=0.16)

# Directional silk / satin ramps
ramp('ribbon_lilac', [
    (0.0, '9c93b8'), (0.08, 'dad3ee'), (0.30, 'f2eefb'), (0.52, 'e0d8f2'),
    (0.76, 'f5f0fc'), (0.93, 'c4bada'), (1.0, '948ab0')
], gloss=0.44, glow=0.12, weave=1.2)

ramp('pleat_crimson', [
    (0.0, '490b15'), (0.09, '7b1522'), (0.34, 'a01d2c'), (0.64, '8a1724'),
    (0.86, 'b02535'), (0.97, '62101c'), (1.0, '420913')
], gloss=0.48, glow=0.10, weave=1.8)

ramp('fur_tail_ramp', [
    (0.0, 'cac4d6'), (0.14, 'ebe7f4'), (0.42, 'faf8ff'), (0.68, 'ffffff'),
    (0.88, 'e8e3f2'), (1.0, 'c6bfd4')
], gloss=0.64, glow=0.14, weave=1.6)
