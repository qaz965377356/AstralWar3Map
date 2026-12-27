"""H009 R · 星冠扫射。局部重建仅写 R 的贴图与模型。时间单位 ms，光轴 +X。"""
from math import cos, hypot, pi, sin, tau
from pathlib import Path

import numpy as np
from PIL import Image

import mdx800_codec as codec
import war3_art_lib as art
from starcourt import meridian
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / 'map/resource'
FLOW, STAR = range(2)
TEXTURES = [r'astral\textures\CrownAurora.blp', r'astral\textures\CrownStar.blp']
NIGHT = (.04, .025, .16)
ICE = (.68, .95, 1.)
CYAN = (.04, .76, 1.)
VIOLET = (.62, .19, 1.)
GOLD = (1., .64, .18)
WHITE = (1., .97, .84)
LENGTH = 760


def write_textures():
    # U 方向整周期，V 方向柔边。RGB 始终白，低亮度只写入独立 Alpha。
    v, u = np.mgrid[-1:1:256j, -1:1:256j]
    a = pi * u
    wave = .5 + .5 * np.cos(3*a + 2*v + np.sin(2*a - 4*v))
    lace = (.5 + .5 * np.cos(7*a - 15*v)) ** 4
    flow = (.48 + .46*wave + .2*lace) * (np.exp(-6*v*v) + .14*np.exp(-2*v*v)) * (1-v*v)
    r = np.hypot(u, v)
    rays = np.cos(2*np.arctan2(v, u)) ** 16
    star = (.96*np.exp(-65*r*r) + .5*np.exp(-6*r*r) + rays*np.exp(-2*r*r)) * np.clip(5-5*r, 0, 1)
    for rel, alpha in zip(TEXTURES, (flow, star)):
        img = Image.new('RGBA', alpha.shape, 'white')
        img.putalpha(Image.fromarray(np.clip(255*alpha, 0, 255).astype('uint8')))
        (RES / rel.replace('\\', '/')).write_bytes(art.encode_blp1_paletted(img))


def strips(count, steps, point, uv='soft'):
    """每条曲面两边共用采样点。只有滚动光带平铺 U，星芒使用完整 UV。"""
    verts, faces, coords = [], [], []
    for i in range(count):
        for j in range(steps + 1):
            t = j / steps
            verts.extend(point(i, t, k) for k in (-1, 1))
            if j:
                n = len(verts)
                faces.append((n-4, n-3, n-1, n-2))
                reps = 2 if uv == 'flow' else 1
                a, b = ((j-1)*reps/steps, t*reps) if uv in ('flow', 'star') else (.5, .5)
                edge = .49 if uv != 'solid' else .001
                coords.append([(a,.5-edge), (a,.5+edge), (b,.5+edge), (b,.5-edge)])
    return verts, faces, coords


def polar(a, r, z):
    return (r*cos(a), r*sin(a), z)


def ring(radius, width, z, arcs=1, gap=0, phase=0):
    def edge(i, t, k):
        a = phase + tau*(i + gap/2 + (1-gap)*t)/arcs
        return polar(a, radius + k*width*(sin(pi*t)**.55 if gap else 1), z)
    return strips(arcs, max(28, 64//arcs), edge)


def rays(count, start, end, width, z, rise=0, phase=0, twist=0):
    def point(i, t, k):
        a = phase + tau*i/count + twist*t
        r = start + (end-start)*t*(1 if i%2 == 0 else .68)
        w = k*width*(1-t)**1.3
        return r*cos(a)-w*sin(a), r*sin(a)+w*cos(a), z+rise*t
    return strips(count, 12 if not twist else 28, point)


def flare(radius, z):
    # 大型底光细分为网格，确保抬起上坡外沿时，中央接触点仍贴地。
    if radius < 200:
        return strips(1, 1, lambda i,t,k: ((2*t-1)*radius, k*radius, z), 'star')
    verts, faces, uv = [], [], []
    for j in range(9):
        for i in range(9):
            verts.append(((i-4)*radius/4, (j-4)*radius/4, z))
            if i and j:
                n = len(verts)-1
                faces.append((n-10, n-9, n, n-1))
                uv.append([((i-1)/8,(j-1)/8), (i/8,(j-1)/8), (i/8,j/8), ((i-1)/8,j/8)])
    return verts, faces, uv


def spin(x_axis=False, turns=1):
    return [(200+i*200, 45*i*turns if x_axis else 0, 0, 0 if x_axis else 45*i*turns)
            for i in range(9)]


class Crown:
    def __init__(self, name, bounds, end=None):
        self.end = end
        self.data = dict(name=name, bounds_radius=bounds, preview_ortho=bounds*.58,
                         textures=TEXTURES, materials=[], bones=[dict(name='Root', pivot=(0,0,0))],
                         geosets=[], geoset_anims=[], emitters=[])
        if end:
            self.data['sequences'] = [('Birth', 0, end, True), ('Death', end+10, end+110, True)]
        else:
            self.data['sequences'] = [('Birth', 0, 190, True), ('Stand', 200, 1800, False),
                                      ('Death', 1810, 2150, True)]

    def bone(self, name, **tracks):
        bones = self.data['bones']
        bones.append(dict(name=name, parent=0, pivot=(0,0,0), **tracks))
        return len(bones)-1

    def layer(self, geo, tint, alpha, bone=0, *, dark=False, star=False, flow=False, texture=None, solid=False):
        mat = dict(tex_id=texture if texture is not None else (STAR if star else FLOW),
                   filter_mode='Transparent' if solid and not self.end else 'Blend' if dark else 'AddAlpha',
                   priority_plane=0 if dark else 1, unshaded=True, two_sided=True, no_depth_set=not solid)
        if flow:
            mat['tex_anim_id'] = 0
        mats = self.data['materials']
        if mat not in mats:
            mats.append(mat)
        if self.end:
            keys = [*alpha, (self.end, 0), (self.end+10, 0), (self.end+110, 0)]
        else:
            # Birth、Stand、Death 各自有首末键，避免引擎将上一段峰值带进循环。
            if isinstance(alpha, (float, int)):
                alpha = [(0, alpha), (190, alpha)]
            keys = list(alpha)
            if keys[-1][0] < 200:
                keys.extend([(200, keys[-1][1]), (1800, keys[-1][1])])
            keys += [(1810, 0), (2150, 0)]
        geos = self.data['geosets']
        self.data['geoset_anims'].append(dict(geoset_id=len(geos), color=tint, alpha=keys))
        geos.append(dict(geo=geo, material_id=mats.index(mat), bone_id=bone))

    def sparks(self, name, z, count, speed, life, size, *, at=0, tail=True, color=GOLD):
        keys = ([(0,0), (at-1,0)] if at else []) + [(at,count), (at+1,0)]
        if not self.end:
            keys.extend([(200,0), (1800,0), (1810,0)])
        self.data['emitters'].append(dict(
            name=name, parent=0, pivot=(0,0,z), tex_id=STAR, squirt=True,
            head_or_tail='Tail' if tail else 'Head', tail_length=.24,
            speed=speed, variation=.35, lat=78, grav=410, life=life, rate=keys,
            l=22, w=22, c1=WHITE, c2=color, c3=VIOLET, alpha=(255,205,0),
            scale=(size, size*.72, 2)))

    def spec(self, peak):
        return 'astral/models/'+self.data['name']+'.mdx', self.data, peak


def specs():
    api = SimpleNamespace(Crown=Crown, strips=strips, flare=flare)
    return [builder(api) for builder in (meridian.beam, meridian.impact,
                                       meridian.wake, meridian.halo, meridian.nova)]


if __name__ == '__main__':
    import build_map
    write_textures()
    for path, data, _ in specs():
        _, raw = codec.compile_model(data)
        assert codec.parse_mdx_binary(raw)['format_version'] == 800
        (RES / path).write_bytes(raw)
        print(path, len(raw))
    print('Imports:', build_map.sync_imp_ini())
