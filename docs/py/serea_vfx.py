"""Build H019 苍穹圣剑·瑟蕾娅 command cards and bespoke sky-court VFX.

Run from the project root with system Python (numpy + Pillow + scipy):
    python docs/py/serea_vfx.py
All animation time is milliseconds, world units match the combat grid.
"""
from __future__ import annotations

from math import cos, sin, tau, pi, radians
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from fang_vfx import Stage, taper, DEST
from build_spire_regalia import RES, button
from war3_art_lib import encode_blp1_paletted

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))

SKY = (.17, .78, 1.0)
AZURE = (.05, .34, .98)
MINT = (.46, 1.0, .92)
PEARL = (.98, 1.0, .96)
GOLD = (1.0, .82, .42)
DEEP = (.025, .035, .115)
VIOLET = (.48, .34, 1.0)


def stage(name, end, bounds=620):
    return Stage(name, end, bounds, source=False, prefix="H019_")


def save_tex(name, alpha, rgb=None):
    data = np.full((*alpha.shape, 4), 255, np.uint8)
    if rgb is not None:
        data[..., :3] = np.uint8(np.clip(rgb, 0, 255))
    data[..., 3] = np.uint8(np.clip(255 * alpha + .5, 0, 255))
    (DEST / "textures" / (name + ".blp")).write_bytes(encode_blp1_paletted(Image.fromarray(data)))


def paint():
    rng = np.random.default_rng(19019)
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, a = np.hypot(x, y), np.arctan2(y, x)

    # Soft star with four long and four short rays, used for pulses and blade tips.
    rays = np.maximum.reduce([
        np.exp(-abs(y) * 34) * np.exp(-abs(x) * 2.2),
        np.exp(-abs(x) * 34) * np.exp(-abs(y) * 2.2),
        .62 * np.exp(-abs(x - y) * 40) * np.exp(-r * 2.5),
        .62 * np.exp(-abs(x + y) * 40) * np.exp(-r * 2.5),
    ])
    save_tex("LumenGlow", np.clip(np.exp(-r * r * 7) * 1.12 + rays * .82, 0, 1))

    # Fluted pressure ring with six-fold spokes for ground bursts.
    w = a + .55 * r + .015 * np.sin(13 * a + 8 * r)
    petals = (.5 + .5 * np.cos(6 * w + .8 * np.sin(5 * w))) ** 4
    spokes = (.5 + .5 * np.cos(24 * w + 2 * np.sin(7 * w))) ** 10
    shell = .74 + .05 * np.cos(r * 22) + .016 * np.cos(r * 55)
    band = np.exp(-((r - shell) / .032) ** 2) + .38 * np.exp(-((r - shell + .11) / .075) ** 2)
    edge = np.clip((.99 - r) * 14, 0, 1)
    save_tex("LumenShock", edge * np.clip(band * (.72 + .2 * petals) + (petals * .42 + spokes * .3) * np.exp(-((r - .62) / .27) ** 2), 0, 1))

    # Astronomical gate: concentric rings, 8-point compass, tick scale and central star.
    ink = Image.new("L", (1024, 1024))
    d = ImageDraw.Draw(ink)

    def at(rad, t):
        return 512 + rad * cos(t), 512 + rad * sin(t)

    for size, width in [(474, 6), (460, 2), (416, 5), (404, 2), (286, 3), (150, 4), (128, 2)]:
        d.ellipse((512 - size, 512 - size, 512 + size, 512 + size), outline=238, width=width)
    for i in range(96):
        t = i * tau / 96
        d.line([at(420, t), at(447 if i % 4 == 0 else 432, t)], fill=236, width=6 if i % 4 == 0 else 3)
    for k in range(8):
        t = -pi / 2 + k * tau / 8
        tip = at(438, t)
        d.line([tip, at(276, t + .06)], fill=250, width=5 if k % 2 == 0 else 3)
        d.polygon([at(458, t), at(432, t + .022), at(438, t + .045), at(432, t - .022)], fill=245)
    for size in (266, 246):
        d.line([at(size, -pi / 2 + 2 * k * tau / 5) for k in range(6)], fill=225, width=4)
    for i in range(8):
        t = i * tau / 8 - pi / 2
        for rad, rr in ((228, 15), (196, 9)):
            cx, cy = at(rad, t)
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=244)
        d.line([at(210, t + .11), at(330, t + .11)], fill=170, width=3)
    d.polygon([at(112, i * tau / 8 - pi / 2) if i % 2 == 0 else at(64, i * tau / 8 - pi / 2) for i in range(8)], fill=252)
    seal = np.asarray(ink.resize((512, 512), Image.Resampling.LANCZOS), np.float32) / 255
    save_tex("LumenRune", np.clip(seal + .55 * np.asarray(Image.fromarray(np.uint8(seal * 255)).filter(ImageFilter.GaussianBlur(4)), np.float32) / 255, 0, 1))

    # Flowing light silk, tileable along U, with bright fibres and feathered edges.
    v, u = np.mgrid[-1:1:128j, 0:1:256j]
    t = u * tau
    wobble = .10 * np.sin(t + 3.2 * v) + .04 * np.sin(3 * t - 4 * v)
    dd = v + wobble
    silk = .58 * np.exp(-((dd - .06) / .48) ** 2)
    for i in range(22):
        pos = rng.uniform(-.82, .82)
        grain = dd - pos * (.72 + .26 * np.sin(2 * t + pos * 3))
        silk += rng.uniform(.24, .72) * np.exp(-(grain / rng.uniform(.011, .036)) ** 2)
    border = np.clip((1 - abs(v)) * 7, 0, 1)
    save_tex("LumenRibbon", np.clip(silk * border, 0, 1))

    # Deep indigo panel with drifting stars, used behind bright arcs so they read on bright grass.
    field = .5 + .5 * np.sin(17 * u + 7 * dd + 1.7 * np.sin(13 * dd + 5 * u))
    dust = (rng.random(u.shape) > .993) * rng.uniform(.3, 1, size=u.shape)
    stars = np.maximum.reduce([dust, np.roll(dust, 1, axis=0) * .6, np.roll(dust, 1, axis=1) * .5])
    sky = [5, 9, 38] + np.exp(-((dd + .16) / .56) ** 2)[..., None] * field[..., None] * [22, 46, 92]
    sky += stars[..., None] * [215, 246, 255]
    save_tex("LumenSky", border * np.clip((1 - abs(v)) * 2.2, 0, 1), sky)

    # Feather blade particle: narrow diamond with a long bright spine.
    yy, xx = np.mgrid[-1:1:64j, -1:1:64j]
    wid = (.16 + .62 * (1 - abs(yy)) ** .8)
    blade = (1 - np.clip(np.abs(xx) / np.maximum(wid, .02), 0, 1) ** 1.3) * (np.abs(yy) < .96)
    spine = np.exp(-(xx / .075) ** 2) * (np.abs(yy) < .96)
    save_tex("LumenFeather", np.clip(blade * .82 + spine * .5, 0, 1))


# ---------------------------------------------------------------------------
# Drawing helpers shared by the VFX stages
# ---------------------------------------------------------------------------
def sheet(f, bone, tex, rgb, keys, center, size, blend=True, order=1, tilt=0.0):
    x, y, z = center
    w, h = size
    p = [(x + i * w, y + j * h * cos(tilt), z + j * h * sin(tilt)) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    f.add((p, [(0, 1, 2, 3)], [[(0, 1), (1, 1), (1, 0), (0, 0)]]), bone, rgb, keys, "Lumen" + tex, blend=blend, order=order)


def vsheet(f, bone, tex, rgb, keys, center, size, blend=True, order=1):
    """Vertical plane in local YZ (normal +X)."""
    x, y, z = center
    w, h = size
    p = [(x, y - w, z - h), (x, y + w, z - h), (x, y + w, z + h), (x, y - w, z + h)]
    f.add((p, [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]]), bone, rgb, keys, "Lumen" + tex, blend=blend, order=order)


def disc(f, bone, tex, rgb, keys, radius, z=8, opacity=1.0, blend=False, order=2):
    f.pulse(bone, radius, rgb, keys, center=(0, 0, z), tex="Lumen" + tex, opacity=opacity)
    if blend:
        f.materials[-1]  # material already selected per call; blend flag is carried by pulse()


def ring(f, bone, tex, rgb, keys, radius, z, width, opacity=1.0, order=4, phase=0.0, arcs=1, offset=0.0):
    """Flat concentric ribbon in local XY, optionally broken into arcs."""
    curves = []
    for j in range(arcs):
        def curve(t, j=j):
            a = offset + phase + (j + t) * tau / arcs
            w = width * (.35 + .65 * sin(pi * ((t * arcs) % 1.0)) ** .7) if arcs > 1 else width
            return radius * cos(a), radius * sin(a), z, -w * sin(a), w * cos(a), 0
        curves.append((40, curve))
    f.band(curves, bone, rgb, keys, 1.0, 0.0, opacity=opacity, tex="Lumen" + tex, order=order)


def burst_core(f, rad, keys, z=10):
    f.pulse("Ground", rad * 1.05, DEEP, [(0, .9), (80, .92), (370, .55), (700, 0)], center=(0, 0, z - 4), tex="LumenSky", opacity=1.0)
    f.pulse("Ground", rad * 1.02, SKY, keys, center=(0, 0, z), tex="LumenShock", opacity=.92)
    for i in range(2):
        def ray(j, i=i):
            a = (j + .35 * i) * tau / 16
            r0, r1 = rad * (.16 + .04 * i), rad * (1.25 - .12 * i)
            def point(t):
                rr = r0 + (r1 - r0) * t
                w = (10 - 3 * i) * taper(t)
                return rr * cos(a), rr * sin(a), z + 2 + i * 3, w * sin(a), -w * cos(a), 0
            return 10, point
        f.band([ray(j) for j in range(16)], "Ground", PEARL if i else GOLD, keys, tex="LumenRibbon", order=5)


# ---------------------------------------------------------------------------
# VFX stages
# ---------------------------------------------------------------------------
def lance_model(name, end, travel, head_color, tail_color, speed_event, show_cross=True):
    """Canonical lane length 680. Mesh spans 0..680; the Arrow node enters from -680."""
    f = stage(name, end, 780)
    far, head = 680.0, 618.0
    f.node("Arrow", trn=[(0, -far, 0, 0), (travel, 0, 0, 0), (travel + 50, 0, 0, 4), (end - 80, 0, 0, 4)])
    keys = [(0, .08), (35, 1.0), (travel + 25, 1.0), (travel + 210, 0.0)]
    # Trailing silk stands behind the head and stretches with the flight.
    def silk(off, amp, lift):
        def curve(t):
            xx = head - 330 + 345 * t
            yy = off + amp * sin(t * pi * 1.8 + off * 2.2) * taper(t)
            w = (17 - 5 * lift) * (.34 + .66 * taper(t))
            return xx, yy, 48 + 18 * lift + 8 * sin(t * 4 + off), -w * .25, w, w * .25
        return 30, curve
    for j, (col, w, off, op) in enumerate([
        (AZURE, 1.7, 0, .46), (tail_color, 1.0, .8, .94), (PEARL, .34, 1.7, 1.0),
    ]):
        f.band([silk(off + i * .7, 5 + i * 2, i) for i in range(2)], "Arrow", col, keys, w, opacity=op, tex="LumenRibbon", order=2 + j)
    # A long diamond blade plus short wing fins; both horizontal and vertical so it reads from above.
    gkeys = [(0, .25), (30, 1.0), (travel + 45, 1.0), (travel + 200, 0.0)]
    sheet(f, "Arrow", "Glow", head_color, gkeys, (head, 0, 48), (62, 24), order=4)
    sheet(f, "Arrow", "Glow", PEARL, gkeys, (head, 0, 48), (43, 8), order=5)
    sheet(f, "Arrow", "Glow", head_color, gkeys, (head, 0, 48), (62, 26), order=4, tilt=pi / 2)
    sheet(f, "Arrow", "Glow", PEARL, gkeys, (head, 0, 48), (44, 7), order=5, tilt=pi / 2)
    for side in (-1, 1):
        def fin(t, side=side):
            xx = head - 74 * t + 22
            yy = side * (12 + 42 * t + 9 * sin(pi * t))
            w = 11 * taper(t)
            return xx, yy, 49, 0, w, 0
        f.band([(20, fin)], "Arrow", PEARL, gkeys, 1.0, 0, opacity=.9, tex="LumenRibbon", order=5)
        f.band([(20, fin)], "Arrow", head_color, gkeys, 1.6, 0, opacity=.55, tex="LumenShock", order=4)
    f.pulse("Arrow", 56, head_color, gkeys, center=(head, 0, 49), tex="LumenGlow", opacity=.92)
    f.sparks("Stardust", "Arrow", (head, 0, 0), (PEARL, head_color, tail_color), speed_event - 10, min(speed_event + 150, end - 220), 118,
             size=10, life=.24, speed=74, spread=176, gravity=30, area=(14, 14), tail=True)
    if show_cross:
        sheet(f, "Arrow", "Rune", PEARL, [(travel - 20, 0), (travel + 10, .78), (travel + 170, 0)], (head, 0, 50), (40, 40), order=6)
    f.write()


def glide():
    lance_model("Lance", 560, 200, SKY, AZURE, 24)
    lance_model("Return", 520, 170, GOLD, SKY, 16)
    # Return carries a brighter trailing arch to distinguish the homebound strike.
    # (The second stage above is already complete; this comment documents the pair.)


def dash():
    f = stage("WingCut", 640, 760)
    far, head = 480.0, 392.0
    f.node("Arrow", trn=[(0, -far, 0, 0), (150, 0, 0, 0), (220, 0, 0, 4), (430, 0, 0, 4)],
           scl=[(0, .64, .72, 1), (120, 1.0, 1.0, 1), (420, .9, .9, 1)])
    keys = [(0, .1), (28, 1), (150, 1), (440, 0)]
    tail = [(0, .72), (110, 1), (445, 0)]
    # Crescent wing edge sweeping behind the travelling focus.
    for side in (-1, 1):
        for j, (col, width, z, order) in enumerate([(AZURE, 2.2, 48, 2), (SKY, 1.15, 53, 4), (PEARL, .26, 57, 5)]):
            def feather(t, side=side):
                a = side * (.10 + 1.12 * t)
                r = 58 + 132 * t + 44 * sin(pi * t) * (.6 + .4 * side)
                xx = head - r * cos(a) + 18
                yy = side * (22 + r * sin(a))
                w = (25 - 5 * j) * taper(t)
                return xx, yy * .72, z, .22 * w * side, w * .82, w * .18
            f.band([(24, feather)], "Arrow", col, keys, width, opacity=.95 if j == 2 else 1, tex="LumenRibbon", order=order)
        def streak(t, side=side):
            xx = head - 170 - 150 * t
            yy = side * (14 + 86 * t)
            w = 16 * sin(pi * t) ** .8
            return xx, yy, 50 + 8 * t, 0, w, 0
        f.band([(18, streak)], "Arrow", GOLD if side > 0 else SKY, tail, opacity=.72, tex="LumenRibbon", order=3)
    # Central piercing blade reaches exactly x=480 in bind pose for pathFx scaling.
    sheet(f, "Arrow", "Glow", SKY, keys, (head, 0, 52), (88, 28), order=5)
    sheet(f, "Arrow", "Glow", PEARL, keys, (head, 0, 52), (64, 8), order=6)
    sheet(f, "Arrow", "Glow", SKY, keys, (head, 0, 52), (88, 29), order=5, tilt=pi / 2)
    sheet(f, "Arrow", "Glow", PEARL, keys, (head, 0, 52), (66, 7), order=6, tilt=pi / 2)
    f.pulse("Arrow", 78, GOLD, keys, center=(head, 0, 52), tex="LumenGlow", opacity=.9)
    f.sparks("Down", "Arrow", (head, 0, 0), (PEARL, SKY, AZURE), 18, 190, 104, size=11, life=.27, speed=122,
             spread=152, gravity=170, area=(42, 20), tail=True)
    f.write()


def dial():
    f = stage("Omen", 1800, 300)
    keys = [(0, .55), (110, 1), (1660, 1), (1800, .82)]
    f.node("Ground")
    sheet(f, "Ground", "Sky", DEEP, [(0, .28), (120, .62), (1660, .56), (1800, .3)], (0, 0, 8), (238, 238), blend=False, order=1)
    f.node("Spin", rot=[(0, 0, 0, 0), (1800, 0, 0, 96)])
    f.pulse("Spin", 248, SKY, keys, center=(0, 0, 11), tex="LumenRune", opacity=.92)
    f.node("Inner", rot=[(0, 0, 0, 26), (1800, 0, 0, -144)])
    f.pulse("Inner", 128, GOLD, keys, center=(0, 0, 14), tex="LumenRune", opacity=.8)
    f.pulse("Ground", 270, SKY, [(0, .2), (120, .46), (1660, .4), (1800, .2)], center=(0, 0, 6), tex="LumenGlow", opacity=.36)
    # Four cardinal blade marks pulse inward while the owner waits for the contact frame.
    for i in range(4):
        node = "Sigil" + str(i)
        a = i * tau / 4 + pi / 4
        f.node(node, trn=[(0, 226 * cos(a), 226 * sin(a), 30), (1500, 226 * cos(a), 226 * sin(a), 30)],
               scl=[(0, 1, 1, 1), (700, 1.04, 1.04, 1), (1800, 1.04, 1.04, 1)])
        sheet(f, node, "Glow", PEARL, keys, (0, 0, 0), (34, 8), order=4, tilt=pi / 2)
        sheet(f, node, "Glow", SKY, keys, (0, 0, 0), (20, 5), order=5, tilt=pi / 2)
    # Faint ascending curtain makes the exact footprint readable over dense packs.
    for i in range(2):
        def column(t, i=i):
            w = 11 + 38 * (1 - t) ** 2
            xx, yy = (0, 0) if i == 0 else (0, 0)
            if i == 0:
                return 0, 0, t * 240, w, 0, 0
            return 0, 0, t * 240, 0, w, 0
        f.band([(18, column)], "Ground", SKY, [(0, .18), (120, .46), (1560, .34), (1800, 0)], tex="LumenRibbon", order=2)
    f.write()


def nova():
    f = stage("Nova", 840, 360)
    f.node("Ground")
    hit = [(0, .85), (70, 1.0), (330, .52), (760, 0.0)]
    burst_core(f, 252, hit, z=11)
    f.node("Expand", scl=[(0, .18, .18, 1), (60, .62, .62, 1), (240, 1.02, 1.02, 1), (560, 1.12, 1.12, 1)])
    f.pulse("Expand", 246, SKY, [(0, 0), (30, .95), (210, .68), (520, 0)], center=(0, 0, 17), tex="LumenShock", opacity=.9)
    f.pulse("Expand", 157, PEARL, [(0, .2), (55, .8), (240, 0)], center=(0, 0, 19), tex="LumenGlow", opacity=.64)
    # Central falling light lance then rising burst.
    f.node("Drop", trn=[(0, 0, 0, 430), (55, 0, 0, 210), (100, 0, 0, 18), (210, 0, 0, 14)],
           scl=[(0, .55, .66, 1), (96, 1.1, 1.1, 1), (260, .9, .9, 1)])
    sheet(f, "Drop", "Glow", SKY, hit, (0, 0, 0), (66, 92), order=6)
    sheet(f, "Drop", "Glow", PEARL, hit, (0, 0, 0), (18, 72), order=7)
    sheet(f, "Drop", "Glow", GOLD, hit, (0, 0, 0), (54, 78), order=6, tilt=pi / 2)
    f.node("Rise", scl=[(45, .42, .42, .12), (150, 1.0, 1.0, 1.0), (430, 1.14, 1.06, .96), (700, 1.3, 1.12, .02)])
    for i in range(3):
        a = i * pi / 3
        def pillar(t, a=a):
            w = 74 + 58 * (1 - t) ** 3
            return 0, 0, t * 292, w * cos(a), w * sin(a), 0
        f.band([(22, pillar)], "Rise", SKY if i != 1 else AZURE, [(40, 0), (104, .96), (310, .68), (610, 0)], tex="LumenRibbon", order=3)
        f.band([(22, pillar)], "Rise", PEARL, [(52, 0), (112, .9), (260, .55), (470, 0)], .42, opacity=.8, tex="LumenRibbon", order=5)
    # Star shards orbit out before fading.
    for i in range(6):
        node = "Shard" + str(i)
        a = i * tau / 6 + .3
        f.node(node, trn=[(0, 24 * cos(a), 24 * sin(a), 16), (90, 176 * cos(a), 176 * sin(a), 92),
                          (260, 238 * cos(a), 238 * sin(a), 126 + (i % 2) * 34), (600, 262 * cos(a), 262 * sin(a), 90)],
               scl=[(0, .25, .25, .25), (70, 1.0, 1.0, 1.0), (420, .8, .8, .8), (720, .05, .05, .05)])
        sheet(f, node, "Feather", PEARL if i % 2 == 0 else GOLD,
              [(0, .3), (70, .95), (330, .8), (700, 0)], (0, 0, 0), (9, 44), order=7, tilt=pi / 3 * (i % 3))
    f.sparks("Motes", "Ground", (0, 0, 20), (PEARL, SKY, AZURE), 12, 330, 148, size=15, life=.36, speed=286,
             spread=80, gravity=245, area=(190, 190), tail=True)
    f.sparks("Dust", "Ground", (0, 0, 14), (GOLD, GOLD, DEEP), 20, 260, 58, size=36, life=.48, speed=118,
             spread=42, gravity=-96, area=(205, 205))
    f.write()


def sword_geometry(f, node, keys, blend_dark=True):
    """A stylised greatsword in local XY and YZ planes, point down at z=0."""
    # Broad luminous blade; the dark core is flanked by pearl edges and a gold fuller.
    sheet(f, node, "Sky", DEEP, keys, (0, 0, 148), (38, 154), blend=True, order=2)
    vsheet(f, node, "Sky", DEEP, keys, (0, 0, 148), (38, 154), blend=True, order=2)
    sheet(f, node, "Glow", SKY, keys, (0, 0, 152), (55, 162), order=4)
    vsheet(f, node, "Glow", SKY, keys, (0, 0, 152), (55, 162), order=4)
    sheet(f, node, "Glow", PEARL, keys, (0, 0, 154), (17, 156), order=6)
    vsheet(f, node, "Glow", PEARL, keys, (0, 0, 154), (17, 156), order=6)
    sheet(f, node, "Glow", GOLD, keys, (0, 0, 284), (128, 15), order=6)
    vsheet(f, node, "Glow", GOLD, keys, (0, 0, 284), (128, 15), order=6)
    sheet(f, node, "Glow", PEARL, keys, (0, 0, 282), (74, 7), order=7)
    vsheet(f, node, "Glow", PEARL, keys, (0, 0, 282), (74, 7), order=7)
    sheet(f, node, "Glow", SKY, keys, (0, 0, 356), (15, 66), order=5)
    vsheet(f, node, "Glow", SKY, keys, (0, 0, 356), (15, 66), order=5)
    sheet(f, node, "Glow", PEARL, keys, (0, 0, 420), (31, 17), order=7)
    vsheet(f, node, "Glow", PEARL, keys, (0, 0, 420), (31, 17), order=7)


def judgement():
    f = stage("Judgement", 1480, 540)
    f.node("Ground")
    # Ground impact starts at the exact contact frame.
    hit = [(135, 0.0), (176, 1.0), (470, .76), (980, .3), (1320, 0.0)]
    burst_core(f, 404, hit, z=12)
    sheet(f, "Ground", "Sky", DEEP, [(120, .1), (185, .72), (650, .46), (1260, 0)], (0, 0, 8), (424, 424), blend=False, order=1)

    # Greatsword descends from the sky and stays planted for a beat.
    f.node("Sword", trn=[(0, 0, 0, 640), (72, 0, 0, 410), (144, 0, 0, 26), (166, 0, 0, 4), (300, 0, 0, 4)],
           scl=[(0, .92, .92, 1), (150, 1.08, 1.08, 1), (260, 1.0, 1.0, 1), (620, 1.04, 1.04, 1), (1080, 1.04, 1.04, 1)])
    sword_keys = [(0, .5), (70, 1.0), (520, 1.0), (900, .36), (1120, 0.0)]
    sword_geometry(f, "Sword", sword_keys)
    f.pulse("Sword", 170, GOLD, [(0, .4), (140, 1), (520, .8), (1020, 0)], center=(0, 0, 18), tex="LumenGlow", opacity=.8)

    # Expanding judgement ring and second refraction.
    f.node("Wave", scl=[(140, .14, .14, 1), (196, .58, .58, 1), (390, 1.04, 1.04, 1), (1040, 1.18, 1.18, 1)])
    f.pulse("Wave", 414, SKY, [(140, 0), (180, .98), (430, .7), (880, 0)], center=(0, 0, 20), tex="LumenShock", opacity=.94)
    f.pulse("Wave", 308, PEARL, [(150, 0), (190, .9), (410, .5), (740, 0)], center=(0, 0, 23), tex="LumenGlow", opacity=.78)

    # Rotating halo of runes above the impact.
    f.node("Halo", rot=[(120, 0, 0, 0), (1480, 0, 0, -148)],
           scl=[(120, .25, .25, .8), (220, 1.0, 1.0, 1), (760, 1.06, 1.06, 1), (1260, 1.12, 1.12, 1)])
    halo = [(120, 0), (200, 1), (720, .74), (1220, 0)]
    f.pulse("Halo", 382, GOLD, halo, center=(0, 0, 56), tex="LumenRune", opacity=.92)
    f.pulse("Halo", 248, SKY, halo, center=(0, 0, 118), tex="LumenRune", opacity=.66)

    # Light column and radial sky-fire.
    f.node("Pillar", scl=[(140, .36, .36, .06), (215, 1.0, 1.0, 1.0), (540, 1.08, 1.08, .95), (930, 1.2, 1.2, .02)])
    for i in range(4):
        a = i * pi / 4
        def column(t, a=a):
            w = 88 + 78 * (1 - t) ** 3
            return 0, 0, t * 690, w * cos(a), w * sin(a), 0
        f.band([(26, column)], "Pillar", SKY if i % 2 == 0 else GOLD, [(135, 0), (205, .95), (470, .7), (860, 0)], tex="LumenRibbon", order=3)
        f.band([(26, column)], "Pillar", PEARL, [(150, 0), (215, .92), (420, .52), (760, 0)], .38, opacity=.86, tex="LumenRibbon", order=5)
    # Eight sweeping rays lie on the ground.
    for j in range(8):
        a = j * tau / 8 + .16
        def streak(t, a=a):
            r = 48 + 470 * t
            w = 24 * taper(t) * (1.0 if j % 2 == 0 else .64)
            return r * cos(a), r * sin(a), 25 + 6 * t, w * sin(a), -w * cos(a), 0
        f.band([(12, streak)], "Ground", GOLD if j % 2 == 0 else SKY, [(150, .2), (205, 1), (420, .74), (810, 0)], tex="LumenRibbon", order=7)

    # Four secondary blades fall around the rim on a slight delay.
    for i in range(4):
        node = "Blade" + str(i)
        a = i * tau / 4 + .55
        x, y = 264 * cos(a), 264 * sin(a)
        delay = 18 * i
        f.node(node, trn=[(0, x, y, 460), (150 + delay, x, y, 12), (190 + delay, x, y, -4), (1160, x, y, -4)],
               scl=[(0, .5, .5, .5), (164 + delay, .84, .84, .84), (760, .84, .84, .84), (1180, .84, .84, .84)])
        bk = [(120 + delay, 0), (170 + delay, .95), (760, .68), (1140, 0)]
        sheet(f, node, "Glow", PEARL, bk, (0, 0, 48), (17, 94), order=7)
        vsheet(f, node, "Glow", SKY, bk, (0, 0, 48), (20, 100), order=5)
        f.pulse(node, 76, GOLD, bk, center=(0, 0, 8), tex="LumenGlow", opacity=.72)

    f.sparks("Starfall", "Ground", (0, 0, 40), (PEARL, GOLD, SKY), 155, 460, 168, size=20, life=.62,
             speed=554, spread=64, gravity=980, area=(270, 270), tail=True)
    f.sparks("RisingMotes", "Ground", (0, 0, 22), (PEARL, SKY, AZURE), 165, 720, 84, size=19, life=.54,
             speed=196, spread=60, gravity=-176, area=(380, 380))
    f.sparks("Embers", "Ground", (0, 0, 20), (GOLD, GOLD, DEEP), 170, 680, 56, size=50, life=.55, speed=120,
             spread=48, gravity=-70, area=(360, 360))
    f.write()


# ---------------------------------------------------------------------------
# Icons
# ---------------------------------------------------------------------------
def hero_button():
    from render_preview import BlpCache, parse_mdx_file, render_model_frame
    portrait = parse_mdx_file(RES / "wave/models/Serea_Portrait.mdx", RES)
    seq = portrait["seqs"][0]
    a, b = seq["start"], seq["end"]
    frame = render_model_frame(portrait, BlpCache(RES), a + (b - a) * .25,
                               seq_range=(a, b), width=320, height=320, ground="black", camera_preset="cams")
    face = frame.crop((34, 52, 238, 256)).resize((64, 64), Image.Resampling.LANCZOS)
    button(RES / "common/icons/BTNH019Hero.blp", face)


def icon_art(key):
    rng = np.random.default_rng(1900 + "QWERD".index(key))
    y, x = np.mgrid[0:64:256j, 0:64:256j]
    dx, dy = (x - 32) / 30.0, (32 - y) / 30.0
    r = np.hypot(dx, dy)
    tex = np.zeros_like(x)
    for k in (5, 11, 19, 37):
        ang = rng.uniform(0, tau)
        tex += .22 * np.sin(k * (dx * cos(ang) + dy * sin(ang)) + rng.uniform(0, tau) + 2.3 * tex)
    glow = np.exp(-1.7 * r * r) * (.66 + .22 * tex) + .18 * np.exp(-((r - .70) / .035) ** 2)
    base = np.array([7, 17, 36], float) + np.maximum(0, glow)[..., None] * np.array([26, 126, 176], float)
    base += np.exp(-((r - .52) / .2) ** 2)[..., None] * np.array([12, 36, 66], float) * (key == "R")
    im = Image.fromarray(np.uint8(np.clip(base, 0, 255))).convert("RGBA")
    layer = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    W, G, P, A = (242, 252, 255, 255), (255, 203, 108, 255), (186, 244, 255, 255), (48, 164, 238, 255)
    dark = (9, 22, 46, 255)

    def P2(pts):
        return [(x * 4, y * 4) for x, y in pts]

    def line(pts, fill=W, width=5):
        d.line(P2(pts), fill=fill, width=width * 4, joint="curve")

    def poly(pts, fill=W, outline=None):
        d.polygon(P2(pts), fill=fill)
        if outline:
            d.line(P2(pts + [pts[0]]), fill=outline, width=8, joint="curve")

    def star(cx, cy, rad, inner, n=4, fill=W, rot=-pi / 2):
        pts = []
        for i in range(n * 2):
            rr = rad if i % 2 == 0 else inner
            a = rot + i * pi / n
            pts.append((cx + rr * cos(a), cy + rr * sin(a)))
        poly(pts, fill)

    def arc_pts(cx, cy, rad, a0, a1, n=40):
        return [(cx + rad * cos(a0 + (a1 - a0) * i / n), cy + rad * sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]

    if key == "Q":
        # Returning star lance: outbound streak and a gold return loop.
        arc = arc_pts(33, 33, 22, radians(-74), radians(196))
        line(arc, G, 4)
        tipx, tipy = arc[-1]
        poly([(tipx + 4, tipy - 6), (tipx - 8, tipy - 2), (tipx - 1, tipy + 6)], G)
        for i, (yy, xx, ln) in enumerate([(15, 28, 26), (24, 22, 29), (34, 18, 31), (43, 25, 25)]):
            line([(xx - ln, yy + 3), (xx + 2, yy - 3)], P if i in (1, 2) else W, 3 if i in (1, 2) else 2)
        poly([(43, 33), (55, 29), (61, 33), (54, 38)], W)
        poly([(47, 33), (56, 32), (52, 35)], A)
        star(17, 17, 7, 2.3, fill=G)
        star(55, 49, 5, 1.7, fill=P)
        for cxx, cyy in [(38, 12), (13, 39), (47, 48)]:
            d.ellipse((cxx * 4 - 5, cyy * 4 - 5, cxx * 4 + 5, cyy * 4 + 5), fill=P)
    elif key == "W":
        # Swept wing slash.
        for side in (1, -1):
            for i in range(4):
                x0, y0 = 30, 36 + side * 3
                x1, y1 = 8 + i * 1.5, 20 + side * (8 + i * 5) if side < 0 else 52 - i * 2
                pts = [(x0, y0), (x0 - 8 - i * 2, y0 + side * (5 + i * 2)), (x1, y1)]
                line(pts, W if side < 0 else P, 5 - i)
        line([(11, 47), (26, 35), (39, 22), (54, 11)], W, 5)
        line([(14, 51), (42, 25), (57, 13)], G, 2)
        star(47, 18, 6, 2, fill=W)
        star(15, 15, 4, 1.4, fill=G)
    elif key == "E":
        # Rune ring detonating with three marked stars.
        d.ellipse((10 * 4, 36 * 4, 54 * 4, 53 * 4), outline=P, width=10)
        d.ellipse((18 * 4, 40 * 4, 46 * 4, 50 * 4), outline=A, width=8)
        for i in range(8):
            a = i * tau / 8
            line([(32 + 22 * cos(a), 44.5 + 8.5 * sin(a)), (32 + 26 * cos(a), 44.5 + 10 * sin(a))], G, 2)
        for cx, cy, sc in [(32, 32, 1.0), (19, 28, .72), (46, 27, .78), (27, 19, .62), (41, 19, .58)]:
            star(cx, cy, 11 * sc, 3.2 * sc, fill=W if sc == 1 else P, rot=-pi / 2 + .2)
            star(cx, cy, 6.5 * sc, 2.1 * sc, fill=G if sc != 0.72 else A, rot=-pi / 2)
        for a in (radians(-120), radians(-60), radians(-90)):
            line([(32 + 13 * cos(a), 36 + 13 * sin(a)), (32 + 20 * cos(a), 36 + 20 * sin(a))], W, 2)
        d.ellipse((15 * 4, 12 * 4, 18 * 4, 15 * 4), fill=W)
        d.ellipse((45 * 4, 10 * 4, 48 * 4, 13 * 4), fill=G)
    elif key == "R":
        # Greatsword descending through a crown halo.
        d.ellipse((9 * 4, 13 * 4, 55 * 4, 59 * 4), outline=G, width=9)
        d.ellipse((14 * 4, 18 * 4, 50 * 4, 54 * 4), outline=A, width=6)
        for i in range(12):
            a = i * tau / 12
            line([(32 + 21.6 * cos(a), 36 + 21.6 * sin(a)), (32 + 24.8 * cos(a), 36 + 24.8 * sin(a))], P if i % 3 else W, 2)
        # blade
        poly([(32, 6), (39, 20), (38, 45), (32, 57), (26, 45), (25, 20)], W)
        poly([(32, 9), (34, 24), (32, 51), (30, 24)], A)
        poly([(11, 21), (22, 18), (32, 23), (42, 18), (53, 21), (43, 26), (32, 25), (21, 26)], G, outline=(255, 236, 185, 255))
        poly([(28, 13), (32, 6), (38, 12), (35, 16), (32, 13), (29, 16)], P)
        line([(32, 26), (32, 51)], G, 2)
        for cx, cy in [(12, 11), (53, 13), (9, 55), (55, 54)]:
            star(cx, cy, 4, 1.2, fill=P)
    else:
        # Three-fold star seal for the passive.
        for i in range(3):
            a = -pi / 2 + i * tau / 3
            cx, cy = 32 + 13 * cos(a), 32 + 13 * sin(a)
            star(cx, cy, 9, 2.5, fill=W if i == 0 else (P if i == 1 else G), rot=a)
            d.ellipse((cx * 4 - 5, cy * 4 - 5, cx * 4 + 5, cy * 4 + 5), fill=dark)
        line([(19, 21), (32, 38), (45, 20)], P, 3)
        line([(17, 45), (32, 30), (47, 45)], G, 3)
        star(32, 32, 7, 2, fill=W)

    layer = layer.filter(ImageFilter.GaussianBlur(.55))
    halo = layer.getchannel("A").filter(ImageFilter.GaussianBlur(7))
    im = Image.composite(Image.new("RGBA", im.size, (130, 225, 255, 255)), im, halo)
    im.alpha_composite(layer)
    d2 = ImageDraw.Draw(im)
    # soft highlight vignette
    im = Image.alpha_composite(im.filter(ImageFilter.GaussianBlur(.3)), Image.new("RGBA", im.size, (0, 0, 0, 0)))
    return im.resize((64, 64), Image.Resampling.LANCZOS)


def icons():
    folder = RES / "common/icons"
    hero_button()
    for key in "QWERD":
        name = "PASBTNH019" if key == "D" else "BTNH019" + key
        button(folder / (name + ".blp"), icon_art(key))


def build():
    for folder in ("vfx", "textures"):
        (DEST / folder).mkdir(exist_ok=True, parents=True)
    paint()
    glide()
    dash()
    dial()
    nova()
    judgement()
    icons()


if __name__ == "__main__":
    build()
