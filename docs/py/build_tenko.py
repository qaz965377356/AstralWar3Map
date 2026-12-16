"""Rebuild Tenko from map/resource/visitors and the fight configuration."""
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image
import build_spire_regalia as art
import tenko_vfx
from fang_vfx import DEST
from war3_art_lib import encode_blp1_paletted


def textiles():
    y, x = np.mgrid[0:1:128j, 0:1:128j]
    flick = .034*np.sin(28*y+5*x)+.019*np.sin(53*y)
    t = x+flick
    rgb = np.full((*x.shape, 3), [240., 127., 49.])
    rgb[t > .32] = (255, 199, 97)
    rgb[t > .60] = (183, 28, 49)
    rgb[t > .65] = (255, 97, 56)
    rgb[t > .78] = (255, 242, 193)
    rgb *= (.82+.18*np.cos(10*y-2*x)+.045*np.sin(94*y+8*x))[..., None]
    rgb[y > .59] = (199, 17, 48)
    rgb[y > .74] = (255, 182, 41)
    rgb[y > .89] = (29, 146, 168)
    rgb[(y > .59) & (abs(x-.27)<.05)] = (255, 247, 186)
    def save(name, pixels):
        im = Image.fromarray(np.uint8(np.clip(pixels, 0, 255))).convert('RGBA')
        (DEST/'textures'/(name+'.blp')).write_bytes(encode_blp1_paletted(im))
    save('TenkoSilk', rgb)


def icons():
    portrait = art.studio.parse_mdx_file(DEST/"models/Tenko_Portrait.mdx",art.RES)
    frame = art.studio.render_model_frame(portrait,art.studio.BlpCache(art.RES),1250,
        seq_range=(1000,2000),width=320,height=320,ground="slate",camera_preset="cams")
    folder=art.RES/"common/icons"
    art.button(folder/"BTNH017Hero.blp",frame.resize((64,64),Image.Resampling.LANCZOS))
    art.GLYPHS["H017"]="flame feather twin lotus prism"
    for slot,color in zip("qwerd",("ff3658","24b9c9","ff843c","e82a73","f6a437")):
        art.COLORS["H017"]=color
        name="PASBTNH017" if slot=="d" else "BTNH017"+slot.upper()
        art.button(folder/(name+".blp"),art.glyph("H017",slot))


if __name__ == "__main__":
    textiles()
    subprocess.run(["node",str(Path(__file__).with_name("tenko_model.cjs"))],check=True)
    icons()
    tenko_vfx.build()
