"""Optional static CC0 decorations. Export only the assets referenced by this scene."""
import json
from pathlib import Path
import struct

from .landmarks import BUILDINGS, DECOR

ASSETS = Path(__file__).resolve().parent / "assets"
DISTRICTS = json.loads((ASSETS/"Districts/catalog.json").read_text(encoding="utf-8"))
DISTRICT_BOXES = {k: tuple(o["half"]) for k,o in DISTRICTS.items() if o["half"][0]}
# Offsets along the local X axis and pillar half-widths. The centre is passable.
GATES = {"Karc": (292, 59, 108), "Ktus": (296, 70, 124)}
# The raw IDs are local to rpg-v1 bundles. Radius 0 denotes ground cover.
MODELS = {
    "Qsrk": ("SnowRock", 77),
    "Qmrk": ("MossRock", 68),
    "Qbsh": ("SnowBush", 0),
    "Qflw": ("Wildflowers", 0),
    "Qlog": ("OldStump", 48),
}
# Triangle counts by variation, from the PVTX index counts of 1.27a native models
# and our five bundled meshes. Counts exclude material passes and particle emitters.
TRIANGLES = {
    "APct": [78], "ASv0": [67], "ASx0": [73], "IRrs": [54,54,27,54,81,54,27,54,27,81],
    "LOch": [78], "LOh1": [37,26], "LOhb": [42,35,21,28,58], "LOsp": [29],
    "LPrs": [24,72,40,29], "LPwh": [78], "LRrk": [56,56,29,56,83,56,29,56,29,83],
    "LSeb": [114,122], "LTlt": [53,53,49,49,53,53,53,36,36,40],
    "NRic": [159,175,105,184,159,228,70,203,213,194], "NTtw": [67,61,67,67,67,61,61,54,48,54],
    "VSvb": [86,110,102], "YObs": [70], "YOec": [32,24,12], "YOks": [316], "YOlp": [84],
    "YOst": [298], "YOsw": [372], "YOws": [194], "YSco": [98], "YTft": [44,44],
    "YTst": [44,44], "ZPsh": [18,12,24],
    "Qsrk": [66], "Qmrk": [64], "Qbsh": [74], "Qlog": [92], "Qflw": [154],
}
TRIANGLES.update({k:[o["triangles"]] for k,o in DISTRICTS.items()})
TRIANGLES.update({code: [spec.triangles] for code, spec in BUILDINGS.items()})
TRIANGLES.update({code: triangles for code, (_, triangles) in DECOR.items()})
TRIANGLES["NRrk"] = TRIANGLES["LRrk"]
TRIANGLES["WTst"] = TRIANGLES["WTtw"] = TRIANGLES["LTlt"]
TREES = {"LTlt", "YTft", "YTst", "NTtw", "WTst", "WTtw"}
ROCKS = {"LRrk", "IRrs", "NRrk", "Qsrk", "Qmrk", "NRic"}
COVER = {"Qbsh", "Qflw", "LPrs", "APct", "LPwh", "ZPsh"}
HOUSES = {"VSvb", "LSeb", "ASv0", "ASx0", "YS03", "YS04", "YS05", "YS12", "YS14", "YSr4", "YSta", "YSca", "LSwm"}


def cost(kind, variant, lite=False):
    if lite and kind in DISTRICTS:
        return DISTRICTS[kind].get("lite", TRIANGLES[kind][0])
    return TRIANGLES[kind][variant]


def district_path(kind, lite=False):
    spec = DISTRICTS[kind]
    folder = "DistrictsLite" if lite and "lite" in spec else "Districts"
    return folder+"/"+spec["name"]+".mdx"


def radius(kind, native):
    if kind in DISTRICTS:
        return max(DISTRICTS[kind]["half"])
    if kind in BUILDINGS:
        return BUILDINGS[kind].radius
    if kind in DECOR:
        return DECOR[kind][0]
    return MODELS[kind][1] if kind in MODELS else native[kind]


def objects(t):
    return t["doodads"] + t.get("buildings", [])


def decoration_data(ids):
    """W3D v2. Start from single-variation wheat, without a built-in shadow or path."""
    out = bytearray(struct.pack("<III", 2, 0, len(ids)))
    for raw in ids:
        model = ("Districts", DISTRICTS[raw]["name"]) if raw in DISTRICTS else ("Grove", MODELS[raw][0])
        folder, name = model
        # DOO and WPM already encode placement and collision. Never add another native footprint.
        changes = {b"dnam": name, b"dfil": folder + "\\" + name + ".mdl", b"dvar": 1,
                   b"dshd": 0, b"dptx": "none", b"dmis": .25, b"dmas": 3.0}
        out += struct.pack("<4s4sI", b"LPwh", raw.encode("ascii"), len(changes))
        for key, value in changes.items():
            code = {int: 0, float: 2, str: 3}[type(value)]
            out += struct.pack("<4sIII", key, code, 0, 0)
            if code == 3:
                out += value.encode("ascii") + b"\0"
            else:
                out += struct.pack("<i" if code == 0 else "<f", value)
            out += bytes(4)
    return bytes(out)


def assets(t):
    used = {obj["id"] for obj in t["doodads"]}
    plants = sorted(used & MODELS.keys())
    structures = sorted(used & DISTRICTS.keys())
    if not plants and not structures:
        return {}
    paths = []
    if plants:
        paths.append("Grove/Understory.blp")
        paths.extend("Grove/" + MODELS[raw][0] + ".mdx" for raw in plants)
    if structures:
        paths.append("Districts/StoneAndSilk.blp")
    files = {"resource/" + name: (ASSETS/name).read_bytes() for name in paths}
    for raw in structures:
        path = district_path(raw, t["blueprint"].get("quality") == "lite")
        files["resource/" + district_path(raw)] = (ASSETS/path).read_bytes()
    files["map/war3map.w3d"] = decoration_data(plants + structures)
    if plants:
        files["Grove-CREDITS.md"] = (ASSETS/"CREDITS.md").read_bytes()
    return files
