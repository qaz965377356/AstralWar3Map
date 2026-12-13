"""Build hero insignia, cast effects and the selectable arena spring. Run from repo root."""
import math
from pathlib import Path

import numpy as np
from PIL import Image

import add_astral_maiden_obj as units
import mdx800_codec as codec
from vfx_model_forge import make_quad_xy, merge_meshes, make_crystal_gem, make_spin_keys_z
from war3_art_lib import encode_blp1_paletted

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "map/resource/common"
# Motif, symmetry, ink, highlight. Each sigil uses the same line weights.
PALETTES = {
    "Rift": (8, (255, 62, 22), (255, 190, 72)),
    "Aegis": (4, (255, 172, 36), (255, 247, 166)),
    "Ember": (6, (255, 60, 9), (255, 207, 56)),
    "Gale": (3, (22, 214, 191), (161, 248, 255)),
    "Lotus": (8, (37, 222, 166), (228, 255, 201)),
    "Prism": (6, (105, 124, 255), (98, 240, 255)),
    "Tide": (5, (20, 122, 255), (75, 250, 250)),
    "Lunar": (4, (243, 192, 79), (162, 245, 255)),
    "Spring": (8, (22, 207, 150), (140, 255, 229)),
}


def texture(name, rgb, alpha):
    path = RES / "textures" / (name + ".blp")
    rgba = np.dstack((rgb, np.clip(alpha * 255, 0, 255))).astype(np.uint8)
    path.write_bytes(encode_blp1_paletted(Image.fromarray(rgba)))
    return "common\\textures\\" + path.name


def draw_seal(name):
    n, ink, tip = PALETTES[name]
    y, x = np.mgrid[-255:256:2, -255:256:2] / 256
    r, a = np.hypot(x, y), np.arctan2(y, x)
    phase = a * n
    u = np.abs((phase / math.tau + 0.5) % 1 - 0.5) * 2
    lobes = (1 + np.cos(phase)) / 2

    def line(d, width=0.011):
        return 0.84 * np.exp(-(d / width)**2) + 0.30 * np.exp(-(d / (width * 3.8))**2)

    if name == "Rift":  # serrated, broken rock strata
        motif = line(r - .82 + .24 * u) * (u < .84) + line(u - .1, .033) * (r > .49) * (r < .85)
    elif name == "Aegis":
        motif = line(np.maximum(abs(x), abs(y)) - .55) + line(abs(x) + abs(y) - .76)
    elif name == "Ember":
        motif = line(r - .62 - .19 * np.cos(phase + r * 8)) + line(r - .74 + .12 * u)
    elif name == "Gale":
        motif = line(r - .61 - .24 * np.sin(phase + r * 9)) * (.4 + .6 * lobes)
    elif name == "Lotus":
        motif = line(r - .29 - .54 * (1 - u)**.55) + line(r - .22 - .39 * u**.6)
    elif name == "Prism":
        motif = line(r * np.cos((a % (math.pi * 2/3)) - math.pi/3) - .42)
        motif += line(r * np.cos(((a + math.pi/3) % (math.pi * 2/3)) - math.pi/3) - .42)
    elif name == "Tide":
        motif = line(r - .62 - .09 * np.sin(phase + 7*r)) + .65 * line(r - .48 - .1*np.sin(phase + 7*r))
    elif name == "Lunar":
        motif = line(r - .64) + line(r - .75 + .24 * u) * (u < .85)
        motif += line(np.hypot(x - .13, y + .04) - .49) * (x > -.21)
    else:
        motif = line(r - .68 + .12 * np.cos(phase)) + line(r - .67 - .12 * np.cos(phase))
    outer = line(r - .891, .008) * (.24 + .76 * (u < .78)) + line(r - .862, .006)
    ticks = line(r - .924, .017) * (np.cos(phase * 6) > .72)
    gem = line(abs(r - .841) + .24 * u - .083, .014) * (u < .44)
    alpha = (.84 * motif + outer + ticks + gem) * np.clip((.983-r)*40, 0, 1) * np.clip((r-.17)*8, 0, 1)
    mix = np.clip(.16 + .44*lobes + .44*gem + .3*ticks, 0, 1)
    rgb = np.array(ink) + (np.array(tip)-ink) * (np.round(mix*30)/30)[..., None]
    return texture(name + "Filigree", rgb, alpha)


def crystal_fan(name, wearable):
    """Cut facets follow the shoulders on wearable models and the outer rim on casts."""
    count = PALETTES[name][0]
    parts = []
    if wearable:
        # lateral offset, base height, spread, length, width
        shapes = {
            "Rift": [(29, 63, .9, 24, 6), (37, 54, 1.2, 15, 4)],
            "Aegis": [(34, 78, .17, 21, 7), (42, 73, .36, 15, 4), (49, 70, .55, 10, 3)],
            "Ember": [(24, 74, .52, 36, 5), (28, 65, .93, 34, 6), (26, 56, 1.39, 25, 4)],
            "Gale": [(21, 74, .45, 27, 3), (25, 65, .83, 24, 3), (24, 56, 1.23, 18, 2)],
        }
        for side in (-1, 1):
            for offset, z, tilt, length, width in shapes[name]:
                verts, faces, uv = make_crystal_gem(width, length, length*.48, segs=5)
                verts = [(-21 + x - t*.32, side*(offset+y+t*math.sin(tilt)), z+t*math.cos(tilt)) for x,y,t in verts]
                parts.append((verts, faces, uv))
    else:
        for i in range(count):
            a = math.tau * i / count
            height = {"Aegis": 91, "Rift": 54, "Ember": 70, "Spring": 30}.get(name, 36)
            verts, faces, uv = make_crystal_gem(8, height, 10, segs=5)
            verts = [((158+x+t*.30)*math.cos(a)-y*math.sin(a),
                      (158+x+t*.30)*math.sin(a)+y*math.cos(a), 19+t) for x,y,t in verts]
            parts.append((verts, faces, uv))
    return merge_meshes(parts)


def model(name, seal, wearable=False, spring=False):
    _, ink, tip = PALETTES[name]
    color = tuple(v/255 for v in ink)
    light = tuple(v/255 for v in tip)
    loop = spring or wearable
    title = name + ("Mantle" if wearable else "Tide" if spring else "Arrival" if name == "Spring" else "Seal")
    end = 2640 if loop else 920
    mid = (240 + end)//2
    seq = [("Birth", 0, 200, True), ("Stand", 240, end, False), ("Death", end+40, end+400, True)]
    spec = dict(name=title, sequences=seq, bounds_radius=170 if wearable else 350,
                textures=[r"common\textures\CommonScorch.blp", seal, r"common\textures\OpalFacet.blp",
                          r"common\textures\DewStar.blp"],
                bones=[dict(name="Root", pivot=(0,0,0))], geosets=[], geoset_anims=[], materials=[])

    def layer(mesh, tex, peak, tint, bone):
        idx = len(spec["materials"])
        # Explicit keys on both sides of every sequence boundary. Stand loops match in value and velocity.
        sustain = .72 if loop else .56
        curve = [(0,0), (42,.075), (108,.60), (166,.96), (200,1), (240,1),
                 (mid,sustain), (end,1 if loop else .13), (end+40,1 if loop else .13),
                 (end+125,.74 if loop else .09), (end+295,.10 if loop else .01), (end+400,0)]
        spec["materials"].append(dict(tex_id=tex, filter_mode="Blend" if tex==0 else "AddAlpha",
                                      two_sided=True, no_depth_set=True, unshaded=True,
                                      alpha=[(t,round(v*peak,4)) for t,v in curve]))
        spec["geosets"].append(dict(geo=mesh, material_id=idx, bone_id=bone))
        spec["geoset_anims"].append(dict(geoset_id=idx, color=tint, alpha=1.0))

    if wearable:
        spec["bones"].append(dict(name="Breath", parent=0, pivot=(-20,0,62),
                                  trn=[(240,0,0,0),(mid,0,0,4),(end,0,0,0)]))
        layer(crystal_fan(name, True), 2, .65, color, 1)
    else:
        spin = make_spin_keys_z(240, end, 1/PALETTES[name][0] if loop else -.09)
        spec["bones"].append(dict(name="Crest", parent=0, pivot=(0,0,0), rot=[(0,0,0,0),(200,0,0,0),*spin,
                 (end+40,*spin[-1][1:]),(end+400,*spin[-1][1:])],
            scl=[(0,.62), (80,.71), (155,.96), (200,1), (240,1), (mid,1.02 if loop else 1.05),
                 (end,1 if loop else 1.09), (end+40,1 if loop else 1.09), (end+400,1.14)]))
        layer(make_quad_xy(272,6), 0, .43, (.22,.30,.46), 0)
        layer(make_quad_xy(285 if spring else 200,10), 1, .89, (1,1,1), 1)
        layer(crystal_fan(name, False), 2, .76, light, 1)

    span = 62 if wearable else 245
    rate = 5 if wearable else 13 if spring else 46
    spec["emitters"] = [dict(name="OpalDust", parent=0, pivot=(-20,0,55) if wearable else (0,0,14),
        tex_id=3, speed=27 if wearable else 86, lat=32, grav=-16, life=.72,
        rate=[(0,0),(95,rate*.6),(200,rate),(240,rate),(mid,rate*.7 if loop else 3),
              (end,rate if loop else 0),(end+40,0),(end+400,0)],
        l=span, w=14 if wearable else span, c1=light, c2=light, c3=color,
        alpha=(0,220,0), scale=(2,7,1) if wearable else (4,14,1))]
    _, binary = codec.compile_model(spec)
    (RES / "models" / (title + ".mdx")).write_bytes(binary)


def spring_object():
    ver, tables = units.parse_w3u(units.W3U_PATH.read_bytes())
    mods = []
    # The native healing aura ACnr would also affect creeps. All healing stays in the Lua tick.
    for field, value, kind in [
        ("unam","星辉圣泉",3), ("uabi","Avul",3), ("usca",.68,1), ("ussc",2.9,1),
        ("upat",r"PathTextures\4x4SimpleSolid.tga",3), ("ushb","BuildingShadowSmall",3),
        ("utub","英雄右键传送至泉边，靠近恢复生命和法力。",3),
    ]:
        units.set_u_mod(mods, field, value, vt=kind)
    entries = tables[1]
    record = next((e for e in entries if e["cust"] == "nFtn"), None)
    if record is None:
        record = dict(orig="nfoh", cust="nFtn")
        entries.append(record)
    assert record["orig"] == "nfoh"
    record["mods"] = mods
    units.W3U_PATH.write_bytes(units.encode_w3u(ver, tables))


if __name__ == "__main__":
    y, x = np.mgrid[-63:64:2, -63:64:2] / 64
    d = np.hypot(x, y)
    star = np.exp(-d*5) + .8*np.exp(-np.abs(x*y)*54 - d*2.5)
    texture("DewStar", np.full((*d.shape,3),255), star*np.clip((1-d)*6,0,1))
    facet = .31 + .55*(x > -.25) - .38*(x > .15) + .12*(y > .05)
    texture("OpalFacet", np.full((*d.shape,3),255), facet)
    for name in PALETTES:
        seal = draw_seal(name)
        if name == "Spring":
            model(name, seal)
        else:
            from build_spire_impacts import forge
            forge(name)
        if name in ("Rift","Aegis","Ember","Gale"):
            model(name, seal, wearable=True)
        if name == "Spring":
            model(name, seal, spring=True)
    spring_object()
