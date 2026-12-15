"""First cohort, local +X. Geometry in world units except 185-radius seals."""
import argparse
from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image

import mdx800_codec as codec
from war3_art_lib import encode_blp1_paletted
from sword_wave import strips

RIFT = ((1, .035, .06), (1, .62, .25))
SUN = ((.18, .48, 1), (1, .84, .36))
GOLD = ((1, .52, .04), (1, .96, .62))
FIRE = ((1, .16, .01), (1, .83, .22))
ICE = ((.03, .59, 1), (.61, 1, .98))
JADE = ((.01, .79, .59), (.72, 1, .92))
DEST = Path(__file__).resolve().parents[2] / "map/resource/founders/vfx"


def polar(a, r, y, z):
    return r*cos(a)-y*sin(a), r*sin(a)+y*cos(a), z


def taper(t):
    return max(0, sin(pi*t))**.68


def scale(*keys):
    return [(t, xy, xy, z) for t, xy, z in keys]


class Glyph:
    def __init__(self, name, palette, end, bound, idle=False):
        self.end, self.palette, self.idle = end, palette, idle
        self.data = dict(name=name, bounds_radius=bound, preview_ortho=bound,
            textures=[r"founders\vfx\Feather.blp"],
            materials=[dict(tex_id=0, filter_mode=m, two_sided=True, unshaded=True,
                            no_depth_set=True) for m in ("Blend", "AddAlpha")],
            sequences=[("Stand" if idle else "Birth", 0, end, not idle),
                       ("Death", end+10, end+110, True)],
            bones=[dict(name="Root", pivot=(0, 0, 0))], geosets=[], geoset_anims=[])

    def stroke(self, name, paths, *, palette=None, alpha=1, start=0, stop=None, **tracks):
        """Group one moving silhouette per bone, with a dark lip and a narrow hot edge."""
        stop = stop or self.end
        bone = len(self.data["bones"])
        self.data["bones"].append(dict(name=name, parent=0, pivot=(0, 0, 0), **tracks))
        hue, edge = palette or self.palette
        keys = [(start, .66 if not start else 0), (start+35, 1), (start+100, .91),
                (start+int((stop-start)*.65), .56), (stop, 0)]
        if self.idle:
            keys = [(0, .84), (stop//2, 1), (stop, .84)]
        for size, color, mode in ((1.38, (.043, .014, .072), 0), (1, hue, 1), (.39, edge, 1)):
            geo = strips((n, lambda t, k, f=f: f(t, k*size)) for n, f in paths)
            idx = len(self.data["geosets"])
            self.data["geosets"].append(dict(geo=geo, material_id=mode, bone_id=bone))
            self.data["geoset_anims"].append(dict(geoset_id=idx, color=color,
                alpha=[(t, a*alpha) for t, a in keys] + [(self.end+10, 0), (self.end+110, 0)]))

    def save(self, folder):
        raw = codec.compile_model(self.data)[1]
        assert codec.parse_mdx_binary(raw)["format_version"] == 800
        (folder / (self.data["name"]+".mdx")).write_bytes(raw)


def rim(n, inset, curl=0):
    # Leave gaps for hostile telegraphs. The outermost dark edge stays inside 185.
    def arc(t, k, a):
        b = sin(pi*t)
        r = 185 - (15-10.8*k)*b - inset*(1-b) - curl*t
        return polar(a + (t-.5)*4.85/n, r, 0, 12 + 4*b)
    return [(28, lambda t, k, a=tau*i/n: arc(t, k, a)) for i in range(n)]


def spikes(n, inside, outside, width, height, twist=0):
    def tooth(t, k, i):
        a = tau*i/n + twist*t
        r = inside + (outside-inside)*(t if i%2 == 0 else t*.81)
        return polar(a, r, width*k*taper(t), 9 + height*t**1.6 + 6*k*taper(t))
    return [(28 if twist else 8, lambda t, k, i=i: tooth(t, k, i)) for i in range(n)]


def facets(n, radius, height):
    def panel(t, k, a, side):
        b = 1-abs(2*t-1)
        return polar(a, radius*(.76+.24*b), radius*(side*.39*b+k*.15*taper(t)),
                     6 + height*t + k*7*taper(t))
    return [(10, lambda t, k, a=tau*i/n, s=s: panel(t, k, a, s))
            for i in range(n) for s in (-1, 1)]


def seals(folder):
    for name, palette, n, inset, curl in [
            ("RiftSeal", RIFT, 4, 46, 0), ("AegisSeal", SUN, 8, 16, 0),
            ("EmberSeal", FIRE, 5, 28, 19), ("GaleSeal", ICE, 3, 6, 33),
            ("LotusSeal", JADE, 6, 56, 0), ("Sunfall", GOLD, 5, 34, 0),
            ("LotusAxis", JADE, 8, 49, 0)]:
        g = Glyph(name, palette, 560, 195)
        g.stroke("Boundary", rim(n, inset, curl), alpha=.9,
                 rot=[(0, 0, 0, 0), (560, 0, 0, 21 if curl else 0)])
        g.stroke("Contact", spikes(n, 11, 90, 10, 18, curl*.012), stop=300,
                 scl=scale((0,.57,1), (85,1,1), (300,1.42,.28)))
        g.save(folder)
    for i, opacity in enumerate((.92, .65, .41)):
        g = Glyph("Edict"+str(i+1), SUN, 620, 195)
        g.stroke("Crown", rim(8, 19) + spikes(8, 116, 165, 6, 11), alpha=opacity,
                 rot=[(0,0,0,i*22.5), (620,0,0,i*22.5)])
        g.save(folder)


def guards(folder):
    for name, palette in (("Glint", SUN), ("Kindle", FIRE)):
        g = Glyph(name, palette, 265, 73)
        g.stroke("Socket", spikes(6, 0, 55, 11, 20, .42),
                 scl=scale((0,.38,.52), (65,1,1), (265,.14,.1)))
        g.save(folder)
    g = Glyph("Daze", GOLD, 740, 124)
    g.stroke("Stars", spikes(5, 23, 56, 8, 0), trn=[(0,0,0,82), (740,0,0,87)],
             rot=[(0,0,0,0), (740,0,0,155)])
    g.save(folder)

    for name, palette, count, r, h, turn in [
            ("BloodPlate", RIFT, 4, 79, 107, 32), ("Bulwark", SUN, 6, 85, 109, 12),
            ("Scales", FIRE, 7, 94, 94, -28), ("Mend", GOLD, 3, 56, 62, 27),
            ("Rime", ICE, 5, 49, 48, 0), ("Fracture", SUN, 3, 58, 64, -20)]:
        end = 545 if name == "Rime" else 740
        g = Glyph(name, palette, end, 166)
        paths = facets(count, r, h)
        if name == "Fracture":
            paths = paths[::2] + spikes(3, 22, 60, 9, 7)
        g.stroke("Plates", paths, rot=[(0,0,0,0), (end,0,0,turn)],
                 scl=scale((0,.73,.26), (95,1,1), (end-180,1,.96), (end,.87,.75)),
                 trn=[(0,0,0,0), (end,0,0,48 if name == "Mend" else 0)])
        g.save(folder)


def warlord(folder):
    g = Glyph("Fault", RIFT, 250, 184)
    g.stroke("Edge", [(28, lambda t,k,i=i: (260*t-130, (25*k+14*i)*taper(t)+82*t-41,
              12+69*t+8*k*taper(t))) for i in (0, 1)],
             scl=scale((0,.55,1), (65,1,1), (250,1.12,.42)))
    g.stroke("Chips", spikes(6, 47, 119, 9, 23), start=20,
             scl=scale((20,.46,.38), (100,.97,1), (250,1.2,.11)))
    g.save(folder)
    for name, pull in (("Fissures", False), ("Collapse", True)):
        g = Glyph(name, RIFT, 490, 196)
        def crack(t, k, i):
            return polar(i*tau/7, 12+(143+16*sin(i*5))*t,
                         (10*k+13*sin(t*17+i))*taper(t), 9+9*t)
        g.stroke("Cracks", [(16, lambda t,k,i=i: crack(t,k,i)) for i in range(7)], alpha=.84)
        if pull:
            g.stroke("Gather", spikes(4, 65, 176, 13, 28, 1.03),
                     scl=scale((0,1,1), (210,.35,.64), (490,.24,.1)),
                     rot=[(0,0,0,0), (310,0,0,59)])
        g.save(folder)
    g = Glyph("BashAegisSeal", SUN, 560, 195)
    g.stroke("Boundary", rim(8, 16), alpha=.93)
    def lip(t,k,i):
        b = taper(t)
        return polar((t-.5)*2.87, 68-18*i+16*k*b, 0, 10+b*(52-21*i)+10*k*b)
    g.stroke("Lip", [(32,lambda t,k,i=i: lip(t,k,i)) for i in (0,1)],
             palette=GOLD, stop=325, trn=[(0,-68,0,0), (72,-31,0,0), (325,0,0,0)],
             scl=scale((0,.82,.5), (98,1,1), (325,1,.08)))
    g.save(folder)


def dragon(folder):
    # Inward blue trails belong only to the human combo refund.
    g = Glyph("Recharge", ICE, 470, 135)
    g.stroke("Intake", spikes(4, 24, 117, 13, 22, 1.33),
             scl=scale((0,1,1), (215,.63,.65), (470,.19,.4)),
             trn=[(0,0,0,0), (470,0,0,58)],
             rot=[(0,0,0,0), (470,0,0,121)])
    g.save(folder)

    g = Glyph("Breath", FIRE, 610, 846)
    # At +220 ms Weapon Ref is (57.83, +/-4.02, 73.33) before 1.15 unit scale.
    def rail(t,k,s):
        return 750*t, s*(55+280*t-(1.38-k)*14*taper(t)), 10+18*t
    def stream(t,k,i):
        x = 66.5 + (659-abs(i)*24)*t
        bend = sin(11*t+i)*17*taper(t)
        return x, i*108*t + bend + (14+49*t)*k*taper(t), 84.3-55*t+26*taper(t)*(k+sin(t*6+i))
    g.stroke("Banks", [(32,lambda t,k,s=s: rail(t,k,s)) for s in (-1,1)], alpha=.82)
    g.stroke("Jet", [(36,lambda t,k,i=i: stream(t,k,i)) for i in range(-2,3)],
             scl=[(0,.17,.24,1), (110,1,1,1), (310,1,.86,.88), (520,1,.49,.37)],
             trn=[(0,55.2,0,0), (110,0,0,0), (520,0,0,0)], stop=520)
    g.save(folder)
    g = Glyph("Molten", FIRE, 510, 300)
    g.stroke("Fall", [(12,lambda t,k,i=i: (83*t+17*k*taper(t), 17*i*t+14*k*taper(t),
              5+142*t)) for i in (-1,1)], trn=[(0,59,0,112), (160,0,0,0), (220,0,0,0)],
              stop=220)
    g.stroke("Cinders", spikes(7,10,102,12,33,.42), start=149,
             scl=scale((149,.22,1), (245,.9,1), (510,1.12,.14)))
    g.save(folder)
    g = Glyph("Unfurl", FIRE, 760, 350)
    def pinion(t,k,s,i):
        return (3-108*t-22*i*t+25*k*taper(t), s*(22+(219-i*24)*t),
                50+85*t-19*i*t+47*taper(t)+k*13*taper(t))
    g.stroke("Wings", [(28,lambda t,k,s=s,i=i: pinion(t,k,s,i)) for s in (-1,1) for i in range(5)],
             scl=scale((0,.36,.57), (165,1,1), (400,1.05,1), (760,.91,.5)))
    g.save(folder)
    for name, n, r, h in [("Talon", 3, 135, 75), ("Spines", 9, 241, 45), ("Caldera", 10, 314, 125)]:
        g = Glyph(name, FIRE, 510, r*1.4)
        g.stroke("Flame", spikes(n, 19, r, 21, h, .71),
                 scl=scale((0,.52,.25), (89,1,1), (510,1.16,.07)),
                 rot=[(0,0,0,0), (510,0,0,38)])
        g.save(folder)


def swords(folder):
    g = Glyph("Static", ICE, 355, 132)
    def fork(t, k, i):
        offset = 16*sin(5*pi*t) + 10*k*taper(t)
        return polar(i*tau/3, 13+85*t, offset, 14 + 59*(1-t)**2 + k*5*taper(t))
    g.stroke("Fork", [(10, lambda t,k,i=i: fork(t,k,i)) for i in range(3)],
             scl=scale((0,.64,1), (80,1,1), (355,1.17,.17)))
    g.save(folder)

    g = Glyph("Twin", ICE, 420, 225, True)
    for s, palette in [(-1, FIRE), (1, ICE)]:
        g.stroke("Flame" if s < 0 else "Storm", [
            (12, lambda t,k,s=s: (239*t-124, 30*s+k*17*taper(t), 65+7*s+8*k*taper(t))),
            (8, lambda t,k,s=s: (-72+8*k*taper(t), 30*s+50*t-25, 65+7*s)),
            (28, lambda t,k,s=s: (-160+122*t, s*(33+28*(1-t)**2)+12*k*taper(t), 68+10*s))],
            trn=[(0,0,0,0), (210,0,0,12*s), (420,0,0,0)])
    g.save(folder)
    for name, palette in (("Arc", ICE), ("Coal", FIRE)):
        g = Glyph(name, palette, 265, 170)
        g.stroke("Wake", [(28,lambda t,k,s=s: (-114*t,s*(11+30*t*t)+12*k*taper(t),
                  53-28*t+8*k*taper(t))) for s in (-1,1)],
                  trn=[(0,0,0,0), (265,-29,0,-18)])
        g.save(folder)
    for name, palette, turn in (("Tempo", JADE, 131), ("Resolve", GOLD, -53)):
        g = Glyph(name, palette, 690, 142)
        g.stroke("Petals", spikes(5, 41, 102, 14, 62, 1.21),
                 rot=[(0,0,0,0), (690,0,0,turn)],
                 scl=scale((0,.61,.28), (140,1,1), (690,.83,.39)))
        g.save(folder)


def build(folder=DEST):
    folder.mkdir(exist_ok=True, parents=True)
    # Constant RGB even where transparent: DX9 AddAlpha applies coverage exactly once.
    mask = Image.new("RGBA", (64, 64))
    for y in range(64):
        a = (1 - abs(y-31.5)/31.5)**1.8
        mask.paste((255, 255, 255, round(255*a)), (0, y, 64, y+1))
    (folder / "Feather.blp").write_bytes(encode_blp1_paletted(mask))
    for group in (seals, guards, warlord, dragon, swords):
        group(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEST)
    build(parser.parse_args().output)
