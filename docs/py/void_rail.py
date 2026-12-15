"""One-shot MDX800 effects. +X is forward. Time keys are in milliseconds.
VoidRailPierce is a standalone, full-length study. RangerWindLance uses the
existing H007:q local envelope (273 x 254) and immediate damage timing.
"""
from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

import numpy as np
from PIL import Image

import mdx800_codec as codec
import war3_art_lib as art

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / 'map/resource'
MASK = 'common/textures/InkWash.blp'
STREAM_TEX = 'common/textures/VoidRailStream.blp'
HALO_TEX = 'common/textures/VoidRailHalo.blp'
INK = (.009, .017, .036)
ICE = (.86, .95, 1.)
AURA = (.52, .86, 1.)
MINT = (.08, .92, .73)
WASH, STREAM, HALO, CLOUD = range(4)


def _write_straight_blp(alpha_f: np.ndarray, rel_path: str):
    """Straight-alpha white-RGB BLP1: prevents DX9 AddAlpha (SRC_ALPHA, ONE) from squaring soft edges."""
    a = np.clip(alpha_f * 255.0, 0, 255).astype(np.uint8)
    rgb = np.full(a.shape + (3,), 255, dtype=np.uint8)
    img = Image.fromarray(np.dstack([rgb, a]))
    (RES / rel_path).write_bytes(art.encode_blp1_paletted(img))


def write_textures():
    # 1. InkWash: finite brush imprint with white RGB and grayscale alpha.
    with Image.open(ROOT / 'docs/art/void_rail/InkWash.png') as mask:
        image = Image.new('RGBA', mask.size, 'white')
        image.putalpha(mask)
        (RES / MASK).write_bytes(art.encode_blp1_paletted(image))

    # 2. VoidRailStream: 100% U-periodic seamless energy streak + wide Gaussian fake-bloom V falloff.
    n = 256
    u = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, n, dtype=np.float32)[:, None]
    dv = v - 0.5
    ang = tau * u
    # Periodic multi-harmonic energy filaments (zero U seam, continuous under TXAN scroll)
    w1 = 0.5 + 0.5 * np.sin(ang * 2.0 + np.sin(ang * 3.0) * 0.9 + dv * 11.0)
    w2 = 0.5 + 0.5 * np.cos(ang * 5.0 - dv * 17.0 + 0.6 * np.sin(ang * 2.0))
    w3 = 0.5 + 0.5 * np.sin(ang * 9.0 + dv * 23.0)
    streak = np.clip(0.50 + 0.28 * w1 + 0.16 * w2 + 0.10 * w3, 0.0, 1.0)
    core = np.exp(-((dv / 0.10) ** 2.0)) * 0.94
    mid = np.exp(-((dv / 0.23) ** 2.0)) * (0.48 + 0.44 * streak)
    bloom = np.exp(-((dv / 0.37) ** 2.0)) * (0.28 + 0.24 * w1)
    edge = np.clip(1.0 - np.abs(dv) * 2.0, 0.0, 1.0)
    edge = edge * edge * (3.0 - 2.0 * edge)
    _write_straight_blp(np.clip((core + mid * 0.72 + bloom * 0.52) * edge, 0.0, 1.0), STREAM_TEX)

    # 3. VoidRailHalo: wide radial fake-bloom + crisp 4-point star flare, straight-alpha white RGB.
    lin = np.linspace(-1.0, 1.0, n, dtype=np.float32)
    gx, gy = np.meshgrid(lin, lin)
    r = np.sqrt(gx * gx + gy * gy)
    theta = np.arctan2(gy, gx)
    core_h = np.exp(-((r / 0.14) ** 2.0)) * 0.96
    glow_h = np.exp(-((r / 0.40) ** 2.0)) * 0.62
    rays_h = (np.abs(np.cos(theta * 2.0)) ** 10.0) * np.exp(-((r / 0.68) ** 2.0)) * 0.68
    diag_h = (np.abs(np.cos(theta * 2.0 + pi * 0.5)) ** 14.0) * np.exp(-((r / 0.52) ** 2.0)) * 0.36
    t_e = np.clip((r - 0.72) / 0.26, 0.0, 1.0)
    fade_h = 1.0 - t_e * t_e * (3.0 - 2.0 * t_e)
    _write_straight_blp(np.clip((core_h + glow_h + rays_h + diag_h) * fade_h, 0.0, 1.0), HALO_TEX)


def mesh(curves, uv='stroke'):
    """A list of ruled surfaces. 'stream' tiles seamless U for TXAN flow; 'stroke' maps [0,1]."""
    verts, faces, coords = [], [], []
    u_rep = 2.6 if uv == 'stream' else 1.0
    for steps, point in curves:
        for i in range(steps + 1):
            u = i / steps
            verts.extend(point(u, k) for k in (-1, 1))
            if i:
                n = len(verts)
                faces.append((n-4, n-3, n-1, n-2))
                a, b = ((i-1)/steps * u_rep, u * u_rep) if uv in ('stroke', 'stream') else (.5, .5)
                v = .499 if uv != 'solid' else .001
                coords.append([(a, .5-v), (a, .5+v), (b, .5+v), (b, .5-v)])
    return verts, faces, coords


def feathers(n, point, steps=32):
    return [(steps, lambda t, k, j=i: point(t, k, j)) for i in range(n)]


def fall(t):
    return max(0., sin(pi*t)) ** .66


class Effect:
    def __init__(self, wind):
        self.wind = wind
        self.name = 'RangerWindLance' if wind else 'VoidRailPierce'
        self.end = 850 if wind else 4720
        self.length = 273 if wind else 920
        self.hue = MINT if wind else (.60, .88, 1.)
        self.fire = 0 if wind else 3031
        self.geos, self.anims, self.emitters, self.materials = [], [], [], []
        self.tex_anims = [[(0, 0.0, 0.0, 0.0), (self.end, -2.6 if wind else -9.6, 0.0, 0.0)]]
        self.bones = [dict(name='Root', pivot=(0, 0, 0))]

    def node(self, name, pivot, **tracks):
        self.bones.append(dict(name=name, parent=0, pivot=pivot, **tracks))
        return len(self.bones)-1

    def layer(self, curves, color, keys, bone=0, *, tex=STREAM, dark=False, solid=False, scroll=False):
        mat = dict(tex_id=tex, filter_mode='Blend' if dark else 'AddAlpha',
                   priority_plane=0 if dark else 1, unshaded=True, two_sided=True, no_depth_set=True)
        if scroll:
            mat['tex_anim_id'] = 0
        if mat not in self.materials:
            self.materials.append(mat)
        alpha = {0: 0, self.end: 0, self.end+10: 0, self.end+110: 0}
        # The first bright sample must not interpolate through the whole charge.
        if keys[0][0] > 0 and keys[0][1] > 0:
            alpha[keys[0][0] - 1] = 0
        for t, value in keys:
            if 0 <= t < self.end:
                alpha[t] = value
        self.anims.append(dict(geoset_id=len(self.geos), color=color, alpha=sorted(alpha.items())))
        if solid:
            uv = 'solid'
        elif scroll:
            uv = 'stream'
        elif tex == STREAM:
            uv = 'falloff'
        else:
            uv = 'stroke'
        self.geos.append(dict(geo=mesh(curves, uv), bone_id=bone, material_id=self.materials.index(mat)))

    def particles(self, name, pivot, start, stop, rate, life, size, speed, *, area=0,
                  parent=0, smoke=False, lat=68, gravity=100, tail=False, squirt=False):
        # Stop emission early enough that even the youngest particle dies in Birth.
        assert stop + round(life*1000) <= self.end
        if squirt:
            # 1ms step triggers exact burst count in War3 1.27a, WebGL2 studio, and software_eval.
            s0 = max(0, start - 1)
            keys = [(0, 0), (s0, 0), (start, rate), (stop, 0),
                    (self.end, 0), (self.end+10, 0), (self.end+110, 0)]
        else:
            keys = [(0, 0), (start, 0), (start+12, rate), (stop-15, rate), (stop, 0),
                    (self.end, 0), (self.end+10, 0), (self.end+110, 0)]
        self.emitters.append(dict(
            name=name, parent=parent, pivot=pivot, tex_id=CLOUD if smoke else HALO,
            speed=speed, variation=.38, lat=lat, grav=gravity, life=life, rate=keys, squirt=squirt,
            l=26 if area else 4, w=area or 4, filter_mode='Blend' if smoke else 'Additive',
            head_or_tail='Tail' if tail else 'Head', tail_length=.28, time=.32,
            cols=4 if smoke else 1, rows=4 if smoke else 1,
            c1=(.29, .27, .27) if smoke else ICE, c2=(.65, .58, .54) if smoke else self.hue,
            c3=(.33, .30, .29) if smoke else (.22, .48, .72),
            alpha=(90, 141, 0) if smoke else (255, 215, 0), scale=size))

    def build(self):
        if not self.wind:
            self.charge()
        self.rail()
        if self.wind:
            self.wind_arrow()
        else:
            self.impact()
        textures = [MASK, STREAM_TEX, HALO_TEX, 'common/textures/CommonSmoke4x4.blp']
        return dict(name=self.name, bounds_radius=365 if self.wind else 1150,
                    sequences=[('Birth', 0, self.end, True), ('Death', self.end+10, self.end+110, True)],
                    textures=[path.replace('/', chr(92)) for path in textures],
                    tex_anims=self.tex_anims,
                    bones=self.bones, materials=self.materials, geosets=self.geos,
                    geoset_anims=self.anims, emitters=self.emitters)

    def charge(self):
        center = (0, 0, 78)
        draw = self.node('Inhale', center,
                         scl=[(0, 1), (240, .79), (505, .29), (630, .04)],
                         rot=[(0, 0, 0, 0), (360, 0, 0, 110), (620, 0, 0, 235)])

        def filaments(t, k, i):
            a = i*2.4 + 1.85*t
            r = (95 + 165*t + 36*sin(i)) + k*(10 - 6*t)
            return r*cos(a), r*sin(a), 78 + 64*sin(i*2 + 3*t)
        self.layer(feathers(7, filaments), ICE, [(0, .22), (93, .95), (498, 1), (619, 0)], draw)
        self.particles('Dew', center, 6, 533, 50, .28, (30, 22, 0), 86,
                       area=250, parent=draw, lat=150, gravity=0)
        spin = self.node('Four tides', center,
                         rot=[(i*340, 9*sin(i), 13*cos(i), i*55) for i in range(10)],
                         scl=[(570, .26), (880, 1.16), (1420, 1.0), (1880, 1.08),
                              (2230, .86), (2450, .46), (2770, .18)])
        orb = [(552, 0), (810, .94), (2030, .96), (2340, .64), (2620, 0)]

        def tide(t, k, i):
            a = i*pi/2 + 1.78*t
            rad = 42 + 86*t + (12+32*t)*k*fall(t)
            return rad*cos(a), rad*sin(a), 78 + (26+14*k)*sin(4*t+i*pi)
        self.layer(feathers(4, tide), INK, orb, spin, dark=True)
        self.layer(feathers(4, tide), ICE, orb, spin, tex=WASH)

        # Inclined, broken crescents hug the core rather than intersecting flat rings.
        def shell(t, k, i):
            a = i*tau/3 + 3.8*t
            r = 40 + 16*k*fall(t)
            return r*cos(a), r*sin(a), 78 + 28*sin(3*t + i*2) + 12*k*fall(t)
        self.layer(feathers(3, shell), ICE, orb, spin)
        self.particles('Static', center, 590, 2420, 30, .42, (20, 26, 0), 195,
                       parent=spin, lat=174, gravity=0, tail=True)
        pulse = [(70, 0), (518, .52), (610, 1), (758, .44), (1220, .68),
                 (1720, .48), (2120, .62), (2380, .92), (2830, 1), (3055, 1), (3240, 0)]
        # Core star + wide fake-bloom atmospheric halo (compensates War3 DX9 lack of HDR Bloom)
        self.glint(center, 165, pulse)
        self.glint(center, 260, [(t, min(1.0, v * .58)) for t, v in pulse], color=AURA)
        # Tips share the same spiral and pivot as the draw-in ribbons.
        def seed(t, k, i):
            x, y, z = filaments(.012, 0, i)
            return x+48*(t-.5), y+26*k, z+14*k
        self.layer(feathers(7, seed, 1), ICE, [(0, .35), (64, 1), (380, 1), (610, 0)], draw, tex=HALO)
        def breaker(t, k, i):
            a = i*pi/2 + 1.5*t + .43
            rad = 76 + 64*t + k*20*fall(t)
            return rad*cos(a), rad*sin(a), 84 + (32+k*7)*sin(i*pi+3*t)
        self.layer(feathers(4, breaker), AURA,
                   [(676, 0), (900, .92), (1910, .82), (2410, 0)], spin, tex=WASH)
        flash = [(330, 0), (636, 1), (820, .06), (2150, 0), (2460, .52),
                 (2800, 1), (3031, .92), (3160, 0)]
        self.layer([(30, lambda t, k: (560*t-280, k*15*fall(t), 78+k*10*fall(t)))], ICE, flash)
        self.layer([(30, lambda t, k: (620*t-310, k*38*fall(t), 78+k*20*fall(t)))], AURA,
                   [(t, v * .52) for t, v in flash])

        def rays(t, k, i):
            a = i*2.4
            r = t*(188 + 78*sin(i*7))
            return r*cos(a) - k*34*t*sin(a), r*sin(a) + k*34*t*cos(a), 78 + t*(52*cos(i)+k*18)
        crown = self.node('Radiance', center, scl=[(2240, .18), (2710, .92), (3032, 1.08), (3150, .48)],
                          rot=[(2240, 0, 0, -18), (3070, 0, 0, 13)])
        self.layer(feathers(9, rays, 5), ICE,
                   [(2240, 0), (2650, .48), (3000, .92), (3150, 0)], crown, tex=WASH)

    def glint(self, center, size, keys, color=ICE):
        x, y, z = center
        def glow(t, k, i):
            a = (2*t-1)*size
            return x+a*(.45 if self.wind else 1), y+k*size*(1-i), z+k*size*i
        self.layer(feathers(2, glow, 1), color, keys, tex=HALO)

    def rail(self):
        L, wind, f = self.length, self.wind, self.fire
        z = 51 if wind else 72
        radius = 40 if wind else 64
        def times(*keys):
            return [(f + round(t*(.54 if wind else 1)), v) for t, v in keys]
        # Diamond cross-section. Collapse about its own axis, leaving the hairline
        # aloft, then lower that line to the scar without moving either endpoint.
        spine = self.node('Spine', (0, 0, z),
                          scl=[(t, 1, v, v) for t, v in times((0, .82), (45, 1.04), (175, .96),
                                                             (310, .28), (510, .16), (1120, .06))],
                          trn=[(t, 0, 0, v) for t, v in times((140, 0), (350, -z*.59), (830, -z*.85))])
        def section(u, i):
            a = i*pi/2 + .24*sin(6*u)
            w = radius*fall(u)**.72*(1+.08*sin(28*u)+.043*cos(47*u))
            return L*u, w*cos(a), z+.72*w*sin(a)
        def facet(t, k, i):
            return section(t, i+(k+1)//2)
        hold = times((0, .90), (41, 1), (225, .98), (740, .86), (1220, 0))
        self.layer(feathers(4, facet), INK, hold, spine, dark=True, solid=True)
        # Raised and lower facets catch different edges in the combat and side cameras.
        seam_w = 5 if wind else 9
        seam_h = 4 if wind else 7
        def seam(t, k, i):
            x, y, h = section(t, i)
            return x, y + k*seam_w*fall(t), h + (1 if i%2 else -1)*k*seam_h*fall(t)
        self.layer(feathers(3, seam, 42), ICE, times((0, .88), (57, 1), (270, .94), (640, 0)), spine)
        # Rim-hugging fake-bloom outer halo (sits along the two outer shoulders so the
        # pitch-black void ink core in the center stays crisp instead of blowing out white!)
        def aura_rim(t, k, i):
            s = 1 if not i else -1
            env = fall(t) ** .58
            offset = (radius * (0.95 if wind else 1.32)) * env
            band = (32 if wind else 74) * env
            y_val = s * (offset + k * band)
            if wind:
                y_val = max(-124.0, min(124.0, y_val))
            return L*t, y_val, z + s * (10 + k * (26 if wind else 48)) * env
        self.layer(feathers(2, aura_rim, 32), MINT if wind else AURA,
                   times((0, .50), (72, .56 if wind else .48), (290, .36), (720, .18), (1120, 0)), spine)
        # High-speed TXAN scrolling luminous rift filaments along the two outer edges of the core
        def flow_stream(t, k, i):
            s = 1 if not i else -1
            env = fall(t) ** .62
            offset = (radius * (0.78 if wind else 1.04)) * env
            band = (20 if wind else 32) * env
            y_val = s * (offset + k * band)
            if wind:
                y_val = max(-124.0, min(124.0, y_val))
            return L*t, y_val, z + s * (16 + k * (14 if wind else 22) + 7*sin(t*11 + i*pi)) * env
        self.layer(feathers(2, flow_stream, 36), (.48, 1., .86) if wind else (.76, .95, 1.),
                   times((0, .68), (80, .82 if wind else .62), (295, .48), (680, .22), (1040, 0)), spine, scroll=True)
        def brush(t, k, i):
            s = 1 if not i else -1
            return L*t, s*k*radius*2.1, z + s*(k*28+9*sin(t*9))
        def bristle(t, k, i):
            s = 1 if i % 2 else -1
            u = .02*i + t*(.88-.02*i)
            return L*u, s*((radius+5*i)*fall(u)+k*16), z-26+12*sin(i+t*6)+k*11
        self.layer(feathers(8, bristle, 24), INK, times((0, .85), (92, 1), (341, 0)),
                   spine, tex=WASH, dark=True)
        self.layer(feathers(2, brush), INK, hold, spine, tex=WASH, dark=True)
        # Post-flash ink-wash glow: crisp ice-cyan highlight without erasing the dark void core
        self.layer(feathers(2, brush), self.hue,
                   times((0, .54), (64, .64 if wind else .28), (240, .38 if wind else .18), (520, 0)),
                   spine, tex=WASH)
        self.fractures(spine, z, radius, times)
        # White-out impact flash: 68ms (4 frames @60fps) + soft oversized bloom envelope,
        # then snaps cleanly to the dark void-ink scar ringed by ice-cyan bloom.
        self.layer(feathers(4, facet), ICE, times((0, .92), (16, 1), (52, .96), (68, 0)), spine, solid=True)
        if not wind:
            def flash_bloom(t, k, i):
                s = 1 if not i else -1
                return L*t, s*k*radius*2.9*fall(t)**.55, z + s*k*90*fall(t)**.55
            self.layer(feathers(2, flash_bloom, 28), ICE,
                       times((0, .85), (20, 1), (56, .82), (82, 0)), spine)
        # Fine white line outlives the closing volume (widened for War3 combat camera readability).
        hair_w = 4 if wind else 9
        def hair(t, k):
            return L*t, k*hair_w*fall(t), z+k*(hair_w*.75)*fall(t)
        thin = self.node('Filament', (0, 0, z), trn=self.bones[spine]['trn'])
        self.layer([(36, hair)], ICE, times((0, .35), (210, .45), (334, 1), (820, .90), (1090, 0)), thin)
        self.layer([(32, lambda t, k: (L*t, k*(18 if wind else 34), z+k*(10 if wind else 18)))],
                   AURA if not wind else ICE,
                   times((145, 0), (336, .76), (875, .58), (1220, 0)), thin, tex=WASH)
        self.layer([(36, lambda t, k: (L*t, k*86, 6))], INK,
                   times((-100, 0), (0, .58), (320, .95), (845, .72), (1420, 0)), tex=WASH, dark=True)
        # Asymmetric raised shoulders carry the broken ink edges away from the line.
        for side in (-1, 1):
            puff = self.node('Billow'+str(side), (L/2, 0, 5),
                             trn=[(t, 0, side*v, v*.24) for t, v in
                                  times((105, 0), (250, 23), (667, 53), (1340, 82))])
            def dust(t, k):
                return L*t, side*(18 + k*41 + 9*sin(t*13)), 18 + k*13 + 9*fall(t)
            self.layer([(32, dust)], (.11, .16, .19) if wind else (.48, .43, .39),
                       times((126, 0), (456, .85), (890, .64), (1560, 0)), puff, tex=WASH, dark=True)
        self.particles('Split', (L*.5, 0, z), f+1, f+96, 26 if wind else 34, .32 if wind else .34,
                       (28, 20, 0) if wind else (36, 24, 0), 390,
                       area=L*.89, lat=136, gravity=480, tail=True, squirt=True)
        self.particles('Ash', (L*.5, 0, 18), f+153, f+(361 if wind else 916), 36 if wind else 48,
                       .36 if wind else .66, (18, 52, 68) if wind else (52, 104, 136), 116,
                       area=L*.89, smoke=True, lat=96, gravity=132)
        self.particles('Afterglow', (L*.5, 0, 17), f+140, f+(426 if wind else 1110), 40 if wind else 44,
                       .32 if wind else .51, (26, 18, 0) if wind else (30, 20, 0), 169,
                       area=L*.92, lat=71, gravity=80)

    def fractures(self, spine, z, radius, times):
        # Broken foil on the dark body, then two independently drifting showers
        # of splinters. Every shard is tapered and pitched out of the XY plane.
        rng = Random(932)
        length = self.length
        w_mul = 1.0 if self.wind else 1.7
        marks = [(rng.uniform(.06, .92), rng.uniform(.022, .102), rng.uniform(-.94, .94),
                  rng.uniform(-.39, .39), rng.uniform(2.2, 7.2) * w_mul) for _ in range(38)]
        def flake(t, k, i):
            a, span, y, slope, width = marks[i]
            u = min(1., a+t*span)
            drift = (y+slope*(t-.5))*radius*fall(u)
            return length*u, drift+k*width*fall(t)*.86, z+12*sin(13*a)+k*fall(t)*width*.87
        self.layer(feathers(len(marks), flake, 4), ICE,
                   times((0, .66), (48, 1.0), (190, .86), (345, 0)), spine, tex=WASH)
        def filament(t, k, i):
            a, span, y, slope, width = marks[i]
            u = min(1., a+span*t)
            drift = radius*fall(u)*(.81*y+.15*sin(7*t+19*a))
            w = width*fall(t)*(.56+.32*sin(13*t+17*y))
            return length*u, drift+k*w, z+16*sin(11*a)+k*w
        self.layer(feathers(22, filament, 8), ICE,
                   times((0, .62), (48, .94), (190, .76), (345, 0)), spine, solid=True)
        for side in (-1, 1):
            drift = self.node('Scatter'+str(side), (0, 0, z),
                              trn=[(t, length*v*.00083, side*v, h) for (t,v),h in
                                   zip(times((45, 0), (180, 32), (355, 54), (655, 72)), (0, 34, 41, -32))])
            def chip(t, k, i):
                a, span, y, slope, width = marks[i]
                u = a+t*span*.68
                return (length*u, side*(14+23*y+29*slope*t)+k*width*.52*fall(t),
                        z+36*y+44*slope*t+k*width*.56*fall(t))
            self.layer(feathers(19, chip, 3), self.hue,
                       times((34, 0), (104, 1.0), (300, .84), (580, 0)), drift, solid=True)

    def wind_arrow(self):
        # H007:q is already resolved on the cast tick. Its separate GaleSeal
        # marks the selected burst point, which is not necessarily the arrow tip.
        edges = [(0, .94), (48, 1), (245, .78), (470, 0)]
        def edge(t, k, i):
            return 273*t, (2*i-1)*(123+4*k*fall(t)), 8+3*fall(t)
        self.layer(feathers(2, edge), MINT, edges)
        def plume(t, k, i):
            s = 1 if i%2 else -1
            a = t*pi + i//2*.57
            w = (27 if i<2 else 12)*k*fall(t)
            return (266*t, s*(9+fall(t)*(65-17*(i//2))+w),
                    48 + 38*sin(2*a)*fall(t) + w*.74)
        lift = self.node('Flight', (0, 0, 50), scl=[(0, 1, .36, .55), (90, 1, 1, 1),
                                                    (246, 1, .84, .91), (436, 1, .43, .6)])
        self.layer(feathers(4, plume), MINT, edges, lift, tex=WASH)
        def barbs(t, k, i):
            s = 1 if i%2 else -1
            c = i//2
            return 273-t*(57-8*c)-c*10, s*(t*(66-11*c)+k*9*fall(t)), 51+27*t*(1-c)+k*9*fall(t)
        self.layer(feathers(6, barbs, 18), (.55, 1, .89), edges, lift)
        self.glint((19, 0, 51), 42, [(0, .92), (38, 1), (170, 0)])
        self.particles('Fletching', (17, 0, 53), 1, 95, 24, .26, (30, 20, 0), 276,
                       lat=153, tail=True, squirt=True)

    def impact(self):
        # Muzzle discharge flare + expanding shock ring anchor the launch point at t=3031ms.
        self.glint((0, 0, 72), 235, [(3030, 0), (3032, 1), (3090, .94), (3240, .42), (3440, 0)])
        mring = self.node('MuzzleRing', (0, 0, 72),
                          scl=[(3030, .20), (3095, 1.05), (3260, 1.48)])
        def ring(t, k):
            a = t * tau
            r = 88 + k * 24
            return 14 + k*12, r*cos(a), 72 + r*sin(a)
        self.layer([(28, ring)], AURA, [(3030, 0), (3034, .92), (3130, .64), (3290, 0)], mring)

        rng = Random(71)
        tips = [(rng.uniform(62, 195), rng.uniform(-1.2, 1.2), rng.uniform(-48, 128)) for _ in range(17)]
        def splinter(t, k, i):
            r, a, h = tips[i]
            return -r*t*cos(a), r*t*sin(a) + 10*k*(1-t), 71+h*t+8*k*(1-t)
        recoil = self.node('Recoil', (0, 0, 71), scl=[(3030, .20), (3090, 1.12), (3290, .92), (3580, .50)])
        self.layer(feathers(17, splinter, 3), INK,
                   [(3020, 0), (3034, 1), (3290, .96), (3580, 0)], recoil, dark=True, solid=True)
        # Only the standalone study has two implied contact points, as in the clip.
        for x, side, start in [(644, -1, 3080), (794, 1, 3124)]:
            p = (x, 0, 74)
            burst = self.node('Break'+str(x), p, scl=[(start, .15), (start+80, 1.12), (start+340, 1.38)],
                              trn=[(start, 0, 0, 0), (start+360, 44, side*44, 22)],
                              rot=[(start, 0, 0, 0), (start+365, side*35, 21, side*54)])
            def curl(t, k, i):
                a = t*2.65 + .31*i
                r = 54 + i*12 + k*26
                return x + r*cos(a), side*r*sin(a), 67 + 50*sin(a*1.5) + 22*k
            keys = [(start-1, 0), (start+39, 1), (start+155, .90), (start+350, 0)]
            self.layer(feathers(4, curl), ICE, keys, burst, tex=WASH)
            def spray(t, k, i):
                a = i*2.4
                r = 22 + 128*t
                return (x+r*cos(a), side*r*sin(a)+k*13*fall(t),
                        69 + (44+48*cos(9*a))*t + k*12*fall(t))
            self.layer(feathers(12, spray, 5), ICE, keys, burst)
            self.glint(p, 165, [(start-1, 0), (start+19, 1), (start+155, 0)])
            self.glint(p, 230, [(start-1, 0), (start+24, .65), (start+210, 0)], color=AURA)
            self.particles('Chips'+str(x), p, start, start+86, 22, .32, (34, 22, 0),
                           445, lat=125, gravity=540, tail=True, squirt=True)


def build():
    write_textures()
    for wind, folder in [(False, 'common'), (True, 'ranger')]:
        model = Effect(wind)
        raw = codec.compile_model(model.build())[1]
        assert codec.parse_mdx_binary(raw)['format_version'] == 800
        target = RES / folder / 'models' / (model.name+'.mdx')
        target.write_bytes(raw)
        print(target.name, len(raw), 'bytes')


if __name__ == '__main__':
    build()
