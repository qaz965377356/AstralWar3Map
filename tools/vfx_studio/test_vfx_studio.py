"""Automated unit & integration test suite for tools/vfx_studio/."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import struct
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

import numpy as np
from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_DIR.parents[1]
RESOURCE_DIR = REPO_ROOT / "map" / "resource"
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_cache import BlpCache  # noqa: E402
from mdx_parser import parse_mdx_bytes, parse_mdx_file, serialize_for_web  # noqa: E402
from render_preview import eval_node_matrices, blend_dx9_pixels, render_asset_sheet, render_skill_storyboard, render_vfx_sheet  # noqa: E402
from server import create_server  # noqa: E402
from skill_replay import SkillReplayClient, audit_skill_replay  # noqa: E402
from vfx_audit import audit_directory, audit_parsed_model  # noqa: E402


class TestMdxParserAndColors(unittest.TestCase):
    def test_sword_field_strike_times(self) -> None:
        from software_eval import skin_geoset
        for name, bones, strike in (("MirrorVerdict", ["Qingming"], 1150),
                                    ("SwordImmortalGiantSword", ["GiantBlade"], 240),
                                    ("SpiralRain", ["Spiral0", "Spiral1", "Spiral2"], 450),
                                    ("JinhsiJuSpiritUlt", ["CrownBlade"], 450),
                                    ("JinhsiSwordRain", ["Rain0", "Rain1"], 400)):
            model = parse_mdx_file(next(RESOURCE_DIR.glob(f"*/models/{name}.mdx")), RESOURCE_DIR)
            birth = model["seqs"][0]
            self.assertTrue(birth["nonLooping"])
            for bone in bones:
                idx = next(n["objectId"] for n in model["bones"] if n["name"] == bone)
                blade = next(g for g in model["geosets"] if g["matrixGroups"] == [[idx]])
                def tip(t):
                    matrices = eval_node_matrices(model, t, (0, birth["end"]))
                    return skin_geoset(blade, matrices)[0][:, 2].min()
                self.assertGreater(tip(strike-50), 100)
                self.assertAlmostEqual(tip(strike), 0, places=3)
                self.assertAlmostEqual(tip(strike+50), 0, places=3)

    def test_sword_wave_profiles(self) -> None:
        from software_eval import skin_geoset

        def load(name):
            return parse_mdx_file(next(RESOURCE_DIR.glob(f"*/models/{name}.mdx")), RESOURCE_DIR)

        def points(model, label, time):
            idx = next(node["objectId"] for node in model["bones"] if node["name"] == label)
            geo = next(g for g in model["geosets"] if g["matrixGroups"] == [[idx]])
            mats = eval_node_matrices(model, time, (0, model["seqs"][0]["end"]))
            return skin_geoset(geo, mats)[0]

        # A plunge stays centred. The radial wake grows past the opening
        # lotus while the petals rise, then fold back into the floor.
        giant = load("SwordImmortalGiantSword")
        self.assertTrue(giant["seqs"][0]["nonLooping"])
        self.assertNotIn("PassingCut", [b["name"] for b in giant["bones"]])
        wake = [points(giant, "ImpactWake", t) for t in (240, 331, 411, 525)]
        radii = [np.linalg.norm(v[:, :2], axis=1).max() for v in wake]
        self.assertTrue(all(a < b for a, b in zip(radii, radii[1:])))
        for v in wake:
            self.assertLess(np.linalg.norm(v[:, :2].mean(axis=0)), 1)
            self.assertLess(v[:, 2].max(), 23)
        flower = points(giant, "LotusImpact", 331)
        self.assertGreater(flower[:, 2].max(), 100)
        self.assertLess(points(giant, "LotusImpact", 525)[:, 2].max(), 38)
        self.assertGreater(radii[2], np.linalg.norm(flower[:, :2], axis=1).max())

        # The passing cut and both banks of its wake share a foot which
        # crosses the target. A close slash must stay over the target.
        long_cut = load("WarlordCleaveArc")
        idx = next(b["objectId"] for b in long_cut["bones"] if b["name"] == "PassingCut")
        parts = [g for g in long_cut["geosets"] if g["matrixGroups"] == [[idx]]]
        last = -218
        for t in (30, 73, 121, 186, 253):
            mats = eval_node_matrices(long_cut, t, (0, long_cut["seqs"][0]["end"]))
            blade = skin_geoset(parts[0], mats)[0]
            foam = skin_geoset(parts[4], mats)[0]
            foot = blade[0]
            self.assertGreater(foot[0], last)
            last = foot[0]
            self.assertLess(np.linalg.norm(foot - foam[0]), .1)
            self.assertLess(foam[:, 2].max(), 24)
            if t == 121:
                self.assertAlmostEqual(float(foot[0]), 0, delta=.1)
                self.assertGreater(np.ptp(blade[:, 2]), 190)
        heavy = load("VfxSlashHeavyCleave")
        self.assertNotIn("PassingCut", [b["name"] for b in heavy["bones"]])
        a, b = [points(heavy, "RakingCut", t) for t in (83, 159)]
        self.assertGreater(np.ptp(a[:, 1]), 300)
        self.assertGreater(np.linalg.norm(a[0, :2]-b[0, :2]), 95)
        self.assertLess(np.linalg.norm(b[:, :2].mean(axis=0)), 65)

    def test_sword_silhouettes(self) -> None:
        # Measure the exported bind poses, excluding the wings and pommel.
        # Both bounds matter: a one-pixel line can vanish at the combat camera.
        def load(name):
            return parse_mdx_file(next(RESOURCE_DIR.glob(f"*/models/{name}.mdx")),RESOURCE_DIR)
        def vertices(g):
            return np.frombuffer(g["_vertsBytes"],dtype="<f4").reshape(-1,3)
        for name, bone, length, width_axis in (
                ("MirrorVerdict","Qingming",540,1),
                ("SwordImmortalGiantSword","GiantBlade",460,0),
                ("JinhsiJuSpiritUlt","CrownBlade",414,1)):
            m = load(name)
            idx = next(n["objectId"] for n in m["bones"] if n["name"]==bone)
            xyz = vertices(next(g for g in m["geosets"] if g["matrixGroups"]==[[idx]]))
            with self.subTest(name=name):
                body = xyz[(xyz[:,2]>.075*length)&(xyz[:,2]<.64*length)]
                ratio = np.ptp(body[:,width_axis])/length
                self.assertGreater(ratio,.038)
                self.assertLess(ratio,.071)
                self.assertLess(np.ptp(xyz[:,width_axis])/length,.235)
                self.assertLess(np.ptp(xyz[xyz[:,2]==0,width_axis]),.01)
        lotus = load("SwordImmortal")
        for i in (1,5,6,7,8,9):
            v = vertices(lotus["geosets"][i])
            grip_to_tip = np.linalg.norm(v[40]-v[:8].mean(axis=0))+5.25
            widths = [np.linalg.norm(v[a]-v[b]) for a,b in ((26,29),(23,27),(30,32),(34,36))]
            self.assertTrue(.05 < widths[0]/grip_to_tip < .075)
            self.assertTrue(all(a>b for a,b in zip(widths,widths[1:])))
        rune = vertices(load("CommonRuneSword")["geosets"][0])
        self.assertLess(np.ptp(rune[rune[:,2]>23,1]),9)

    def test_shunguang_plunge_and_depth(self) -> None:
        from software_eval import skin_geoset
        for name, count, impact in (("SpiralRain",12,450),("MirrorVerdict",16,550)):
            m = parse_mdx_file(RESOURCE_DIR / f"shunguang/models/{name}.mdx", RESOURCE_DIR)
            targets = [(f"Spiral{i}", impact) for i in range(count)]
            if name == "MirrorVerdict":
                targets.append(("Qingming",1150))
            matrices = {}
            for bone, strike in targets:
                idx = next(n["objectId"] for n in m["bones"] if n["name"] == bone)
                body = next(g for g in m["geosets"] if g["matrixGroups"] == [[idx]])
                layer = m["materials"][body["materialId"]]["layers"][0]
                self.assertEqual(layer["filterMode"],1)
                self.assertEqual(layer["shadingFlags"] & 0xc0, 0)
                def points(offset):
                    t = strike + offset
                    if t not in matrices:
                        matrices[t] = eval_node_matrices(m,t,(0,m["seqs"][0]["end"]))
                    return skin_geoset(body,matrices[t])[0]
                # The same tip must accelerate on-axis, then hold the entire
                # rigid silhouette for 100 ms, even after the contact burst.
                tip = np.argmin(points(0)[:,2])
                path = np.array([points(ms)[tip] for ms in (-75,-50,-25,0)])
                self.assertLess(np.ptp(path[:,:2],axis=0).max(),.01)
                self.assertAlmostEqual(path[-1,2],0,places=3)
                self.assertGreater(path[1,2],140)
                self.assertGreater(path[2,2],path[1,2]*.65)
                np.testing.assert_allclose(points(0),points(100),atol=.01)

    def test_shunguang_relief_and_flow(self) -> None:
        from software_eval import skin_geoset
        for asset, bone, time, height in (("PetalCut","Draw",122,105),
                ("CrossingEchoes","WingRight",150,91), ("MirrorVerdict","Ink",885,86)):
            m = parse_mdx_file(RESOURCE_DIR / f"shunguang/models/{asset}.mdx", RESOURCE_DIR)
            self.assertTrue(m["texAnims"])
            idx = next(n["objectId"] for n in m["bones"] if n["name"] == bone)
            mats = eval_node_matrices(m,time,(0,m["seqs"][0]["end"]))
            zs = [skin_geoset(g,mats)[0][:,2] for g in m["geosets"] if g["matrixGroups"] == [[idx]]]
            self.assertGreater(max(np.ptp(z) for z in zs),height)
            if asset == "MirrorVerdict":
                self.assertGreaterEqual(sum(n["name"].startswith("Shard") for n in m["bones"]), 20)

    def test_shunguang_alternate_textures(self) -> None:
        hero = parse_mdx_file(RESOURCE_DIR / "shunguang/models/YeShunguang.mdx", RESOURCE_DIR)
        for start in (16800,34800):
            for age in (0,230,450,990):
                root = eval_node_matrices(hero, start+age, (start,start+1000))[0]
                np.testing.assert_allclose(root, np.eye(4), atol=1e-5)
        for mat, normal, alternate in ((3,3,5), (5,4,6)):
            track = hero["materials"][mat]["layers"][0]["kmtf"]
            self.assertEqual(track["lineType"], 0)
            keys = {k["t"]: k["v"] for k in track["keys"]}
            for seq in hero["seqs"]:
                expected = alternate if "Alternate" in seq["name"] else normal
                self.assertEqual(keys[seq["start"]], expected)
                self.assertEqual(keys[seq["end"]], expected)

    def test_dafeiyu_fluke_clearance_and_jet_length(self) -> None:
        from software_eval import skin_geoset
        folder = RESOURCE_DIR / "dafeiyu/models"
        hero = parse_mdx_file(folder / "DeepSeekWhale.mdx", RESOURCE_DIR)
        tail = next(g for g in hero["geosets"] if g["materialId"] == 3)
        for seq in hero["seqs"]:
            if seq["name"] in ("Death", "Decay", "Dissipate"):
                continue
            bounds = (seq["start"], seq["end"])
            for t in np.linspace(*bounds, 41):
                points, _ = skin_geoset(tail, eval_node_matrices(hero, t, bounds))
                self.assertGreaterEqual(points[:, 2].min(), 0, (seq["name"], t))
        jet = parse_mdx_file(folder / "WhaleHydroJet.mdx", RESOURCE_DIR)
        # Lua scales the 620-unit tube to the actual reach. Check the end caps too.
        self.assertAlmostEqual(jet["stats"]["geomMin"][0], 0, places=3)
        self.assertAlmostEqual(jet["stats"]["geomMax"][0], 620, places=3)

    def test_parse_all_78_mdx_zero_errors(self) -> None:
        mdxs = sorted(RESOURCE_DIR.rglob("*.mdx"))
        self.assertGreaterEqual(len(mdxs), 78)
        cache = BlpCache(RESOURCE_DIR)
        types = {"vfx": 0, "hero": 0, "portrait": 0, "prop": 0}

        for p in mdxs:
            parsed = parse_mdx_file(p, RESOURCE_DIR)
            self.assertEqual(parsed["version"], 800, p.name)
            self.assertEqual(parsed["boundsErrors"], [], f"Bounds error in {p}: {parsed['boundsErrors']}")
            types[parsed["assetType"]] = types.get(parsed["assetType"], 0) + 1
            web = serialize_for_web(parsed)
            self.assertEqual(len(web["geosets"]), len(parsed["geosets"]))
            for tex in parsed["textures"]:
                if tex["path"]:
                    st = cache.analyze_texture(tex["path"], tex["replaceableId"])
                    self.assertTrue(st["isReal"], f"Missing texture {tex['path']} in {p.name}")
                    self.assertTrue(st["validBlp1"], f"Non-BLP1 texture {tex['path']} in {p.name}")

        self.assertGreaterEqual(types["hero"], 3)
        self.assertGreaterEqual(types["portrait"], 3)
        self.assertGreaterEqual(types["vfx"], 60)

    def test_court_opaque_meshes_test_and_write_depth(self) -> None:
        stems = ["Compass","Causeway","Orrery"]
        stems += [f"{kind}_{side}" for side in ("north","east","south","west")
                  for kind in ("Gate","Well","Orbit")]
        stems += [f"Rim_{side}_{k}" for side in ("north","east","south","west") for k in range(6)]
        self.assertEqual(set(stems), {p.stem for p in (RESOURCE_DIR/"court").glob("*.mdx")})
        for stem in stems:
            p = RESOURCE_DIR / "court" / (stem + ".mdx")
            model = parse_mdx_file(p, RESOURCE_DIR)
            if stem == "Orrery":
                start, quarter, end = [eval_node_matrices(model,t,(0,32000))[0] for t in (0,8000,32000)]
                self.assertGreater(np.linalg.norm(start[:3,:3]-quarter[:3,:3]),1)
                np.testing.assert_allclose(start,end,atol=1e-5)
            self.assertLessEqual(sum(g["vertexCount"] for g in model["geosets"]),7500,stem)
            for mesh in model["geosets"]:
                self.assertLessEqual(mesh["vertexCount"],1500,stem)
                self.assertLess(max(mesh["indices"]),mesh["vertexCount"],stem)
                v = np.array(mesh["verts"]).reshape(-1,3)
                if stem.startswith("Orbit_"):
                    self.assertTrue(((v[:,2] > 3) & (v[:,2] <= 14)).all(), stem)
                tri = v[np.array(mesh["indices"]).reshape(-1,3)]
                edges = tri - np.roll(tri,1,axis=1)
                self.assertTrue(np.isfinite(v).all())
                self.assertLess(np.linalg.norm(edges,axis=2).max(),600,stem)
                layer = model["materials"][mesh["materialId"]]["layers"][0]
                self.assertEqual(layer["filterMode"], 0, p.name)
                self.assertEqual(layer["shadingFlags"] & 0xC0, 0, p.name)

    def test_rim_seams_and_animated_islands(self) -> None:
        for side in ("north","east","south","west"):
            area = 0
            for sector in range(6):
                path = RESOURCE_DIR/"court"/f"Rim_{side}_{sector}.mdx"
                model = parse_mdx_file(path,RESOURCE_DIR)
                sky = [m for m in model["geosets"] if m["materialId"] == 1]
                self.assertEqual(len(sky),1)
                v = np.array(sky[0]["verts"]).reshape(-1,3)
                tri = v[np.array(sky[0]["indices"]).reshape(-1,3)]
                area += np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2].sum()/2
                self.assertTrue((v[:,2] == -112).all())
                for g in model["geosets"]:
                    self.assertIn(g["matrixGroups"], ([[0]],[[1]]))
                    if g["matrixGroups"] == [[1]]:
                        self.assertEqual(g["materialId"],0)
            self.assertAlmostEqual(area,(2704+6016)*3312,delta=1)

    def test_gate_threshold_and_steps_overlap(self) -> None:
        # 从实际 MDX 回读：在门中心和两侧分别检查泉台到末阶的水平面连续性。
        for side in ("north","east","south","west"):
            surfaces = []
            for sector in (2,3):
                model = parse_mdx_file(RESOURCE_DIR/"court"/f"Rim_{side}_{sector}.mdx", RESOURCE_DIR)
                for mesh in model["geosets"]:
                    if mesh["materialId"] != 0 or mesh["matrixGroups"] != [[0]]:
                        continue
                    x,y,z = np.asarray(mesh["verts"]).reshape(-1,3).T
                    u,v = {"north":(x,y),"south":(-x,-y),"east":(-y,x),"west":(y,-x)}[side]
                    local = np.column_stack((u+(sector-2.5)*896,v,z))
                    tri = local[np.asarray(mesh["indices"]).reshape(-1,3)]
                    flat = tri[np.ptp(tri[:,:,2],axis=1) < .01]
                    surfaces.extend(flat[flat[:,0,2] > -112])
            for offset in (-175,0,175):
                spans = []
                for face in surfaces:
                    hits = []
                    for a,b in zip(face,np.roll(face,1,axis=0)):
                        if min(a[0],b[0]) <= offset < max(a[0],b[0]):
                            hits.append(a[1]+(b[1]-a[1])*(offset-a[0])/(b[0]-a[0]))
                    if hits:
                        spans.append((min(hits),max(hits)))
                edge = -90
                for lo,hi in sorted(spans):
                    if lo <= edge+.01:
                        edge = max(edge,hi)
                self.assertGreaterEqual(edge,550,(side,offset))

    def test_combat_poses_at_native_contact_time(self) -> None:
        for stem in ("RiftMarshal", "SunBastion", "EmberHeir", "WyrmAscendant", "WindKestrel",
                     "SwordImmortal", "AstralMaiden", "DeepSeekWhale", "Jinhsi", "YeShunguang"):
            m = parse_mdx_file(next(RESOURCE_DIR.glob(f"*/models/{stem}.mdx")), RESOURCE_DIR)
            seqs = {s["name"]: s for s in m["seqs"]}
            for name in ("Attack - 1", "Attack - 2", "Spell", "Spell Channel"):
                seq = seqs[name]
                lo, hi = seq["start"], seq["end"]
                attack = name.startswith("Attack")
                ready, contact = (156, 285) if attack else (117, 222)
                a, b = [eval_node_matrices(m, lo+t, (lo, hi)) for t in (ready, contact)]
                for bone in m["bones"]:
                    if bone["name"].endswith(("ArmR", "ArmL", "Chest")):
                        i = bone["objectId"]
                        self.assertGreater(np.linalg.norm(a[i][:3,:3]-b[i][:3,:3]), .10,
                                           (stem, name, bone["name"]))

    def test_spire_cast_fades_and_mantles(self) -> None:
        seals = ["Rift", "Aegis", "Ember", "Gale", "Lotus", "Prism", "Tide", "Lunar"]
        models = [name + "Seal" for name in seals] + ["SpringArrival", "SpringTide"]
        models += [name + "Mantle" for name in seals[:4]]
        for name in models:
            parsed = parse_mdx_file(RESOURCE_DIR / f"common/models/{name}.mdx", RESOURCE_DIR)
            self.assertTrue(parsed["emitters"], name)
            for emitter in parsed["emitters"]:
                self.assertEqual(emitter["segmentAlphas"][::2], [0, 0], name)
            for mat in parsed["materials"]:
                layer = mat["layers"][0]
                self.assertIn(layer["filterMode"], (2, 4))
                keys = layer["kmta"]["keys"]
                self.assertEqual(keys[0]["v"], 0, name)
                self.assertEqual(keys[-1]["v"], 0, name)
                self.assertGreater(max(k["v"] for k in keys), .3, name)
                if name.endswith("Mantle") or name == "SpringTide":
                    alpha = {k["t"]: k["v"] for k in keys}
                    stand = parsed["seqs"][1]
                    self.assertEqual(alpha[stand["start"]], alpha[stand["end"]], name)

    def test_mdx800_binary_color_order_rgb_and_kgac_bgr(self) -> None:
        # Fire enchantment must remain orange-red (R > B), Water jet must remain blue (B > R)
        fire = parse_mdx_file(RESOURCE_DIR / "elements/models/ElementEnchantFire.mdx", RESOURCE_DIR)
        self.assertTrue(fire["geosetAnims"])
        fc = fire["geosetAnims"][0]["color"]
        self.assertGreater(fc[0], fc[2], f"Fire GEOA color inverted: {fc}")

        water = parse_mdx_file(RESOURCE_DIR / "dafeiyu/models/WhaleHydroJet.mdx", RESOURCE_DIR)
        w_geo = water["geosetAnims"][0]["color"]
        self.assertGreater(w_geo[2], w_geo[0], f"Water GEOA color inverted: {w_geo}")
        w_mid = water["emitters"][0]["segmentColors"][1]
        self.assertGreater(w_mid[2], w_mid[0], f"Water PRE2 mid color inverted: {w_mid}")

        # Verify KGAC animated track reverses binary BGR -> RGB
        kgac = b"KGAC" + struct.pack("<iii", 1, 1, -1) + struct.pack("<i3f", 0, 0.2, 0.5, 0.9)
        geoa_body = struct.pack("<fI3fI", 1.0, 2, 0.9, 0.5, 0.2, 0) + kgac
        geoa_chunk = b"GEOA" + struct.pack("<I", 4 + len(geoa_body)) + struct.pack("<I", 4 + len(geoa_body)) + geoa_body
        modl = b"Test".ljust(80, b"\x00") + b"".ljust(260, b"\x00") + struct.pack("<f6fI", 100.0, 0, 0, 0, 10, 10, 10, 150)
        raw = (
            b"MDLX"
            + b"VERS" + struct.pack("<II", 4, 800)
            + b"MODL" + struct.pack("<I", len(modl)) + modl
            + geoa_chunk
        )
        parsed = parse_mdx_bytes(raw, "synthetic.mdx")
        self.assertAlmostEqual(parsed["geosetAnims"][0]["color"][0], 0.9, places=4)
        self.assertAlmostEqual(parsed["geosetAnims"][0]["kgac"]["keys"][0]["v"][0], 0.9, places=4)
        self.assertAlmostEqual(parsed["geosetAnims"][0]["kgac"]["keys"][0]["v"][2], 0.2, places=4)


class TestDx9BlendingAndAudit(unittest.TestCase):
    def test_dx9_blend_additive_vs_addalpha_pixel_math(self) -> None:
        dst = np.array([[0.10, 0.10, 0.10]], dtype=np.float32)
        src = np.array([[0.50, 0.40, 0.80]], dtype=np.float32)
        alp = np.array([0.25], dtype=np.float32)

        # FM3 Additive: dst + src * src (ignores alpha=0.25, squares midtones down 50-60%!)
        out_fm3 = blend_dx9_pixels(dst, src, alp, filter_mode=3, simulate_addalpha=False)
        np.testing.assert_allclose(out_fm3, dst + src * src, atol=1e-5)

        # FM4 AddAlpha: dst + src * alpha
        out_fm4 = blend_dx9_pixels(dst, src, alp, filter_mode=4, simulate_addalpha=False)
        np.testing.assert_allclose(out_fm4, dst + src * alp[:, None], atol=1e-5)

        # Simulate A/B override promotes FM3 -> FM4
        out_sim = blend_dx9_pixels(dst, src, alp, filter_mode=3, simulate_addalpha=True)
        np.testing.assert_allclose(out_sim, out_fm4, atol=1e-5)

        # At full alpha=1.0, AddAlpha (0.50) is 2x brighter than DX9 Additive (0.25) on midtones!
        alp_full = np.array([1.0], dtype=np.float32)
        b_fm3 = blend_dx9_pixels(dst, src, alp_full, filter_mode=3)
        b_fm4 = blend_dx9_pixels(dst, src, alp_full, filter_mode=4)
        self.assertGreater(float(b_fm4[0, 0] - dst[0, 0]), float(b_fm3[0, 0] - dst[0, 0]) * 1.9)

    def test_audit_rules_positive_and_negative(self) -> None:
        cache = BlpCache(RESOURCE_DIR)
        # Clean upgraded assets pass with 0 errors and 0 warnings
        for rel in ("astral/models/AstralBeamRay.mdx", "astral/models/AstralMaiden.mdx", "astral/models/AstralMaiden_Portrait.mdx"):
            rep = audit_parsed_model(parse_mdx_file(RESOURCE_DIR / rel, RESOURCE_DIR), cache, resource_root=RESOURCE_DIR)
            self.assertEqual(rep["errors"], 0, rel)
            self.assertEqual(rep["warnings"], 0, f"Unexpected warnings in {rel}: {rep['issues']}")

        # Upgraded legacy assets must pass strict VFX audit with 0 errors and 0 warnings
        dk_parsed = parse_mdx_file(RESOURCE_DIR / "dragonknight/models/DragonBreathCone.mdx", RESOURCE_DIR)
        rep_clean = audit_parsed_model(dk_parsed, cache, strict_vfx=True, resource_root=RESOURCE_DIR)
        self.assertEqual(rep_clean["errors"], 0, rep_clean["issues"])
        self.assertEqual(rep_clean["warnings"], 0, rep_clean["issues"])

        # Synthetic FM3 negative sample must trigger warning by default and error under --strict-vfx
        dk_fm3 = copy.deepcopy(dk_parsed)
        dk_fm3["materials"][1]["layers"][0]["filterMode"] = 3
        rep_norm = audit_parsed_model(dk_fm3, cache, strict_vfx=False, resource_root=RESOURCE_DIR)
        codes = {i["code"] for i in rep_norm["issues"]}
        self.assertIn("MTLS_ADDITIVE_DARKENING", codes)
        self.assertEqual(rep_norm["errors"], 0)

        rep_strict = audit_parsed_model(dk_fm3, cache, strict_vfx=True, resource_root=RESOURCE_DIR)
        self.assertGreater(rep_strict["errors"], 0)

        # Synthetic hero missing CLID & portrait missing CAMS must fail with error
        hero_bad = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralMaiden.mdx", RESOURCE_DIR)
        hero_bad["collisions"] = []
        rep_h = audit_parsed_model(hero_bad, cache, resource_root=RESOURCE_DIR)
        self.assertIn("HERO_MISSING_CLID", {i["code"] for i in rep_h["issues"]})
        self.assertGreater(rep_h["errors"], 0)

        port_bad = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralMaiden_Portrait.mdx", RESOURCE_DIR)
        port_bad["cameras"] = []
        rep_p = audit_parsed_model(port_bad, cache, resource_root=RESOURCE_DIR)
        self.assertIn("PORTRAIT_MISSING_CAMS", {i["code"] for i in rep_p["issues"]})
        self.assertGreater(rep_p["errors"], 0)

        # Full directory audit completes cleanly with 0 blocking errors and 0 legacy FM3 models
        summary = audit_directory(RESOURCE_DIR, strict_vfx=False)
        self.assertEqual(summary["totalErrors"], 0)
        self.assertEqual(summary["additiveDarkeningCount"], 0)
        self.assertGreaterEqual(summary["totalModels"], 78)


class TestOffscreenRendererAndHttpServer(unittest.TestCase):
    def test_offscreen_renders_vfx_hero_portrait_and_ab(self) -> None:
        cache = BlpCache(RESOURCE_DIR)
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            for rel in (
                "astral/models/AstralBeamRay.mdx",
                "astral/models/AstralMaiden.mdx",
                "astral/models/AstralMaiden_Portrait.mdx",
                "loot/models/LootBeamR5.mdx",
            ):
                img, rep = render_asset_sheet(RESOURCE_DIR / rel, RESOURCE_DIR, cache, ab_addalpha=False, cell=128)
                self.assertEqual(rep["errors"], 0)
                self.assertGreater(img.width, 200)
                self.assertGreater(img.height, 150)
                arr = np.asarray(img, dtype=np.float32)
                self.assertGreater(float(arr.std()), 12.0, f"Render looks blank for {rel}")
                out_p = out_dir / (Path(rel).stem + ".png")
                img.save(out_p)
                self.assertTrue(out_p.is_file() and out_p.stat().st_size > 2000)

            # Synthetic FM3 degradation of LootBeamR5 verifies DX9 FM3 vs simulated AddAlpha A/B contrast
            parsed_fm3 = copy.deepcopy(parse_mdx_file(RESOURCE_DIR / "loot/models/LootBeamR5.mdx", RESOURCE_DIR))
            for mat in parsed_fm3["materials"]:
                for layer in mat["layers"]:
                    if int(layer["filterMode"]) == 4:
                        layer["filterMode"] = 3
            rep_fm3 = audit_parsed_model(parsed_fm3, cache, resource_root=RESOURCE_DIR)
            ab_img = render_vfx_sheet(parsed_fm3, cache, rep_fm3, cell=128, ab_addalpha=True)
            arr_ab = np.asarray(ab_img, dtype=np.float32)
            cell_h = 128
            top_row = arr_ab[52 : 52 + cell_h, :, :]
            bot_row = arr_ab[52 + cell_h + 30 : 52 + cell_h * 2 + 30, :, :]
            diff = float(np.abs(top_row - bot_row).mean())
            max_diff = float(np.abs(top_row - bot_row).max())
            self.assertGreater(diff, 0.05, f"FM3 vs AddAlpha A/B rows look identical (diff={diff})")
            self.assertGreater(max_diff, 15.0, f"FM3 vs AddAlpha peak pixel delta too small ({max_diff})")

    def test_http_server_endpoints_and_security(self) -> None:
        httpd, _backend = create_server("127.0.0.1", 0, RESOURCE_DIR)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{port}"
            for static_path in ("/", "/style.css", "/mdx_scene.js", "/webgl_renderer.js", "/app.js"):
                with urlopen(base + static_path) as r:
                    self.assertEqual(r.status, 200)
                    self.assertGreater(len(r.read()), 100)

            with urlopen(base + "/api/models") as r:
                catalog = json.loads(r.read().decode("utf-8"))
                self.assertGreaterEqual(catalog["counts"]["all"], 78)
                self.assertGreaterEqual(catalog["counts"]["hero"], 3)

            with urlopen(base + "/api/model?path=astral/models/AstralMaiden.mdx") as r:
                payload = json.loads(r.read().decode("utf-8"))
                self.assertEqual(payload["model"]["assetType"], "hero")
                self.assertEqual(payload["pairedPortrait"], "astral/models/AstralMaiden_Portrait.mdx")
                self.assertEqual(payload["audit"]["errors"], 0)

            with urlopen(base + "/api/mtime?path=astral/models/AstralMaiden.mdx") as r:
                mt = json.loads(r.read().decode("utf-8"))
                self.assertGreater(mt["stamp"], 0)

            with urlopen(base + "/api/texture?path=astral/textures/AstralBeamTex.blp") as r:
                png = r.read()
                self.assertTrue(png.startswith(b"\x89PNG"))

            # Path traversal must be rejected (400 or 404)
            with self.assertRaises(HTTPError) as ctx:
                urlopen(base + "/api/model?path=../../AGENTS.md")
            self.assertIn(ctx.exception.code, (400, 404))

            # Phase 2 Live-Lua Skill Replay HTTP endpoints
            with urlopen(base + "/api/replay/skills") as r:
                sk = json.loads(r.read().decode("utf-8"))
                self.assertTrue(sk["ok"])
                self.assertGreaterEqual(len(sk["heroes"]), 8)

            with urlopen(base + "/api/replay/run?hero=H009&slot=r&tx=480&ty=220&terrain=slope&dummy=single") as r:
                rep = json.loads(r.read().decode("utf-8"))
                self.assertTrue(rep["castOk"])
                self.assertEqual(rep["audit"]["errors"], 0)
                self.assertGreaterEqual(rep["audit"]["beamMetrics"]["samples"], 50)
                self.assertLess(rep["audit"]["beamMetrics"]["maxTipErr"], 25.0)
        finally:
            _backend.close()
            httpd.shutdown()
            httpd.server_close()


class TestPhase2SkillChoreographyReplay(unittest.TestCase):
    def test_live_lua_skill_replay_and_3d_beam_accuracy(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            # H009:r on both flat & slope terrains with single stationary dummy at (480, 220)
            for terrain in ("flat", "slope"):
                rec = client.record_skill(
                    "H009", "r", target_x=480, target_y=220, terrain_mode=terrain, dummy_mode="single"
                )
                self.assertTrue(rec["castOk"], terrain)
                self.assertEqual(rec["errors"], [], terrain)
                self.assertEqual(rec["audit"]["errors"], 0, f"{terrain}: {rec['audit']['issues']}")
                self.assertEqual(rec["telemetry"]["leakedEffects"], [], terrain)
                bm = rec["audit"]["beamMetrics"]
                self.assertGreaterEqual(bm["samples"], 50, terrain)
                self.assertLess(bm["maxTipErr"], 25.0, f"Beam drift on {terrain}: {bm}")

            # H008:q/r, H010:q/w/r, and H011:q/w/e/r must execute cleanly with 0 leaks & 0 Lua errors
            for hero, slot in (("H008", "q"), ("H008", "r"), ("H010", "q"), ("H010", "w"), ("H010", "r"), ("H011", "q"), ("H011", "w"), ("H011", "e"), ("H011", "r")):
                rec = client.record_skill(hero, slot, target_x=480, target_y=220, terrain_mode="slope", dummy_mode="single")
                self.assertTrue(rec["castOk"], f"{hero}:{slot}")
                self.assertEqual(rec["errors"], [], f"{hero}:{slot}")
                self.assertEqual(rec["audit"]["errors"], 0, f"{hero}:{slot}: {rec['audit']['issues']}")
                self.assertEqual(rec["telemetry"]["leakedEffects"], [], f"{hero}:{slot}")
                if hero == "H011" and slot == "r":
                    casts = [(Path(b["modelPath"]).stem, b["t"]) for b in rec["telemetry"]["transformBatches"]
                             if b["isCreate"] and "JinhsiTemporalRing" not in b["modelPath"]]
                    self.assertEqual(casts, [("JinhsiJuSpiritUlt", 0), ("JinhsiSwordRain", .45)])
                if hero == "H011" and slot == "e":
                    bm_jh = rec["audit"]["beamMetrics"]
                    self.assertGreaterEqual(bm_jh["samples"], 10)
                    self.assertLess(bm_jh["maxTipErr"], 25.0, f"H011:e beam drift: {bm_jh}")

            # Verify 5-frame 3D storyboard renders cleanly for H009:r
            rec_sb = client.record_skill("H009", "r", target_x=480, target_y=220, terrain_mode="slope", dummy_mode="pack")
            cache = BlpCache(RESOURCE_DIR)
            img = render_skill_storyboard(rec_sb, RESOURCE_DIR, cache, cell=144)
            self.assertGreater(img.width, 600)
            self.assertGreater(float(np.asarray(img, dtype=np.float32).std()), 15.0)
        finally:
            client.close()

    def test_shunguang_release_clock(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            rec = client.record_skill("H012","r",target_x=480,target_y=0,dummy_mode="none",dt=.025)
            def caster(at):
                return next(u for u in rec["frames"][at]["units"] if u["role"] == "caster")
            self.assertEqual(caster(29)["anim"],"spell channel alternate")
            self.assertEqual(caster(30)["anim"],"spell slam alternate")
            self.assertAlmostEqual(caster(46)["animAgeSec"],.4)
            self.assertEqual(caster(46)["flyHeight"],0)
        finally:
            client.close()

    def test_active_roster_slope_and_pack(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for hero in ("H001", "H004", "H005", "H007", "H008", "H009", "H010", "H011", "H012"):
                for slot in ("qwerd" if hero == "H005" else "qwer"):
                    for terrain, dummy in (("flat", "pack"), ("slope", "single")):
                        with self.subTest(hero=hero, slot=slot, terrain=terrain):
                            rec = client.record_skill(hero, slot, target_x=480, target_y=220,
                                                      terrain_mode=terrain, dummy_mode=dummy)
                            self.assertTrue(rec["castOk"])
                            self.assertEqual(rec["errors"], [])
                            self.assertEqual(rec["audit"]["issues"], [])
                            self.assertEqual(rec["telemetry"]["leakedEffects"], [])
        finally:
            client.close()

    def test_ground_path_checked_against_its_endpoint(self) -> None:
        fx = {"id": 1, "modelPath": "common/models/GalePath.mdx", "pitchDeg": 0,
              "x": 0, "y": 0, "z": 0, "mat4": np.eye(4).flatten().tolist(), "pathEnd": [600, 0, 0]}
        rec = {"dt": .05, "frames": [{"effects": [fx]} for _ in range(12)]}
        self.assertEqual(audit_skill_replay(rec, RESOURCE_DIR)["issues"], [])
        fx["pathEnd"] = [500, 0, 0]
        self.assertIn("SKILL_BEAM_AIM_DRIFT", [i["code"] for i in audit_skill_replay(rec, RESOURCE_DIR)["issues"]])

    def test_skill_audit_catches_all_5_kkwe_red_lines(self) -> None:
        # Synthetic recording violating all 5 KKWE rules simultaneously
        bad_rec = {
            "dt": 0.05,
            "errors": [],
            "frames": [
                {
                    "t": 0.5,
                    "units": [{"id": 1, "role": "caster", "flyHeight": 220, "x": 0, "y": 0, "z": 220, "terrainZ": 0}],
                    "effects": [
                        {
                            "id": 10, "modelPath": "astral/models/AstralBeamRay.mdx",
                            "x": 0, "y": 0, "z": 250, "pitchDeg": 25.0,
                            # Identity mat4 points straight along +X (760, 0, 250), far away from impact (400, 300, 16)
                            "mat4": [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,250,1],
                        },
                        {
                            "id": 11, "modelPath": "astral/models/AstralBeamImpact.mdx",
                            "x": 400, "y": 300, "z": 16, "pitchDeg": None,
                            "mat4": [1,0,0,0, 0,1,0,0, 0,0,1,0, 400,300,16,1],
                        },
                    ],
                }
            ] * 10,
            "telemetry": {
                "leakedEffects": [{"id": 10, "modelPath": "astral/models/AstralBeamRay.mdx", "createdAt": 0.0}],
                "transformBatches": [
                    {"t": 0.1, "fxId": 10, "isCreate": False, "ops": ["Reset", "RotZ", "RotY", "Scale"]}
                ],
                "animEvents": [{"t": 0.0, "role": "caster", "anim": "spell channel"}],
                "setUnitPosSwallows": [{"t": 0.0, "unitId": 1, "x": 200, "y": 0}],
                "dedupCollisions": [{"t": 0.05, "modelPath": "common/models/VfxSlashCross.mdx", "x": 100, "y": 100}],
            },
        }
        au = audit_skill_replay(bad_rec, RESOURCE_DIR)
        codes = {i["code"] for i in au["issues"]}
        self.assertIn("SKILL_EFFECT_HANDLE_LEAK", codes)
        self.assertIn("SKILL_BEAM_AIM_DRIFT", codes)
        self.assertIn("SKILL_ANCL_ANIM_DROP", codes)
        self.assertIn("SKILL_SETUNITPOS_SWALLOW", codes)
        self.assertIn("SKILL_DEDUP_COLLISION", codes)
        self.assertGreaterEqual(au["errors"], 3)
        self.assertGreaterEqual(au["warnings"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
