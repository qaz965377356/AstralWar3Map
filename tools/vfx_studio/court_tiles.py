"""Shared tile lookup for the replay camera and the offline renderer.
The sandbox supplies height. The map supplies world-space Yblm variation.
"""
import base64
from pathlib import Path
import struct

import numpy as np

ATLAS = "TerrainArt/Cityscape/City_BlackMarble.blp"


def load_court(root: Path, cache):
    raw = (root.parent / "map/war3map.w3e").read_bytes()
    if raw[:4] != b"W3E!" or raw[17:21] != b"Yblm":
        raise ValueError("court requires the AstralSpire Yblm terrain")
    cliff = 17 + struct.unpack_from("<I", raw, 13)[0] * 4
    grid = cliff + 4 + struct.unpack_from("<I", raw, cliff)[0] * 4
    nx, ny, ox, oy = struct.unpack_from("<IIff", raw, grid)
    variants = np.frombuffer(raw, np.uint8, offset=grid+16).reshape(ny, nx, 7)[..., 5]
    _, _, atlas, real, valid = cache.resolve(ATLAS)
    if not (real and valid) or atlas.shape[1] != atlas.shape[0]*2 or variants.max() >= 16:
        raise ValueError("court requires 16 Yblm variants and an 8 x 4 BLP1 atlas")
    return ox, oy, variants, atlas


def court_json(root: Path, cache):
    ox, oy, variants, _ = load_court(root, cache)
    ny, nx = variants.shape
    return dict(atlas=ATLAS, origin=[ox, oy], width=nx, height=ny,
                cells=base64.b64encode(variants.tobytes()).decode("ascii"))
