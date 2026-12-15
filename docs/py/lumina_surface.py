"""Lumina UV sheets. Source art is preserved at full resolution for the Blender master."""
from pathlib import Path
import numpy as np
from PIL import Image
from war3_art_lib import encode_blp1_jpeg, encode_blp1_paletted

ART = Path(__file__).resolve().parents[1]/'art/lumina'


def sheets():
    with Image.open(ART/'Turnaround.png') as source:
        assert source.size==(1536,1024)
        yield 'LuminaFront',source.crop((45,0,557,1024))
        yield 'LuminaBack',source.crop((976,0,1488,1024))
    with Image.open(ART/'FaceSource.png') as face:
        assert face.size==(1254,1254)
        yield 'LuminaFace',face.copy()
    v,u = np.mgrid[-1:1:256j,-1:1:256j]
    r = np.hypot(u,v)
    alpha = (.48*np.exp(-8*r*r) + np.cos(2*np.arctan2(v,u))**18*np.exp(-3*r*r))
    glow = Image.new('RGBA',(256,256),(108,236,255))
    glow.putalpha(Image.fromarray(np.uint8(np.clip(255*alpha,0,255))))
    yield 'LuminaLight',glow
    sky = np.array([14,18,60])+np.exp(-3*(u*u+(v-.17)**2))[...,None]*[32,102,116]
    rng = np.random.default_rng(44)
    sky[rng.integers(0,256,275),rng.integers(0,256,275)] = [154,188,247]
    yield 'LuminaSky',Image.fromarray(np.uint8(sky))


def write_textures(folder):
    paths = {}
    for name,im in sheets():
        if name=='LuminaLight':
            blob=encode_blp1_paletted(im)
        else:
            tex=im.convert('RGB').resize((512,512),Image.Resampling.LANCZOS)
            blob=encode_blp1_jpeg(tex,quality=95,has_alpha=False)
        paths[name] = folder/(name+'.blp')
        paths[name].write_bytes(blob)
    return paths
