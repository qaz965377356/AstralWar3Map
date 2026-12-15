"""H009 R · 星冠扫射。局部重建仅写 R 的贴图与模型。时间单位 ms，光轴 +X。"""
from math import cos, hypot, pi, sin, tau
from pathlib import Path

import numpy as np
from PIL import Image

import mdx800_codec as codec
import war3_art_lib as art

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

    def layer(self, geo, tint, alpha, bone=0, *, dark=False, star=False, flow=False):
        mat = dict(tex_id=STAR if star else FLOW, filter_mode='Blend' if dark else 'AddAlpha',
                   priority_plane=0 if dark else 1, unshaded=True, two_sided=True, no_depth_set=True)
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


def beam():
    m = Crown('AstralBeamRay', 825)
    m.data['tex_anims'] = [[(0,0,0,0), (190,-.95,0,0), (200,-1,0,0), (1800,-9,0,0)]]
    braid = m.bone('Aurora', rot=spin(True))
    seal = m.bone('Diadem', rot=spin(True, -1))
    # 即发即中。中心线从首帧贯穿全长，所有收放只在 YZ 截面完成。
    def shaft(w, offset=0, twist=0, phase=0, count=3, uv='soft'):
        def edge(i, t, k):
            a = phase + (pi if not offset else tau)*i/count + twist*t
            profile = (.68 + .32*t + .16*sin(pi*t)) * min(1, .18 + 13*t, .16 + 12*(1-t))
            r = (offset + k*w)*profile
            return t*LENGTH, r*cos(a), r*sin(a)
        return strips(count, 32 if twist else 16, edge, uv)

    m.layer(shaft(68, count=4), NIGHT, .96, dark=True)
    m.layer(shaft(15), ICE, .88)
    m.layer(shaft(30), CYAN, .37)
    for phase, color in ((0,CYAN), (pi,VIOLET)):
        m.layer(shaft(46, 35, tau*.82, phase, 1), color, .39, braid)
        m.layer(shaft(18, 35, tau*.82, phase, 1, 'flow'), color, 1., braid, flow=True)
    m.layer(shaft(10, 48, -pi, .5, 2, 'flow'), GOLD, .86, seal, flow=True)
    flash = [(0,.85), (75,.85), (165,0), (190,0)]
    m.layer(shaft(30), WHITE, flash)
    m.layer(shaft(79), CYAN, [(0,.5), (75,.5), (190,0)])

    # 额心八瓣星冠，金色长尖与短尖交替。推进脉冲每 200 ms 抵达一次。
    def crown(i, t, k):
        a = tau*(i+t)/8
        r = 29 + (34 if i%2 == 0 else 16)*(1-abs(2*t-1))**2 + k*11
        return 54 + 30*sin(pi*t), r*cos(a), r*sin(a)
    m.layer(strips(8, 12, crown), GOLD, .96, seal)
    m.layer(strips(1,1,lambda i,t,k: (54,(2*t-1)*78,k*78), 'star'), ICE, .74, star=True)
    for phase, color in ((0,GOLD), (200,ICE)):
        trn, alpha = [(0,0,0,0)], [(0,0), (190,0)]
        for t in range(200+phase, 1800, 400):
            trn.extend([(t,0,0,0), (t+198,646,0,0), (t+199,0,0,0)])
            alpha.extend([(t,0), (t+40,1), (t+164,1), (t+198,0)])
        trn.append((1800,0,0,0))
        alpha.append((1800,0))
        pulse = m.bone('Comet'+str(phase), trn=trn)
        def glint(i, t, k):
            a = tau*i/4
            r = 24 + 32*sin(pi*t) + k*14*sin(pi*t)
            return 114*t, r*cos(a), r*sin(a)
        m.layer(strips(4, 28, glint), color, alpha, pulse)
    return m.spec(940)


def impact():
    m = Crown('AstralBeamImpact', 180)
    petals = m.bone('Refraction', rot=spin())
    pulse = m.bone('Contact', scl=[(200+100*i, 1. if i%2 == 0 else .74) for i in range(17)])
    m.layer(flare(112,1), NIGHT, .95, dark=True, star=True)
    m.layer(ring(47,39,2), NIGHT, .92, dark=True)
    m.layer(ring(62,17,4,6,.16), VIOLET, .83, petals)
    m.layer(ring(47,10,5,4,.10), CYAN, .95, petals)
    m.layer(rays(10,4,87,14,4,45,twist=.24), GOLD, .90, petals)
    m.layer(rays(8,2,46,17,5,82,phase=pi/8), CYAN, .78, pulse)
    m.layer(flare(115,14), CYAN, .73, star=True)
    m.layer(flare(75,15), WHITE, [(0,1.), (80,1.), (190,.84)], pulse, star=True)
    m.sparks('FirstContact', 9, 18, 426, .30, 13)
    return m.spec(810)


def wake():
    m = Crown('AstralBeamWake', 145, 410)
    spread = m.bone('Afterglow', scl=[(0,.4),(140,.88),(410,1.12)])
    m.layer(flare(134,0), NIGHT, [(0,1.), (170,.85)], dark=True, star=True)
    m.layer(ring(92,18,3,5,.25), VIOLET, [(0,.3),(80,.67),(255,.19)], spread)
    m.layer(rays(8,15,102,12,5,phase=.22), CYAN, [(0,.67),(110,.46),(260,0)], spread)
    m.sparks('Stardust', 8, 7, 285, .34, 16, at=26, tail=False, color=ICE)
    return m.spec(130)


def jewels(radius, length, width, z, filled=False):
    def edge(i, t, k):
        a = tau*i/8
        r = radius + length*(2*t-1)
        w = width*(1-abs(2*t-1))
        if filled:
            w *= k
        else:
            w = (w + k*4) * (1 if i < 8 else -1)
        return r*cos(a)-w*sin(a), r*sin(a)+w*cos(a), z
    return strips(8 if filled else 16, 2, edge, 'solid')


def stars(radius, size, z, phase=0):
    def point(i, t, k):
        x, y, _ = polar(phase + tau*i/8, radius, z)
        return x + (2*t-1)*size, y + k*size, z
    return strips(8, 1, point, 'star')


def halo():
    m = Crown('AstralCrownHalo', 230)
    seal = m.bone('Zodiac', rot=spin(turns=-1), scl=[(0,.44),(125,1.04),(190,1.),(200,1.),(1800,1.)])
    m.layer(ring(148,48,7), NIGHT, .72, seal, dark=True)
    m.layer(ring(166,10,8,8,.15), GOLD, .88, seal)
    m.layer(ring(141,16,7,8,.08,pi/8), CYAN, .71, seal)
    m.layer(rays(16,5,176,14,6,phase=pi/8), VIOLET, .57, seal)
    m.layer(flare(147,7), CYAN, [(0,.85),(100,.85),(190,.36)], star=True)
    m.layer(ring(101, 5, 5, 8, .25), VIOLET, .79, seal)
    m.layer(jewels(162, 37, 16, 9), GOLD, .98, seal)
    m.layer(jewels(162, 23, 8, 10, filled=True), ICE, .94, seal)
    m.layer(stars(164, 31, 11, pi/8), WHITE, .96, seal, star=True)
    m.sparks('Ascend', 12, 24, 460, .32, 13, color=CYAN)
    return m.spec(720)


def nova():
    m = Crown('AstralSupernova', 510, 930)
    wave = m.bone('Corona', scl=[(0,.18),(83,.55),(225,.91),(390,1.),(930,1.)])
    # 结算当帧显示 460 码外缘，随后星芒追至边界。外环半径 436 + 24。
    m.layer(ring(405,55,2), NIGHT, [(0,.88),(260,.81),(690,.32)], dark=True)
    m.layer(flare(440,3), NIGHT, [(0,.98),(335,.76)], dark=True, star=True)
    m.layer(ring(436,24,6,8,.09), GOLD, [(0,.99),(330,.94),(720,.44)])
    m.layer(ring(414,36,7,8,.06,pi/8), CYAN, [(0,.65),(285,.97),(650,.36)], wave)
    m.layer(rays(16,0,450,38,9), GOLD, [(0,.93),(80,.93),(325,.28),(518,0)])
    m.layer(rays(16,36,432,52,10,phase=pi/8,twist=.25), VIOLET, [(0,.48),(180,.95),(630,0)], wave)
    m.layer(rays(8,28,360,28,12,130), CYAN, [(0,.9),(95,.92),(480,0)], wave)
    m.layer(flare(425,18), CYAN, [(0,.82),(85,.82),(325,.36),(635,0)], star=True)
    m.layer(flare(180,19), WHITE, [(0,1.),(80,1.),(180,0)], star=True)
    m.layer(jewels(405, 54, 18, 12), GOLD, [(0,.84),(250,1.),(650,.42)], wave)
    m.layer(stars(405, 55, 13), WHITE, [(0,.95),(360,1.),(672,.62)], wave, star=True)
    m.layer(stars(312, 69, 14, pi/8), CYAN, [(0,0),(145,.95),(550,0)], wave, star=True)
    m.sparks('NovaRays', 15, 40, 690, .53, 21, at=8)
    m.sparks('NovaDust', 28, 32, 415, .68, 26, at=118, tail=False, color=CYAN)
    # 星阵中心距地 14u，超出中心 90u 后按 10% 坡度抬边。局部缩放随波一起扩散。
    for layer in m.data['geosets']:
        verts, faces, uv = layer['geo']
        layer['geo'] = ([(x,y,z + .10*max(0, hypot(x,y)-90)) for x,y,z in verts], faces, uv)
    return m.spec(180)


def specs():
    return [beam(), impact(), wake(), halo(), nova()]


if __name__ == '__main__':
    import build_map
    write_textures()
    for path, data, _ in specs():
        _, raw = codec.compile_model(data)
        assert codec.parse_mdx_binary(raw)['format_version'] == 800
        (RES / path).write_bytes(raw)
        print(path, len(raw))
    print('Imports:', build_map.sync_imp_ini())
