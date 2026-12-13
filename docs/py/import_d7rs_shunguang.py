"""H012 adapter for the read-only D7RS masters. Use --dry-run or --output DIR for QA."""

import argparse
import re
from pathlib import Path

import numpy as np
from hero_asset_pipeline import HeroPipeline, HeroPlan, Part
from hero_mdx_finalize import portrait_camera, sync_imports
from hero_mesh_optimizer import summarize_budget
from hero_motion_bake import extract_clip
from hero_rig_retarget import Rig, calibrate
from mdx_parser import parse_mdx_file
from scipy.spatial.transform import Rotation
from shunguang_motion import BAKE_OPTIONS, author_motion
from software_eval import eval_node_matrices, skin_geoset

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs/art/shunguang/d7rs_src"
FALLBACK = (
    Path.home()
    / "Documents/Codex/MapReports/破晓の物语-506B2875/D7RSC001-Study/Extracted/assets/war3mapImported"
)
RES = ROOT / "map/resource"
OUT = RES / "shunguang"
MASTERS = [
    ("ys43_leaf_normal_seq13_ace0291e3c6d1805.mdx", 34, (30, 31)),
    ("ys43_leaf_white_seq14_7aafc2ab2d0a8fa9.mdx", 48, (44, 45)),
]

OLD = {
    "Amber",
    "Profile",
    "Silk",
    "Chestnut",
    "Brocade",
    "Snow",
    "MoonSilk",
    "MoonSilkBack",
    "FrostProfile",
    "Fringe",
    "FrostFringe",
    "CloudMark",
    "BrocadePanels",
    "Ornaments",
    "FrostPlume",
}
# (material, base texture, pro texture, form visibility, source geoset -> triangles)
# Hair 20/16 has matching bangs UV. The long locks do not share topology.
PARTS = [
    Part(
        "body",
        "Body_D",
        "Body_Pro_D",
        None,
        {0: 60, 8: 108, 21: 418, 22: 192, 23: 148, 24: 148, 25: 98, 26: 192},
    ),
    Part("face", "Face_D", "Face_DPro", None, {1: 44, 2: 616}, full_detail=True),
    Part(
        "legs",
        "Leg_D",
        "Leg_Pro_D",
        None,
        {11: 159, 27: 60, 28: 148, 29: 60, 30: 126, 31: 126, 32: 124, 33: 148},
        portrait=False,
    ),
    Part(
        "fringe", "Hair_D", "Hair_Pro_D", None, {20: 504}, mode="None", full_detail=True
    ),
    Part("ties", "Hair2_D", None, None, {4: 44, 5: 147}),
    Part("ears", "Hair_D", None, None, {3: 70}, mode="None", full_detail=True),
    Part(
        "locks",
        "Hair_D",
        None,
        False,
        {14: 390, 15: 105, 16: 105, 17: 48, 18: 48, 19: 72},
        mode="None",
    ),
    Part("ribbon", "Hair2_D", None, False, {6: 105}),
    Part(
        "pro",
        "Hair_Pro_D",
        None,
        True,
        {17: 395, **{i: 29 for i in range(18, 35)}},
        mode="None",
    ),
    Part("sword", "Weapon_Map2_D", None, None, {10: 330}, portrait=False),
    Part("crest", "Hair_TX", None, True, {7: 55}, mode="AddAlpha"),
    Part("belt", "Body_Pro_D", None, True, {9: 152}),
]
# Representative bind pivots for the 24 channels of shunguang_motion.animate.
JOINTS = [
    ("Root", None, (0, 0, 0)),
    ("Hips", 0, 0),
    ("Spine", 1, 2),
    ("Chest", 2, 3),
    ("Head", 3, 13),
    ("HairFlow", 4, (-14, 0, 148)),
    ("UpperArmL", 3, 180),
    ("LowerArmL", 6, 370),
    ("UpperArmR", 3, 221),
    ("LowerArmR", 8, 371),
    ("UpperLegL", 1, 373),
    ("LowerLegL", 10, 374),
    ("UpperLegR", 1, 375),
    ("LowerLegR", 12, 376),
    ("Plume", 1, (-9, 0, 94)),
    ("Locks", 5, (-26, 0, 112)),
    ("PlumeMid", 14, (-35, 0, 71)),
    ("PlumeTip", 16, (-46, 0, 49)),
    ("Hem", 1, (6, 0, 91)),
    ("RibbonL", 6, 181),
    ("RibbonR", 8, 222),
    ("WristR", 9, 236),
    ("AnkleL", 11, 331),
    ("AnkleR", 13, 338),
]


def resolve_source(preferred=SRC, fallback=FALLBACK):
    for folder in (preferred, fallback):
        if all((folder / fn).is_file() for fn, *_ in MASTERS):
            return folder
    raise FileNotFoundError(f"D7RS masters missing in {preferred} and {fallback}")


def texture_sources(folder):
    result = {}
    for key in sorted({k for part in PARTS for k in (part.base, part.alternate) if k}):
        matches = list(folder.glob(f"Zhenzhen_{key}_????????????????.blp"))
        if len(matches) != 1:
            raise ValueError(
                f"Expected one {key} texture in {folder}, found {len(matches)}"
            )
        result[key] = matches[0]
    return result


def source_models(folder):
    models = []
    for fn, count, shoes in MASTERS:
        model = parse_mdx_file(folder / fn)
        if len(model["geosets"]) != count or model["version"] != 800:
            raise ValueError(f"Unexpected master layout: {fn}")
        seq = next(s for s in model["seqs"] if s["name"] == "Stand")
        t = seq["start"]
        mats = eval_node_matrices(model, t, (t, seq["end"]))
        model["stand"] = mats
        parts = [skin_geoset(g, mats)[0] for g in model["geosets"]]
        eyes = np.mean([mats[i] @ [*model["pivots"][i], 1] for i in (19, 21)], axis=0)
        look = eyes - mats[13] @ [*model["pivots"][13], 1]
        if not (look[0] > 0 and parts[2][:, 0].max() > eyes[0]):
            raise ValueError(f"Expected +X facing in Stand: {fn}")
        print(
            fn,
            "Stand Z",
            np.vstack(parts)[:, 2].min(),
            np.vstack(parts)[:, 2].max(),
            "shoe",
            min(parts[i][:, 2].min() for i in shoes),
            "eyes-head",
            look[:2],
        )
        models.append(model)
    for i, j in [(0, 0), (2, 2), (20, 16), *((i, i + 14) for i in range(21, 34))]:
        a, b = (m["geosets"][k] for m, k in zip(models, (i, j)))
        if any(a[key] != b[key] for key in ("_uvsBytes", "_indicesBytes")):
            raise ValueError(f"Cannot swap textures on mismatched Geosets {i}/{j}")
    return models


class ShunguangRig(Rig):
    def __init__(self, model):
        soles = np.vstack(
            [
                np.frombuffer(model["geosets"][j]["_vertsBytes"], "<f4").reshape(-1, 3)
                for j in MASTERS[0][2]
            ]
        )
        # Both source files face +X. Keep the accepted map scale and hand alignment.
        calibration = calibrate(soles, model["pivots"][13], (1, 0), scale=0.78)
        self.turns = {
            s: Rotation.from_euler("x", -7 * s, degrees=True) for s in (1, -1)
        }
        anchors = {
            ref: i
            for i, (_, _, ref) in enumerate(JOINTS)
            if isinstance(ref, int) and i not in (19, 20, 21)
        }
        anchors.update({1: 2, 12: 3})
        rules = [
            (lambda n: "ArmTapeA" in n and "_L_" in n, 19),
            (lambda n: "ArmTapeA" in n, 20),
            (lambda n: "Cheongsam" in n and "_F_" in n, 18),
            (lambda n: "Cheongsam" in n, 1),
        ]
        super().__init__(
            model, JOINTS, calibration, anchors, rules=rules, adjust=self.adjust
        )

    def adjust(self, name, p):
        if name == "WristR":
            p = p + [0.02, -1.78, -4.31]
        if name.startswith(("LowerArm", "Ribbon", "Wrist")):
            return self.lower(p, 1 if name.endswith("L") else -1)
        return p

    def prepare(self, model, geoset, positions):
        if geoset["id"] in (8, 9):
            return drape(model, geoset, positions)
        return positions

    def lower(self, p, sign):
        shoulder = self.src[180 if sign > 0 else 221]
        return shoulder + self.turns[sign].apply(p - shoulder)

    def skin(self, model, kind, gid, g, p, groups):
        if kind == "sword":
            # Source Prop2 is far outside the body in bind space. Rebase on the grip.
            v = p - self.src[237]
            p = (
                np.column_stack((-v[:, 2] * 1.11, v[:, 0], -v[:, 1])) * self.scale
                + self.bones[21]["pivot"]
            )
            return p, [(21,)] * len(p)
        if kind == "crest":
            return self.world(p), [(4,)] * len(p)
        if kind in ("locks", "pro", "ribbon", "ties", "fringe", "face", "ears"):

            def hair(x, y, z):
                if kind in ("face", "ears", "fringe") or z > 144:
                    return (4,)
                if z > 138:
                    return (4, 5)
                return (5,) if z > 116 else (5, 15) if z > 108 else (15,)

            return self.world(p), [hair(*v) for v in p]
        if gid == 11:
            tail = [
                (14,)
                if z > 76
                else (14, 16)
                if z > 68
                else (16,)
                if z > 55
                else (16, 17)
                if z > 47
                else (17,)
                for z in p[:, 2]
            ]
            return self.world(p), tail
        # Preserve the source finger curl in local space.
        # Only rewrite the mesh. All parent movement still comes from H012.
        if gid in (21, 23, 24) and kind == "body":
            mats = model["stand"]
            ref = {n["name"]: i for i, n in model["nodesById"].items()}

            def local(i):
                name = model["nodesById"][i]["name"]
                side = "L" if "_L_" in name or " L " in name else "R"
                if "Finger" in name:
                    anchor = ref[f"Bip001 {side} Hand"]
                else:
                    return np.eye(4)
                return np.linalg.inv(mats[anchor]) @ mats[i]

            offsets = np.array(
                [np.mean([local(i) for i in w], axis=0) for w in g["matrixGroups"]]
            )
            p = (
                np.einsum("ijk,ik->ij", offsets[groups, :3, :3], p)
                + offsets[groups, :3, 3]
            )
        if kind == "belt":
            table = [
                (
                    19
                    if "_L_" in model["nodesById"][w[0]]["name"]
                    or " L " in model["nodesById"][w[0]]["name"]
                    else 20,
                )
                for w in g["matrixGroups"]
            ]
        else:
            table = [self.mapping.fold(group) for group in g["matrixGroups"]]
        weights = [table[i] for i in groups]
        for sign, arm in ((1, (6, 7, 19)), (-1, (8, 9, 20))):
            blend = np.array([len(set(w).intersection(arm)) / len(w) for w in weights])
            p = p + (self.lower(p, sign) - p) * blend[:, None]
        return self.world(p), weights


def drape(model, g, pos):
    """Bake the curved Stand straps before reduction of the straight bind strips."""
    mats = model["stand"]
    posed = skin_geoset(g, mats)[0]
    nodes = {n["name"]: i for i, n in model["nodesById"].items()}
    result = pos.copy()
    for sign, side in ((1, "L"), (-1, "R")):
        ids = pos[:, 1] * sign > 0
        joint = nodes[f"Bip001 {side} UpperArm"]
        p = np.asarray(model["pivots"][joint])
        pivot = (mats[joint] @ [*p, 1])[:3]
        # Keep seam vertices on the shoulder, free the tips from its rotation.
        mix = np.clip((np.linalg.norm(pos[ids] - p, axis=1) - 8) / 16, 0, 1)[:, None]
        result[ids] += (posed[ids] - pivot + p - pos[ids]) * mix
    return result


def prune_legacy_textures():
    # Check every MDX in the resource tree, even outside H012. Remove only
    # known old character maps and never match by a broad filename pattern.
    refs = set()
    for path in RES.rglob("*.mdx"):
        if path.parent == OUT / "models":
            m = parse_mdx_file(path, RES)
            assert not m["boundsErrors"]
            for tex in m["textures"]:
                assert (RES / tex["path"].replace("\\", "/")).is_file(), tex
        refs.update(
            x.lower().replace(b"/", b"\\")
            for x in re.findall(
                rb"shunguang[\\/]textures[\\/][\w.-]+\.blp",
                path.read_bytes(),
                re.IGNORECASE,
            )
        )
    for stem in sorted(OLD):
        path = OUT / "textures" / (stem + ".blp")
        if ("shunguang\\textures\\" + path.name).lower().encode() not in refs:
            path.unlink(missing_ok=True)


def build(*, source=None, output=ROOT / "map", dry_run=False):
    folder = resolve_source() if source is None else Path(source)
    print("D7RS", folder)
    models = source_models(folder)
    rig = ShunguangRig(models[0])
    plan = HeroPlan(
        "YeShunguang",
        "shunguang",
        PARTS,
        texture_sources(folder),
        prefix="D7_",
        max_kib=376,
        portrait_kib=448,
        sockets={
            "Chest": (3, (2, 0, 94)),
            "Head": (4, (0, 0, 114)),
            "Overhead": (4, (0, 0, 135)),
            "Hand Left": (7, rig.world(rig.lower(rig.src[201], 1))),
            "Hand Right": (9, rig.bones[21]["pivot"]),
        },
        collision=((0, 0, 62), 47),
        portrait_cut=103,
        camera=portrait_camera((78, -2, 114), (0, 0, 109)),
    )
    pipeline = HeroPipeline(
        plan, models, rig, author_motion(rig.bones), **BAKE_OPTIONS
    ).build()
    echo = extract_clip(pipeline.bones, pipeline.sequences, "Spell", 220, 570)
    echo[0].update(
        trn=[(0, -298, 0, 30), (165, -85, 0, 6), (365, 240, 0, 30)],
        rot=[(0, 0, 19, -44), (270, 0, 5, 48)],
    )
    pipeline.add_echo(
        "SwordEcho",
        echo,
        [("Birth", 0, 570, True), ("Death", 580, 710, True)],
        [(0, 0), (55, 0.92), (210, 0.79), (420, 0), (570, 0), (580, 0), (710, 0)],
        max_kib=240,
    )
    for name, stats in pipeline.stats.items():
        print(
            name, stats["fileSize"], summarize_budget(pipeline.budgets[name].values())
        )
    if dry_run:
        return pipeline
    count = pipeline.export(output)
    if Path(output).resolve() == ROOT / "map":
        from preview_shunguang import read_model, sheet

        read_model.cache_clear()
        sheet(d7rs=True, write_icons=False)
        prune_legacy_textures()
        count = sync_imports(RES)
    print("Imports", count)
    return pipeline


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "map",
        help="Map directory containing resource/ and table/",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Build and validate without publishing"
    )
    build(**vars(parser.parse_args()))
