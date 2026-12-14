"""Effects for the wing return, lantern grid and poison/rupture kit."""
from math import cos, pi, sin, tau
from pathlib import Path

import mdx800_codec as codec
import fang_vfx
import fang_aim_models
from sword_wave import strips

DEST = Path(__file__).resolve().parents[2] / "map/resource/wave/vfx"
VIOLET = ((.48, .13, .96), (.50, .96, 1))
GOLD = ((1, .37, .035), (1, .91, .44))
WHITE = ((.22, .62, .96), (1, .98, .79))


def write(name, palette, curves, *, transform=None, duration=520, idle=False, flash=48, bound=420, folder=DEST):
    """Curves are in local +X. The three shells share a tapered texture."""
    hue, edge = palette
    geos, anims = [], []
    materials = [dict(tex_id=0, filter_mode=mode, unshaded=True, two_sided=True,
                      no_depth_set=True) for mode in ("Blend", "AddAlpha")]
    for i, (size, color, alpha) in enumerate(((1.25, (.026, .01, .065), .92),
                                              (1., hue, .94), (.31, edge, 1.))):
        geo = strips(curves(size))
        geos.append(dict(geo=geo, bone_id=0, material_id=min(i, 1)))
        if idle:
            keys = [(0, .83), (duration // 2, 1.), (duration, .83)]
        else:
            keys = [(0, .12), (flash, 1.), (int(duration * .45), .83), (duration, 0)]
        keys += [(duration + 10, 0), (duration + 110, 0)]
        anims.append(dict(geoset_id=i, color=color, alpha=[(t, a * alpha) for t, a in keys]))
    spec = dict(name=name, bounds_radius=bound, preview_ortho=bound,
                sequences=[("Stand" if idle else "Birth", 0, duration, not idle),
                           ("Death", duration + 10, duration + 110, True)],
                textures=[r"common\textures\CommonRibbonTrail.blp"], materials=materials,
                bones=[dict(name="Root", pivot=(0, 0, 0), **(transform or {}))],
                geosets=geos, geoset_anims=anims)
    raw = codec.compile_model(spec)[1]
    assert codec.parse_mdx_binary(raw)["format_version"] == 800
    (folder / (name + ".mdx")).write_bytes(raw)


def wind_lance(w):
    # Local 273 x 254, then scaled to the real corridor. A raised tip and
    # two swept vanes keep the silhouette readable from the side as well.
    def shaft(t, k):
        return 273*t, 11*w*k*sin(pi*t)**.5, 48+12*t+6*w*k*sin(pi*t)
    yield 36, shaft
    for side in (-1, 1):
        def blade(t, k, side=side):
            return 273-63*t, side*(52*t**1.5+15*k*w*sin(pi*t)), 60-13*t+7*k*w*sin(pi*t)
        yield 28, blade
        def wind(t, k, side=side):
            return 257*t, side*(10+76*sin(pi*t)**1.45+6*k*w*sin(pi*t)), 37+22*cos(t*pi*2)
        yield 40, wind
        def rim(t, k, side=side):
            return 273*t, side*(124+3*k*w*sin(pi*t)), 8+4*sin(pi*t)
        yield 24, rim
        for j in range(3):
            def vane(t, k, j=j, side=side):
                return 74+15*j-27*t, side*(46*t + 7*w*k*sin(pi*t)), 52+side*15*t
            yield 12, vane


def trail(color, name):
    # Outer glints coincide with the two actual edges of the damage corridor.
    def curves(w):
        for j in (-1, 0, 1):
            def rail(t, k, row=j):
                taper = sin(pi * (.02 + .96*t)) ** .62
                offset = (92 - 12*cos(pi*2*t)) * row
                x = 600*t
                y = offset + (8 if row else 39) * w * k * taper
                z = 8 + (6 if row else 18) * sin(pi*t)
                return x, y, z
            yield 32, rail
        for x in (105, 300, 495):
            for side in (-1, 1):
                def chevron(t, k, x=x, side=side):
                    return x + 38*t, side*(43*(1-t)+6*w*k*sin(pi*t)), 11 + 5*t
                yield 10, chevron
    write(name, color, curves, duration=420, bound=660)


def sweep(name, palette, half_angle, radius, count):
    def curves(w):
        for j in range(count):
            def arc(t, k, j=j):
                a = (t * 2 - 1) * half_angle * pi / 180
                taper = max(.0001, sin(pi*t))**.62
                r = radius * (.98 - j*.17) + (23-j*5)*k*w*taper
                return r*cos(a), r*sin(a), 34 + (j-1)*18 + 44*t + k*w*taper*8
            yield 42, arc
    write(name, palette, curves, transform={"scl": [(0,.56,.56,.8),(80,1,1,1),(410,1.04,1.04,1)]},
          duration=410, bound=radius*1.2)


def plume(w):
    for i in range(6):
        def feather(t,k,i=i):
            a = .4 + i * .18
            length = 155 - 12*i
            taper = sin(pi*t)**.70
            return (length*t*cos(a)+12*sin(pi*t), (8+i*4)*sin(t*pi),
                    24 + length*t*sin(a)+k*13*w*taper)
        yield 24, feather


def ring(w):
    for j in range(6):
        def leaf(t,k,j=j):
            a = (j + .93*t)*tau/6
            r = 91 + (6+8*k*w)*sin(pi*t)
            return r*cos(a), r*sin(a), 8+6*sin(pi*t)
        yield 24, leaf


def guard(w):
    for j in range(3):
        def strand(t,k,j=j):
            a = (t+j/3)*tau
            r = 60 + 17*sin(pi*t) + 9*k*w*sin(pi*t)
            return r*cos(a), r*sin(a), 6+137*t+13*k*w*sin(pi*t)
        yield 44, strand


def build():
    DEST.mkdir(parents=True, exist_ok=True)
    write("RangerWindLance", ((.01,.64,.58),(.62,1,.85)), wind_lance, duration=415, bound=320,
          folder=DEST.parents[1] / "ranger/models")
    for color, name in ((VIOLET,"WingPath"),(GOLD,"LampPath")):
        trail(color,name)
    sweep("WingArc", VIOLET, 55, 300, 2)
    fang_vfx.build()
    fang_aim_models.build()
    write("WingEcho", VIOLET, plume, idle=True, duration=1200, bound=190,
          transform={"trn":[(0,0,0,0),(600,0,0,13),(1200,0,0,0)]})
    write("LampMark", GOLD, ring, bound=140)
    write("SoulWard", WHITE, guard, duration=1450, bound=170,
          transform={"rot":[(0,0,0,0),(725,0,0,117),(1450,0,0,234)]})


if __name__ == "__main__":
    build()
