"""Rebuild pinned CC0 scenery only. No network or converter needed by the editor."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from urllib.request import urlopen

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terrain_studio.grove import ASSETS, MODELS

ROOT = ASSETS.parents[2]
sys.path.insert(0, str(ROOT/"docs/py"))
import mdx800_codec
import war3_art_lib

REV = "e47a86cdc6a7c57ea8c8e515602953da2e24c50e"
SOURCE = f"https://raw.githubusercontent.com/trebeljahr/quaternius-showcase/{REV}/public/glb/nature_pack/"
# original name, width, height, embedded base, SHA-256
SOURCES = {
    "Qsrk": ("Rock_Snow_1", 179, 225, 53, "5a8deba050790cbf727ee3ac85cabcd997e93460b5fe6ff8ef621e7fa1bdae6a"),
    "Qmrk": ("Rock_Moss_6", 191, 130, 35, "8ab1a011df419c684c31a25be05fdd4ad2ebe4375956bd9cf8428d8df691cf07"),
    "Qbsh": ("Bush_Snow_2", 120, 85, 16, "9c55ccbc56c5afb181b866749f232f730c316703c3ec7b5ede3c1845298dbbbb"),
    "Qlog": ("TreeStump_Moss", 140, 89, 14, "194f67985d88a6e4a0857971772a292ab517306c3f6c7820a7302bba4ee40803"),
    "Qflw": ("Flowers", 80, 70, 7, "908fe034ca440664a3c7af11b96d7638e453b05b62544160deceb055f397b996"),
}
PALETTE = {
    "Rock": ((57, 57, 70), (147, 157, 164)), "Snow": ((154, 184, 213), (255, 252, 243)),
    "Wood": ((62, 39, 30), (185, 136, 80)), "Green": ((25, 59, 38), (142, 179, 69)),
    "Cyan": ((86, 65, 159), (212, 184, 255)), "Yellow": ((224, 128, 33), (255, 242, 122)),
    "Spruce": ((16, 46, 52), (71, 132, 112)), "Moss": ((48, 63, 29), (144, 156, 63)),
}


def atlas():
    rng = np.random.default_rng(7831)
    canvas = Image.new("RGB", (256, 128))
    y, x = np.mgrid[0:64, 0:64]
    for i, (kind, (low, high)) in enumerate(PALETTE.items()):
        grain = rng.normal(0, .043, x.shape)
        vein = np.sin(x*.65 + 2*np.sin(y*.36)) if kind == "Wood" else np.cos(y*.48+x*.35)
        value = np.clip(.98 - y/65 + grain + .043*vein, 0, 1)
        color = np.array(low) + (np.subtract(high, low)*value[:, :, None])
        canvas.paste(Image.fromarray(color.astype(np.uint8)), (i % 4 * 64, i//4 * 64))
    return canvas


def simplify(raw, positions, triangles, materials):
    """Collapse low-error edges without reversing faces or removing material seams."""
    target = {"Qsrk": 66, "Qmrk": 64, "Qbsh": 74, "Qlog": 92, "Qflw": 154}[raw]
    points, remap = np.unique(positions.round(4), axis=0, return_inverse=True)
    faces = remap[np.array(triangles)]
    colors = np.array(materials)
    while len(faces) > target:
        a, b, c = points[faces].transpose(1, 0, 2)
        normal = np.cross(b-a, c-a)
        normal /= np.maximum(1e-9, np.linalg.norm(normal, axis=1))[:, None]
        edges = np.vstack([faces[:, [0,1]], faces[:, [1,2]], faces[:, [2,0]]])
        edges = np.unique(np.sort(edges, axis=1), axis=0)
        # Penalise moving vertices on a material seam or a silhouette edge.
        quadrics = np.zeros((len(points), 3, 3))
        masks = np.zeros(len(points), dtype=int)
        for k in range(3):
            np.add.at(quadrics, faces[:, k], normal[:, :, None] * normal[:, None, :])
            np.bitwise_or.at(masks, faces[:, k], 1 << colors)
        src, dst = np.vstack([edges, edges[:, ::-1]]).T
        delta = points[src]-points[dst]
        cost = np.einsum("ni,nij,nj->n", delta, quadrics[src], delta)
        cost += .055*np.sum(delta**2, axis=1)
        cost[masks[src] != masks[dst]] *= 15
        for idx in np.argsort(cost, kind="stable"):
            u, v = src[idx], dst[idx]
            affected = (faces == u).any(axis=1)
            shared = affected & (faces == v).any(axis=1)
            if shared.sum() != 2 or affected.sum() <= 2:
                continue
            changed = affected & ~shared
            update = np.where(faces[changed] == u, v, faces[changed])
            x, y, z = points[update].transpose(1, 0, 2)
            if np.any(np.sum(np.cross(y-x, z-x)*normal[changed], axis=1) < 1e-5):
                continue
            faces[changed] = update
            faces, colors = faces[~shared], colors[~shared]
            break
        else:
            break
    # Split normals at every facet for the original flat-shaded silhouettes.
    expanded = points[faces].reshape(-1, 3)
    return expanded, [tuple(face) for face in np.arange(len(expanded)).reshape(-1, 3)], colors


def mesh(raw):
    """Parse only the five pinned, single-mesh Z-up source files."""
    name, width, height, bury, digest = SOURCES[raw]
    cache = ROOT/"build/terrain/source"/(name+".glb")
    if cache.exists():
        data = cache.read_bytes()
    else:
        with urlopen(SOURCE+cache.name, timeout=25) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected source data for {name}")
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True, parents=True)
        cache.write_bytes(data)
    end = 20 + struct.unpack_from("<I", data, 12)[0]
    meta = json.loads(data[20:end])
    binary = memoryview(data)[end+8:]

    def array(index):
        accessor = meta["accessors"][index]
        view = meta["bufferViews"][accessor["bufferView"]]
        offset = view["byteOffset"] + accessor.get("byteOffset", 0)
        dtype = {5123: "<u2", 5125: "<u4", 5126: "<f4"}[accessor["componentType"]]
        count = accessor["count"] * {"VEC3": 3, "SCALAR": 1}[accessor["type"]]
        return np.frombuffer(binary, dtype=dtype, count=count, offset=offset).reshape(-1, 3)

    verts, faces, colors = [], [], []
    for part in meta["meshes"][0]["primitives"]:
        mat = meta["materials"][part["material"]]["name"]
        if mat == "Green":
            mat = {"Qbsh": "Spruce", "Qmrk": "Moss", "Qlog": "Moss"}.get(raw, mat)
        tri = array(part["indices"]).astype(int) + len(verts)
        faces.extend(map(tuple, tri))
        colors.extend([list(PALETTE).index(mat)] * len(tri))
        verts.extend(array(part["attributes"]["POSITION"]))
    v = np.array(verts, float)
    v -= v.min(axis=0)
    extent = v.max(axis=0)
    unit = v/extent
    v[:, :2] = (v[:, :2] - extent[:2]*.5)*width/max(extent[:2])
    v[:, 2] = unit[:, 2]*height - bury
    v, faces, colors = simplify(raw, v, faces, colors)
    unit = (v - v.min(axis=0))/np.ptp(v, axis=0)
    uv = []
    for face, slot in zip(faces, colors):
        coords = []
        for k in face:
            x, y, z = unit[k]
            u = .1 + .48*x + .32*y
            depth = .82*z + .18*y
            coords.append(((slot % 4 + u)/4, (slot//4+.90-.80*depth)/2))
        uv.append(coords)
    return v.tolist(), faces, uv


def main():
    out = ASSETS/"Grove"
    out.mkdir(exist_ok=True)
    tex = atlas()
    texture = out/"Understory.blp"
    texture.write_bytes(war3_art_lib.encode_blp1_jpeg(tex, quality=95))
    war3_art_lib.decode_and_verify_blp1(texture, tex)
    for raw, (name, _) in MODELS.items():
        geo = mesh(raw)
        vertices = len(mdx800_codec.prepare_geoset_mesh(*geo)[0])
        if vertices > 480 or len(geo[1]) > 160:
            raise ValueError(f"{name} exceeds decoration budget")
        spec = dict(name=name, sequences=[("Stand", 0, 1000, False)],
                    textures=[r"Grove\Understory.blp"],
                    materials=[dict(tex_id=0, filter_mode="None", two_sided=False, unshaded=False, no_depth_set=False)],
                    bones=[dict(name="Root", pivot=(0, 0, 0))],
                    geosets=[dict(geo=geo, material_id=0, bone_id=0, unselectable=True)])
        data = mdx800_codec.compile_model(spec)[1]
        (out/(name+".mdx")).write_bytes(data)
        print(name, vertices, "verts", len(geo[1]), "triangles", len(data), "bytes")


if __name__ == "__main__":
    main()
