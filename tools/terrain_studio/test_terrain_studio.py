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
from terrain_studio.terrain import TILE, WATER_OFFSET, distance


def simple():
    return dict(format="rpg-v1", name="test", seed=42, radius=32,
                grid=dict(cells=32, tile_size=128, tileset="L", ground_tiles=["Lgrs", "Ldrt"],
                          cliff_tiles=["CLdi"], margin=128),
                layers=[], regions=[dict(id="a", center=[-1024, 0]), dict(id="b", center=[1024, 0])],
                routes=[["a", "b"]])


class TerrainTests(unittest.TestCase):
    def test_compact_archive_has_one_copy_of_runtime_assets(self):
        from terrain_studio import packing
        bp = json.loads(server.FROZEN.read_text(encoding="utf-8"))
        for low in (False,True):
            variant = pipeline.quality_profile(bp, True) if low else bp
            scene,r = pipeline.compile_scene(variant)
            files = pipeline.native_files(scene)
            size = r["assets"]
            self.assertEqual(size,packing.stats(files))
            self.assertEqual((size["models"],size["textures"]),(26,5))
            self.assertLessEqual(size["total_bytes"],360*1024)
            self.assertLess(r["triangles"],140000)
            self.assertEqual(r["props"],1162 if low else 1382)
            self.assertEqual(r["assemblies"],69)
            self.assertLessEqual(r["peak_triangles"],9500 if low else 11000)
            archive = pipeline.terrain_archive(scene,r,files)
            self.assertEqual(archive,pipeline.terrain_archive(scene,r,files))
            walk = pipeline.walk_archive(scene,r,files)
            for raw,prefix in [(archive,""),(walk,"TerrainWalk/")]:
                self.assertLessEqual(len(raw),256*1024)
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    self.assertIsNone(z.testzip())
                    self.assertEqual(json.loads(z.read("blueprint.json")),variant)
                    self.assertEqual(json.loads(z.read("report.json")),r)
                    self.assertFalse(any(k.endswith((".png",".jpg",".webp",".zip")) for k in z.namelist()))
                    runtime = {k for k in z.namelist() if k.endswith((".mdx",".blp"))}
                    self.assertEqual(runtime,{prefix+k for k in files if k.endswith((".mdx",".blp"))})
                    self.assertEqual(len(z.namelist()),len(set(z.namelist())))
                    for k in files:
                        if k.startswith(("map/","resource/")):
                            self.assertEqual(z.read(prefix+k),files[k])
                    if prefix:
                        self.assertIn("TerrainWalk/.w3x",z.namelist())
                        self.assertIn(b'"-crown"',z.read("TerrainWalk/map/war3map.j"))

    def test_compact_texture_preview_matches_bake_without_changing_layout(self):
        from terrain_studio import render_districts,packing
        import war3_art_lib as art
        bp = simple()
        bp.update(props=[dict(id="Kbar",at=[410,400]),dict(id="Qsrk",at=[515,776]),
                         dict(id="Jcol",at=[-200,460]),dict(id="Fhex",at=[0,0])])
        source,_ = pipeline.compile_scene(bp)
        compact,report = pipeline.compile_scene(dict(bp,compact=True))
        a,b = pipeline.native_files(source),pipeline.native_files(compact)
        self.assertFalse(report["issues"])
        self.assertLess(packing.stats(b)["texture_bytes"],packing.stats(a)["texture_bytes"]//2)
        for k,data in a.items():
            if not k.endswith(".blp"):
                self.assertEqual(data,b[k])
        _,tex = render_districts.prepare(None,compact["doodads"],compact["ground_tiles"],compact=True)
        for name,expected in [("Districts/StoneAndSilk",(128,128)),("Grove/Understory",(128,64)),
                              ("Ruins/Patina",(256,256)),("Frost/Dial",(128,256)),
                              ("war3mapMap",(256,256))]:
            raw = b["resource/"+name+".blp"]
            self.assertEqual(struct.unpack_from("<2I",raw,12),expected)
            levels = max(expected).bit_length()
            sizes = struct.unpack_from("<16I",raw,92)
            self.assertTrue(all(sizes[:levels]) and not any(sizes[levels:]))
            if name != "war3mapMap":
                decoded = np.asarray(art.decode_blp1_to_rgba(raw),np.float32)/255
                np.testing.assert_array_equal(tex[name+".blp"], decoded)
        raw = a["resource/Grove/Understory.blp"]
        self.assertIs(raw,packing.compact_texture("unknown.blp",raw))
        flagged = bytearray(raw)
        struct.pack_into("<I",flagged,8,8)
        self.assertEqual(bytes(flagged),packing.compact_texture("Grove/Understory.blp",bytes(flagged)))

    def test_asset_and_archive_limits_are_enforced(self):
        from terrain_studio import packing
        bp = dict(simple(),compact=True,props=[dict(id="Ften",at=[250,900])])
        for key in ("assetsKiB","zipKiB"):
            packing.check_size({"budget":{key:2}},key,2048)
            with self.assertRaisesRegex(ValueError,key):
                packing.check_size({"budget":{key:2}},key,2049)
            for bad in [0,-1,True,None,3.1,"256"]:
                with self.assertRaisesRegex(ValueError,key):
                    pipeline.compile_scene(dict(bp,budget={key:bad}))
        with self.assertRaisesRegex(ValueError,"compact"):
            pipeline.compile_scene(dict(bp,compact=1))
        tiny = dict(bp,budget={"assetsKiB":1})
        scene,r = pipeline.compile_scene(tiny)
        self.assertIn("assetsKiB",r["issues"][0])
        with self.assertRaisesRegex(ValueError,"assetsKiB"):
            pipeline.native_files(scene)
        with self.assertRaises(ValueError):
            server.respond(dict(blueprint=tiny),export=True)
        tiny = dict(bp,budget={"zipKiB":1})
        with self.assertRaisesRegex(ValueError,"zipKiB"):
            server.respond(dict(blueprint=tiny),export=True)
        scene,r = pipeline.compile_scene(tiny)
        with self.assertRaisesRegex(ValueError,"zipKiB"):
            pipeline.walk_archive(scene,r,pipeline.native_files(scene))

    def test_lite_reserve_protects_only_scenery(self):
        bp = simple()
        bp["budget"]=dict(triangles=6300,liteTriangles=3200)
        bp["layers"]=[dict(id="snow",op="scatter",kinds=["Fsno"],spacing=200),
                      dict(id="gap",op="reserve",liteOnly=True)]
        a,_ = pipeline.compile_scene(bp)
        low = pipeline.quality_profile(bp,True)
        self.assertEqual(low["budget"]["triangles"],3200)
        b,_ = pipeline.compile_scene(low)
        self.assertTrue(a["doodads"])
        self.assertFalse(b["doodads"])
        self.assertEqual(base.encode_w3e(a),base.encode_w3e(b))
        self.assertEqual(a["wpm"],b["wpm"])
        bp["layers"][-1]["op"]="block"
        with self.assertRaisesRegex(ValueError,"liteOnly"):
            pipeline.compile_scene(bp)


    def test_concept_preflight_uses_live_tools(self):
        from terrain_studio.concept import preflight
        draw = dict(name="image_gen__imagegen", callable=True)
        view = dict(name="view_image", callable=True)
        tools = [view, draw]
        self.assertEqual(preflight(dict(tools=tools))["tool"],draw["name"])
        self.assertEqual(preflight(dict(tools=tools,has_reference=True))["route"],"reference")
        for inventory in ({}, {"model":"imagegen"}, dict(tools=[view]), dict(tools=[draw]),
                          dict(tools=[view,dict(draw,callable=False)]),
                          dict(tools=[view,dict(draw,image_generation=False)]),
                          dict(tools=tools,generation_failed=True)):
            self.assertEqual(preflight(inventory)["route"],"blockout")
        other = dict(name="other", callable=True, image_generation=True)
        self.assertEqual(preflight(dict(tools=[other],can_view_images=True))["tool"],"other")

    def test_blockout_is_read_only_and_supports_unknown_models(self):
        from terrain_studio import concept
        bp = simple()
        bp.update(props=[dict(id="Ften",at=[225,615])],concept=dict(center=[0,0],span=3500,pitch=52))
        t,_ = pipeline.compile_scene(bp)
        encoded = base.encode_doo(t)
        original = concept.frame(t, 256)
        blockout = concept.frame(t, 256, blockout=True)
        self.assertNotEqual(original.tobytes(),blockout.tobytes())
        self.assertEqual(base.encode_doo(t),encoded)
        bp["props"][0]["id"]="LTlt"
        native,_ = pipeline.compile_scene(bp)
        self.assertEqual(concept.frame(native,256,blockout=True).tobytes(),blockout.tobytes())
        bp["concept"]["center"]=[9999,0]
        with self.assertRaisesRegex(ValueError,"中心越界"):
            concept.frame(native,256,blockout=True)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"image.png"
            blockout.crop((0,0,50,30)).save(path)
            with self.assertRaisesRegex(ValueError,"正方形"):
                concept.reference_info(path)

    def test_reserve_keeps_manual_placement_and_terrain(self):
        bp = simple()
        bp["props"] = [dict(id="Fgrs",at=[0,0])]
        bp["layers"] = [dict(op="scatter",id="grass",spacing=145,kinds=["Fgrs"])]
        before,_ = pipeline.compile_scene(bp)
        bp["layers"].append(dict(id="quiet",op="reserve",shape="ellipse",center=[0,0],size=[1620,2200]))
        after,_ = pipeline.compile_scene(bp)
        self.assertEqual(base.encode_w3e(before),base.encode_w3e(after))
        self.assertEqual(before["wpm"],after["wpm"])
        np.testing.assert_array_equal(after["roads"], before["roads"])
        self.assertEqual(after["doodads"][0],before["doodads"][0])
        self.assertLess(len(after["doodads"]),len(before["doodads"]))
        self.assertGreater(len(after["doodads"]),1)
        self.assertFalse(any(abs(d["x"])<480 and abs(d["y"])<700 for d in after["doodads"][1:]))

    def test_frost_support_and_water(self):
        bp = simple()
        bp["props"] = [dict(id="Fcol",at=[-241,500]),dict(id="Fcol",at=[241,500]),
                       dict(id="Flin",at=[0,500],dz=496,blocking=False),
                       dict(id="Fped",at=[0,-800]),dict(id="Fgem",at=[0,-800],dz=212,blocking=False)]
        t,r = pipeline.compile_scene(bp)
        self.assertEqual(r["support_warnings"],[])
        self.assertNotIn("resource/Frost/Dial.blp",grove.assets(t))
        bp["props"][-1]["dz"]=320  # above the seat, yet below the gold claws
        bp["props"].pop(0)  # an unsupported lintel end
        self.assertEqual([p["id"] for p in pipeline.compile_scene(bp)[1]["support_warnings"]],["Flin","Fgem"])
        bp["layers"]=[dict(id="pool",op="water",shape="ellipse",center=[0,700],size=[1000,800],
                           level=124,depth=155)]
        bp["props"]=[dict(id="Fflo",at=[0,700],dz=-7)]
        t,_ = pipeline.compile_scene(bp)
        self.assertAlmostEqual(t["doodads"][0]["z"],117,delta=.13)
        self.assertFalse(navigation.probe(t,0,700)["walkable"])

    def test_frozen_crown_scene_and_broken_bridge(self):
        from terrain_studio import concept,sandbox
        bp = json.loads(server.FROZEN.read_text(encoding="utf-8"))
        t,r = pipeline.compile_scene(bp)
        self.assertEqual((r["issues"],r["steep_props"],r["support_warnings"]),([],0,[]))
        self.assertEqual(len(r["routes"]),13)
        self.assertEqual(sum(d["id"] in ("Fgem","Ffin") for d in t["doodads"]),7)
        self.assertEqual(len([d for d in t["doodads"] if d["id"]=="Fped"]),7)
        self.assertTrue(navigation.probe(t,0,-2800)["walkable"])
        self.assertFalse(navigation.probe(t,420,-2800)["walkable"])
        self.assertTrue(navigation.probe(t,3350,48)["water"])
        self.assertTrue(set(bp["assemblies"]) <= set(server.presets()))
        info = concept.reference_info(server.FROZEN.parent/"concepts/frozen_crown.png")
        self.assertEqual(info["sha256"],bp["concept"]["sha256"])
        self.assertEqual(info["side"],bp["concept"]["referenceSize"])
        pts = concept.landmarks(t)
        self.assertGreaterEqual(len(pts),13)
        self.assertLess(max(pt["errorPct"] for pt in pts),3)
        lite, lr = pipeline.compile_scene(pipeline.quality_profile(bp,True))
        self.assertEqual(lr["issues"],[])
        self.assertEqual(base.encode_w3e(t),base.encode_w3e(lite))
        self.assertLess(lr["props"],r["props"])
        # Connected endpoints alone would pass if one branch of a loop was
        # obstructed. Isolate each upper trail from the court and lower trail.
        for scene in (t,lite):
            cells = scene["wpm_w"]
            axis = scene["ox"] + (np.arange(cells)+.5)*32
            walk = navigation.walkable(np.frombuffer(scene["wpm"],np.uint8).reshape(cells,cells))
            clear = navigation.erode(walk,bp["radius"])
            points = {reg["id"]:tuple((c-scene["ox"])//32 for c in reg["center"])
                      for reg in bp["regions"]}
            for start,end,side in (("west","camp",axis < -1950),("east","rim",axis > 2200)):
                local = clear & side[None,:] & (axis[:,None] > 0)
                self.assertTrue(navigation.search(local,points[start],points[end]),start)
        self.assertEqual([p for p in lite["doodads"] if not p["source"]],
                         [p for p in t["doodads"] if not p["source"]])
        files = pipeline.native_files(t)
        source, imports = sandbox.source_files(t,files)
        self.assertTrue(all(not k.endswith((".png",".txt")) for k in source))
        self.assertIn(b'"-crown"',source["map/war3map.j"])
        self.assertNotIn(b"war3mapMap.blp",source["table/imp.ini"])
        for code, meta in grove.FROST.items():
            path = grove.model_path(code)
            model = source["resource/"+path]
            self.assertEqual(struct.unpack_from("<4s8xI",model),(b"MDLX",800))
            self.assertIn(path.replace("/","\\\\").encode(),source["table/imp.ini"])
            self.assertIn(b"LPwh"+code.encode(),files["map/war3map.w3d"])
            self.assertIn(("Frost\\"+meta["texture"]+".blp").encode(),model)
        self.assertEqual(set(imports),{key.split("/",1)[1].replace("/","\\\\") for key in files
                         if key.startswith("resource/") and key!="resource/war3mapMap.blp"})
        broken = dict(bp, layers=[l for l in bp["layers"] if l["id"]!="唯一冰桥"],
                      regions=[r for r in bp["regions"] if r["id"]!="bridge"],
                      routes=[], separate=[["entry","dial"]])
        self.assertEqual(pipeline.compile_scene(broken)[1]["issues"],[])
        broken["separate"],broken["routes"]=[],[["entry","dial"]]
        self.assertIn("道路中断",pipeline.compile_scene(broken)[1]["issues"][0])


    def test_ruin_kit_and_contact_diagnostics(self):
        bp = simple()
        # A beam rests on two columns, rotated 90 degrees. One missing capital
        # or an unintended lift must be visible even when the path below passes.
        bp["assemblies"] = {"gate": [
            dict(id="Jbas", at=[-352,0]), dict(id="Jbas", at=[352,0]),
            dict(id="Jarc", at=[0,0], dz=80)]}
        bp["props"] = [dict(assembly="gate", at=[0,0],angle=90,scale=1.2)]
        full, report = pipeline.compile_scene(bp)
        self.assertEqual(report["support_warnings"], [])
        self.assertEqual(report["issues"], [])
        exploded = server.ungroup(bp,0)
        flat, _ = pipeline.compile_scene({**bp,"props":exploded})
        self.assertEqual(pipeline.native_files(full),pipeline.native_files(flat))
        with self.assertRaises(ValueError):
            server.ungroup(bp,-1)
        bp["assemblies"]["gate"].pop(0)
        self.assertEqual(pipeline.compile_scene(bp)[1]["support_warnings"][0]["id"],"Jarc")
        self.assertNotIn("resource/Ruins/Drum.mdx",grove.assets(full))
        for raw, meta in grove.RUINS.items():
            asset = (grove.ASSETS/grove.model_path(raw)).read_bytes()
            self.assertEqual(struct.unpack_from("<4s8xI",asset),(b"MDLX",800))
            self.assertIn(b"Ruins\\Patina.blp",asset)
            self.assertEqual(struct.unpack_from("<I",asset,asset.index(b"PVTX")+4)[0]//3,
                             meta["triangles"])

    def test_sunken_ruins_export_and_lite(self):
        bp = json.loads(server.RUINS.read_text(encoding="utf-8"))
        scene, report = pipeline.compile_scene(bp)
        self.assertEqual((report["issues"],report["support_warnings"],report["steep_props"]),([],[],0))
        self.assertGreaterEqual(report["assemblies"],100)
        self.assertGreater(report["raised"],100)
        self.assertGreater(report["sunk"],100)
        self.assertEqual(len(report["routes"]),11)
        self.assertEqual(bp["separate"],[["cistern","island"]])
        self.assertTrue(navigation.probe(scene,0,3250)["walkable"])
        self.assertFalse(navigation.probe(scene,418,3250)["walkable"])
        self.assertTrue(navigation.probe(scene,-3030,1460)["water"])
        files = pipeline.native_files(scene)
        self.assertEqual(files["resource/Ruins/Patina.blp"][:4],b"BLP1")
        self.assertTrue(all(grove.bundled(d["id"]) for d in scene["doodads"]))
        for raw in grove.RUINS:
            self.assertIn("resource/"+grove.model_path(raw),files)
            self.assertIn(b"LPwh"+raw.encode(),files["map/war3map.w3d"])
        lite, low = pipeline.compile_scene(pipeline.quality_profile(bp,True))
        self.assertEqual(low["issues"],[])
        self.assertEqual(low["support_warnings"],[])
        self.assertEqual(base.encode_w3e(scene),base.encode_w3e(lite))
        self.assertEqual([p for p in scene["doodads"] if not p["source"]],
                         [p for p in lite["doodads"] if not p["source"]])
        self.assertLess(low["peak_triangles"],report["peak_triangles"])

    def test_offline_district_reads_the_exported_mesh(self):
        from terrain_studio import render_districts
        bp = simple()
        bp["props"] = [dict(id="Jcol",at=[0,0],scaleZ=.75,dz=70)]
        t,_ = pipeline.compile_scene(bp)
        m,tex = render_districts.prepare(None,t["doodads"],t["ground_tiles"])
        self.assertIn("Ruins/Patina.blp",tex)
        a = render_districts.render(t,m,tex,[0,0],1300,280,38)
        flat = render_districts.render(t,m,tex,[0,0],1300,280,38,grounded=True)
        self.assertNotEqual(a.tobytes(),flat.tobytes())
        self.assertEqual(t["doodads"][0]["z"],70)
        bp["props"][0]["scaleZ"] = 1.25
        raised,_ = pipeline.compile_scene(bp)
        b = render_districts.render(raised,m,tex,[0,0],1300,280,38)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertEqual(raised["wpm"],t["wpm"])
        with self.assertRaisesRegex(ValueError,"--game"):
            render_districts.prepare(None,[dict(id="LTlt",var=0)],t["ground_tiles"])

    def test_assembly_transform_contact_and_doo(self):
        bp = simple()
        bp["layers"] = [dict(id="shelf", op="level", shape="rect", center=[0, 448],
                             size=[1536, 512], height=96)]
        bp["assemblies"] = {"arch": [
            dict(id="Qmrk", at=[256, 0], angle=20, scale=.8, scaleZ=1.25, dz=-8),
            dict(id="Qflw", at=[256, 0], ground=True, dz=8),
            dict(id="Kwal", at=[0, 0], dz=240, blocking=False)]}
        bp["props"] = [dict(assembly="arch", at=[0, 0], angle=90, scale=1.5, dz=20)]
        t, report = pipeline.compile_scene(bp)
        self.assertFalse(report["issues"])
        self.assertEqual(len(t["doodads"]), 3)
        rock, flower, beam = t["doodads"]
        self.assertAlmostEqual(rock["x"], 0)
        self.assertAlmostEqual(rock["y"], 384)
        self.assertEqual((rock["z"], flower["z"], beam["z"]), (8, 128, 380))
        self.assertTrue(navigation.probe(t, 0, 0)["walkable"])
        self.assertFalse(navigation.probe(t, 0, 384)["walkable"])
        x, y, z, yaw, sx, sy, sz = struct.unpack_from("<7f", base.encode_doo(t), 24)
        for actual, expected in zip((x,y,z,yaw,sx,sy,sz),(0,384,8,np.deg2rad(110),1.2,1.2,1.875)):
            self.assertAlmostEqual(actual, expected, places=5)
        bp["assemblies"]["arch"][2]["blocking"] = True
        self.assertFalse(navigation.probe(pipeline.compile_scene(bp)[0],0,0)["walkable"])

    def test_assembly_rejects_ambiguous_or_unsafe_placement(self):
        for obj in [dict(assembly="missing"), dict(id="Qmrk",assembly="r"),
                    dict(assembly="r",scale=2), dict(id="Qmrk",scaleZ=0),
                    dict(id="LTlt",blocking=False),dict(id="Qmrk",dz=float("inf")),
                    dict(id="hcas",dz=30),dict(id="hcas",scaleZ=2)]:
            bp = simple()
            bp["assemblies"]={"r":[dict(id="Qmrk",at=[128,0],scale=1.7)]}
            bp["props"] = [dict(obj, at=[0,0])]
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                pipeline.compile_scene(bp)
        for parts in ([],[dict(assembly="r",at=[0,0])],[dict(id="hcas",at=[0,0])]):
            with self.assertRaises(ValueError):
                pipeline.compile_scene({**simple(),"assemblies":{"r":parts}})

    def test_road_verge_keeps_visible_trail_narrow(self):
        bp = simple()
        river = dict(id="river", op="water", shape="path", points=[[0, -2200], [0, 2200]],
                     width=768, level=0, depth=144)
        trail = dict(id="trail", op="road", shape="path", points=[[-1024, 0], [1024, 0]],
                     widths=[128, 160], height=48, feather=64, tile="Ldrt", shoulder="Lgrs")
        bp["layers"] = [river, trail]
        before, report = pipeline.compile_scene(bp)
        self.assertTrue(report["issues"])
        trail["verge"] = 192
        after, report = pipeline.compile_scene(bp)
        self.assertFalse(report["issues"])
        self.assertTrue(np.array_equal(after["gt"], before["gt"]))
        self.assertTrue(after["roads"][18, 16])
        self.assertFalse(before["roads"][18, 16])
        self.assertFalse(after["water"][18, 16])
        self.assertTrue(after["water"][19, 16])
        trail["verge"] = -1
        with self.assertRaisesRegex(ValueError, "trail"):
            pipeline.compile_scene(bp)
        river["verge"] = 128
        with self.assertRaisesRegex(ValueError, "river"):
            pipeline.compile_scene(bp)

    def test_tapered_river_and_road(self):
        bp = simple()
        river = dict(id="stream", op="water", level=0, depth=120, shape="path",
                     points=[[0, -2200], [0, 0], [0, 2200]], widths=[1152, 256, 1152], smooth=True)
        bp["layers"] = [river]
        t, report = pipeline.compile_scene(bp)
        self.assertTrue(report["issues"])
        self.assertTrue(navigation.probe(t, 384, -1664)["water"])
        self.assertFalse(navigation.probe(t, 384, 0)["water"])
        self.assertTrue(navigation.probe(t, 384, 1664)["water"])
        self.assertTrue(t["water"][:, 16].all())
        road = dict(id="ford", op="road", shape="path", points=[[-1024, 0], [0, 0], [1024, 0]],
                    widths=[768, 384, 768], heights=[32, 64, 96], tile="Ldrt")
        bp["layers"].append(road)
        t, report = pipeline.compile_scene(bp)
        self.assertFalse(report["issues"])
        self.assertEqual(navigation.probe(t, 0, 0)["height"], 64)
        self.assertTrue(t["roads"][18, 8])
        self.assertFalse(t["roads"][18, 16])
        self.assertEqual(navigation.probe(t, 512, 128)["height"], 80)

    def test_path_width_envelope(self):
        # A wider bend can win over a nearer, narrow segment. A very short
        # segment may be entirely contained in the disc at its wide endpoint.
        layer = dict(shape="path", points=[[0, 0], [1024, 0], [1024, 128]],
                     widths=[128, 128, 768], heights=[0, 128, 256])
        d, z = distance(layer, np.array([768., 256.]), np.array([96., 96.]))
        self.assertAlmostEqual(d[0], np.hypot(256, 32) - 384)
        self.assertAlmostEqual(d[1], 32)
        self.assertEqual(z.tolist(), [96, 32])
        # The edge of a cone with radii 100 and 400, separated by 500.
        # A point on the outer tangent is on the boundary, even between nodes.
        d, _ = distance(dict(shape="path", points=[[0, 0], [500, 0]], widths=[200, 800]),
                        np.array([100.]), np.array([200.]))
        self.assertAlmostEqual(d[0], 0)

    def test_tapered_masks_match_plantings(self):
        bp = simple()
        area = dict(shape="path", points=[[-1408, 0], [1408, 0]], widths=[192, 1472])
        bp["layers"] = [dict(id="mask", op="block", **area),
                        dict(id="cover", op="scatter", kinds=["ZPsh"], spacing=154, **area)]
        t, _ = pipeline.compile_scene(bp)
        self.assertTrue(navigation.probe(t, -1152, 512)["walkable"])
        self.assertFalse(navigation.probe(t, 1152, 512)["walkable"])
        self.assertTrue(any(p["x"] > 800 and abs(p["y"]) > 380 for p in t["doodads"]))
        self.assertFalse(any(p["x"] < -800 and abs(p["y"]) > 380 for p in t["doodads"]))

    def test_widths_compatible_and_validated(self):
        bp = simple()
        layer = dict(id="track", op="road", shape="path", heights=[32, 48, 12],
                     points=[[-1400, 256], [0, 0], [1152, 1024]], width=480, smooth=True,
                     tile="Ldrt", shoulder="Lgrs", feather=128)
        bp["layers"] = [layer]
        original = pipeline.native_files(pipeline.compile_scene(bp)[0])
        layer["widths"] = [layer.pop("width")] * 3
        self.assertEqual(original, pipeline.native_files(pipeline.compile_scene(bp)[0]))
        for patch in [dict(width=100), dict(widths=[]), dict(widths=[32, 64]),
                      dict(widths=[480, 0, 480]), dict(widths=[True, 1, 1]),
                      dict(widths=[100, float("nan"), 100]), dict(widths="123"),
                      dict(heights="123"), dict(heights=None)]:
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, "track"):
                pipeline.compile_scene({**bp, "layers": [{**layer, **patch}]})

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
            self.assertEqual({k for k in bundle.namelist() if k.endswith(".png")},
                             {"terrain.png", "overview.png", "height.png", "slope.png",
                              "pathing.png", "perspective.png"})
            self.assertIn("map/war3map.w3e", bundle.namelist())
        bp["layers"] = [dict(id="stop", op="block")]
        with self.assertRaises(ValueError):
            server.respond(dict(blueprint=bp), export=True)

    def test_overview_uses_compiled_scene_without_changing_exports(self):
        bp = simple()
        bp["props"] = [dict(id="LTlt", at=[-900, 900]), dict(id="Karc", at=[720, 420], angle=90)]
        bp["layers"] = [dict(id="pool", op="water", level=0, depth=128, shape="ellipse",
                             center=[1024, -1024], size=[1024, 1024])]
        t, _ = pipeline.compile_scene(bp)
        files = pipeline.native_files(t)
        view = render.map_image(t, "overview", 256)
        self.assertEqual(view.size, (256, 256))
        self.assertEqual(view.tobytes(), render.map_image(t, "overview", 256).tobytes())
        self.assertNotEqual(view.tobytes(), render.map_image(t, "terrain", 256).tobytes())
        r, g, b = view.getpixel((192, 192))
        self.assertGreater(b, max(r, g), "the pond is in the southeast")
        self.assertEqual(files, pipeline.native_files(t))
        self.assertEqual(server.respond(dict(blueprint=bp, mode="overview"))[0], "application/json")
        with self.assertRaises(ValueError):
            server.respond(dict(blueprint=bp, mode="not-a-view"))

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

    def test_egret_bay_crossing_and_trails(self):
        from terrain_studio.sandbox import scene_files
        bp = json.loads((ROOT/"docs/terrain/blueprint_egret_bay.json").read_text(encoding="utf-8"))
        t, report = pipeline.compile_scene(bp)
        self.assertEqual(report["issues"], [])
        self.assertEqual((report["radius"], report["steep_props"]), (64, 0))
        self.assertEqual(len(bp["routes"]), 13)
        self.assertEqual(bp["separate"], [["harbor", "isle"]])
        self.assertTrue(navigation.probe(t, -1536, 2304)["walkable"])
        self.assertTrue(navigation.probe(t, -2048, 2304)["water"])
        self.assertTrue(navigation.probe(t, 512, 2816)["water"])
        # Count wet vertices only in the river valley, excluding sea and pools.
        def wet_column(x):
            south, north = -t["oy"]//TILE, (4480-t["oy"])//TILE
            return t["water"][south:north, (x-t["ox"])//TILE].sum()
        self.assertGreaterEqual(wet_column(512), 2*wet_column(-2048))
        script = scene_files(t)["map/war3map.j"]
        for view in bp["views"]:
            self.assertIn(f'"-{view}"'.encode(), script)

        lite, reduced = pipeline.compile_scene(pipeline.quality_profile(bp, True))
        self.assertEqual(reduced["issues"], [])
        self.assertLess(reduced["trees"], report["trees"])
        self.assertEqual(base.encode_w3e(t), base.encode_w3e(lite))

        # Reaching a waypoint does not prove the route depends on it. Remove
        # the actual crossing, then check for bypasses even for a point unit.
        cut = {**bp, "layers": [l for l in bp["layers"] if l["id"] != "白鹭堤"],
               "regions": [r for r in bp["regions"] if r["id"] != "ford"],
               "routes": [["harbor", "spring"], ["court", "moor"]],
               "separate": [["harbor", "court"]]}
        without, cut_report = pipeline.compile_scene(cut)
        self.assertEqual(cut_report["issues"], [])
        self.assertTrue(navigation.probe(without, -1536, 2304)["water"])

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
