"""Adapt selected assets/ masters to MDX800 and generate command cards.

Run python docs/py/build_wave_heroes.py (meshoptimizer==0.2.30a0, Node
and the project's war3-model installation are required for the mesh pass).
"""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from hero_mesh_optimizer import optimize_part_mesh


def reduce_meshes():
    result = []
    for row in json.load(sys.stdin):
        pos = np.array(row["pos"], np.float32).reshape(-1, 3)
        uv = np.array(row["uv"], np.float32).reshape(-1, 2)
        groups = np.array(row["skin"], np.uint8)
        faces = np.array(row["faces"], np.uint32).reshape(-1, 3)
        p, t, g, f, _ = optimize_part_mesh(pos, uv, groups, faces, row["budget"])
        # Keep the master's authored normals, including splits on UV seams.
        indices = {(tuple(x), tuple(y), h): i for i, (x, y, h) in enumerate(zip(pos, uv, groups))}
        result.append(dict(indices=[indices[tuple(x), tuple(y), h] for x, y, h in zip(p, t, g)],
                           faces=f.ravel().tolist()))
    json.dump(result, sys.stdout)


def fang_icon(slot):
    """Match each combat silhouette and hue at command-card scale."""
    from PIL import Image
    import build_spire_regalia as art

    y, x = np.mgrid[0:256, 0:256]/4
    color = np.array({"q":[18,252,111], "w":[255,144,17], "e":[33,195,255], "r":[214,44,249]}[slot])
    bg = np.exp(-((x-35)**2+(y-27)**2)/510)
    rgb = np.array([7.,10.,26.]) + bg[...,None] * color*.26

    def stroke(t, d, width, strength=1):
        w = .01+width*np.sin(np.pi*t.clip(0,1))**.7
        mask = (t>0)*(t<1)*np.clip(np.minimum(t,1-t)*16,0,1)
        light = .49*np.exp(-abs(d)/4.2) + .92*np.exp(-(d/w)**2)
        edge = .98*np.exp(-((d-.4*w)/(.49*w))**2)
        rgb[:] += (mask*strength)[...,None]*(light[...,None]*color+edge[...,None]*[183,202,195])

    if slot == "e":
        dx, dy = x-11, 53-y
        r, angle = np.hypot(dx,dy), np.arctan2(dy,dx)
        for j in range(-2,3):
            t = r/(62-5*abs(j))
            stroke(t, r*(angle-np.pi/4-j*.211-.14*np.sin(6*t)+.06*np.sin(12*t+j)), 3.2-abs(j)*.37)
    elif slot == "q":
        for j in range(3):
            t = (y-6-3*j)/(51-6*j)
            stroke(t,x-(47-10*j)+16*np.sin(np.pi*t)+14*(t-.5),4.2)
    elif slot == "w":
        t = (x-5)/39
        stroke(t,y-39+24*t+5*np.sin(5.9*t),3.1)
        for j in range(4):
            t = (y-13)/(45-2*j)
            stroke(t,x-43-(10+2*j)*np.sin(t*np.pi)+(13+6*j)*t,2.9,1-.14*j)
        rgb += np.exp(-((x-43)**2+(y-14)**2)/21)[...,None]*[246,198,133]
    else:
        for j in (-2,-1,1,2,0):
            t = (52-y)/(48-8*abs(j))
            stroke(t,x-31-(j*11+4)*t,6 if not j else 3.7,1. if not j else .81)
        stroke((x-5)/55, y-47-3*np.sin(x*.72),2.2)
    for j in range(14):
        a, b = 8+(17*j)%48, 8+(11*j)%48
        rgb += np.exp(-((x-a)**2+(y-b)**2)/1.13)[...,None]*(color+[120,120,120])
    im = Image.fromarray(np.uint8(np.clip(rgb, 0, 255))).resize((64,64), Image.Resampling.LANCZOS)
    return art.button(art.RES / f"common/icons/BTNH015{slot.upper()}.blp", im)


def icons():
    from PIL import Image
    import build_spire_regalia as art

    cache = art.studio.BlpCache(art.RES)
    for hid, model, color, shapes in [
        ("H013", "Nocturne", "ad79ff", "twin feather wings vortex wing"),
        ("H014", "Lamplighter", "ffa447", "bud prism comet sun lotus"),
        ("H015", "Sesshomaru", "44f695", "volley crescent windscar cleave moon"),
        ("H016", "Kotori", "ff4817", "crescent meteor lance volcano flame"),
    ]:
        if "--kotori" in sys.argv and hid != "H016":
            continue
        portrait = art.studio.parse_mdx_file(art.RES / "wave/models" / (model + "_Portrait.mdx"), art.RES)
        seq = portrait["seqs"][0]
        a, b = seq["start"], seq["end"]
        frame = art.studio.render_model_frame(portrait, cache, a + (b - a) * .25,
                                              seq_range=(a, b), width=320, height=320,
                                              ground="black", camera_preset="cams")
        folder = art.RES / "common/icons"
        art.button(folder / f"BTN{hid}Hero.blp", frame.resize((64, 64), Image.Resampling.LANCZOS))
        art.COLORS[hid], art.GLYPHS[hid] = color, shapes
        for slot in "qwerd":
            if hid == "H015" and slot != "d":
                fang_icon(slot)
                continue
            filename = f"PASBTN{hid}.blp" if slot == "d" else f"BTN{hid}{slot.upper()}.blp"
            art.button(folder / filename, art.glyph(hid, slot))


if __name__ == "__main__":
    if "--reduce" in sys.argv:
        reduce_meshes()
    elif "--wind-icon" in sys.argv:
        fang_icon("e")
    elif "--fang-icons" in sys.argv:
        for slot in "qwer":
            fang_icon(slot)
    else:
        subprocess.run(["node", str(Path(__file__).with_name("wave_assets.cjs")), sys.executable, *sys.argv[1:]], check=True)
        icons()
