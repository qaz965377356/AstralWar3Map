"""Authoring only. Read the existing local wave character, export self-contained metric glTF.
The game, check script and demo package never import the map or its Python tools.
"""
import json
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np
from atelier import tailor, keep_original

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT.parent / "map/resource"
sys.path.insert(0, str(ROOT.parent / "tools/vfx_studio"))
from blp_cache import BlpCache
from mdx_parser import parse_mdx_file
from software_eval import sample_quat, sample_vec3, skin_geoset, eval_node_matrices

source = parse_mdx_file(RES / "wave/models/Remilia.mdx")
cache = BlpCache(RES)
scale = .014
doc = dict(asset=dict(version="2.0", generator="Scarlet Court • skinned transfer"),
           scene=0, scenes=[dict(nodes=[0, 29])], nodes=[dict(name="Origin", children=[1])],
           skins=[], animations=[], meshes=[], textures=[], images=[], materials=[],
           accessors=[], bufferViews=[], samplers=[dict(wrapS=33071, wrapT=33071, magFilter=9729, minFilter=9987)])
binary = bytearray()


def view(data):
    binary.extend(b"\0" * (-len(binary) % 4))
    doc["bufferViews"].append(dict(buffer=0, byteOffset=len(binary), byteLength=len(data)))
    binary.extend(data)
    return len(doc["bufferViews"]) - 1


def access(data, fmt="VEC3", dtype="<f4", limits=False):
    a = np.ascontiguousarray(data, dtype=dtype)
    assert np.isfinite(a).all()
    info = dict(bufferView=view(a.tobytes()), count=len(a), type=fmt,
                componentType={"<f4": 5126, "<u2": 5123, "u1": 5121}[dtype])
    if limits:
        info.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
    doc["accessors"].append(info)
    return len(doc["accessors"]) - 1


def xyz(values):
    # Proper rotation (Y,Z,X), so there is no reflection and no change to winding.
    return np.asarray(values)[..., [1, 2, 0]]


nodes = source["nodesById"]
bones = range(1, 29)
pivots = {i: xyz(nodes[i]["pivot"]) * scale for i in bones}
pivots[0] = np.zeros(3)
bind = []
for i in bones:
    n = nodes[i]
    parent = max(n["parentId"], 0)
    rest = pivots[i] - pivots[parent]
    doc["nodes"].append(dict(name=n["name"], translation=rest.tolist()))
    if parent:
        doc["nodes"][parent].setdefault("children", []).append(i)
    ibm = np.eye(4)
    ibm[:3, 3] = -pivots[i]
    bind.append(ibm.T.flatten())
doc["nodes"].append(dict(name="Scarlet", mesh=0, skin=0))
doc["skins"].append(dict(joints=list(bones), skeleton=1, inverseBindMatrices=access(bind, "MAT4")))
primitives = []
for i, g in enumerate(source["geosets"]):
    img, png, _, real, valid = cache.resolve(source["textures"][i]["path"])
    assert real and valid
    doc["images"].append(dict(bufferView=view(png), mimeType="image/png"))
    doc["textures"].append(dict(source=i, sampler=0))
    tex = dict(index=i)
    doc["materials"].append(dict(name=("Silk", "Portrait")[i], doubleSided=True,
        alphaMode="MASK", alphaCutoff=.47, pbrMetallicRoughness=dict(
            baseColorTexture=tex, metallicFactor=0, roughnessFactor=.82),
        emissiveTexture=tex, emissiveFactor=[.24 if i == 0 else .45] * 3))
    p = xyz(np.frombuffer(g["_vertsBytes"], "<f4").reshape(-1, 3)) * scale
    n = xyz(np.frombuffer(g["_normsBytes"], "<f4").reshape(-1, 3))
    n /= np.maximum(1e-7, np.linalg.norm(n, axis=1)[:, None])
    uv = np.frombuffer(g["_uvsBytes"], "<f4").reshape(-1, 2)
    ids = np.frombuffer(g["_indicesBytes"], "<u2")
    joints = np.zeros((len(p), 4), int)
    weights = np.zeros((len(p), 4))
    for j, group in enumerate(np.frombuffer(g["_vgroupsBytes"], "u1")):
        boneset = g["matrixGroups"][group]
        assert 1 <= len(boneset) <= 4 and set(boneset) <= set(bones)
        joints[j, :len(boneset)] = np.array(boneset) - 1
        weights[j, :len(boneset)] = 1 / len(boneset)
    if i == 0:
        ids = keep_original(ids, [g["matrixGroups"][j] for j in np.frombuffer(g["_vgroupsBytes"], "u1")])
        used, ids = np.unique(ids, return_inverse=True)
        p, n, uv, joints, weights = (attr[used] for attr in (p, n, uv, joints, weights))
    attrs = dict(POSITION=access(p, limits=True), NORMAL=access(n), TEXCOORD_0=access(uv, "VEC2"),
                 JOINTS_0=access(joints, "VEC4", "u1"), WEIGHTS_0=access(weights, "VEC4"))
    primitives.append(dict(attributes=attrs, indices=access(ids, "SCALAR", "<u2"), material=i))
    print(i, img.size, len(p), len(ids) // 3, "triangles")
vesper="--vespers" in sys.argv
for (name, metal, rough), (p, n, colors, joints, weights, ids, *detail) in zip(
        [("Brocade",.0,.52), ("Filigree",.57,.28), ("Garnet",.34,.16)],tailor(vesper), strict=True):
    index = len(doc["materials"])
    props = dict(metallicFactor=metal, roughnessFactor=rough)
    doc["materials"].append(dict(name=name,doubleSided=True,pbrMetallicRoughness=props))
    attrs = dict(POSITION=access(xyz(p)*scale,limits=True),NORMAL=access(xyz(n)),COLOR_0=access(colors),
                 JOINTS_0=access(joints,"VEC4","u1"),WEIGHTS_0=access(weights,"VEC4"))
    if detail and name=="Brocade":
        attrs["TEXCOORD_0"]=access(detail[0],"VEC2")
    primitives.append(dict(attributes=attrs,indices=access(ids,"SCALAR","<u2"),material=index))
    print(name,len(p),len(ids)//3,"triangles")
doc["meshes"].append(dict(name="Scarlet", primitives=primitives))
clips = {"Stand": "Hover", "Walk": "Glide", "Attack": "Lance", "Attack 2": "Rose",
         "Spell": "Cast", "Spell Slam": "Dive", "Death": "Fall"}
for seq in source["seqs"]:
    if seq["name"] not in clips:
        continue
    clip = dict(name=clips[seq["name"]], samplers=[], channels=[])
    a, b = seq["start"], seq["end"]
    for i in bones:
        node = nodes[i]
        for key, path in [("rot", "rotation"), ("trn", "translation"), ("scl", "scale")]:
            track = node.get(key)
            times = {k["t"] for k in track["keys"] if a <= k["t"] <= b} if track else set()
            # Include rest keys even on constant bones so transitions reset all tracks.
            ts = sorted(times | {a, b})
            if key == "rot":
                v = np.array([sample_quat(track, t, [], (a, b)) for t in ts])[:, [1, 2, 0, 3]]
                v /= np.linalg.norm(v, axis=1)[:, None]
                for k in range(1, len(v)):
                    if v[k] @ v[k-1] < 0:
                        v[k] *= -1
            else:
                if not track:
                    continue
                default = (0.,) * 3 if key == "trn" else (1.,) * 3
                v = xyz([sample_vec3(track, t, default, [], (a, b)) for t in ts])
                if key == "trn":
                    v = v * scale + doc["nodes"][i]["translation"]
                else:
                    v = np.maximum(v, .001)
            clip["channels"].append(dict(sampler=len(clip["samplers"]), target=dict(node=i, path=path)))
            clip["samplers"].append(dict(input=access((np.array(ts)-a)*.001, "SCALAR", limits=True),
                output=access(v, "VEC4" if key == "rot" else "VEC3")))
    doc["animations"].append(clip)
    if clip["name"] in ("Hover", "Glide"):
        ends = [skin_geoset(source["geosets"][0], eval_node_matrices(source, t, (a, b)))[0] for t in (a, b)]
        assert np.max(np.abs(ends[0] - ends[1])) < 1e-4
binary.extend(b"\0" * (-len(binary) % 4))
doc["buffers"] = [dict(byteLength=len(binary))]
header = json.dumps(doc, separators=(",", ":")).encode()
header += b" " * (-len(header) % 4)
directory = Path(sys.argv[sys.argv.index("--out")+1]) if "--out" in sys.argv else ROOT / "Game/Assets"
directory.mkdir(parents=True, exist_ok=True)
out = directory / ("ScarletVesper.glb" if vesper else "Scarlet.glb")
payload = (struct.pack("<4sIII4s", b"glTF", 2, len(header)+len(binary)+28, len(header), b"JSON")
           + header + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
if vesper:
    sys.path.insert(0, str(ROOT / "ArtSource/Cel"))
    from retouch import finish as finish_cel
    with tempfile.TemporaryDirectory(prefix='vesper-cel-') as scratch:
        raw = Path(scratch)/out.name
        raw.write_bytes(payload)
        finish_cel("ScarletVesper",raw,out)
else:
    out.write_bytes(payload)
print(out.name, out.stat().st_size, [x["name"] for x in doc["animations"]])
