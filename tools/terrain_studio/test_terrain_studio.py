"""Regression tests for the isolated authoring pipeline and native file formats."""
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"docs/py"), str(ROOT/"tools")]
import spire_terrain_baker as base
from terrain_studio import grove, navigation, pipeline, render, server
from terrain_studio.terrain import WATER_OFFSET


def simple():
    return dict(format="rpg-v1", name="test", seed=42, radius=32,
                grid=dict(cells=32, tile_size=128, tileset="L", ground_tiles=["Lgrs", "Ldrt"],
                          cliff_tiles=["CLdi"], margin=128),
                layers=[], regions=[dict(id="a", center=[-1024, 0]), dict(id="b", center=[1024, 0])],
                routes=[["a", "b"]])


class TerrainTests(unittest.TestCase):
    def test_river_and_causeway(self):
        bp = simple()
        bp["layers"].append(dict(id="river", op="water", level=0, depth=128, shape="path",
                                 points=[[0, -2200], [0, 2200]], width=640))
        t, report = pipeline.compile_scene(bp)
        self.assertTrue(report["issues"])
        self.assertFalse(navigation.probe(t, 0, 0)["walkable"])
        w3e = base.encode_w3e(t)
        offset = 37 + 3*4 + 7*(16*33+16)
        gh, wh, flag, _, layer = struct.unpack_from("<HHBBB", w3e, offset)
        self.assertEqual((gh-8192)/4, -128)
        self.assertAlmostEqual((wh-8192)/4+WATER_OFFSET, 0, delta=.125)
        self.assertEqual((flag & 64, layer & 15), (64, 2))
        bp["layers"].append(dict(id="road", op="road", shape="path", width=512, tile="Ldrt",
                                 points=[[-1024, 0], [1024, 0]], heights=[0, 128]))
        t, report = pipeline.compile_scene(bp)
        self.assertEqual(report["issues"], [])
        point = navigation.probe(t, 0, 0)
        self.assertEqual((point["height"], point["tile"], point["water"], point["walkable"]),
                         (64, "Ldrt", False, True))
        bp["layers"].reverse()
        self.assertTrue(pipeline.compile_scene(bp)[1]["issues"])

    def test_clearance_and_isolation(self):
        bp = simple()
        bp["layers"] = [dict(id=str(sign), op="block", shape="rect", center=[0, sign*1040],
                             size=[160, 2016]) for sign in (-1, 1)]
        bp["radius"] = 0
        self.assertFalse(pipeline.compile_scene(bp)[1]["issues"])
        bp["radius"] = 64
        self.assertTrue(pipeline.compile_scene(bp)[1]["issues"])
        bp["separate"] = bp.pop("routes")
        self.assertTrue(pipeline.compile_scene(bp)[1]["issues"])
        bp["layers"].append(dict(id="gate", op="block", shape="rect", center=[0, 0], size=[160, 192]))
        self.assertFalse(pipeline.compile_scene(bp)[1]["issues"])

    def test_climb_and_footprints(self):
        bp = simple()
        bp["layers"] = [dict(id="wall", op="level", shape="rect", center=[0, 0],
                             size=[384, 4400], height=420)]
        self.assertTrue(pipeline.compile_scene(bp)[1]["issues"])
        bp["layers"][0]["enabled"] = False
        bp["layers"].append(dict(id="raise", op="raise", height=90))
        bp["props"] = [dict(id="LTlt", at=[-1024, 0], scale=2)]
        t, report = pipeline.compile_scene(bp)
        self.assertTrue(report["issues"])
        self.assertEqual(t["doodads"][0]["z"], 90)
        self.assertFalse(navigation.probe(t, -900, 0)["walkable"])
        self.assertTrue(navigation.probe(t, -790, 0)["walkable"])

    def test_no_wrap(self):
        t, _ = pipeline.compile_scene(simple())
        for x, y in ((-2049, 0), (2048, 0), (0, 2048)):
            with self.assertRaises(ValueError):
                navigation.probe(t, x, y)
        m = np.zeros((5, 5), dtype=bool)
        m[1, -1] = m[2, 0] = True
        self.assertFalse(navigation.search(m, (4, 1), (0, 2)))

    def test_reject_invalid_blueprints(self):
        for patch in [dict(regions=[dict(id="a", center=[2048, 0])]), dict(routes=[["a", "bad"]]),
                      dict(layers=[dict(id="x", op="raise", height=2400)]),
                      dict(layers=[dict(id="x", op="paint", tile="oops")]),
                      dict(layers=[dict(id="x", op="water", level=3000, depth=1500)]),
                      dict(layers=[dict(id="x", op="road", shape="path", width=128,
                                        points=[[0, 0], [2, 2]], heights=[10])]),
                      dict(props=[dict(id="bad!", at=[0, 0])])]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                pipeline.compile_scene({**simple(), **patch})
        bp = simple()
        bp["grid"]["tile_size"] = 64
        with self.assertRaises(ValueError):
            pipeline.compile_scene(bp)

    def test_riverlands_determinism_and_native_formats(self):
        bp = json.loads(server.RIVERLANDS.read_text(encoding="utf-8"))
        t, report = pipeline.compile_scene(bp)
        self.assertFalse(report["issues"])
        self.assertEqual((len(report["routes"]), report["regions"]), (7, 8))
        self.assertGreater(np.ptp(t["elevation"]), 1200)
        self.assertGreater(len(t["doodads"]), 200)
        self.assertFalse(any(b & 4 for b in t["wpm"]))
        files = pipeline.native_files(t)
        self.assertEqual(files, pipeline.native_files(base.build_terrain(bp)))
        self.assertEqual(struct.unpack_from("<4sIII", files["map/war3map.wpm"]), (b"MP3W", 0, 512, 512))
        self.assertEqual(len(files["map/war3map.shd"]), 512*512)
        self.assertEqual(struct.unpack_from("<II", files["map/war3map.w3r"]), (5, 8))
        self.assertEqual(files["resource/war3mapMap.blp"][:4], b"BLP1")
        doo = files["map/war3map.doo"]
        self.assertEqual(struct.unpack_from("<4sIII", doo), (b"W3do", 8, 11, len(t["doodads"])))
        self.assertEqual(len(doo), 24+50*len(t["doodads"]))
        self.assertEqual(struct.unpack_from("<f", doo, 32)[0], 72)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder).resolve()
            pipeline.write_files(out, files)
            pipeline.verify_files(out, files)
            (out/"map/war3map.wpm").write_bytes(b"MP3W")
            with self.assertRaises(ValueError):
                pipeline.verify_files(out, files)
        with self.assertRaises(ValueError):
            pipeline.destination(ROOT, "map/map/war3map.w3e")

    def test_preview_and_zip(self):
        bp = simple()
        kind, data = server.respond(dict(blueprint=bp, mode="height"))
        self.assertEqual(kind, "application/json")
        self.assertFalse(json.loads(data)["report"]["issues"])
        kind, data = server.respond(dict(blueprint=bp), export=True)
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            self.assertEqual(json.loads(bundle.read("blueprint.json")), bp)
            self.assertEqual(len([k for k in bundle.namelist() if k.endswith(".png")]), 5)
            self.assertIn("map/war3map.w3e", bundle.namelist())
        bp["layers"] = [dict(id="stop", op="block")]
        with self.assertRaises(ValueError):
            server.respond(dict(blueprint=bp), export=True)

    def test_terrain_walk_template(self):
        from terrain_studio.sandbox import scene_files
        bp = simple()
        t, _ = pipeline.compile_scene(bp)
        files = scene_files(t)
        ini = files["table/w3i.ini"].decode()
        self.assertIn("地图宽度 = 32", ini)
        self.assertIn("镜头范围 = {-1920.0000,", ini)
        self.assertIn("玩家数量 = 1", ini)
        self.assertNotIn("[玩家2]", ini)
        self.assertIn(b"DefineStartLocation(0, -1024.0000, 0.0000)", files["map/war3map.j"])
        self.assertNotIn(b"exec-lua", files["map/war3map.j"])
        bp.update(regions=[], routes=[])
        with self.assertRaises(ValueError):
            scene_files(pipeline.compile_scene(bp)[0])

    def test_snow_ground_and_shadow_mask(self):
        bp = json.loads(server.RIVERLANDS.read_text(encoding="utf-8"))
        t, report = pipeline.compile_scene(bp)
        self.assertEqual(report["steep_props"], 0)
        w3e = base.encode_w3e(t)
        palette = t["ground_tiles"]
        self.assertNotIn(b"Ywmb", w3e[17:17+len(palette)*4])
        self.assertTrue(set(palette) <= render.TILE_SAMPLES.keys())
        snow = render.TILE_SAMPLES["Wsnw"]
        marble = render.TILE_SAMPLES["Ywmb"]
        self.assertGreater(snow[2], marble[2]+40)
        pixels = np.asarray(render.map_image(t, "tiles", size=128))
        self.assertTrue(np.all(pixels[t["gt"][-2::-1,:-1] == palette.index("Wsnw")] == snow))
        offset = 37+4*(len(palette)+len(t["cliff_tiles"]))
        indices = np.frombuffer(w3e[offset+4::7], np.uint8) & 15
        for code in ("Wsnw", "Nsnr", "Wsng"):
            self.assertGreater(np.count_nonzero(indices == palette.index(code)), 100)
        shadow = render.shadows(t)
        self.assertEqual(set(shadow), {0, 255})
        self.assertLess(shadow.count(255), len(shadow)*.03)
        off, _ = pipeline.compile_scene(pipeline.quality_profile(bp, False))
        self.assertEqual(render.shadows(off), bytes(len(shadow)))
        for codec in (base.encode_w3e, base.encode_doo, base.encode_wpm):
            self.assertEqual(codec(t), codec(off))
        self.assertNotIn("quality", bp)
        self.assertEqual(bp["shadows"], "contact")

    def test_lite_and_budgets(self):
        bp = json.loads(server.RIVERLANDS.read_text(encoding="utf-8"))
        full, report = pipeline.compile_scene(bp)
        lite_bp = pipeline.quality_profile(bp, True)
        self.assertEqual(lite_bp, pipeline.quality_profile(lite_bp, True))
        lite, reduced = pipeline.compile_scene(lite_bp)
        self.assertFalse(reduced["issues"])
        self.assertEqual(base.encode_w3e(full), base.encode_w3e(lite))
        self.assertEqual(full["doodads"][:len(bp["props"])], lite["doodads"][:len(bp["props"])])
        for name in ("peak_triangles", "p95_triangles", "triangles", "trees", "props", "peak_props"):
            self.assertLess(reduced[name], report[name])
        self.assertLessEqual(report["peak_triangles"], 2680)
        self.assertLessEqual(report["peak_props"], 48)
        self.assertLessEqual(reduced["peak_triangles"], 1850)
        self.assertLessEqual(reduced["peak_props"], 34)
        over = simple()
        over.update(budget=dict(triangles=10), props=[dict(id="Qflw", at=[0,0])])
        self.assertTrue(pipeline.compile_scene(over)[1]["issues"])
        with self.assertRaises(ValueError):
            server.respond(dict(blueprint=over), export=True)

    def test_grove_asset_closure(self):
        for kind, (_, last) in base.VERIFIED_DOODADS.items():
            self.assertEqual(len(grove.TRIANGLES[kind]), last+1)
        bp = simple()
        bp["props"] = [dict(id="Qflw", at=[-1024,0])]
        t, report = pipeline.compile_scene(bp)
        self.assertFalse(report["issues"], "nonblocking understory should not impede the route")
        self.assertEqual(set(grove.assets(t)), {"resource/Grove/Understory.blp", "resource/Grove/Wildflowers.mdx",
                                                "map/war3map.w3d", "Grove-CREDITS.md"})
        bp["props"] = [dict(id=k, at=[0, (i-2)*360]) for i, k in enumerate(grove.MODELS)]
        files = grove.assets(pipeline.compile_scene(bp)[0])
        defs = files["map/war3map.w3d"]
        self.assertEqual(struct.unpack_from("<III", defs), (2,0,5))
        self.assertEqual(files["resource/Grove/Understory.blp"][:4], b"BLP1")
        for raw, (name, _) in grove.MODELS.items():
            self.assertIn(b"LPwh"+raw.encode("ascii"), defs)
            self.assertIn(("Grove\\"+name+".mdl").encode("ascii"), defs)
            model = files["resource/Grove/"+name+".mdx"]
            self.assertEqual(model[:4], b"MDLX")
            self.assertEqual(struct.unpack_from("<I", model, 12)[0], 800)
            self.assertIn(b"Grove\\Understory.blp", model)
            count = struct.unpack_from("<I", model, model.index(b"PVTX")+4)[0]//3
            self.assertEqual(count, grove.TRIANGLES[raw][0])
            self.assertLessEqual(count, 160)
        self.assertFalse(grove.assets(pipeline.compile_scene(simple())[0]))

    def test_sandbox_views(self):
        from terrain_studio.sandbox import scene_files
        bp = json.loads(server.RIVERLANDS.read_text(encoding="utf-8"))
        script = scene_files(pipeline.compile_scene(bp)[0])["map/war3map.j"]
        for view in (b"home", b"snow", b"forest", b"ford"):
            self.assertIn(b'"-'+view+b'"', script)
        bp["views"] = {"outside": [9000, 0]}
        with self.assertRaises(ValueError):
            scene_files(pipeline.compile_scene(bp)[0])

    def test_stormwind_layout_and_routes(self):
        from terrain_studio import landmarks
        bp = json.loads(server.EXAMPLE.read_text(encoding="utf-8"))
        t, report = pipeline.compile_scene(bp)
        self.assertEqual(report["issues"], [])
        self.assertEqual(len(report["routes"]), 9)
        self.assertTrue(all(row["ok"] for row in report["routes"]))
        self.assertGreater(report["trees"], 1000)
        self.assertEqual(report["steep_props"], 0)
        self.assertLessEqual(report["peak_triangles"], bp["budget"]["triangles"])
        self.assertLessEqual(report["peak_props"], bp["budget"]["peak"])
        # Main buildings remain native. Each added detail model is authored
        # locally, without a dependency on the optional CC0 foliage pack.
        resources = grove.assets(t)
        self.assertIn("resource/Districts/StoneAndSilk.blp", resources)
        self.assertFalse(any(k.startswith("resource/Grove/") for k in resources))
        buildings = {d["id"]: d for d in t["buildings"]}
        self.assertEqual(buildings["hcas"]["x"], 0)
        self.assertLess(abs(buildings["hcas"]["y"]), 1024)
        self.assertLess(abs(buildings["hcas"]["y"]-bp["views"]["castle"][1]), 128)
        self.assertGreater(buildings["ofrt"]["x"], 4000)
        self.assertLess(buildings["ofrt"]["y"], -4000)
        self.assertGreater(buildings["unp2"]["x"], 4000)
        self.assertLess(abs(buildings["unp2"]["y"]), 1100)
        self.assertTrue(all(not navigation.probe(t, p["x"], p["y"])["walkable"] for p in t["buildings"]))
        self.assertTrue(all(d["id"] not in landmarks.BUILDINGS for d in t["doodads"]))
        self.assertGreaterEqual(sum(d["id"]=="VSvb" and d["x"]<-4000 for d in t["doodads"]), 5)
        j, i = np.unravel_index(t["elevation"].argmax(), t["elevation"].shape)
        self.assertGreater(min(i, j), bp["grid"]["cells"]//2)
        self.assertGreater(t["elevation"][j,i], 1200)
        self.assertIn(t["ground_tiles"][t["gt"][j,i]], ("Wsnw","Nsnr"))
        for at in ((3000,-1810), (-1664,-5376)):
            self.assertTrue(navigation.probe(t, *at)["water"])
        for bridge in ((-3456,-256), (3456,-256), (7210,-2640)):
            self.assertTrue(navigation.probe(t, *bridge)["walkable"])
        for obj in t["doodads"]:
            if obj["id"].startswith("NWi"):
                self.assertAlmostEqual(obj["z"], 0, delta=.125)
        lite, other = pipeline.compile_scene(pipeline.quality_profile(bp, True))
        self.assertFalse(other["issues"])
        self.assertEqual(lite["buildings"], t["buildings"])
        self.assertEqual(base.encode_w3e(lite), base.encode_w3e(t))
        self.assertLess(other["trees"], report["trees"])
        self.assertLess(other["peak_props"], report["peak_props"])

    def test_native_building_placement_and_jass(self):
        from terrain_studio import landmarks, sandbox
        bp = json.loads(server.EXAMPLE.read_text(encoding="utf-8"))
        t, _ = pipeline.compile_scene(bp)
        files = pipeline.native_files(t)
        units = files["map/war3mapUnits.doo"]
        self.assertEqual(struct.unpack_from("<4sIII", units), (b"W3do", 8, 11, 16))
        self.assertEqual(len(units), 16 + 111*len(t["buildings"]))
        scene = sandbox.scene_files(t)
        self.assertEqual(scene["map/war3mapUnits.doo"], units)
        script = scene["map/war3map.j"]
        self.assertIn(files["TerrainLandmarks.j"], script)
        self.assertEqual(script.count(b"call CreateTerrainLandmarks()"), 1)
        self.assertIn(b"Player(PLAYER_NEUTRAL_PASSIVE)", script)
        self.assertIn(b"PauseUnit(u, true)", script)
        self.assertIn(b"UnitAddAbility(u, 'Aloc')", script)
        for idx, obj in enumerate(t["buildings"]):
            pos = 16 + idx*111
            raw, x, y = struct.unpack_from("<4s4xff", units, pos)
            self.assertEqual((raw.decode(), x, y), (obj["id"], obj["x"], obj["y"]))
            self.assertEqual(struct.unpack_from("<i", units, pos+37)[0], 15)
            color, waygate, order = struct.unpack_from("<iii", units, pos+99)
            self.assertEqual((color, waygate, order), (landmarks.BUILDINGS[obj["id"]].color,-1,idx))
        self.assertEqual(script.count(b"call TerrainLandmark('"), len(t["buildings"]))
        self.assertFalse(any(name.startswith("resource/Grove") for name in files))

    def test_blight_flags_and_runtime_match(self):
        from terrain_studio import landmarks, sandbox
        bp = json.loads(server.EXAMPLE.read_text(encoding="utf-8"))
        t, report = pipeline.compile_scene(bp)
        self.assertGreater(report["blight_cells"], 9000)
        flags = np.frombuffer(base.encode_wpm(t)[16:], np.uint8).reshape(t["wpm_h"], -1)
        actual = (flags & 32) != 0
        replay = np.zeros_like(actual)
        for x0,y0,x1,y1 in landmarks.blight_runs(t):
            replay[(y0-t["oy"])//32:(y1-t["oy"])//32, (x0-t["ox"])//32:(x1-t["ox"])//32] = True
        np.testing.assert_array_equal(actual,replay)
        self.assertEqual(set(flags[actual]), {0x28,0x2a})
        self.assertFalse((flags & 4).any())
        for point in ((6464,-256), (5440,0), (7600,610), (6600,-1030)):
            self.assertTrue(navigation.probe(t,*point)["blight"])
        for point in ((0,0),(-6400,0),(6100,-5350),(5300,6100)):
            self.assertFalse(navigation.probe(t,*point)["blight"])
        script = sandbox.scene_files(t)["map/war3map.j"]
        self.assertIn(b"call SetBlightRect(",script)
        self.assertGreater(script.index(b"call ApplyTerrainBlight()"),script.index(b"call CreateTerrainLandmarks()"))
        self.assertNotIn(b"SetBlightRect",sandbox.scene_files(base.build_terrain(simple()))["map/war3map.j"])

    def test_open_only_at_castle_gates(self):
        t = base.build_terrain(json.loads(server.EXAMPLE.read_text(encoding="utf-8")))
        # The south road must meet the gate even after the city plateau is painted.
        for x, y in ((0, -2048), (0, -2176), (0, -2304), (256, -2304), (384, -2304)):
            point = navigation.probe(t, x, y)
            self.assertIn(point["tile"], ("Ysqd", "Vcbp"))
            self.assertTrue(point["walkable"])
        walls = [p for p in t["doodads"] if p["id"]=="Kwal"]
        self.assertEqual(len(walls),26)
        for sign in (-1,1):
            for i in range(-1824,1825,32):
                self.assertEqual(navigation.probe(t,i,sign*1872)["walkable"], -224<=i<224)
                self.assertEqual(navigation.probe(t,sign*1856,i)["walkable"], -480<=i<-32)
        for kind in ("Karc","Ktus"):
            bp = simple()
            bp["props"] = [dict(id=kind, at=[0,0],angle=90)]
            t = base.build_terrain(bp)
            self.assertTrue(navigation.probe(t,0,0)["walkable"])
            self.assertFalse(navigation.probe(t,0,296)["walkable"])
            self.assertTrue(navigation.probe(t,296,0)["walkable"])

    def test_district_mesh_and_import_closure(self):
        from terrain_studio import landmarks
        bp = json.loads(server.EXAMPLE.read_text(encoding="utf-8"))
        std = base.build_terrain(bp)
        lite = base.build_terrain(pipeline.quality_profile(bp,True))
        for scene, low in [(std,False),(lite,True)]:
            files = grove.assets(scene)
            obj = files["map/war3map.w3d"]
            self.assertEqual(struct.unpack_from("<III",obj), (2,0,len(grove.DISTRICTS)))
            for code, entry in grove.DISTRICTS.items():
                self.assertIn(b"LPwh"+code.encode(),obj)
                path = "Districts/"+entry["name"]
                self.assertIn((path.replace("/",chr(92))+".mdl").encode(),obj)
                data = files["resource/"+path+".mdx"]
                self.assertEqual(struct.unpack_from("<4s8xI",data), (b"MDLX",800))
                self.assertIn(b"Districts\\StoneAndSilk.blp",data)
                tris = struct.unpack_from("<I",data,data.index(b"PVTX")+4)[0]//3
                self.assertEqual(tris,grove.cost(code,0,low))
                self.assertLessEqual(tris,500)
        self.assertLess(navigation.inspect(lite)["peak_triangles"],navigation.inspect(std)["peak_triangles"])
        # A pure native building still needs no w3d custom data or imported models.
        bp = simple()
        bp["props"]=[dict(id="ndgt",at=[0,700])]
        self.assertFalse(grove.assets(base.build_terrain(bp)))

    def test_pinned_scatter_keeps_appearance_and_respects_new_obstructions(self):
        from terrain_studio.terrain import pin_plantings
        bp = simple()
        bp["layers"]=[dict(id="trees",op="scatter",kinds=["LTlt","NTtw"],spacing=280,limit=40)]
        t=base.build_terrain(bp)
        bp["plantings"]=pin_plantings(bp,t)
        first=t["doodads"][0]
        bp["props"]=[dict(id="YOlp",at=[first["x"],first["y"]])]
        rebuilt=base.build_terrain(bp)
        self.assertEqual(t["doodads"][1:],rebuilt["doodads"][1:])
        bp["layers"][0]["density"]=0
        self.assertEqual(len(base.build_terrain(bp)["doodads"]),1)

    def test_blocked_building_and_scatter_rejected(self):
        bp = simple()
        bp["props"] = [dict(id="hcas", at=[-1024,0])]
        self.assertTrue(pipeline.compile_scene(bp)[1]["issues"])
        bp["props"] = []
        bp["layers"] = [dict(id="wrong", op="scatter", kinds=["hcas"], spacing=1024)]
        with self.assertRaises(ValueError):
            pipeline.compile_scene(bp)

    def test_court_unchanged(self):
        bp = json.loads(base.BLUEPRINT_PATH.read_text(encoding="utf-8"))
        t, _ = pipeline.compile_scene(bp)
        for ext in ("w3e", "wpm", "doo", "w3r"):
            self.assertEqual(getattr(base, "encode_"+ext)(t), (base.MAP_DIR/("war3map."+ext)).read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
