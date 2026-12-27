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
sys.path.append(str(REPO_ROOT / "docs/py"))

from blp_cache import BlpCache  # noqa: E402
from mdx_parser import parse_mdx_bytes, parse_mdx_file, serialize_for_web  # noqa: E402
from render_preview import eval_node_matrices, blend_dx9_pixels, render_asset_sheet, render_skill_storyboard, render_vfx_sheet  # noqa: E402
from server import create_server  # noqa: E402
from skill_replay import SkillReplayClient, audit_skill_replay  # noqa: E402
from vfx_audit import audit_directory, audit_parsed_model  # noqa: E402


class TestArtReview(unittest.TestCase):
    def test_sections_interpolate_and_exclude_unused_vertices(self):
        from art_review import face_section
        g = dict(_vertsBytes=struct.pack("<12f", 0,-4,0, 0,4,0, 3,0,2, 1,99,1),
                 _indicesBytes=struct.pack("<3H", 0,1,2))
        self.assertEqual(face_section(g, 0)["width"], 8)
        self.assertEqual(face_section(g, 1)["width"], 4)
        self.assertEqual(face_section(g, 1)["frontX"], 1.5)
        with self.assertRaises(ValueError):
            face_section(g, 3)

    def test_rotation_peaks_are_clip_relative_and_sign_invariant(self):
        from art_review import motion_peaks
        track = dict(keys=[dict(t=t, v=v) for t, v in [
            (500, [0,0,0,1]), (520, [0,0,0,-1]), (530, [1,0,0,0])]])
        m = dict(globalSeqs=[], bones=[dict(name="hand", rot=track)])
        self.assertEqual(motion_peaks(m, (500, 520)), {})
        self.assertEqual(motion_peaks(m, (500, 530))["hand"]["ms"], [20,30])

    def test_layer_isolation_keeps_source_and_slots(self):
        from art_review import isolate
        m = dict(geosets=[1], emitters=[2], ribbons=[3], materials=[
            dict(layers=[dict(filterMode=i) for i in [2,4]]), dict(layers=[dict(filterMode=1)])])
        original = copy.deepcopy(m)
        glow = isolate(m, "glow")
        self.assertEqual(glow["materials"][1]["layers"], [])
        self.assertEqual(glow["materials"][0]["layers"], [dict(filterMode=4)])
        self.assertEqual(isolate(m, "base")["materials"][0]["layers"], [dict(filterMode=2)])
        self.assertFalse(glow["emitters"] or glow["ribbons"])
        self.assertEqual(isolate(m, "particles")["emitters"], [2])
        self.assertEqual(isolate(m, "ribbons")["ribbons"], [3])
        self.assertEqual(m, original)

    def test_skill_passes_keep_the_same_camera_and_recording(self):
        from contextlib import closing
        with closing(SkillReplayClient(RESOURCE_DIR)) as client:
            rec = client.record_skill("H007", "q")
        def render(select):
            im = render_skill_storyboard(rec, RESOURCE_DIR, BlpCache(RESOURCE_DIR),
                cell=128, frame_indices=[1], guides=False, effect_filter=select)
            return np.asarray(im)
        full = render(None)
        hidden = render(lambda path, model: None)
        self.assertEqual(full.shape, hidden.shape)
        self.assertFalse(np.array_equal(full, hidden))
        self.assertTrue(np.array_equal(render(lambda path, model: model), full))


class TestHawke(unittest.TestCase):
    def test_open_helm_and_shield_contact(self):
        from art_review import face_section, motion_peaks
        from preview_founders import record
        m = parse_mdx_file(RESOURCE_DIR/"aegis/models/SunBastion.mdx", RESOURCE_DIR)
        face, = [g for g in m["geosets"] if m["textures"][
            m["materials"][g["materialId"]]["layers"][0]["textureId"]]["path"].endswith("Visage.blp")]
        widths = [face_section(face, z)["width"] for z in (105.7, 104.3, 100.8, 99.4, 98)]
        np.testing.assert_allclose(widths, np.array([18.3, 18, 14.5, 12.1, 8.3])*.65, atol=.12)
        pivots = {b["name"]: b["pivot"] for b in m["bones"]}
        for joint, height in {"Pelvis":57,"ArmL":91,"HandL":52,"CalfL":32.5}.items():
            self.assertAlmostEqual(pivots[joint][2], height)
        self.assertLess(pivots["ArmL"][1]-pivots["ArmR"][1], 36)
        self.assertTrue({"Cape","TailL","TailR"} <= pivots.keys())
        sockets = record(m, 1)["posed"]
        for name in ("Attack - 1", "Attack - 2"):
            seq = next(s for s in m["seqs"] if s["name"] == name)
            peaks = motion_peaks(m, (seq["start"], seq["end"]))
            self.assertLess(peaks["Spine"]["ms"][0], peaks["LowerArmL"]["ms"][0])
            self.assertLess(peaks["LowerArmL"]["ms"][0], peaks["HemL"]["ms"][0])
            for ms in (220,285):
                pos = sockets[f"{name} +{ms}ms"]["Weapon Ref"]
                self.assertGreater(pos[0], sockets["Stand +0ms"]["Weapon Ref"][0]+10)
                self.assertGreater(pos[2], 40)

    def test_hawke_weight_transfer_keeps_planted_feet(self):
        m = parse_mdx_file(RESOURCE_DIR/"aegis/models/SunBastion.mdx", RESOURCE_DIR)
        ids = {b["name"]:b["objectId"] for b in m["bones"]}
        for seq in m["seqs"]:
            if not seq["name"].startswith(("Stand","Spell","Attack")):
                continue
            a, b = seq["start"], seq["end"]
            for t in range(a,b+1,10):
                mats = eval_node_matrices(m,t,(a,b))
                for foot,side in (("FootL",1),("FootR",-1)):
                    x,_,z,_ = mats[ids[foot]] @ [0,side*10,0,1]
                    self.assertAlmostEqual(x,7*side,delta=.35)
                    self.assertAlmostEqual(z,0,delta=.10)

    def test_hawke_particles_finish_before_release(self):
        times = {"BashAegisSeal":600, "AegisSeal":600, "AegisRend":600,
                 "SunCrash":700, "SunShatter":720, "SunMantle":2160,
                 "Bulwark":780, "Edict1":660, "Edict2":660, "Edict3":660}
        for name, lifetime in times.items():
            with self.subTest(model=name):
                m = parse_mdx_file(RESOURCE_DIR/f"founders/vfx/{name}.mdx", RESOURCE_DIR)
                self.assertTrue(m["texAnims"] and m["emitters"])
                self.assertLessEqual(m["seqs"][0]["end"], lifetime)
                for em in m["emitters"]:
                    last = max(k["t"] for k in em["tracks"]["KP2E"]["keys"] if k["v"]>0)
                    self.assertLess(last + em["lifespan"]*1000, m["seqs"][0]["end"])
                    self.assertEqual(em["segmentAlphas"][-1], 0)
                    self.assertTrue(em["squirt"])

    def test_hawke_terrain_and_attachments(self):
        from contextlib import closing
        cases = [("q","BashAegisSeal","SunCrash"), ("w","AegisSeal","Bulwark"),
                 ("e","AegisRend","SunShatter"), ("r","Edict1","SunMantle")]
        with closing(SkillReplayClient(RESOURCE_DIR)) as client:
            for slot, ground, air in cases:
                rec = client.record_skill("H004",slot,terrain_mode="slope",duration=4)
                records = [e for f in rec["frames"] for e in f["effects"]]
                floor = [e for e in records if Path(e["modelPath"]).stem == ground]
                airborne = [e for e in records if Path(e["modelPath"]).stem == air]
                self.assertTrue(floor and airborne)
                self.assertTrue(all(e.get("groundPlane") for e in floor))
                self.assertFalse(any(e.get("groundPlane") for e in airborne))
                self.assertEqual(len({e["id"] for e in airborne}),1)
                self.assertFalse(rec["telemetry"]["leakedEffects"])

    def test_hawke_combo_uses_real_casts(self):
        from contextlib import closing
        with closing(SkillReplayClient(RESOURCE_DIR)) as client:
            for mode in ("pack", "none"):
                rec = client.record_skill("H004", "eq", target_x=240, target_y=90,
                                          terrain_mode="slope", dummy_mode=mode)
                self.assertTrue(rec["castOk"])
                self.assertFalse(rec["audit"]["errors"] or rec["telemetry"]["leakedEffects"])
                models = set(Path(p).stem for p in rec["modelsUsed"])
                self.assertTrue({"AegisRend", "BashAegisSeal", "SunCrash", "SunShatter"} <= models)
                self.assertEqual("Daze" in models, mode == "pack")


class TestKestrel(unittest.TestCase):
    def test_ranger_native_draw_and_release(self):
        from add_astral_maiden_obj import W3A_PATH, W3U_PATH, parse_w3u, w3a_lib
        rows = parse_w3u(W3U_PATH.read_bytes())[1][1]
        unit = {m[0]:m[2] for row in rows if row["cust"]=="H007" for m in row["mods"]}
        self.assertTrue(unit["ua1m"].endswith("KestrelFlight.mdx"))
        self.assertEqual(unit["ua1z"],1200)
        self.assertAlmostEqual(unit["udp1"],.285)
        self.assertAlmostEqual(unit["ucpt"],.22)
        rows = w3a_lib.parse_w3a(W3A_PATH.read_bytes())[1][1]
        tip = next(m[4] for row in rows if row["cust"]=="A043" for m in row["mods"] if m[0]=="aub1")
        self.assertIn("贯穿",tip)
        model = parse_mdx_file(RESOURCE_DIR/"ranger/models/WindKestrel.mdx",RESOURCE_DIR)
        bones = {b["name"]:b for b in model["bones"]}
        self.assertTrue(4500 <= model["stats"]["triangles"] <= 6500)
        for seq in model["seqs"]:
            if not seq["name"].startswith("Attack"):
                continue
            lo,hi = seq["start"],seq["end"]
            def point(name,ms):
                bone = bones[name]
                mat = eval_node_matrices(model,lo+ms,(lo,hi))[bone["objectId"]]
                return (mat @ np.array([*bone["pivot"],1]))[:3]
            self.assertLess(np.linalg.norm(point("String",285)-point("HandR",285)),1.)
            self.assertGreater(np.linalg.norm(point("String",308)-point("String",285)),15.)
            self.assertLess(np.linalg.norm(point("Bow",285)-point("HandL",285)),.01)

    def test_ranger_ea(self):
        client = SkillReplayClient()
        self.addCleanup(client.close)
        for mode in ("pack","single","none"):
            rec = client.record_skill("H007","ea",terrain_mode="slope",dummy_mode=mode)
            self.assertEqual(rec["errors"]+rec["audit"]["issues"],[])
            self.assertEqual(rec["cameraDistance"],2380)
            caster = next(u for u in rec["frames"][0]["units"] if u["role"]=="caster")
            self.assertEqual((caster["modelScale"],caster["animAgeSec"]),(1.15,.22))
            events = rec["telemetry"]
            self.assertFalse(events["leakedEffects"])
            hits = [h["target"] for h in events["hitEvents"] if h["time"]>0]
            self.assertEqual(hits, ["dummy_3","dummy_2"] if mode=="pack" else [])
            shots = [a for a in events["castAreas"] if a["slot"]=="a"]
            self.assertEqual(len(shots),int(mode!="none"))
            if shots:
                self.assertEqual((shots[0]["reach"],shots[0]["halfWidth"],shots[0]["remaining"]),(1000,68,4))
                flight = [e["x"] for f in rec["frames"] for e in f["effects"]
                          if e["modelPath"].endswith("KestrelFlight.mdx")]
                self.assertGreater(flight[-1]-flight[0],300)
                self.assertIn("ranger/models/KestrelPierce.mdx",rec["modelsUsed"])

    def test_authored_mips_straight_alpha_and_wrap(self):
        from render_preview import _sample_texture, _terrain_rays, _build_camera
        cache = BlpCache(RESOURCE_DIR)
        for path in ["ranger/textures/KestrelCoat.blp","ranger/textures/KestrelLight.blp"]:
            levels = cache.mipmaps(path)
            wire = cache.texture_bytes(path)
            self.assertEqual(struct.unpack_from("<3I",wire),(*levels[0].shape[1::-1],len(levels)))
            self.assertEqual(levels[-1].shape,(1,1,4))
            self.assertEqual(len(wire),12+sum(level.size for level in levels))
        upper = np.array([[[1.,0.,0.,0.],[0.,0.,1.,1.]]])
        lower = np.array([[[0.,1.,0.,1.]]])
        def sample(wrap,du):
            return _sample_texture(((upper,lower),(wrap,False)),np.array([0.]),np.array([.5]),(du,0),(0,0))[0]
        np.testing.assert_allclose(sample(True,0),[.5,0,.5,.5])
        np.testing.assert_allclose(sample(False,0),[1,0,0,0])
        np.testing.assert_allclose(sample(True,1),[0,1,0,1])
        cam = _build_camera((0,-900,1300),(0,0,0),34,64,64)
        rays,z = _terrain_rays(cam,"slope")
        x,y,h = (cam["eye"]+rays*z[...,None]).transpose(2,0,1)
        np.testing.assert_allclose(h,np.clip(.09*(x-120)+.04*y,-48,64),atol=.001)

    def test_preview_track_isolation_and_fast_bursts(self):
        from software_eval import sample_quat, sample_scalar
        import shutil, subprocess
        track = {"keys":[{"t":500,"v":[1.,0.,0.,0.]}]}
        self.assertEqual(sample_quat(track,0,[],(0,400)),(0,0,0,1))
        self.assertEqual(sample_scalar({"keys":[{"t":501,"v":1}]},0,0,[],(0,400)),0)
        if not shutil.which("node"):
            self.skipTest("Node not available")
        js = (STUDIO_DIR/"web/mdx_scene.js").read_text("utf8") + """
import assert from 'node:assert/strict';
assert.deepEqual(sampleQuat({keys:[{t:500,v:[1,0,0,0]}]},0,[],0,400),[0,0,0,1]);
const rt = new MdxModelRuntime({geosets:[],nodes:[],seqs:[{start:0,end:500}],
  emitters:[{squirt:true,tracks:{KP2E:{keys:[{t:7,v:4},{t:8,v:0},{t:45,v:3},{t:46,v:0}]}}}]});
const scene = new SceneInstance(rt);
scene.step(.025);
assert.equal(scene.emitterStates[0].particles.length,4);
scene.step(.025);
assert.equal(scene.emitterStates[0].particles.length,7);
scene.seekTo(67);
assert.equal(scene.emitterStates[0].particles.length,7);
"""
        subprocess.run(["node","--input-type=module"],input=js,text=True,check=True)


class TestAssetWorkshop(unittest.TestCase):
    def test_summary_uses_same_chunk_counts_as_full_parser(self):
        from mdx_parser import MdxParseError, summarize_mdx
        for path in ("ranger/models/WindKestrel.mdx", "ranger/models/RangerGaleTrap.mdx",
                     "astral/models/AstralBeamRay.mdx"):
            raw = (RESOURCE_DIR / path).read_bytes()
            parsed = parse_mdx_bytes(raw, path)
            summary = summarize_mdx(raw)
            for key in ("triangles", "ribbons", "emitters"):
                self.assertEqual(summary[key], parsed["stats"][key])
            self.assertEqual(summary["sequences"], [s["name"] for s in parsed["seqs"]])
            self.assertEqual(summary["hasFilterMode3"], "3" in parsed["stats"]["filterModes"])
            with self.assertRaises(MdxParseError):
                summarize_mdx(raw[:-1])

    def test_palette_alpha_variants_jpeg_and_bad_mip(self):
        import war3_art_lib as art

        original = Image.new("RGBA", (8, 8), (41, 99, 203, 255))
        original.putalpha(Image.frombytes("L", original.size, bytes(range(0, 256, 4))))
        raw = bytearray(art.encode_blp1_paletted(original))
        for picture_type in (3, 4, 5):
            struct.pack_into("<I", raw, 20, picture_type)
            actual = art.decode_blp1_to_rgba(raw)
            self.assertEqual(actual.getchannel("A").tobytes(), original.getchannel("A").tobytes())
            self.assertEqual(actual.getpixel((3, 4))[:3], (41, 99, 203))
        opaque = art.decode_blp1_to_rgba(art.encode_blp1_paletted(original, include_alpha=False))
        self.assertEqual(opaque.getchannel("A").getextrema(), (255, 255))
        jpeg = art.decode_blp1_to_rgba(art.encode_blp1_jpeg(original, quality=95, has_alpha=True))
        self.assertLess(np.abs(np.asarray(jpeg, dtype=float) - np.asarray(original)).max(), 6)
        # A too-short declared mip must not silently read alpha out of the next one.
        struct.pack_into("<I", raw, 92, 64)
        with self.assertRaisesRegex(ValueError, "透明通道"):
            art.decode_blp1_to_rgba(raw)
        struct.pack_into("<I", raw, 8, 7)
        with self.assertRaises(art.UnsupportedBlpError):
            art.decode_blp1_to_rgba(raw)
        with self.assertRaises(ValueError):
            art.decode_blp1_to_rgba(b"BLP1")

    def test_texture_diagnosis_and_dependency_invalidation(self):
        import os
        import war3_art_lib as art
        from server import VfxStudioBackend

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            mpq = root / "mpq"
            mpq.mkdir()
            resources = root / "project"
            resources.mkdir()
            data = art.encode_blp1_paletted(Image.new("RGBA", (8, 8), (90, 105, 130, 255)))
            (mpq / "Native.blp").write_bytes(data)
            (resources / "Damaged.blp").write_bytes(b"BLP1")
            (resources / "Unknown.blp").write_bytes(b"BLP2")
            cache = BlpCache(resources, mpq, external_refs={"TExTures\\Unresolved.blp"})
            for path, expected in [
                ("native.blp", "native"), ("Textures/Unresolved.blp", "external"),
                ("absent.blp", "missing"), ("Damaged.blp", "corrupt"), ("Unknown.blp", "unsupported"),
            ]:
                self.assertEqual(cache.analyze_texture(path)["status"], expected)
            self.assertEqual(cache.analyze_texture("", 1)["status"], "replaceable")
            self.assertIsNone(cache.lookup("../mpq/Native.blp"))
            (resources / "test.mdx").write_bytes((RESOURCE_DIR / "astral/models/AstralBeamRay.mdx").read_bytes())
            backend = VfxStudioBackend(resources, mpq, root / "absent", root / "absent")
            self.addCleanup(backend.close)
            before = backend.get_model_payload("test.mdx")
            tex = before["model"]["textures"][0]
            self.assertEqual(tex["status"], "missing")
            target = resources / tex["path"].replace("\\", "/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            backend.blp_cache.refresh_index()
            added = backend.get_model_payload("test.mdx")
            self.assertEqual(added["model"]["textures"][0]["status"], "local")
            self.assertNotEqual(before["revision"], added["revision"])
            stamp = target.stat()
            # Simulate a tool replacing bytes but restoring both the size and mtime.
            target.write_bytes(b"XXXX" + data[4:])
            os.utime(target, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
            broken = backend.get_model_payload("test.mdx")
            self.assertNotEqual(added["revision"], broken["revision"])
            self.assertIn("TEX_CORRUPT", {i["code"] for i in broken["audit"]["issues"]})
            target.unlink()
            self.assertEqual(backend.get_model_mtime_stamp("test.mdx")["revision"], before["revision"])

    def test_library_full_mode_isolation_and_cvfx_index(self):
        from server import VfxStudioBackend

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            assets = root / "Extracted/assets"
            indexes = root / "Extracted/indexes"
            vault = root / "vault"
            for path in (assets, indexes, vault):
                path.mkdir(parents=True)
            (indexes / "curated_index.csv").write_text(
                "path,category,display_name\nwind_crease.mdx,effect,Wind\n", encoding="utf-8")
            (indexes / "cvfx_index.csv").write_text("path,textures\nother.cvfx,a.ctex\n", encoding="utf-8")
            (assets / "wind_crease.mdx").write_bytes((RESOURCE_DIR / "ranger/models/RangerGaleTrap.mdx").read_bytes())
            (assets / "wind_lance.mdx").write_bytes((RESOURCE_DIR / "ranger/models/RangerPierceBeam.mdx").read_bytes())
            (vault / "wind_crease.mdx").write_bytes((RESOURCE_DIR / "ranger/models/WindKestrel.mdx").read_bytes())
            (vault / "catalog.json").write_text(json.dumps({
                "assets": [{"path": "wind_crease.mdx", "name": "Wind", "category": "boss"}]
            }), encoding="utf-8")
            backend = VfxStudioBackend(root / "project", None, root / "Extracted", vault)
            self.addCleanup(backend.close)
            curated = backend.list_models()
            self.assertEqual(curated["counts"]["d7rsc"], 1)
            self.assertEqual(curated["counts"]["vault_boss_unit"], 1)
            self.assertEqual(len({m["sha256"] for m in curated["models"]}), 2)
            self.assertTrue(all(m["errors"] is None for m in curated["models"]))
            full = backend.list_models(full=True)
            self.assertEqual(full["counts"]["d7rsc"], 2)
            self.assertEqual(full["counts"]["cvfx"], 1)
            self.assertIn("d7rsc/wind_lance.mdx", [m["path"] for m in full["models"]])
            self.assertTrue(any(m["format"] == "CVFX" for m in full["models"]))
            for path in ("d7rsc/other.cvfx", "vault/../Extracted/assets/wind_crease.mdx"):
                with self.assertRaises((FileNotFoundError, ValueError)):
                    backend.get_model_payload(path)
            payload = backend.get_model_payload("vault/wind_crease.mdx")
            self.assertEqual(payload["model"]["assetType"], "hero")
            self.assertTrue(all(t["source"] == "vault" for t in payload["model"]["textures"]))
            inspected = backend.list_models()
            self.assertEqual(next(m["errors"] for m in inspected["models"] if m["source"] == "vault"),
                             payload["audit"]["errors"])

    def test_isolated_export_and_reference_only_assets(self):
        import io
        import zipfile
        from fitting_export import build_fit_archive
        from server import VfxStudioBackend

        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp)
            (local / "candidate.mdx").write_bytes((RESOURCE_DIR / "ranger/models/RangerGaleTrap.mdx").read_bytes())
            backend = VfxStudioBackend(RESOURCE_DIR, None, local / "unavailable", local)
            self.addCleanup(backend.close)
            request = {
                "schema": "vfx-studio.fit/1", "key": "H007:wq", "fit": {"effect": "vault/candidate.mdx"},
                "assets": [{"path": "ranger/models/RangerPierceBeam.mdx"},
                           {"path": "vault/candidate.mdx", "source": "project", "included": True}],
            }
            raw = build_fit_archive(backend, request)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                names = archive.namelist()
                self.assertIn("resource/ranger/models/WindKestrel_Portrait.mdx", names)
                self.assertIn("table/imp.ini", names)
                self.assertFalse(any("candidate.mdx" in n for n in names))
                manifest = json.loads(archive.read("fitting.json"))
                external = next(a for a in manifest["assets"] if a["path"].startswith("vault/"))
                self.assertFalse(external["included"])
                self.assertEqual(external["source"], "vault")
                self.assertTrue(external["dependencies"])
                for item in manifest["assets"]:
                    if item["included"]:
                        for t in item["dependencies"]:
                            if t["path"]:
                                self.assertIn("resource/" + t["path"].replace("\\", "/"), names)
            request["assets"][0]["sha256"] = "mismatch"
            with self.assertRaisesRegex(ValueError, "已变化"):
                build_fit_archive(backend, request)
            request["assets"][0] = {"path": "../candidate.mdx"}
            with self.assertRaises(ValueError):
                build_fit_archive(backend, request)

    def test_fit_replay_preserves_lua_hit_events_and_units(self):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("Node is optional for web preview unit tests")
        script = """
import assert from 'node:assert/strict';
const unit={role:'caster', anim:'attack', hp:50, x:18, modelPath:'hero.mdx'};
const fx={id:2,modelPath:'a.mdx',x:10};
const rec={dt:0.05, telemetry:{hitEvents:[{time:0.05,amount:494}]}, frames:
  [0,1,2,3].map(i=>({t:i*0.05, units:[unit], effects:i===1?[fx]:[]}))};
const before=JSON.stringify(rec);
const fit={track:'a.mdx',effect:'b.mdx',body:'c.mdx',animation:'Spell Two',
           anchor:'event',scale:0.5,yaw:180,height:20,startMs:100,endMs:200};
const out=fitReplay(rec,fit);
assert.equal(JSON.stringify(rec),before);
assert.equal(out.telemetry,rec.telemetry);
assert.deepEqual(out.frames.map(f=>f.effects.length),[0,0,1,1]);
assert.equal(out.frames[2].effects[0].modelPath,'b.mdx');
assert.equal(out.frames[2].units[0].anim,'Spell Two');
assert.equal(out.frames[2].units[0].hp,50);
const m=[1,0,0,0,0,1,0,0,0,0,1,0,10,11,12,1];
const preview=fitMatrix(m,fit);
assert.equal(preview[0],-0.5);
assert.equal(preview[14],32);
assert.equal(m[14],12);
const cross={slot:'w',phase:'impact',x:11,y:22,radius:450,halfWidth:65,yaw:0};
const crossShape=areaOutlines('H014',cross)[0];
assert.equal(crossShape.length,12);
assert.deepEqual(crossShape[0],[-439,-43]);
assert.deepEqual(crossShape[5],[461,-43]);
assert.deepEqual(areaOutlines('H014',{...cross,phase:'cast'}),[]);
const sector=areaOutlines('H015',{slot:'q',fromX:10,fromY:5,reach:280,yaw:90,halfAngle:55})[0];
assert.deepEqual(sector[0],[10,5]);
assert.ok(Math.abs(sector[25][1]-285)<0.001);
const [rect,burst]=areaOutlines('H007',{slot:'q',fromX:0,fromY:0,reach:920,halfWidth:92,
                                       yaw:0,x:210,y:0,radius:260});
assert.deepEqual(rect[2],[920,92]);
assert.deepEqual(burst[0],[470,0]);
assert.ok(Math.abs(terrainHeight('slope',0,0)+10.8)<0.0001);
assert.equal(terrainHeight('slope',3000,0),64);
assert.equal(terrainHeight('slope',-3000,0),-48);
assert.equal(groundStrip().length,24);
assert.deepEqual(terrainIntersection('flat',[0,0,100],[1,0,-1]),[100,0]);
assert.deepEqual(terrainIntersection('slope',[120,0,100],[0,0,-1]),[120,0]);
assert.deepEqual(terrainIntersection('slope',[3000,0,100],[1,0,-1]),[3036,0]);
assert.equal(terrainIntersection('slope',[120,0,100],[0,0,1]),null);
const q = {heroId:'H015',slot:'q'};
const saved = {schema:'vfx-studio.fit/1',key:'H015:q',notes:{reference:'my note',adaptation:''}};
assert.equal(notesFor(q,saved).reference,'my note');
assert.equal(notesFor(q,saved).adaptation,'');
assert.ok(notesFor(q,saved).pending.length);
assert.ok(notesFor({heroId:'H015',slot:'e'},saved).reference.includes('风之伤'));
assert.ok(!notesFor({heroId:'H011',slot:'q'},saved).reference.includes('惊龙破空'));
assert.ok(notesFor({heroId:'H012',slot:'re'},saved).reference.includes('taptap.cn'));
assert.ok(notesFor({heroId:'H013',slot:'q'},saved).reference.includes('T14-B'));
assert.ok(notesFor({heroId:'H014',slot:'qre'},saved).reference.includes('T14-C'));
assert.deepEqual(saved.notes,{reference:'my note',adaptation:''});
"""
        source = "\n".join((STUDIO_DIR / "web" / filename).read_text(encoding="utf-8")
                           for filename in ("fit_replay.js", "skill_notes.js"))
        proc = subprocess.run([node, "--input-type=module", "-"], input=source + script,
                              capture_output=True, timeout=15, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)


class TestMdxParserAndColors(unittest.TestCase):
    def test_infall_has_depth_and_separate_response(self):
        """W keeps its contact radius while the curved streams and chips contract."""
        from software_eval import skin_geoset, sample_scalar

        model = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralInfall.mdx", RESOURCE_DIR)
        parts = {b["name"]: model["geosets"][b["geosetId"]] for b in model["bones"]}
        span = (0, model["seqs"][0]["end"])

        def pose(part, t):
            return skin_geoset(parts["Nebula_" + part], eval_node_matrices(model, t, span))[0]

        radius = lambda xyz: np.hypot(xyz[:, 0], xyz[:, 1])
        for t in (0, 148, 350):
            self.assertAlmostEqual(float(np.mean(radius(pose("Perimeter", t)))), 196, delta=2)
        # A single XY plane or a uniform scale of the entire model must fail.
        strands = pose("BentLight", 148)
        self.assertGreater(np.ptp(strands[:, 2]), 68)
        self.assertGreaterEqual(len(parts["Nebula_BentLight"]["matrixGroups"]), 3)
        self.assertLess(np.mean(radius(pose("Sundust", 350))),
                        .3 * np.mean(radius(pose("Sundust", 148))))
        for layer in model["geosetAnims"]:
            self.assertEqual(sample_scalar(layer["kgao"], span[1], 1, [], span), 0)

    def test_pojun_particle_layers(self):
        cache = BlpCache(RESOURCE_DIR)
        folder = RESOURCE_DIR / "warlord/forge"
        models = {p.stem: parse_mdx_file(p, RESOURCE_DIR) for p in folder.glob("*.mdx")}
        for name, model in models.items():
            with self.subTest(name=name):
                report = audit_parsed_model(model, cache, strict_vfx=True, resource_root=RESOURCE_DIR)
                self.assertEqual((report["errors"], report["warnings"]), (0, 0), report["issues"])
                end = model["seqs"][0]["end"]
                for em in model["emitters"]:
                    self.assertTrue(em["squirt"])
                    burst, = [k for k in em["tracks"]["KP2E"]["keys"] if k["v"] > 0]
                    self.assertLessEqual(burst["t"] + 1000*em["lifespan"], end + .01)
                    self.assertEqual(em["segmentAlphas"][-1], 0)
                    if em["rows"] > 1:
                        self.assertEqual((em["rows"], em["cols"]), (4, 4))
                        self.assertEqual(em["headUv"][:2] + em["headDecayUv"][:2], [0, 7, 8, 15])
        for name in ("SunRend", "Earthfall", "SkyRuin"):
            model = models[name]
            self.assertGreaterEqual(len(model["texAnims"]), 2)
            layers = {e["name"]: e for e in model["emitters"]}
            self.assertEqual(layers["Dust"]["filterMode"], 0)
            self.assertEqual(layers["Heated dust"]["filterMode"], 1)
            self.assertGreater(layers["Dust"]["lifespan"], layers["Flash"]["lifespan"])
            self.assertEqual(layers["Ejecta"]["headOrTail"], 1)
            self.assertLess(layers["Flash"]["segmentScaling"][-1], layers["Flash"]["segmentScaling"][0])
            if name != "SunRend":
                self.assertGreater(layers["Debris"]["gravity"], layers["Ejecta"]["gravity"])
                self.assertGreater(layers["Debris"]["lifespan"], layers["Ejecta"]["lifespan"])
                self.assertEqual(layers["Debris"]["filterMode"], 0)
        for name in ("Grasp", "Rupture", "BloodNova", "SunRend", "SkyRuin"):
            model = models[name]
            self.assertGreaterEqual(len(model["texAnims"]), 2)
            pull = name == "Grasp"
            bone = next(b for b in model["bones"] if b["name"] == ("Undertow" if pull else "Shock"))
            radii = [k["v"][0] for k in bone["scl"]["keys"]]
            if pull:
                self.assertAlmostEqual(radii[2], .35)
                self.assertEqual(radii, sorted(radii, reverse=True))
            else:
                self.assertGreater(max(radii), 2*radii[0])
        peaks = [max(b["scl"]["keys"], key=lambda k: k["v"][2])["t"]
                 for b in models["SkyRuin"]["bones"] if b["name"].startswith("Mantle")]
        self.assertEqual(len(peaks), 3)
        self.assertTrue(peaks[0] < peaks[1] < peaks[2])
        self.assertTrue(any(e["rows"] == 4 for e in models["BloodAegis"]["emitters"]))
        self.assertFalse(models["Rupture"]["emitters"], "no inward streaks without a pull")
        self.assertTrue(models["Grasp"]["emitters"])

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
        # The optimizer reorders vertices. Measure each sword in its own bind frame.
        swords = [b for b in lotus["bones"] if b["name"].startswith(("MainSword","FlySword"))]
        # The only baked blade is the one in the hand. Both escorts are real,
        # independently transformed MDX meshes and must disappear when fired.
        self.assertEqual([b["name"] for b in swords], ["MainSword"])
        for escort in ("AzureJian", "DawnJian"):
            m = load(escort)
            steel = vertices(m["geosets"][0])
            self.assertGreater(len(steel),100)
            self.assertGreaterEqual(np.ptp(steel[:,0]),93)
            self.assertGreater(np.ptp(steel[:,1]),6)
            self.assertGreater(np.ptp(steel[:,2]),24)
            self.assertEqual(m["seqs"][0]["name"], "Stand")
        for bone in swords:
            points = []
            for g in lotus["geosets"]:
                groups = np.frombuffer(g["_vgroupsBytes"], np.uint8)
                for i, ids in enumerate(g["matrixGroups"]):
                    if list(ids) == [bone["objectId"]]:
                        # Enamel island 4 carries the steel, separate from the hilt.
                        uv = np.frombuffer(g["_uvsBytes"], "<f4").reshape(-1, 2)
                        steel = (uv[:,0] < .25) & (uv[:,1] > .25) & (uv[:,1] < .5)
                        points.extend(vertices(g)[(groups == i) & steel])
            local = np.array(points) - bone["pivot"]
            tip = local[np.linalg.norm(local,axis=1).argmax()]
            length = np.linalg.norm(tip)
            self.assertGreater(length, 50)
            depth = local @ (tip / length)
            widths = []
            for dist in (9, .42*length, .72*length, .89*length):
                ring = local[abs(depth-dist) < .05]
                self.assertGreaterEqual(len(ring), 4)
                widths.append(np.linalg.norm(ring[:,None]-ring,axis=2).max())
            self.assertTrue(.05 < widths[0]/length < .075)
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

    def test_shunguang_field_contrast(self) -> None:
        from render_preview import render_model_frame
        cache = BlpCache(RESOURCE_DIR)
        # Check the composited field, including overlapping meshes. A material
        # inspection alone cannot catch a solid fan sampling a dark atlas texel.
        for asset, frames in (("MirrorVerdict", (288, 768, 1248)), ("SpiralRain", (450, 535))):
            model = parse_mdx_file(RESOURCE_DIR / f"shunguang/models/{asset}.mdx", RESOURCE_DIR)
            for ms in frames:
                with self.subTest(asset=asset, ms=ms):
                    frame = render_model_frame(model, cache, ms, width=170, height=170,
                        seq_range=(0, model["seqs"][0]["end"]), ground="grass")
                    rgb = np.asarray(frame)
                    self.assertLess(np.mean(rgb.max(axis=2) < 32), .003)
                    self.assertGreater(np.count_nonzero(rgb[:,:,2] > 160), 25)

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

    def test_character_uv_islands(self) -> None:
        # Validate the exported, triangulated UVs, including both seams.
        def check(mesh, axes):
            uv = np.frombuffer(mesh["_uvsBytes"], dtype="<f4").reshape(-1,2)
            triangles = np.frombuffer(mesh["_indicesBytes"], dtype="<u2").reshape(-1,3)
            self.assertTrue(np.all((uv >= .006) & (uv <= .994)))
            for axis in axes:
                values = uv[triangles,axis]
                self.assertTrue(((values.max(axis=1)<.495) | (values.min(axis=1)>.505)).all())
            return uv

        astra = parse_mdx_file(RESOURCE_DIR/"astra/models/AstraDragon.mdx", RESOURCE_DIR)
        parts = {g["materialId"]:g for g in astra["geosets"]}
        def bones(g):
            return {i for k in set(g["_vgroupsBytes"]) for i in g["matrixGroups"][k]}
        self.assertEqual(bones(parts[1]), {18,19,20,21,22})  # Back.blp only on tail
        self.assertEqual(bones(parts[6]), {4,5,17})
        self.assertGreater(parts[6]["triangleCount"], 1800)
        hair = astra["materials"][6]["layers"][0]["textureId"]
        self.assertTrue(astra["textures"][hair]["path"].endswith("SilverLocks.blp"))
        check(parts[6], ())
        check(parts[7], (0,))

        # A valid UV layout cannot catch a contaminated source image. Check
        # decoded BLP pixels, using the old panel as a positive skin control.
        cache = BlpCache(RESOURCE_DIR)
        def rgb(path):
            image = cache.resolve(path, replaceable_id=0)[0]
            return np.asarray(image.convert("RGB"),dtype=np.int16).transpose(2,0,1)
        def flesh(path):
            r,g,b = rgb(path)
            return np.count_nonzero((r>220) & (r-g>18) & (r-b>7))
        self.assertGreater(flesh("astra/textures/Back.blp"), 500)
        self.assertLess(flesh(astra["textures"][hair]["path"]), 32)

    def test_shunguang_d7rs_contract(self) -> None:
        from software_eval import skin_geoset
        folder = RESOURCE_DIR / "shunguang/models"
        imports = (REPO_ROOT/"map/table/imp.ini").read_text("utf-8").replace("\\\\", "/")
        used = set()
        for stem, max_kib in (("YeShunguang", 376), ("YeShunguang_Portrait", 448), ("SwordEcho", 240)):
            path = folder / (stem+".mdx")
            m = parse_mdx_file(path, RESOURCE_DIR)
            self.assertEqual((m["version"], m["boundsErrors"]), (800, []))
            self.assertNotIn(b"war3mapimported", path.read_bytes().lower())
            self.assertLessEqual(len(m["nodesById"]), 64)
            self.assertLess(m["fileSize"], max_kib*1024)
            self.assertIn(path.relative_to(RESOURCE_DIR).as_posix(), imports)
            for tex in m["textures"]:
                rel = tex["path"].replace("\\","/")
                self.assertRegex(rel, r"^shunguang/textures/D7_\w+\.blp$")
                self.assertIn(rel, imports)
                self.assertEqual((RESOURCE_DIR/rel).read_bytes()[:4], b"BLP1")
                used.add(rel)
            for g in m["geosets"]:
                self.assertLessEqual(len(g["matrixGroups"]), 255)
                self.assertTrue(all(1 <= len(w) <= 4 for w in g["matrixGroups"]))
                uv = np.frombuffer(g["_uvsBytes"], "<f4").reshape(-1,2)
                self.assertTrue(((uv >= 0) & (uv <= 1)).all())
                tri = np.frombuffer(g["_indicesBytes"], "<u2").reshape(-1,3)
                p = np.frombuffer(g["_vertsBytes"], "<f4").reshape(-1,3)
                a,b,c = p[tri].transpose(1,0,2)
                self.assertTrue((np.linalg.norm(np.cross(b-a,c-a),axis=1) > 1e-6).all())
                self.assertTrue((p >= g["minExtent"]).all() and (p <= g["maxExtent"]).all())
            # The parser's boundsErrors checks indices. Also exercise animated
            # geometry against the actual MODL / SEQS / GEOS extents and radii.
            for s in m["seqs"]:
                lo, hi = s["start"], s["end"]
                for t in (lo, (lo+hi)//2, hi):
                    matrices = eval_node_matrices(m,t,(lo,hi))
                    for g in m["geosets"]:
                        p = skin_geoset(g, matrices)[0]
                        mn, mx, r = p.min(0), p.max(0), np.linalg.norm(p,axis=1).max()
                        for bound in (m["model"], s, g):
                            self.assertTrue((mn >= bound["minExtent"]).all() and
                                            (mx <= bound["maxExtent"]).all() and
                                            r <= bound["boundsRadius"], (stem,s["name"],g["id"],t))
        self.assertEqual(used, {p.relative_to(RESOURCE_DIR).as_posix()
                                for p in (folder.parent/"textures").glob("D7_*.blp")})
        hero = parse_mdx_file(folder/"YeShunguang.mdx", RESOURCE_DIR)
        self.assertTrue(4500 <= hero["stats"]["triangles"] <= 6500)
        attachments = {a["name"]:hero["nodesById"][a["parentId"]]["name"] for a in hero["attachments"]}
        self.assertEqual(attachments, {"Origin Ref":"Root","Chest Ref":"Chest","Head Ref":"Head",
                                       "Overhead Ref":"Head","Weapon Ref":"WristR",
                                       "Hand Left Ref":"LowerArmL","Hand Right Ref":"LowerArmR"})
        sphere, = hero["collisions"]
        self.assertEqual(sphere["shapeName"], "Sphere")
        self.assertTrue(40 <= sphere["radius"] <= 55 and 55 <= sphere["verts"][0][2] <= 70)

    def test_shunguang_leg_profiles(self) -> None:
        from software_eval import skin_geoset
        hero = parse_mdx_file(RESOURCE_DIR/"shunguang/models/YeShunguang.mdx", RESOURCE_DIR)
        legs, = [g for g in hero["geosets"] if self.sg_texture(hero,g)=="Leg_D"]
        p = np.frombuffer(legs["_vertsBytes"],dtype="<f4").reshape(-1,3)
        for sign in (-1,1):
            def section(z):
                band = p[(p[:,1]*sign>0) & (p[:,0]>-10) & (abs(p[:,2]-z)<2.5)]
                self.assertGreaterEqual(len(band),12)
                return np.ptp(band[:,:2],axis=0)
            depth,width = section(57)
            knee = section(40)[1]
            self.assertTrue(9 < width < 10.4 and 9.7 < depth < 11.8)
            self.assertTrue(6 < knee < 7 and 1.35 < width/knee < 1.6)
        for seq in (s for s in hero["seqs"] if s["name"] in ("Stand","Stand Alternate")):
            for t in np.linspace(seq["start"],seq["end"],13):
                mats = eval_node_matrices(hero,t,(seq["start"],seq["end"]))
                feet = skin_geoset(legs,mats)[0]
                self.assertAlmostEqual(float(feet[:,2].min()),0,delta=.45)
                for a in hero["attachments"]:
                    if a["name"].startswith("Hand "):
                        hand = mats[a["objectId"]] @ [*a["pivot"],1]
                        self.assertGreater(abs(hand[1]),14, "hand intersects thigh")

    @staticmethod
    def sg_texture(m,g):
        tid = m["materials"][g["materialId"]]["layers"][0]["textureId"]
        return m["textures"][tid]["path"].split("D7_")[-1].removesuffix(".blp")

    def test_shunguang_alternate_textures(self) -> None:
        from software_eval import sample_scalar, skin_geoset
        hero = parse_mdx_file(RESOURCE_DIR / "shunguang/models/YeShunguang.mdx", RESOURCE_DIR)
        clips = {s["name"]:s for s in hero["seqs"]}
        base = ("Stand","Stand Ready","Walk","Attack - 1","Attack - 2","Attack Slam","Spell",
                "Spell Throw","Spell Channel","Spell Slam","Death","Dissipate","Decay")
        self.assertEqual(set(clips),set(base) | {name.replace(" - "," Alternate - ") if " - " in name
                                                 else name+" Alternate" for name in base})
        spans = sorted((s["start"],s["end"]) for s in clips.values())
        self.assertTrue(all(a < b < c for (a,b),(c,_) in zip(spans,spans[1:])))
        swaps = {"Body_D":"Body_Pro_D","Face_D":"Face_DPro","Leg_D":"Leg_Pro_D","Hair_D":"Hair_Pro_D"}
        observed = set()
        for g in hero["geosets"]:
            layer, = hero["materials"][g["materialId"]]["layers"]
            self.assertEqual(layer["shadingFlags"] & 0x31, 0x31)
            if not layer["kmtf"]:
                continue
            key = self.sg_texture(hero,g)
            observed.add(key)
            self.assertEqual(layer["kmtf"]["lineType"],0)
            keys = {k["t"]:k["v"] for k in layer["kmtf"]["keys"]}
            for name,s in clips.items():
                for t in (s["start"],s["end"]):
                    expected = swaps[key] if "Alternate" in name else key
                    self.assertTrue(hero["textures"][keys[t]]["path"].endswith("D7_"+expected+".blp"))
        self.assertEqual(observed,set(swaps))
        for name,s in clips.items():
            lo,hi = s["start"],s["end"]
            alt = "Alternate" in name
            for t in (lo,(lo+hi)//2,hi):
                mats = eval_node_matrices(hero,t,(lo,hi))
                if not name.startswith(("Death","Dissipate","Decay")):
                    np.testing.assert_allclose(mats[0], np.eye(4), atol=1e-5)
                visible = []
                for ga in hero["geosetAnims"]:
                    alpha = sample_scalar(ga["kgao"],t,1,[],(lo,hi))
                    if alpha > 0:
                        visible.append(hero["geosets"][ga["geosetId"]])
                if t==hi and name.startswith(("Dissipate","Decay")):
                    self.assertEqual(visible,[])
                    continue
                exclusive = {self.sg_texture(hero,g) for g in visible
                             if not hero["materials"][g["materialId"]]["layers"][0]["kmtf"]}
                self.assertEqual({"Hair_Pro_D","Hair_TX","Body_Pro_D"} & exclusive,
                                 {"Hair_Pro_D","Hair_TX","Body_Pro_D"} if alt else set())
                # The long brown locks and the white fan must never overlap.
                self.assertEqual(any(self.sg_texture(hero,g)=="Hair_D" and
                                     g["triangleCount"] > 700 for g in visible), not alt)
                if name in ("Stand","Stand Alternate"):
                    points = np.vstack([skin_geoset(g,mats)[0] for g in visible])
                    self.assertTrue(120 <= points[:,2].max() <= 135)
                    self.assertAlmostEqual(float(points[:,2].min()),0,delta=.45)

    def test_shunguang_face_and_portrait_pixels(self) -> None:
        from render_preview import render_model_frame
        cache = BlpCache(RESOURCE_DIR)
        folder = RESOURCE_DIR / "shunguang/models"
        hero = parse_mdx_file(folder/"YeShunguang.mdx", RESOURCE_DIR)
        portrait = parse_mdx_file(folder/"YeShunguang_Portrait.mdx", RESOURCE_DIR)
        cam, = portrait["cameras"]
        self.assertTrue(0 < cam["nearClip"] < 10 < 200 < cam["farClip"])
        self.assertTrue(25 < cam["fovDeg"] < 38 and cam["position"][0] > 65)
        self.assertTrue(106 < cam["target"][2] < 112 and abs(cam["target"][1]) < 2)
        self.assertGreater(sum(g["triangleCount"] for g in portrait["geosets"]
                               if self.sg_texture(portrait,g)=="Face_D"), 3600)
        hero["cameras"] = [dict(position=(78,-2,114),target=(0,0,109),fovDeg=32,nearClip=4,farClip=500)]
        hair = {}
        for m,name in [(hero,"Stand"),(hero,"Stand Alternate"),(portrait,"Portrait"),(portrait,"Portrait Talk")]:
            s = next(s for s in m["seqs"] if s["name"]==name)
            lo,hi = s["start"],s["end"]
            t = (lo+hi)//2 if name.endswith("Talk") else lo
            im = render_model_frame(m,cache,t,seq_range=(lo,hi),width=256,height=256,
                                    ground="black",camera_preset="cams")
            rgb = np.asarray(im.convert("RGB"),dtype=np.int16)
            hair[name] = rgb[46:84,109:147].mean()
            r,g,b = rgb.transpose(2,0,1)
            iris = (r>120) & (r-g>60) & (r-b>50)
            for x in (94,133):
                self.assertGreater(iris[94:122,x:x+29].sum(),30,name)
            self.assertGreater(rgb[118:135,115:141].mean(),190)
            self.assertLess((rgb[93:141,108:148].max(2)<32).sum(),35)
            self.assertTrue(24000 < (rgb.max(2)>40).sum() < 41000)
            self.assertLess(rgb[:4].max(),30)
        self.assertGreater(hair["Stand Alternate"] - hair["Stand"],70)
        self.assertLess(abs(hair["Stand"] - hair["Portrait"]),18)

        # Test the visible leg marking, including its actual side. Sampling
        # atlas halves alone cannot distinguish the thigh from the trim.
        hero["cameras"] = [dict(position=(410,0,66),target=(0,0,63),fovDeg=22,nearClip=4,farClip=1000)]
        for name in ("Stand", "Stand Alternate"):
            s = next(s for s in hero["seqs"] if s["name"]==name)
            im = render_model_frame(hero,cache,s["start"],seq_range=(s["start"],s["end"]),
                                    width=384,height=384,ground="black",camera_preset="cams")
            r,g,b = np.asarray(im.convert("RGB"),dtype=np.int16).transpose(2,0,1)
            red = (r>130) & (r-g>60) & (r-b>50)
            self.assertGreater(red[187:215,207:228].sum(),140)
            self.assertLess(red[187:215,156:177].sum(),60)
            stocking = red[218:296,207:228].sum()
            if name=="Stand":
                self.assertLess(stocking,25)
            else:
                self.assertGreater(stocking,700)

    def test_shunguang_pose_landmarks(self) -> None:
        hero = parse_mdx_file(RESOURCE_DIR/"shunguang/models/YeShunguang.mdx", RESOURCE_DIR)
        bones = {b["name"]: b["objectId"] for b in hero["bones"]}
        seq = {s["name"]:s for s in hero["seqs"]}
        def matrices(name,t):
            lo,hi = seq[name]["start"],seq[name]["end"]
            self.assertLessEqual(lo+t,hi)
            return eval_node_matrices(hero,lo+t,(lo,hi))
        blade, = [g for g in hero["geosets"] if self.sg_texture(hero,g)=="Weapon_Map2_D"]
        self.assertEqual(blade["matrixGroups"],[[bones["WristR"]]])
        mesh = np.frombuffer(blade["_vertsBytes"],"<f4").reshape(-1,3)
        tip = mesh[mesh[:,0].argmax()]
        def point(name,t,part="WristR",p=tip):
            return (matrices(name,t)[bones[part]] @ [*p,1])[:3]
        for suffix in (""," Alternate"):
            for idx in ("1","2"):
                clip = "Attack"+suffix+" - "+idx
                self.assertGreater(np.linalg.norm(point(clip,285)-point(clip,156)),65)
            q,w,e = (name+suffix for name in ("Attack Slam","Spell","Spell Throw"))
            self.assertLess(point(q,146)[1], -55)
            self.assertGreater(point(q,220)[0], 90)
            self.assertGreater(point(q,320)[1], 50)
            self.assertLess(point(q,463)[1], -55)
            self.assertLess(point(w,321)[1], -65)
            hand = next(a["pivot"] for a in hero["attachments"] if a["name"]=="Hand Left Ref")
            def palm(t):
                return point(e,t,"LowerArmL",hand)[2]
            self.assertGreater(palm(550)-palm(670),40)
            r = "Spell Slam"+suffix
            self.assertGreater(point(r,684)[2]-point(r,950)[2],135)
            for clip in (e,r):
                for t in (0,230,450,990,seq[clip]["duration"]):
                    np.testing.assert_allclose(matrices(clip,t)[0],np.eye(4),atol=1e-5)
            a,b = matrices("Spell Channel"+suffix,420),matrices(r,0)
            for i in bones.values():
                np.testing.assert_allclose(a[i],b[i],atol=1e-4)
            # Sample real contact vertices in world space, including native move speed.
            from software_eval import skin_geoset
            leg, = [g for g in hero["geosets"] if self.sg_texture(hero,g)=="Leg_D"]
            p = np.frombuffer(leg["_vertsBytes"],"<f4").reshape(-1,3)
            for side,offset in (("L",0),("R",280)):
                mask = np.array([bones["Ankle"+side] in leg["matrixGroups"][i]
                                 for i in leg["vgroups"]]) & (p[:,2]<.5)
                self.assertGreater(mask.sum(),12)
                sole = np.array([skin_geoset(leg,matrices("Walk"+suffix,t+offset))[0][mask]
                                 + [t*.320/1.15,0,0] for t in range(0,176,35)])
                self.assertLess(np.ptp(sole,axis=0).max(),1.6)
                self.assertLess(np.abs(sole[:,:,2]).max(),1.0)

    def test_shunguang_secondary_motion_and_echo(self) -> None:
        folder = RESOURCE_DIR / "shunguang/models"
        hero = parse_mdx_file(folder/"YeShunguang.mdx", RESOURCE_DIR)
        echo = parse_mdx_file(folder/"SwordEcho.mdx", RESOURCE_DIR)
        # Only the normal form participates in W's two crossing echoes.
        base = [g for g in hero["geosets"] if self.sg_texture(hero,g)
                not in ("Hair_Pro_D","Hair_TX","Body_Pro_D")]
        self.assertEqual(len(base),len(echo["geosets"]))
        for g,h in zip(base,echo["geosets"]):
            self.assertEqual(self.sg_texture(hero,g),self.sg_texture(echo,h))
            for field in ("_vertsBytes","_indicesBytes","_uvsBytes","_vgroupsBytes","matrixGroups"):
                self.assertTrue(g[field]==h[field],field)
        self.assertEqual([s["name"] for s in echo["seqs"]],["Birth","Death"])
        self.assertTrue(all(m["layers"][0]["filterMode"]==2 for m in echo["materials"]))
        for a in echo["geosetAnims"]:
            curve = {k["t"]:k["v"] for k in a["kgao"]["keys"]}
            self.assertGreater(curve[55],.9)
            self.assertEqual(curve[420],0)
        bones = {b["name"]:b["objectId"] for b in hero["bones"]}
        for seq in (s for s in hero["seqs"] if s["name"].startswith("Walk")):
            lo, hi = seq["start"], seq["end"]
            frames = [eval_node_matrices(hero, t, (lo,hi)) for t in [lo,lo+250,hi]]
            for name in ("PlumeTip","RibbonR","RibbonL","Locks","Hem"):
                i = bones[name]
                self.assertTrue(any(i in row for g in base for row in g["matrixGroups"]))
                np.testing.assert_allclose(frames[0][i],frames[2][i],atol=1e-4)
                self.assertFalse(np.allclose(frames[0][i],frames[1][i]))

    def test_dafeiyu_maelstrom_pull_crest_and_fade(self):
        from software_eval import sample_scalar

        m = parse_mdx_file(RESOURCE_DIR / "dafeiyu/models/WhaleMaelstrom.mdx", RESOURCE_DIR)
        birth = m["seqs"][0]
        self.assertEqual((birth["name"], birth["end"], birth["nonLooping"]), ("Birth", 1320, True))
        self.assertEqual(set(m["stats"]["filterModes"]), {"2", "4"})
        span = (0, birth["end"])
        nodes = {b["name"]: b["objectId"] for b in m["bones"]}

        def scale(name, ms, axis=0):
            mat = eval_node_matrices(m, ms, span)[nodes[name]]
            return np.linalg.norm(mat[:3, axis])

        self.assertAlmostEqual(scale("Root", 395), 1)
        self.assertGreater(scale("Undertow", 125), .95)
        self.assertLess(scale("Undertow", 395), .35)
        self.assertLess(scale("Crown", 420, 2), .4)
        self.assertGreater(scale("Crown", 600, 2), .95)
        self.assertLess(scale("BreakingWave", 420), .2)
        self.assertGreater(scale("BreakingWave", 835), .95)

        tracks = {a["geosetId"]: a["kgao"] for a in m["geosetAnims"]}
        def peak(name, ms):
            return max(sample_scalar(tracks[g["id"]], ms, 1, [], span)
                       for g in m["geosets"] if g["matrixGroups"] == [[nodes[name]]])
        self.assertEqual(peak("BreakingWave", 419), 0)
        self.assertEqual(peak("Undertow", 650), 0)
        self.assertGreater(peak("BreakingWave", 790), .7)
        for track in tracks.values():
            self.assertEqual(sample_scalar(track, birth["end"], 1, [], span), 0)
        for emitter in m["emitters"]:
            keys = emitter["tracks"]["KP2E"]["keys"]
            last = max(i for i, key in enumerate(keys) if key["v"] > 0)
            self.assertLessEqual(keys[last+1]["t"] + 1000*emitter["lifespan"], birth["end"])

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

    def test_dragon_volume_and_lifetime(self):
        # Timed MDX lifetimes from playDragonKnight, including the onUnit effects.
        times = {"DragonTalon":550, "Breath":660, "Molten":500, "Spines":550,
                 "Caldera":840, "Spall":620, "EmberSeal":600, "Scales":780, "Unfurl":800,
                 "Kindle":300, "Recharge":510}
        for name, lifetime in times.items():
            m = parse_mdx_file(RESOURCE_DIR/f"founders/vfx/{name}.mdx", RESOURCE_DIR)
            modes = {l["filterMode"] for mat in m["materials"] for l in mat["layers"]}
            self.assertEqual(modes, {1,2,4} if name == "Molten" else {2,4})
            if name in ("Molten", "Caldera", "Spall"):
                # These use articulated shells and UV-stable palette bands in place of a scrolling sheet.
                self.assertGreaterEqual(len(m["bones"]), 18)
                self.assertGreater(m["stats"]["triangles"], 1400)
                self.assertTrue(m["emitters"] and not m["boundsErrors"])
                if name == "Molten":
                    from software_eval import skin_geoset
                    points = [skin_geoset(m["geosets"][0], eval_node_matrices(m,t,(0,500)))[0]
                              for t in (1, 250, 498)]
                    centre = [v[:, 2].mean() for v in points]
                    self.assertGreater(centre[0]-centre[2], 295)
                    self.assertGreater(centre[1]-centre[2], centre[0]-centre[1])
            else:
                self.assertTrue(m["texAnims"] and m["emitters"], name)
            self.assertLessEqual(m["seqs"][0]["end"], lifetime)
            for em in m["emitters"]:
                last = max(k["t"] for k in em["tracks"]["KP2E"]["keys"] if k["v"] > 0)
                self.assertLess(last + 1000*em["lifespan"], m["seqs"][0]["end"])
            # Every shell has non-flat cross sections, even in an isolated side view.
            for g in m["geosets"]:
                xyz = np.frombuffer(g["_vertsBytes"], dtype="<f4").reshape(-1,3)
                self.assertGreater(np.linalg.svd(xyz-xyz.mean(0),compute_uv=False)[-1], 1, name)
                if name in ("Caldera", "Spall") and g["id"] == 3:
                    self.assertEqual(g["triangleCount"], 6)  # three crossing glints, one material
                    self.assertEqual(m["materials"][g["materialId"]]["layers"][0]["filterMode"], 4)
                else:
                    self.assertGreater(g["triangleCount"], 12, name)
            if name == "Breath":
                banks = [g for g in m["geosets"] if g["matrixGroups"] == [[0]]]
                self.assertEqual(len(banks), 2)
                for g in banks:
                    xyz = np.frombuffer(g["_vertsBytes"], dtype="<f4").reshape(-1,3)
                    self.assertAlmostEqual(xyz[:,0].max(),750)
                    self.assertTrue(np.all(abs(xyz[:,1]) <= 55+280*xyz[:,0]/750))

    def test_founder_rigs_and_foot_contact(self) -> None:
        from software_eval import skin_geoset
        from founders_sculpt import FORMS
        from add_astral_maiden_obj import parse_w3u, W3U_PATH
        roster = {u["cust"]: {k:v for k,_,v,_ in u["mods"]}
                  for u in parse_w3u(W3U_PATH.read_bytes())[1][1]}
        cages = set()
        for h, form in FORMS.items():
            obj = roster[f"H{h:03d}"]
            path = obj["umdl"].replace(chr(92), "/")
            self.assertEqual(path, f"{form.folder}/models/{form.name}.mdx")
            self.assertAlmostEqual(obj["ucpt"], .22)
            self.assertAlmostEqual(obj["udp1"], .285)
            m = parse_mdx_file(RESOURCE_DIR/path, RESOURCE_DIR)
            cages.add(m["geosets"][0]["_vertsBytes"])
            # Keep the original roster limit. Only the morph has two articulated membranes and an extra tail segment.
            self.assertTrue(4500 <= m["stats"]["triangles"] <= (7600 if h == 6 else 6500))
            if h in (5, 6):
                self.assertLessEqual(m["fileSize"], (336 if h == 6 else 280)*1024)
                joints = [b["objectId"] for b in m["bones"] if b["name"].startswith("SC_Bend")]
                self.assertEqual(len(joints), 3 if h == 6 else 2)
                for joint in joints:
                    self.assertTrue(any(joint in ids and len(ids)>1 for ids in m["geosets"][3]["matrixGroups"]))
            self.assertTrue(24 <= len(m["bones"]) <= 40)
            self.assertFalse(m["boundsErrors"])
            shared = {r"common\textures\CourtSilk.blp", r"common\textures\CourtStroke.blp"} if h in (5, 6) else set()
            self.assertTrue(all(t["path"].startswith(form.folder+chr(92)) or t["path"] in shared for t in m["textures"]))
            anchors = {a["name"]:m["nodesById"][a["parentId"]]["name"] for a in m["attachments"]}
            self.assertEqual(anchors["Weapon Ref"], {4:"HandL",6:"Head"}.get(h,"MainSword"))
            self.assertEqual(anchors["Origin Ref"], "Root")
            for b in m["bones"]:
                if b["name"] not in ("FootL","FootR"): continue
                side = 1 if b["name"] == "FootL" else -1
                walk = next(s for s in m["seqs"] if s["name"] == "Walk")
                a, z = walk["start"], walk["end"]
                for dt in range(-50,51,10):
                    t = a+((dt+(0 if side>0 else (z-a)//2))%(z-a))
                    mats = eval_node_matrices(m,t,(a,z))
                    sole = mats[b["objectId"]] @ [0,side*form.stride,0,1]
                    self.assertAlmostEqual(sole[0]+dt*obj["umvs"]/obj["usca"]/1000,0,delta=.45)
                    self.assertAlmostEqual(sole[2],0,delta=.3)
                    np.testing.assert_allclose(mats[0],np.eye(4),atol=1e-5)
                    self.assertGreater(skin_geoset(m["geosets"][3],mats)[0][:,2].min(),-.3)
        self.assertEqual(len(cages),len(FORMS))

    def test_combat_poses_at_native_contact_time(self) -> None:
        for stem in ("RiftMarshal", "SunBastion", "EmberHeir", "WyrmAscendant", "WindKestrel",
                     "SwordImmortal", "AstralMaiden", "DeepSeekWhale", "Jinhsi", "YeShunguang"):
            m = parse_mdx_file(next(RESOURCE_DIR.glob(f"*/models/{stem}.mdx")), RESOURCE_DIR)
            seqs = {s["name"]: s for s in m["seqs"]}
            actions = ["Attack - 1", "Attack - 2", "Spell", "Spell Channel"]
            if stem == "Jinhsi":
                actions += ["Spell Throw", "Spell Slam"]
            for name in actions:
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


class TestVoidRail(unittest.TestCase):
    def test_charge_does_not_light_path_and_white_flash_inverts(self):
        from software_eval import sample_scalar

        model = parse_mdx_file(RESOURCE_DIR / "common/models/VoidRailPierce.mdx")
        tracks = {g["geosetId"]: g["kgao"] for g in model["geosetAnims"]}
        spine = next(b["objectId"] for b in model["bones"] if b["name"] == "Spine")
        layers = [g for g in model["geosets"] if g["matrixGroups"] == [[spine]]]

        def opacity(g, ms):
            return sample_scalar(tracks[g["id"]], ms, 1, [], (0, 4720))

        self.assertTrue(layers)
        for g in layers:
            for t in (708, 1888, 3030):
                self.assertEqual(opacity(g, t), 0)
        # Two matching volumes are shaded differently. The bright impact flash
        # holds 68ms (~4 frames @60fps) then inverts cleanly to the dark void silhouette.
        shells = [g for g in layers if g["maxExtent"][0] == 920 and g["triangleCount"] == 256]
        modes = {model["materials"][g["materialId"]]["layers"][0]["filterMode"]: g for g in shells}
        self.assertGreater(opacity(modes[4], 3045), .9)
        self.assertGreater(opacity(modes[4], 3080), .9)
        self.assertEqual(opacity(modes[4], 3100), 0)
        self.assertGreater(opacity(modes[2], 3100), .9)

    def test_wind_envelope_and_particle_lifetimes(self):
        cache = BlpCache(RESOURCE_DIR)
        for path, stop in [("common/models/VoidRailPierce.mdx", 4720),
                           ("ranger/models/RangerWindLance.mdx", 820)]:
            model = parse_mdx_file(RESOURCE_DIR / path)
            self.assertEqual(model["version"], 800)
            self.assertEqual(set(model["stats"]["filterModes"]), {"2", "4"})
            self.assertGreaterEqual(model["seqs"][0]["duration"], stop)
            # DX9 no-bloom compensation: seamless TXAN flow, straight-alpha glow textures, real tailLength
            self.assertTrue(model.get("texAnims"), f"{path} missing TXAN flow track")
            rep = audit_parsed_model(model, cache, strict_vfx=True, resource_root=RESOURCE_DIR)
            codes = {iss["code"] for iss in rep["issues"]}
            self.assertEqual(rep["errors"], 0, rep["issues"])
            self.assertEqual(rep["warnings"], 0, rep["issues"])
            self.assertNotIn("ADDALPHA_PREMULT_FALLOFF", codes)
            self.assertNotIn("PRE2_SHORT_TAIL", codes)
            particles = model["emitters"]
            self.assertTrue(any(p["name"] == "Afterglow" for p in particles))
            self.assertTrue(any(p["name"] in ("Fletching", "Dew") for p in particles))
            for particle in particles:
                if particle["headOrTail"] in (1, 2):
                    self.assertGreaterEqual(particle["tailLength"], 0.20)
                keys = particle["tracks"]["KP2E"]["keys"]
                last = max(i for i, key in enumerate(keys) if key["v"] > 0)
                self.assertLessEqual(keys[last+1]["t"] + 1000*particle["lifespan"], stop)
            if path.startswith("ranger/"):
                self.assertEqual(model["stats"]["geomMin"][:2], [0, -127])
                self.assertEqual(model["stats"]["geomMax"][:2], [273, 127])

        # Negative audit checks: premultiplied AddAlpha texture and short Tail emitter must surface info cues
        bad = copy.deepcopy(parse_mdx_file(RESOURCE_DIR / "common/models/VoidRailPierce.mdx"))
        from war3_art_lib import encode_blp1_paletted
        # CommonRibbonTrail now has straight alpha. Create a true premultiplied
        # BLP fixture so the negative check does not rely on a live art defect.
        self.assertFalse(cache.analyze_texture(r"common\textures\CommonRibbonTrail.blp")["isPremultAlpha"])
        with tempfile.TemporaryDirectory() as directory:
            src = Path(directory)
            f = src / "intentional_premult.blp"
            values = np.tile(np.arange(0, 256, 4, dtype=np.uint8), (64, 1))
            rgba = np.repeat(values[:, :, None], 4, axis=2)
            f.write_bytes(encode_blp1_paletted(Image.fromarray(rgba)))
            broken = BlpCache(src, mpq_dir=RESOURCE_DIR)
            self.assertTrue(broken.analyze_texture(f.name)["isPremultAlpha"])
            bad["textures"][1]["path"] = f.name
            bad["emitters"][1]["tailLength"] = 0.048
            bad_rep = audit_parsed_model(bad, broken, strict_vfx=True, resource_root=RESOURCE_DIR)
        bad_codes = {iss["code"] for iss in bad_rep["issues"]}
        self.assertIn("ADDALPHA_PREMULT_FALLOFF", bad_codes)
        self.assertIn("PRE2_SHORT_TAIL", bad_codes)


class TestLumina(unittest.TestCase):
    def test_head_proportions_match_unit_and_portrait(self):
        # Bind geometry, independent of zoom, pose and halo. Avoid a wide portrait-only variant.
        meshes = []
        for suffix in ("", "_Portrait"):
            m = parse_mdx_file(RESOURCE_DIR / f"astral/models/AstralMaiden{suffix}.mdx")
            face, hair = [np.frombuffer(g["_vertsBytes"], "<f4").reshape(-1, 3)
                          for g in m["geosets"][:2]]
            top = hair[:, 2].max()
            ratio = top / (top - face[:, 2].min())
            self.assertAlmostEqual(ratio, 7, delta=.12)
            self.assertAlmostEqual(np.ptp(face[:, 1]), 10.15, delta=.22)
            self.assertLess(np.ptp(hair[hair[:, 2] > 101, 1]), 15)
            meshes.append(face)
        np.testing.assert_allclose(meshes[0], meshes[1], atol=1e-5)

    def test_crown_and_grip_follow_native_contacts(self):
        from software_eval import skin_geoset

        unit = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralMaiden.mdx")
        portrait = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralMaiden_Portrait.mdx")
        self.assertEqual(len(unit["attachments"]), 7)
        self.assertTrue(unit["collisions"])
        self.assertEqual(len(unit["bones"]), 27)
        self.assertLessEqual(unit["stats"]["triangles"], 6500)
        self.assertFalse(any("LuminaSky" in tex["path"] for tex in unit["textures"]))
        self.assertTrue(any("LuminaSky" in tex["path"] for tex in portrait["textures"]))
        self.assertTrue(portrait["cameras"])
        ids = {b["name"]: b["objectId"] for b in unit["bones"]}
        clips = {s["name"]: (s["start"],s["end"]) for s in unit["seqs"]}

        def pose(name, t):
            a,b = clips[name]
            return eval_node_matrices(unit, a+t, (a,b))

        for t in range(0,1901,50):
            head = pose("Spell Channel",t)[ids["Head"]]
            gem = (head @ np.array([8.45,0,126/1.15,1]))[:3]*1.15
            np.testing.assert_allclose(gem, [9.7175,0,126], atol=.25)
        for name in ("Attack - 1","Attack - 2"):
            grip = pose(name,220)[ids["Focus"]]
            point = (grip @ np.array([9,-28,66,1]))[:3]*1.15
            self.assertLess(np.linalg.norm(point-[40,0,92]), 7.)
        # Both support phases stay on the ground and do not drift with unit motion.
        for first in (0,200):
            for t in range(first,first+71,10):
                legs = skin_geoset(unit["geosets"][6],pose("Walk",t))[0]
                self.assertAlmostEqual(float(legs[:,2].min()),0,delta=.23)

    def test_prism_has_real_links_and_no_false_contacts(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        for mode,hits,links in (("pack",2,1),("single",1,0),("none",0,0)):
            rec = client.record_skill("H009","q",terrain_mode="slope",dummy_mode=mode)
            self.assertEqual(rec["audit"]["errors"],0)
            self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"],2)
            self.assertEqual(rec["telemetry"]["leakedEffects"],[])
            self.assertEqual(len(rec["telemetry"]["hitEvents"]),hits)
            frame = rec["frames"][0]
            self.assertAlmostEqual(frame["units"][0]["modelScale"],1.15)
            self.assertAlmostEqual(frame["units"][0]["animAgeSec"],.22)
            paths = [Path(e["modelPath"]).stem for e in frame["effects"]]
            self.assertEqual(paths.count("LuminaPrism"),1)
            self.assertEqual(paths.count("LuminaLink"),links)
            self.assertEqual(paths.count("LuminaSpark"),2*links)
            self.assertNotIn("AstralPrismLance",paths)
            ids = [e["id"] for e in frame["effects"] if "Lumina" in e["modelPath"]]
            self.assertFalse(any(fx["id"] in ids for f in rec["frames"] if f["t"] > .65
                                 for fx in f["effects"]))


class TestArticulatedSpells(unittest.TestCase):
    @staticmethod
    def samples(name, part, times, idx=0):
        from software_eval import skin_geoset
        model = parse_mdx_file(next(RESOURCE_DIR.rglob(name+".mdx")), RESOURCE_DIR)
        geo = model["geosets"][part]
        seq = model["seqs"][idx]
        span = (seq["start"],seq["end"])
        return [skin_geoset(geo,eval_node_matrices(model,t,span))[0] for t in times]

    def test_deformation_not_just_object_rotation_or_uniform_zoom(self):
        # Distances from the centroid are invariant to rigid transforms. Divide
        # by mean radius so that zooming a rigid statue cannot pass either.
        import numpy as np
        for name,part,times,idx in [
            ("JadeHerald",0,(116,417),0), ("Yearfall",0,(129,400),0),
            ("WhaleSpiritUlt",1,(300,801),1), ("WingEcho",0,(0,325),0)]:
            with self.subTest(name=name):
                profiles = []
                for p in self.samples(name,part,times,idx):
                    self.assertTrue(np.isfinite(p).all())
                    distances = np.linalg.norm(p - p.mean(axis=0),axis=1)
                    profiles.append(distances/distances.mean())
                self.assertGreater(float(np.std(profiles[1]-profiles[0])),.023)

    def test_no_popping_between_stand_loops(self):
        import numpy as np
        for name,count,lo,hi in [("WingEcho",3,0,1200),("SoulLantern",2,1,6001)]:
            for idx in range(count):
                with self.subTest(name=name,part=idx):
                    start,mid,end = self.samples(name,idx,(lo,355,hi))
                    self.assertGreater(float(np.max(abs(mid-start))),1.)
                    np.testing.assert_allclose(start,end,atol=.003)
        # The old whale Stand ended during its 2.15-second timed handle.
        m = parse_mdx_file(RESOURCE_DIR/"dafeiyu/models/WhaleSpiritUlt.mdx",RESOURCE_DIR)
        self.assertGreaterEqual(sum(s["duration"] for s in m["seqs"][:2]),2150)


class TestSkillPresentation(unittest.TestCase):
    def test_material_cues_and_impact_frames(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        for hero, slot, dragon, sound, sec in (
            ("H005","d",False,"H005_D",0), ("H005","d",True,"H005_Human",0),
            ("H005","q",True,"H005_Breath",0), ("H008","r",False,"H008_Verdict",1.05),
            ("H011","r",False,"H011_Impact",.65), ("H012","r",False,"H012_Verdict",1.15),
        ):
            with self.subTest(sound=sound):
                r = client.record_skill(hero,slot,dragon_start=dragon,dummy_mode="pack")
                self.assertTrue(r["castOk"])
                events = r["telemetry"]["sfxEvents"]
                path = "resource\\SkillAudio\\" + sound + ".wav"
                matches = [e for e in events if e["path"] == path]
                self.assertEqual([e["t"] for e in matches], [sec])
                self.assertGreater(matches[0]["volume"], 0)
                self.assertTrue((RESOURCE_DIR/"SkillAudio"/(sound+".wav")).is_file())
                if dragon:
                    self.assertFalse(any(e["path"].endswith(("H005_Q.wav","H005_D.wav")) for e in events))
                self.assertEqual(r["telemetry"]["leakedEffects"], [])

    def test_sculpted_silhouettes_and_follow_through(self):
        for model, part, minimum, life in (
            ("wave/vfx/H019_Judgement",5,900,2080),
            ("wave/vfx/H017_NineTails",0,1000,1480),
            ("wave/vfx/WingEcho",0,900,1200),
            ("wave/vfx/H016_Axe",0,800,945),
            ("dafeiyu/models/WhaleSpiritUlt",1,3300,180),
            ("jinhsi/models/Yearfall",0,1600,1140),
        ):
            with self.subTest(model=model):
                m = parse_mdx_file(RESOURCE_DIR/(model+".mdx"),RESOURCE_DIR)
                mesh = m["geosets"][part]
                self.assertGreater(len(mesh["indices"])//3,minimum)
                self.assertEqual(m["seqs"][0]["end"],life)
                self.assertTrue(np.isfinite(mesh["verts"]).all())
                self.assertGreater(np.ptp(np.asarray(mesh["verts"]).reshape(-1,3),axis=0).min(),8)
                self.assertNotIn("3",m["stats"]["filterModes"])


class TestAstralCrown(unittest.TestCase):
    def test_models_match_builder_and_handle_lifetimes(self):
        import astral_crown
        import mdx800_codec
        from software_eval import sample_scalar

        cache = BlpCache(RESOURCE_DIR)
        for path, spec, _ in astral_crown.specs():
            raw = (RESOURCE_DIR / path).read_bytes()
            # Python 3.9 和 3.12 的浮点舍入会令法线末位不同，按几何和动画验收。
            expected = parse_mdx_bytes(mdx800_codec.compile_model(spec)[1], path)
            model = parse_mdx_bytes(raw, path)
            self.assertEqual(len(model["geosets"]), len(expected["geosets"]))
            for current, built in zip(model["geosets"], expected["geosets"]):
                np.testing.assert_allclose(current["verts"], built["verts"], atol=1e-4)
                np.testing.assert_array_equal(current["indices"], built["indices"])
            for key in ("seqs", "materials", "geosetAnims", "texAnims", "bones", "emitters"):
                self.assertEqual(model[key], expected[key], path)
            audit = audit_parsed_model(model, cache, strict_vfx=True, resource_root=RESOURCE_DIR)
            self.assertEqual((audit["errors"], audit["warnings"]), (0, 0), audit["issues"])
            crystal = spec["name"] in ("AstralBeamImpact", "AstralCrownHalo", "AstralBeamRay")
            self.assertEqual(set(model["stats"]["filterModes"]), {"1","2","4"} if crystal else {"2","4"})
            if crystal:
                solids = [g for g in model["geosets"]
                          if model["materials"][g["materialId"]]["layers"][0]["filterMode"] == 1]
                self.assertGreaterEqual(len(solids), 2)
                for g in solids:
                    layer = model["materials"][g["materialId"]]["layers"][0]
                    self.assertEqual(layer["shadingFlags"] & 0xc0, 0)
                    self.assertGreater(g["maxExtent"][2]-g["minExtent"][2], 30)
            if path.endswith("BeamRay.mdx"):
                self.assertEqual((model["stats"]["geomMin"][0], model["stats"]["geomMax"][0]), (0, 760))
                self.assertTrue(model["texAnims"][0]["ktat"])
                # One 4.5s muzzle charge is retimed to each rank by Lua.
                tracks = [g["kgao"] for g in model["geosetAnims"]]
                def alpha(track, ms):
                    return sample_scalar(track, ms, 1, [], (0, 4550))
                self.assertTrue(any(alpha(t, 0) > .8 and alpha(t, 70) > .8 and alpha(t, 190) == 0
                                    for t in tracks))
                self.assertTrue(model["seqs"][0]["nonLooping"])
                self.assertGreaterEqual(model["seqs"][0]["end"],4500)
                self.assertTrue(any(alpha(t, 4220)-alpha(t,200) > .35 for t in tracks))
                self.assertTrue(any(min(alpha(t,ms) for ms in range(0,4501,40)) >= .95
                                    for t in tracks))
                self.assertTrue(all(alpha(t,4550)==0 for t in tracks))
            budget = {"AstralBeamWake": 420, "AstralSupernova": 1450}.get(spec["name"])
            if budget:
                end = model["seqs"][0]["end"]
                self.assertLessEqual(end, budget)
                for em in model["emitters"]:
                    keys = em["tracks"]["KP2E"]["keys"]
                    self.assertEqual(keys[-1]["t"] - keys[-2]["t"], 1)
                    self.assertLessEqual(keys[-1]["t"] + 1000*em["lifespan"], end)
                    self.assertEqual(keys[-1]["v"], 0)

    def test_beam_ramps_at_fixed_distance_and_through_retargeting(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        single = client.record_skill("H009","r",target_x=595,target_y=-155,terrain_mode="slope")
        pack = client.record_skill("H009","r",target_x=411,target_y=152,terrain_mode="slope",dummy_mode="pack")
        ref = single["telemetry"]["hitEvents"]
        # Solo dummy is beyond the nova. Entire channel has the original raw budget.
        values = [row["amount"] for row in ref]
        self.assertEqual((len(values),sum(values)),(23,2760))
        self.assertEqual(values, sorted(values))
        self.assertGreaterEqual(values[-1],values[0]*3.9)
        self.assertLessEqual(values[-1],values[0]*4.1)
        by_time = {row["time"]:row["amount"] for row in ref}
        for row in pack["telemetry"]["hitEvents"]:
            if row["time"] < 4.5:
                self.assertEqual(row["amount"],by_time[row["time"]])
        for rec in [single,pack]:
            self.assertEqual(rec["audit"]["errors"],0)
            self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"],.1)
            rays = [e for f in rec["frames"] for e in f["effects"] if e["modelPath"].endswith("BeamRay.mdx")]
            widths = [e["scaleY"] for e in rays]
            self.assertEqual(widths, sorted(widths))
            self.assertGreater(widths[-1],widths[0]*2.75)
            self.assertTrue(all(e["scaleY"]==e["scaleZ"] for e in rays))
            audio = [e for e in rec["telemetry"]["sfxEvents"] if e.get("managed")]
            self.assertEqual(len(audio),2)
            self.assertEqual({e["stop"] for e in audio},{4.55})
            self.assertFalse(rec["telemetry"]["leakedEffects"])

    def test_sweep_and_nova_on_slope(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        rec = client.record_skill("H009", "r", terrain_mode="slope", dummy_mode="pack")
        self.assertEqual(rec["audit"]["errors"], 0)
        self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
        self.assertEqual(rec["telemetry"]["leakedEffects"], [])
        frames = rec["frames"]
        self.assertEqual([frames[i]["units"][0]["flyHeight"] for i in (0, 4, 8)], [0, 110, 220])
        self.assertEqual(frames[-1]["units"][0]["flyHeight"], 0)
        self.assertEqual(len(rec["telemetry"]["hitEvents"]), 27)
        for model in ("AstralBeamRay", "AstralBeamImpact", "AstralCrownHalo", "AstralSeraph", "AstralSupernova"):
            samples = [(f["t"], fx["id"]) for f in frames for fx in f["effects"]
                       if fx["modelPath"].endswith(model + ".mdx")]
            self.assertEqual(len({i for _, i in samples}), 1, model)
            if model == "AstralSupernova":
                self.assertGreaterEqual(samples[0][0], 4.5)
            else:
                self.assertEqual(samples[0][0], 0)
                self.assertLessEqual(samples[-1][0], 4.5)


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

    def test_audit_peak_particles_uses_timeline_overlap(self) -> None:
        cache = BlpCache(RESOURCE_DIR)
        base_model = {
            "sourcePath": "synthetic/staggered.mdx",
            "assetType": "vfx",
            "version": 800,
            "fileSize": 4096,
            "model": {"boundsRadius": 200.0},
            "stats": {"triangles": 32},
            "boundsErrors": [],
            "seqs": [{"name": "Birth", "start": 0, "end": 1200, "nonLooping": True}],
            "globalSeqs": [],
            "textures": [],
            "materials": [],
            "texAnims": [],
            "geosets": [],
            "geosetAnims": [],
            "ribbons": [],
            "attachments": [],
            "collisions": [],
            "cameras": [],
        }

        # 4 staggered squirt bursts (60 each, 0.25s lifespan, 300ms apart): peak is 60, not 240
        staggered = copy.deepcopy(base_model)
        staggered["emitters"] = [
            {
                "name": f"Burst{i}",
                "squirt": True,
                "lifespan": 0.25,
                "emissionRate": 0.0,
                "headOrTail": 0,
                "tailLength": 0.0,
                "tracks": {"KP2E": {"interp": 0, "globalSeqId": -1, "keys": [{"t": i * 300, "v": 60}, {"t": i * 300 + 1, "v": 0}]}},
            }
            for i in range(4)
        ]
        rep_staggered = audit_parsed_model(staggered, cache, resource_root=RESOURCE_DIR)
        self.assertAlmostEqual(rep_staggered["estPeakParticles"], 60.0, delta=0.5)
        self.assertNotIn("PRE2_EXCESSIVE_RATE", {i["code"] for i in rep_staggered["issues"]})

        # 4 overlapping squirt bursts (60 each, 0.50s lifespan, 50ms apart): peak is 240 -> warning
        overlapping = copy.deepcopy(base_model)
        overlapping["emitters"] = [
            {
                "name": f"Overlap{i}",
                "squirt": True,
                "lifespan": 0.50,
                "emissionRate": 0.0,
                "headOrTail": 0,
                "tailLength": 0.0,
                "tracks": {"KP2E": {"interp": 0, "globalSeqId": -1, "keys": [{"t": i * 50, "v": 60}, {"t": i * 50 + 1, "v": 0}]}},
            }
            for i in range(4)
        ]
        rep_overlap = audit_parsed_model(overlapping, cache, resource_root=RESOURCE_DIR)
        self.assertAlmostEqual(rep_overlap["estPeakParticles"], 240.0, delta=0.5)
        self.assertIn("PRE2_EXCESSIVE_RATE", {i["code"] for i in rep_overlap["issues"]})

        # Short continuous pulse (300/s for 100ms, lifespan 1.0s): total live is ~30, not 300
        short_pulse = copy.deepcopy(base_model)
        short_pulse["emitters"] = [
            {
                "name": "ShortPulse",
                "squirt": False,
                "lifespan": 1.0,
                "emissionRate": 0.0,
                "headOrTail": 0,
                "tailLength": 0.0,
                "tracks": {"KP2E": {"interp": 0, "globalSeqId": -1, "keys": [{"t": 0, "v": 300}, {"t": 100, "v": 0}]}},
            }
        ]
        rep_pulse = audit_parsed_model(short_pulse, cache, resource_root=RESOURCE_DIR)
        self.assertAlmostEqual(rep_pulse["estPeakParticles"], 30.0, delta=3.0)
        self.assertNotIn("PRE2_EXCESSIVE_RATE", {i["code"] for i in rep_pulse["issues"]})


class TestOffscreenRendererAndHttpServer(unittest.TestCase):
    def test_astra_portrait_horns_fit_during_turns(self) -> None:
        from render_preview import _auto_camera_for_model, _project_points
        from software_eval import skin_geoset
        model = parse_mdx_file(RESOURCE_DIR / "astra/models/AstraDragon_Portrait.mdx", RESOURCE_DIR)
        # VFX Studio overlays a 4:5 guide occupying 78% of the viewport height.
        camera = _auto_camera_for_model(model, "cams", 400, 500)
        geo = next(g for g in model["geosets"] if g["materialId"] == 0)
        rest = np.frombuffer(geo["_vertsBytes"], dtype="<f4").reshape(-1, 3)
        horns = (rest[:, 2] > 107) & (np.abs(rest[:, 1]) > 7.8)
        self.assertGreater(horns.sum(), 100)
        for seq in model["seqs"]:
            bounds = seq["start"], seq["end"]
            for time in np.linspace(*bounds, 25):
                mats = eval_node_matrices(model, time, bounds)
                points = skin_geoset(geo, mats)[0][horns]
                x, y, _ = _project_points(points, camera)
                self.assertTrue(x.min() >= 44 and x.max() <= 355 and y.min() >= 55,
                                f"{seq['name']} at {time}ms clips a horn")

    def test_astra_bangs_frame_both_eyes(self) -> None:
        """Check the unit itself. Moving the portrait camera cannot hide a regression."""
        from render_preview import render_model_frame
        model = parse_mdx_file(RESOURCE_DIR / "astra/models/AstraDragon.mdx", RESOURCE_DIR)
        model["cameras"] = [dict(position=(232, 0, 106), target=(0, 0, 106), fovDeg=7.15,
                                 nearClip=.29, farClip=580)]
        stand = next(s for s in model["seqs"] if s["name"] == "Stand")
        frame = render_model_frame(model, BlpCache(RESOURCE_DIR), stand["start"],
                                   seq_range=(stand["start"], stand["end"]), width=720, height=720,
                                   ground="slate", camera_preset="cams")
        rgb = frame.convert("RGB").resize((360, 360), Image.Resampling.LANCZOS)
        r, g, b = np.asarray(rgb, dtype=np.int16).transpose(2, 0, 1)
        # Broad tolerances for BLP decoding. Count violet iris pixels independently
        # and bound exposed skin between temples and chin (old square jaw ~7800).
        iris = (b-r > 35) & (b-g > 50) & (b > 155) & (g < 185)
        for x in (110, 185):
            self.assertGreater(iris[185:215, x:x+50].sum(), 40)
        skin = (r > 220) & (r-g > 18) & (r-b > 7)
        self.assertTrue(4700 < skin[175:250, 100:240].sum() < 7000)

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

    def test_d7rsc_category_endpoints_and_isolation(self) -> None:
        import csv
        import shutil
        import tempfile
        from urllib.error import HTTPError
        from urllib.request import urlopen

        with tempfile.TemporaryDirectory() as tmp:
            d7_root = Path(tmp) / "Extracted"
            d7_assets = d7_root / "assets" / "DawnTest"
            d7_tex = d7_root / "assets" / "astral" / "textures"
            d7_idx = d7_root / "indexes"
            d7_assets.mkdir(parents=True)
            d7_tex.mkdir(parents=True)
            d7_idx.mkdir(parents=True)

            shutil.copy2(RESOURCE_DIR / "astral" / "models" / "AstralMaiden.mdx", d7_assets / "SampleHero.mdx")
            shutil.copy2(RESOURCE_DIR / "astral" / "textures" / "AstralBeamTex.blp", d7_tex / "AstralBeamTex.blp")
            with (d7_idx / "curated_index.csv").open("w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        "path", "category", "display_name", "folder", "family",
                        "bytes", "triangles", "bones", "pre2", "prem", "ribb", "filter_modes",
                    ],
                )
                w.writeheader()
                w.writerow(
                    {
                        "path": "DawnTest/SampleHero.mdx",
                        "category": "hero",
                        "display_name": "测试英雄 (SampleHero)",
                        "folder": "D7RSC · 英雄角色",
                        "family": "hero",
                        "bytes": str((d7_assets / "SampleHero.mdx").stat().st_size),
                        "triangles": "100",
                        "bones": "40",
                        "pre2": "0",
                        "prem": "0",
                        "ribb": "0",
                        "filter_modes": "Blend",
                    }
                )

            httpd_base, _b0 = create_server("127.0.0.1", 0, RESOURCE_DIR, d7rsc_dir=Path(tmp) / "missing")
            base_all_count = _b0.list_models()["counts"]["all"]
            _b0.close()
            httpd_base.server_close()

            httpd, _backend = create_server("127.0.0.1", 0, RESOURCE_DIR, d7rsc_dir=d7_root)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                base = f"http://127.0.0.1:{port}"
                with urlopen(base + "/") as r:
                    html = r.read().decode("utf-8")
                    self.assertIn('data-filter="d7rsc"', html)
                    self.assertIn('id="d7SubTabs"', html)
                    self.assertIn('data-d7="boss_unit"', html)

                with urlopen(base + "/api/models") as r:
                    cat = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(cat["counts"]["all"], base_all_count)
                    self.assertEqual(cat["counts"]["d7rsc"], 1)
                    self.assertEqual(cat["counts"]["d7rsc_hero"], 1)
                    d7_entries = [m for m in cat["models"] if m.get("source") == "d7rsc"]
                    self.assertEqual(len(d7_entries), 1)
                    self.assertEqual(d7_entries[0]["path"], "d7rsc/DawnTest/SampleHero.mdx")
                    self.assertEqual(d7_entries[0]["name"], "测试英雄 (SampleHero)")
                    self.assertEqual(d7_entries[0]["d7Category"], "hero")

                with urlopen(base + "/api/model?path=d7rsc/DawnTest/SampleHero.mdx") as r:
                    payload = json.loads(r.read().decode("utf-8"))
                    self.assertEqual(payload["source"], "d7rsc")
                    self.assertEqual(payload["model"]["assetSource"], "d7rsc")
                    self.assertTrue(all(tx.get("source") == "d7rsc" for tx in payload["model"]["textures"]))

                with urlopen(base + "/api/texture?path=astral/textures/AstralBeamTex.blp&source=d7rsc") as r:
                    self.assertTrue(r.read().startswith(b"\x89PNG"))

                with self.assertRaises(HTTPError) as ctx:
                    urlopen(base + "/api/model?path=d7rsc/../../AGENTS.md")
                self.assertIn(ctx.exception.code, (400, 404))
            finally:
                _backend.close()
                httpd.shutdown()
                httpd.server_close()


class TestPhase2SkillChoreographyReplay(unittest.TestCase):
    def test_wave_fitting_samples_reopen_without_vault(self):
        import io
        from zipfile import ZipFile
        from fitting_export import build_fit_archive, WAVE_KITS
        from server import VfxStudioBackend
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            backend = VfxStudioBackend(RESOURCE_DIR, None, stage / "offline", stage / "offline")
            self.addCleanup(backend.close)
            for hid, (actor, effects) in WAVE_KITS.items():
                model = f"wave/models/{actor}.mdx"
                request = {"schema": "vfx-studio.fit/1", "key": hid + ":q",
                           "assets": [{"path": model}, {"path":"wave/units/SilkQueen.mdx"}],
                           "fit": {"body": model}}
                with ZipFile(io.BytesIO(build_fit_archive(backend, request))) as archive:
                    manifest = json.loads(archive.read("fitting.json"))
                    self.assertEqual(len(manifest["cards"]), 12)
                    self.assertNotIn("resource/wave/units/SilkQueen.mdx", archive.namelist())
                    self.assertIn(f"resource/wave/models/{actor}_Portrait.mdx", archive.namelist())
                    for fx in effects:
                        self.assertIn(f"resource/wave/vfx/{fx}.mdx", archive.namelist())
                    archive.extractall(stage / hid)
                root = stage / hid / "resource"
                cache = BlpCache(root)
                for file in root.rglob("*.mdx"):
                    rep = audit_parsed_model(parse_mdx_file(file, root), cache, resource_root=root)
                    # Isolated exports must preserve the source diagnostics, including
                    # legacy straight-alpha advice. Never accept a new issue or warning.
                    original = RESOURCE_DIR / file.relative_to(root)
                    source = audit_parsed_model(parse_mdx_file(original, RESOURCE_DIR), backend.blp_cache,
                                                resource_root=RESOURCE_DIR)
                    self.assertEqual(rep["issues"], source["issues"], file.name)
                    for issue in rep["issues"]:
                        if file.name == "Lamplighter.mdx" and issue["code"] == "HERO_SIZE_BUDGET":
                            self.assertLessEqual(file.stat().st_size, 352*1024)
                            self.assertEqual(issue["severity"], "warning")
                        else:
                            self.assertEqual(issue["severity"], "info", file.name)
                for card in manifest["cards"]:
                    self.assertEqual((root / card["path"]).read_bytes()[:4], b"BLP1")

    def test_wave_native_objects_and_reduced_masters(self):
        from add_wave_obj import HEROES, ENEMIES, alib, ulib, W3A_PATH, W3U_PATH, kits, properties
        def table(rows, value):
            self.assertEqual(len({r["cust"] for r in rows}), len(rows))
            return {r["cust"]: {m[0]: m[value] for m in r["mods"]} for r in rows}
        units = table(ulib.parse_w3u(W3U_PATH.read_bytes())[1][1], 2)
        abilities = table(alib.parse_w3a(W3A_PATH.read_bytes())[1][1], 4)
        cards = kits()
        cache = BlpCache(RESOURCE_DIR)
        models = {row[0]: row[-1] for row in properties()}
        self.assertEqual(units["U0RM"]["umdl"], units["H018"]["umdl"])
        self.assertNotEqual(units["H018"]["umdl"], units["H013"]["umdl"])
        self.assertEqual(units["U0RM"]["uico"], units["H018"]["uico"])
        self.assertEqual(units["U0RM"]["usca"], units["H018"]["usca"])
        self.assertEqual(units["U0RM"]["uabi"], "")
        self.assertEqual(units["U0RM"]["uhab"], "")
        for hero, (_, name, _, _, passive) in HEROES.items():
            if models[hero] != "-":
                name = models[hero]
            unit = units[hero]
            self.assertAlmostEqual(unit["ucpt"], .035 if hero=="H020" else .22, places=5)
            if hero == "H020":
                self.assertAlmostEqual(unit["udp1"],.235,places=4)
                self.assertAlmostEqual(unit["ucbs"],.10,places=4)
                self.assertEqual(unit["ua1r"],155)
            model = RESOURCE_DIR / unit["umdl"].replace("\\", "/")
            self.assertEqual(model.stem, name)
            parsed = parse_mdx_file(model, RESOURCE_DIR)
            self.assertEqual(parsed["version"], 800)
            self.assertGreaterEqual(parsed["stats"]["collisions"], 1)
            # H020's moving canopy and wrist solve intentionally ship with
            # higher fidelity. Account for these two warnings explicitly,
            # without lowering the shared budget or masking other issues.
            self.assertLessEqual(parsed["stats"]["triangles"], 11000 if hero=="H020" else 6500)
            self.assertLessEqual(parsed["fileSize"], {"H014":352,"H020":1030}.get(hero,280)*1024)
            issues = audit_parsed_model(parsed, cache, resource_root=RESOURCE_DIR)["issues"]
            allowed = {"H014":{"HERO_SIZE_BUDGET"},"H020":{"HERO_TRI_BUDGET","HERO_SIZE_BUDGET"}}
            for issue in issues:
                self.assertEqual(issue["severity"],"warning")
                self.assertIn(issue["code"],allowed.get(hero,set()))
            portrait = parse_mdx_file(model.with_name(name + "_Portrait.mdx"), RESOURCE_DIR)
            self.assertGreater(len(portrait["cameras"]), 0)
            if hero=="H020":
                self.assertEqual([a["name"] for a in portrait["seqs"]],["Portrait","Portrait Talk"])
            else:
                self.assertEqual(1, len(portrait["seqs"]))
            rows = [r for r in cards if r[0] == hero]
            if hero in {"H018", "H020"}:
                clips = {seq["name"].lower() for seq in parsed["seqs"]}
                self.assertTrue({"death", "spell slam", "spell two"} <= clips)
                for row in rows:
                    self.assertIn(row[-1].lower(), clips)
            self.assertEqual(unit["uabi"].split(","), ["AInv", *[r[3] for r in rows], passive])
            self.assertEqual(len({abilities[r[3]]["Ncl6"] for r in rows}), 4)
            for row in rows:
                _, _, key, code, icon, title, _, cd, mana, reach, _, radius, anim = row
                a = abilities[code]
                self.assertEqual((a["ahky"], a["anam"], a["aart"]), (key.upper(), title, icon))
                self.assertEqual(a["Ncl2"], 2 if int(reach) else 0)
                if hero=="H015":
                    self.assertEqual((a["Ncl3"], a["aare"]), (17, 0))
                if hero=="H020":
                    self.assertAlmostEqual(a["Ncl1"],dict(q=.12,w=.07,e=.06,r=.17)[key],places=5)
                    self.assertEqual(a["Ncl3"],1 if key=="w" else 17)
                self.assertEqual(a["aani"], anim.replace(" ", ","))
                for field, value in (("acdn",cd), ("amcs",mana), ("aran",reach), ("aare",radius)):
                    self.assertAlmostEqual(a[field], float(value), places=4)
            for icon in [unit["uico"], abilities[passive]["aart"], *[r[4] for r in rows]]:
                path = RESOURCE_DIR / icon.replace("\\", "/")
                disabled = RESOURCE_DIR / "ReplaceableTextures/CommandButtonsDisabled" / ("DIS" + path.name)
                for file in (path, disabled):
                    self.assertEqual(file.read_bytes()[:4], b"BLP1")
        for uid, (_, model, title, _) in ENEMIES.items():
            self.assertEqual(units[uid]["unam"], title)
            self.assertEqual(units[uid]["umdl"], rf"wave\units\{model}.mdx")
        self.assertEqual(units["H011"]["uabi"], "AInv,A065,A066,A067,A068,A069")
        self.assertEqual(units["H011"]["uhab"], "")
        self.assertEqual(abilities["A069"]["anam"], "岁华双印")
        for i, key in enumerate("QWER"):
            skill = abilities[f"A0{65+i}"]
            self.assertEqual(skill["ahky"], key)
            self.assertEqual(skill["Ncl2"], 0 if key == "W" else 2)
            self.assertGreater(skill["acdn"], 0)
        for row in cards:
            if row[0] == "H012":
                self.assertEqual(abilities[row[3]]["anam"], row[5])

    def test_remi_impact_frames_and_dash_alignment(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        for x,y in ((365,45),(-460,140),(70,-480)):
            rec = client.record_skill("H018","qwer",target_x=x,target_y=y,
                                      terrain_mode="slope",dummy_mode="none")
            self.assertEqual(rec["audit"]["errors"],0,rec["audit"])
            self.assertGreater(rec["audit"]["beamMetrics"]["samples"],0)
            self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"],2)
            first = {}
            for frame in rec["frames"]:
                for fx in frame["effects"]:
                    first.setdefault(Path(fx["modelPath"]).stem,frame["t"])
            self.assertEqual(set(first), {"H018_"+n for n in
                             ("Vesper","CrimsonStep","Omen","Briar","Eclipse","Coronation")})
            self.assertAlmostEqual(first["H018_Briar"]-first["H018_Omen"], .45)
            self.assertAlmostEqual(first["H018_Coronation"]-first["H018_Eclipse"], .95)
            self.assertEqual(rec["telemetry"]["totalEffectsCreated"],rec["telemetry"]["totalEffectsDestroyed"])
        warning = parse_mdx_file(RESOURCE_DIR/"wave/vfx/H018_Warning.mdx",RESOURCE_DIR)
        self.assertGreaterEqual(warning["seqs"][0]["end"],1950)

    def test_tinglan_rain_weaver_replay(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        seen = set()
        for slot in ("q", "w", "e", "r", "wa", "eq", "rw", "eqrwq"):
            for x, y, dummies in ((410,125,"pack"), (-430,124,"single"), (73,-500,"none")):
                with self.subTest(slot=slot, x=x, y=y, dummies=dummies):
                    rec = client.record_skill("H020",slot,target_x=x,target_y=y,
                                              terrain_mode="slope",dummy_mode=dummies)
                    tel = rec["telemetry"]
                    self.assertTrue(rec["castOk"])
                    self.assertEqual(rec["errors"] + rec["audit"]["issues"], [])
                    self.assertEqual(tel["totalEffectsCreated"],tel["totalEffectsDestroyed"])
                    self.assertFalse(tel["leakedEffects"])
                    self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], .1)
                    seen.update(rec["modelsUsed"])
                    phases = [p for p in tel["castAreas"] if p["phase"]!="cast"]
                    cuts = [p for p in phases if p["phase"]=="cut"]
                    self.assertEqual(len(cuts),slot.count("q")+int(slot.startswith("eq")))
                    if slot.startswith("eq"):
                        self.assertEqual([p["echo"] for p in cuts[:2]], [False, True])
                        self.assertNotEqual(cuts[0]["fromX"],cuts[1]["fromX"])
                    if "r" in slot:
                        gate = [p for p in phases if p["phase"] in ("open","tide","pearl","crest","deluge","close")]
                        begin = gate[0]["time"]
                        self.assertEqual([round(p["time"]-begin,2) for p in gate], [0,.25,.90,1.05,1.6,2.25,3.4])
                        self.assertEqual(gate[5]["gold"],"rw" in slot)
                        self.assertEqual("rain/vfx/Aureate.mdx" in rec["modelsUsed"],"rw" in slot)
                        self.assertEqual("rain/vfx/Rainfall.mdx" in rec["modelsUsed"],"rw" not in slot)
                    if slot=="wa":
                        parry = next(p for p in phases if p["phase"]=="parry")
                        self.assertEqual(parry["perfect"],dummies!="none")
                        self.assertEqual(round(parry["time"],2), .55 if dummies=="none" else .25)
                    if dummies=="none":
                        self.assertFalse(tel["hitEvents"])
                        self.assertFalse(any(p["phase"] in ("contact","join") for p in phases))
        self.assertIn("rain/models/Tinglan.mdx",seen)
        for effect in ("Mirror Slip Shatter Brocade Nick Dew Shear Refraction Mantle Reversal OpenFan "
                       "RainCourt MoonGate Pilgrims Aureate Pearl Ripple Rainfall Cascade Cloudbreak").split():
            self.assertIn(f"rain/vfx/{effect}.mdx",seen)

    def test_serea_returning_lance_and_sky_verdict(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        for x, y in ((460, 210), (-430, 150), (60, -520)):
            rec = client.record_skill("H019", "qwer", target_x=x, target_y=y,
                                      terrain_mode="slope", dummy_mode="none")
            self.assertEqual(rec["errors"] + rec["audit"]["issues"], [])
            self.assertGreater(rec["audit"]["beamMetrics"]["samples"], 0)
            self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
            self.assertEqual(rec["telemetry"]["totalEffectsCreated"], rec["telemetry"]["totalEffectsDestroyed"])
            for name in ("Lance", "Return", "WingCut", "Omen", "Nova", "Judgement"):
                self.assertIn(f"wave/vfx/H019_{name}.mdx", rec["modelsUsed"])
            phases = [(a["slot"], a["phase"], round(a["time"], 2)) for a in rec["telemetry"]["castAreas"]
                      if a["phase"] in ("lance", "return", "flight", "impact", "judgement")]
            self.assertEqual(phases, [("q", "lance", 0.0), ("q", "return", 0.4), ("w", "flight", 0.8),
                                      ("e", "impact", 2.0), ("r", "judgement", 3.1)])
            self.assertFalse(rec["frames"][-1]["effects"])
        rec = client.record_skill("H019", "q", target_x=300, target_y=0, dummy_mode="none")
        q_areas = {a["phase"]: a for a in rec["telemetry"]["castAreas"] if a["phase"] in ("lance", "return")}
        self.assertEqual((round(q_areas["lance"]["reach"]), round(q_areas["lance"]["time"], 2)), (680, 0.0))
        self.assertEqual((round(q_areas["return"]["time"], 2), round(q_areas["return"]["x"]), round(q_areas["return"]["y"])),
                         (0.4, 0, 0))
        self.assertEqual(rec["audit"]["errors"], 0)
        rec = client.record_skill("H019", "r", target_x=320, target_y=80, dummy_mode="none")
        r_times = {a["phase"]: round(a["time"], 2) for a in rec["telemetry"]["castAreas"] if a["slot"] == "r"}
        self.assertEqual(r_times.get("judgement"), 0.7)
        self.assertEqual(rec["audit"]["errors"], 0)
        self.assertFalse(rec["frames"][-1]["effects"])

    def test_kotori_combustion_assets(self):
        for name in ("Axe", "Brand", "Crater", "Crown", "Rekindle", "Salvo", "Sunfire", "Fault"):
            model = parse_mdx_file(RESOURCE_DIR / f"wave/vfx/H016_{name}.mdx", RESOURCE_DIR)
            self.assertTrue(model["texAnims"], name)
            self.assertEqual({2, 4}, {lyr["filterMode"] for mat in model["materials"] for lyr in mat["layers"]})
            if name in ("Axe", "Crater", "Salvo", "Sunfire", "Fault"):
                sheets = [em for em in model["emitters"] if em["rows"] * em["cols"] == 16]
                self.assertGreaterEqual(len(sheets), 2, name)
                self.assertTrue(all(em["squirt"] for em in sheets))

    def test_kotori_eclipse_release_and_echo(self):
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for x, y in ((460,80), (-420,-300), (0,780)):
                rec = client.record_skill("H016", "r", target_x=x, target_y=y,
                                          terrain_mode="slope", dummy_mode="none")
                self.assertEqual(rec["audit"]["errors"], 0)
                self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
                impacts = [a for a in rec["telemetry"]["castAreas"] if a["phase"] == "impact"]
                self.assertEqual([(a["time"], a["reach"], a["halfWidth"]) for a in impacts],
                                 [(2.35,1060,160), (2.75,1060,160)])
                # Each burst must start at contact, even if the lane is empty.
                first = {}
                for frame in rec["frames"]:
                    for fx in frame["effects"]:
                        first.setdefault(Path(fx["modelPath"]).stem, frame["t"])
                self.assertEqual(first, {"H016_Crown":0, "H016_Sunfire":2.35, "H016_Fault":2.75})
                self.assertFalse(rec["frames"][-1]["effects"])
        finally:
            client.close()

    def test_tenko_familiar_and_recall(self):
        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        model = parse_mdx_file(RESOURCE_DIR / "wave/models/Tenko.mdx", RESOURCE_DIR)
        self.assertTrue(model["collisions"])
        self.assertTrue({"Walk","Attack","Spell","Spell One","Spell Two","Spell Channel","Death","Decay"}
                        <= {s["name"] for s in model["seqs"]})
        def wrist(clip, ms):
            seq = next(s for s in model["seqs"] if s["name"] == clip)
            bounds = seq["start"], seq["end"]
            hand = next(b["objectId"] for b in model["bones"] if b["name"] == "Bone_Hand_R")
            matrix = eval_node_matrices(model, bounds[0] + ms, bounds)[hand]
            return (matrix @ np.array([*model["pivots"][hand], 1.]))[:3]

        self.assertGreater(wrist("Attack", 285)[0], 50, "Hand must reach forward at udp1")
        self.assertLess(np.linalg.norm(wrist("Spell", 0) - wrist("Stand", 0)), 1)
        for mode in ("single","pack","none"):
            rec = client.record_skill("H017", "qwer", target_x=470, target_y=90,
                                      terrain_mode="slope", dummy_mode=mode)
            self.assertEqual(rec["errors"] + rec["audit"]["issues"], [])
            self.assertFalse(rec["telemetry"]["leakedEffects"])
            # Targets still carry the combat system's six-second elemental status.
            for fx in rec["frames"][-1]["effects"]:
                self.assertIn(Path(fx["modelPath"]).stem, {"ElementMarkFire", "ElementEnchantFire"})
            self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
            self.assertGreater(rec["audit"]["beamMetrics"]["samples"], 0)
            beats = [a["time"] for a in rec["telemetry"]["castAreas"] if a["phase"] == "festival"]
            self.assertEqual(beats, [2.55, 3.15, 3.75])
            for name in ("Familiar", "Knot", "Recall", "Stride", "Foxfire", "Festival", "Lanterns", "Converge", "NineTails"):
                self.assertIn(f"wave/vfx/H017_{name}.mdx", rec["modelsUsed"])

    def test_kotori_salvo_aim_and_rekindle(self):
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for x, y in ((480, 220), (-310, 135), (0, -530), (-430, -320), (500, 0)):
                rec = client.record_skill("H016", "wqer", target_x=x, target_y=y, terrain_mode="slope")
                self.assertEqual(rec["audit"]["errors"], 0, rec["audit"])
                self.assertGreater(rec["audit"]["beamMetrics"]["samples"], 30)
                self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
                for name in ("Axe", "Brand", "Crater", "Salvo", "Rekindle", "Crown", "Sunfire", "Fault"):
                    self.assertIn(f"wave/vfx/H016_{name}.mdx", rec["modelsUsed"])
            empty = client.record_skill("H016", "wqer", dummy_mode="none")
            self.assertEqual(empty["audit"]["errors"], 0)
            self.assertNotIn("wave/vfx/H016_Rekindle.mdx", empty["modelsUsed"])
        finally:
            client.close()

    def test_wave_contact_times_and_empty_casts(self):
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for hero, key, name in (("H013", "w", "spell three"), ("H013", "e", "spell two"),
                                    ("H015", "q", "attack one"), ("H015", "w", "spell throw"),
                                    ("H015", "e", "attack slam")):
                frame = client.record_skill(hero, key, target_x=220, target_y=0)["frames"][0]
                actor = next(u for u in frame["units"] if u["role"] == "caster")
                self.assertEqual(actor["anim"], name)
                self.assertAlmostEqual(actor["animAgeSec"], .22, places=2)
            for hero, key, beats in (
                ("H007", "wq", [0,.60]),
                ("H012", "re", [0,.55,1.15,1.85,2.3]),
                ("H013", "wq", [0,.6,.6]),
                ("H013", "r", [1]),
                ("H014", "qre", [0,1,1.9,2.8]),
                ("H015", "wqr", [0,.6,.6,1.2,1.6,2,2.4,2.6]),
                ("H015", "e", [.15]),
                ("H015", "r", [0,.4,.8,1.2]),
            ):
                for dummy in ("single", "none"):
                    with self.subTest(hero=hero, slot=key, dummy=dummy):
                        rec = client.record_skill(hero, key, target_x=220, target_y=0,
                                                  terrain_mode="slope", dummy_mode=dummy)
                        self.assertTrue(rec["castOk"], rec["errors"])
                        self.assertFalse(rec["errors"])
                        self.assertEqual(rec["audit"]["issues"], [])
                        self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
                        tel = rec["telemetry"]
                        self.assertFalse(tel["leakedEffects"])
                        self.assertEqual([h["time"] for h in tel["hitEvents"]], beats if dummy == "single" else [])
                        if hero == "H015" and key == "r":
                            self.assertEqual("wave/vfx/H015_FangBreak.mdx" in rec["modelsUsed"], dummy == "single")
                        if hero == "H015" and key == "wqr":
                            self.assertFalse(rec["frames"][-1]["effects"], "let the aftershock finish before looping")
                        if hero == "H015" and key == "e":
                            self.assertEqual("wave/vfx/H015_WindHit.mdx" in rec["modelsUsed"], dummy == "single")
                            self.assertEqual(tel["totalEffectsCreated"], 6 if dummy == "single" else 5)
                        if key == "qre":
                            locks = [(x["x"], x["y"]) for x in tel["castAreas"] if x["phase"] == "lock"]
                            self.assertEqual(locks, [(220, 0), (149.6,105.6), (149.6,105.6)])
        finally:
            client.close()

    def test_all_aim_models_match_runtime_dimensions(self):
        from fang_aim_models import assets
        for path, data in assets():
            self.assertEqual(path.read_bytes(), data, f"Rebuild {path.name} with fang_aim_models.py")

    def test_wave_aim_mesh_matches_lua_hits(self):
        from fang_aim_preview import probe_rows, verify
        rows = probe_rows()
        self.assertEqual([row["key"] for row in rows], ["q","qWide","w","e","r","spread"])
        for row in rows:
            path = RESOURCE_DIR / row["path"].replace("\\","/")
            verify(row, parse_mdx_file(path, RESOURCE_DIR))

    def test_wave_wind_front_and_ridge_transforms(self):
        from software_eval import skin_geoset
        from fitting_export import WAVE_KITS
        from catalog import PROJECT_ALIASES

        for name in WAVE_KITS["H015"][1]:
            self.assertIn("杀生丸", PROJECT_ALIASES[name.lower()])
            asset = parse_mdx_file(RESOURCE_DIR / f"wave/vfx/{name}.mdx", RESOURCE_DIR)
            self.assertIn("4", asset["stats"]["filterModes"])
            self.assertNotIn("3", asset["stats"]["filterModes"])
            if name.startswith("H015_Aim_"):
                self.assertEqual(asset["seqs"][0]["name"], "Stand")
                self.assertFalse(asset["seqs"][0]["nonLooping"])
                self.assertEqual(len(asset["emitters"]), 0)
            else:
                self.assertGreater(len(asset["emitters"]), 0, name)
                self.assertTrue(asset["seqs"][0]["nonLooping"])
        model = parse_mdx_file(RESOURCE_DIR / "wave/vfx/H015_WindScar.mdx", RESOURCE_DIR)
        for name in ("Front", "Scour"):
            idx = next(n["objectId"] for n in model["bones"] if n["name"] == name)
            geo = next(g for g in model["geosets"] if g["matrixGroups"] == [[idx]])
            for tick in range(1, 11):
                mats = eval_node_matrices(model, tick * 50, (0, model["seqs"][0]["end"]))
                x = skin_geoset(geo, mats)[0][:, 0].max()
                self.assertAlmostEqual(x, 76 * tick, delta=1, msg=name)

        client = SkillReplayClient(RESOURCE_DIR)
        self.addCleanup(client.close)
        for key, count in (("e", 5), ("w", 1)):
            for x, y in ((380, 0), (0, 380), (-380, 0), (0, -380), (300, -300)):
                rec = client.record_skill("H015", key, target_x=x, target_y=y, terrain_mode="slope")
                self.assertEqual(rec["audit"]["issues"], [])
                self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], 2)
                tel = rec["telemetry"]
                self.assertFalse(tel["leakedEffects"])
                self.assertEqual(tel["totalEffectsCreated"], tel["totalEffectsDestroyed"])
                self.assertEqual(len(rec["frames"][0]["effects"]), count)
                self.assertEqual(len(tel["hitEvents"]), 1)
                if key == "e":
                    self.assertEqual(tel["hitEvents"][0]["time"], .25 if x*y == 0 else .30)
        preview = render_skill_storyboard(rec, RESOURCE_DIR, BlpCache(RESOURCE_DIR), cell=152,
                                          frame_indices=[3], ground="court", guides=False)
        self.assertGreater(np.asarray(preview).std(), 10)

    def test_echo_chain_requires_real_hits(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for dummy in ("none", "single", "pack"):
                rec = client.record_skill("H012", "qwe", dummy_mode=dummy, terrain_mode="slope")
                self.assertTrue(rec["castOk"], rec["errors"])
                self.assertEqual(rec["errors"], [])
                self.assertEqual(rec["audit"]["errors"], 0, rec["audit"]["issues"])
                self.assertEqual(rec["telemetry"]["leakedEffects"], [])
                for name in ("EchoFlash", "SixfoldSeal"):
                    self.assertEqual("shunguang/models/" + name + ".mdx" in rec["modelsUsed"], dummy != "none")
        finally:
            client.close()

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

            for hero, slot in (("H008", "q"), ("H008", "r"), ("H010", "q"), ("H010", "w"), ("H010", "r")):
                rec = client.record_skill(hero, slot, target_x=480, target_y=220, terrain_mode="slope", dummy_mode="single")
                self.assertTrue(rec["castOk"], f"{hero}:{slot}")
                self.assertEqual(rec["errors"], [], f"{hero}:{slot}")
                self.assertEqual(rec["audit"]["errors"], 0, f"{hero}:{slot}: {rec['audit']['issues']}")
                self.assertEqual(rec["telemetry"]["leakedEffects"], [], f"{hero}:{slot}")

            # Verify 5-frame 3D storyboard renders cleanly for H009:r
            rec_sb = client.record_skill("H009", "r", target_x=480, target_y=220, terrain_mode="slope", dummy_mode="pack")
            cache = BlpCache(RESOURCE_DIR)
            img = render_skill_storyboard(rec_sb, RESOURCE_DIR, cache, cell=144)
            self.assertGreater(img.width, 600)
            self.assertGreater(float(np.asarray(img, dtype=np.float32).std()), 15.0)
        finally:
            client.close()

    def test_jinhsi_slope_and_impact(self):
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for slot in ("w", "r", "e", "re", "qwe"):
                rec = client.record_skill("H011", slot, target_x=480, target_y=0,
                                          terrain_mode="slope", dummy_mode="pack")
                self.assertEqual(rec["audit"]["issues"], [], slot)
                planes, impacts = [], []
                for frame in rec["frames"]:
                    for fx in frame["effects"]:
                        if fx.get("groundPlane"):
                            planes.append(fx)
                        if "Yearburst" in fx["modelPath"]:
                            impacts.append(frame["t"])
                self.assertTrue(planes)
                for fx in planes:
                    # The sandbox hillside rises by .09 per X and .04 per Y.
                    mat = fx["mat4"]
                    for k in (0, 4):
                        self.assertAlmostEqual(mat[k+2], .09*mat[k]+.04*mat[k+1], delta=.002)
                if slot.startswith("r"):
                    self.assertAlmostEqual(impacts[0], .65, delta=.001)
                if "e" in slot:
                    self.assertGreater(rec["audit"]["beamMetrics"]["samples"], 0)
                    self.assertLess(rec["audit"]["beamMetrics"]["maxTipErr"], .1)
        finally:
            client.close()

    def test_shunguang_release_clock(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            rec = client.record_skill("H012","r",target_x=480,target_y=0,dummy_mode="none",dt=.025)
            def caster(at):
                return next(u for u in rec["frames"][at]["units"] if u["role"] == "caster")
            self.assertEqual(caster(7)["anim"],"spell channel alternate")
            self.assertEqual(caster(8)["anim"],"spell slam alternate")
            self.assertEqual(caster(30)["anim"],"spell slam alternate")
            self.assertAlmostEqual(caster(0)["animAgeSec"],.22)
            self.assertAlmostEqual(caster(22)["animAgeSec"],.35)
            self.assertAlmostEqual(caster(46)["animAgeSec"],.95)
            self.assertTrue(caster(0)["flyHeight"] < caster(6)["flyHeight"] < caster(12)["flyHeight"])
            self.assertTrue(caster(32)["flyHeight"] > caster(38)["flyHeight"] > caster(45)["flyHeight"] > 0)
            self.assertEqual(caster(46)["flyHeight"],0)
            for slot,key in [("q","attack slam"),("w","spell"),("e","spell throw")]:
                rec = client.record_skill("H012",slot,target_x=285,target_y=0,dummy_mode="none",dt=.025)
                self.assertEqual(caster(0)["anim"],key)
                self.assertAlmostEqual(caster(0)["animAgeSec"],.22)
                self.assertEqual(caster(0)["x"],285 if slot=="w" else 0)
                if slot=="e":
                    self.assertAlmostEqual(caster(18)["animAgeSec"],.67)
                self.assertEqual(rec["audit"]["errors"],0)
        finally:
            client.close()

    def test_founder_native_and_ai_handoffs(self):
        client = SkillReplayClient()
        try:
            with self.assertRaises(ValueError):
                client.record_skill("H004", "q", dragon_start=True)
            for h in (1, 4, 5, 6, 7, 8):
                for ai in (False, True):
                    for slot in ("qwerd" if h in (5,6) else "qwer"):
                        rec = client.record_skill(
                            f"H00{5 if h==6 else h}", slot, target_x=220, target_y=0,
                            dummy_mode="pack", terrain_mode="slope", duration=8,
                            dragon_start=h==6, direct_ai=ai)
                        self.assertTrue(rec["castOk"], (h, ai, slot, rec["errors"]))
                        self.assertFalse(rec["errors"] or rec["audit"]["errors"])
                        self.assertFalse(rec["telemetry"]["leakedEffects"])
                        unit = next(u for u in rec["frames"][0]["units"] if u["role"]=="caster")
                        if h in (5, 6):
                            dragon = (h==6) != (slot=="d")
                            form = "WyrmAscendant" if dragon else "EmberHeir"
                            self.assertTrue(unit["modelPath"].endswith(form+".mdx"))
                        # AI D returns immediately after morph, with no cast animation.
                        if slot=="d" and ai:
                            self.assertEqual(unit["anim"], "stand")
                        else:
                            self.assertEqual(len(rec["telemetry"]["animEvents"]), 1)
                            self.assertEqual(unit["animAgeSec"], 0 if ai else .22)
        finally:
            client.close()

    def test_active_roster_slope_and_pack(self) -> None:
        client = SkillReplayClient(RESOURCE_DIR)
        try:
            for hero in ("H001", "H004", "H005", "H007", "H008", "H009", "H010", "H012", "H013", "H014", "H015"):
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


class TestHeroAssetPipeline(unittest.TestCase):
    """Synthetic masters exercise the exporter without proprietary inputs or native wheels."""

    @staticmethod
    def master():
        from hero_rig_retarget import Rig, calibrate

        # Two triangles, weighted to a moving chest. Root 0 is a valid parent.
        geo = {
            "id": 0,
            "_vertsBytes": np.array([(0, -2, 0), (0, 2, 0), (0, 2, 10), (0, -2, 10)], "<f4").tobytes(),
            "_uvsBytes": np.array([(0, 0), (1, 0), (1, 1), (0, 1)], "<f4").tobytes(),
            "_indicesBytes": np.array([0, 1, 2, 0, 2, 3], "<u2").tobytes(),
            "_vgroupsBytes": bytes(4),
            "matrixGroups": [[12]],
        }
        model = {"pivots": [(0, 0, 0), (0, 0, 6), (0, 0, 10)], "geosets": [geo],
                 "nodesById": {12: {"name": "helper", "parentId": 8}}}
        joints = [("Root", None, 0), ("Chest", 0, 1), ("Head", 1, 2),
                  ("HandL", 1, (0, 3, 5)), ("HandR", 1, (0, -3, 5))]
        space = calibrate([(0, 0, 0)], model["pivots"][2], (1, 0), target_height=10)
        rig = Rig(model, joints, space, {8: 1})
        rig.bones[1]["trn"] = [(0, 0, 0, 0), (50, 32, 0, 0), (100, 0, 0, 0)]
        return model, rig

    def test_mesh_targets_seams_and_missing_reducer(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from hero_mesh_optimizer import (
            allocate_budget,
            optimize_part_mesh,
            summarize_budget,
        )

        self.assertEqual(allocate_budget(9, {"face": 2, "hair": 1, "trim": 1}),
                         {"face": 4, "hair": 3, "trim": 2})
        for total, weights in [(1, {"a": 1, "b": 2}), (3, {"a": -1}), (0, {})]:
            with self.assertRaises(ValueError):
                allocate_budget(total, weights)
        xyz = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0), (0, 0, 0), (3, 3, 0)]
        uv = [(0, 0), (1, 0), (0, 1), (1, 1), (0, 0), (1, 0)]
        groups = [0, 0, 0, 0, 1, 0]
        faces = [(0, 1, 2), (3, 2, 1), (4, 1, 2), (1, 1, 2)]
        with patch.dict(sys.modules, {"meshoptimizer": None}):
            p, tex, skin, tri, stats = optimize_part_mesh(xyz, uv, groups, faces, 4)
            self.assertEqual((len(p), len(tri), stats.vertices_before, stats.triangles_before), (5, 3, 6, 4))
            seam = np.all(p == 0, axis=1)
            self.assertEqual(set(zip(map(tuple, tex[seam]), skin[seam])),
                             {((0, 0), 0), ((1, 1), 0), ((0, 0), 1)})
            self.assertEqual(summarize_budget([stats, stats]).triangles_after, 6)
            with self.assertRaisesRegex(RuntimeError, "pip install meshoptimizer"):
                optimize_part_mesh(xyz, uv, groups, faces, 1)

        def reduce_one(dest, indices, pos, attributes, weights, *, target_index_count, target_error):
            self.assertEqual((len(pos), len(attributes), target_index_count), (6, 6, 3))
            np.testing.assert_allclose(weights, [.32, .32])
            self.assertAlmostEqual(target_error.value, .25)
            dest[:3] = indices[:3]
            return 3

        reducer = SimpleNamespace(simplify_with_attributes=reduce_one)
        with patch.dict(sys.modules, {"meshoptimizer": reducer}):
            *_, stats = optimize_part_mesh(xyz, uv, groups, faces, 1, error=.25)
            self.assertEqual((stats.vertices_after, stats.triangles_after), (3, 1))
        for target, bad in [(0, faces), (4, [(0, 0, 0)]), (5, [(0, 1, -1)])]:
            with self.assertRaises(ValueError):
                optimize_part_mesh(xyz, uv, groups, bad, target)

    def test_rig_bind_space_ancestor_chains_and_group_limit(self):
        from itertools import combinations

        from hero_rig_retarget import BoneMap, build_skeleton, calibrate, matrix_groups

        space = calibrate([(0, 0, -2), (0, 0, 1)], (0, 0, 8), (0, 1), target_height=20)
        np.testing.assert_allclose(space.world((0, 1, -2)), (2, 0, 0))
        np.testing.assert_allclose(space.world((0, 0, 8)), (0, 0, 20))
        with self.assertRaises(ValueError):
            calibrate([(0, 0, -2)], (0, 0, 8), (0, 0), scale=1)
        with self.assertRaises(ValueError):
            build_skeleton([("Root", None, 0), ("Head", 1, 0)], [(0, 0, 0)], space)
        nodes = {i: {"name": "Twist", "parentId": i-1} for i in range(1, 401)}
        nodes[220]["name"] = "Ribbon"
        mapping = BoneMap(nodes, {0: 0, 10: 3}, 24, [(lambda n: n == "Ribbon", 5)])
        self.assertEqual(mapping.fold([400, 350, 50, 1]), (0, 3, 5))
        self.assertEqual(matrix_groups([(3, 0), (0, 3), (2,)], 24), ([0, 0, 1], [(0, 3), (2,)]))
        for group in [(), (24,), (0, 1, 2, 3, 4)]:
            with self.assertRaises(ValueError):
                matrix_groups([group], 24)
        pairs = list(combinations(range(24), 2))
        self.assertEqual(len(matrix_groups(pairs[:255], 24)[1]), 255)
        with self.assertRaises(ValueError):
            matrix_groups(pairs[:256], 24)
        for parent in (99, 1):
            with self.assertRaises(ValueError):
                BoneMap({1: {"name": "Cycle", "parentId": parent}}, {}, 24).joint(1)

    def test_motion_sign_loop_root_and_contacts(self):
        from hero_motion_bake import (
            bake_motion,
            compress_keys,
            continuous_quaternions,
            extract_clip,
            sequence_name,
            strip_root_motion,
            validate_loop,
        )

        q = continuous_quaternions([(0, 0, 0, 1), (0, 0, 0, -2), (0, 0, .1, 1)])
        np.testing.assert_allclose(np.linalg.norm(q, axis=1), 1)
        self.assertTrue(np.all(np.sum(q[:-1] * q[1:], axis=1) > 0))
        with self.assertRaises(ValueError):
            continuous_quaternions([(0, 0, 0, 0)])
        validate_loop([(0, 0, 0, 0), (20, 0, 0, 360)])
        with self.assertRaises(ValueError):
            validate_loop([(0, 0, 0, 0), (20, 0, 10, 0)])
        self.assertEqual(strip_root_motion([(1, 2, 3, 4)], keep_z=False), [(1, 0, 0, 0)])
        self.assertEqual(sequence_name("run"), "Walk")
        keys = [(0, 0, 0, 0), (100, 0, 0, 0), (285, 0, 0, 0), (500, 0, 0, 0)]
        self.assertEqual(compress_keys(keys, 1), [keys[0], keys[-1]])
        turn = [(0, 0, 0, 0), (25, 0, 0, 45), (100, 0, 0, 180)]
        self.assertEqual(compress_keys(turn, .1), [turn[0], turn[-1]])
        self.assertEqual(compress_keys(turn, .1, interpolation="nlerp"), turn)
        peak = [keys[0], (200, 9, 0, 0), keys[-1]]
        self.assertEqual(compress_keys(peak, .1, rotation=False), peak)
        with self.assertRaises(ValueError):
            compress_keys(keys, .1, protected=[220])
        bones = [{"trn": [(0, 99, -5, 4)]},
                 {"rot": keys + [(600, 0, 0, 0), (820, 0, 0, 0), (1000, 0, 0, 0)]}]
        clips = [("Attack - 1", 0, 500, True), ("cast", 600, 1000, True)]
        out = bake_motion(bones, clips, alternate_offset=1200, rotation_tolerance=lambda *_: 1,
                          udp1=.285, ucpt=.22)
        self.assertEqual([c[0] for c in out], ["Attack - 1", "Spell", "Attack Alternate - 1", "Spell Alternate"])
        self.assertEqual(bones[0]["trn"], [(0, 0, 0, 4), (1200, 0, 0, 4)])
        self.assertEqual([k[0] for k in bones[1]["rot"][:6]], [0, 285, 500, 600, 820, 1000])
        self.assertEqual(extract_clip(bones, out, "Spell", 220, 180)[1]["rot"][0][0], 0)
        with self.assertRaises(ValueError):
            bake_motion([], clips, alternate_offset=990)
        with self.assertRaises(ValueError):
            extract_clip(bones, out, "Spell", 220, 181)

    def test_standard_parts_and_invalid_anchors(self):
        from hero_mdx_finalize import inject_standard_parts, portrait_camera

        _, rig = self.master()
        spec = {"bones": rig.bones}
        inject_standard_parts(spec)
        self.assertEqual([a["parent"] for a in spec["attachments"]], [0, 1, 2, 2, 4, 3, 4])
        self.assertEqual(spec["collisions"][0]["radius"], 5)
        self.assertEqual(spec["collisions"][0]["pivot"], (0, 0, 5))
        for args in [{"sockets": {"Head": (33, (0, 0, 1))}}, {"collision": ((0, 0, 0), -1)}]:
            with self.assertRaises(ValueError):
                inject_standard_parts(spec, **args)
        with self.assertRaises(ValueError):
            portrait_camera((0, 0, 0), (0, 0, 0))

    def test_pipeline_dry_run_animated_extents_and_dual_forms(self):
        from dataclasses import replace

        from hero_asset_pipeline import HeroPipeline, HeroPlan, Part, plan_layers
        from hero_mdx_finalize import portrait_camera
        from war3_art_lib import encode_blp1_jpeg

        master, rig = self.master()
        sequences = [("idle", 0, 100, False)]
        body = Part("body", "Base", None, None, {0: 2})
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            tex = folder / "sample.blp"
            tex.write_bytes(encode_blp1_jpeg(Image.new("RGB", (64, 64), "red"), quality=94, has_alpha=False))
            plan = HeroPlan("Demo", "demo", [body], {"Base": tex, "Alt": tex})
            pipeline = HeroPipeline(plan, [master], rig, sequences).build()
            self.assertEqual(list(folder.iterdir()), [tex])
            path = Path("demo/models/Demo.mdx")
            data = pipeline.files[path]
            model = parse_mdx_bytes(data)
            self.assertEqual((model["version"], model["boundsErrors"]), (800, []))
            self.assertFalse(model["materials"][0]["layers"][0]["kmtf"])
            self.assertEqual((len(model["attachments"]), len(model["collisions"])), (7, 1))
            for extent in (model["model"], model["seqs"][0], model["geosets"][0]):
                self.assertGreaterEqual(extent["maxExtent"][0], 32)
                self.assertGreaterEqual(extent["boundsRadius"], np.hypot(32, 10))
            # The last 28 bytes before UVAS are the per-Geoset animation extent.
            self.assertGreaterEqual(struct.unpack_from("<7f", data, data.index(b"UVAS") - 28)[4], 32)
            parts = [replace(body, alternate="Alt"), Part("tail", "Base", None, False, {0: 2}),
                     Part("wing", "Alt", None, True, {0: 2})]
            dual = replace(plan, parts=parts, camera=portrait_camera((30, 0, 8), (0, 0, 6)))
            output = HeroPipeline(dual, [master], rig, sequences, alternate_offset=200).build()
            self.assertEqual(list(folder.iterdir()), [tex])
            model = parse_mdx_bytes(output.files[path])
            self.assertEqual([k["v"] for k in model["materials"][0]["layers"][0]["kmtf"]["keys"]], [0, 0, 1, 1])
            self.assertEqual([[k["v"] for k in a["kgao"]["keys"]] for a in model["geosetAnims"][1:]],
                             [[1, 1, 0, 0], [0, 0, 1, 1]])
            portrait = parse_mdx_bytes(output.files[Path("demo/models/Demo_Portrait.mdx")])
            self.assertEqual((len(portrait["cameras"]), portrait["boundsErrors"]), (1, []))
            self.assertEqual(output.export(folder / "map"), 6)
            imports = (folder / "map/table/imp.ini").read_text("utf-8")
            for filename in ("Demo_Portrait.mdx", "BTNDemo.blp", "DISBTNDemo.blp", "Alt.blp"):
                self.assertIn(filename, imports)
            for key, blob in output.files.items():
                if key.name.endswith("BTNDemo.blp"):
                    self.assertEqual((blob[:4], struct.unpack_from("<II", blob, 12)), (b"BLP1", (64, 64)))
            for bad in [replace(plan, max_triangles=1), replace(plan, textures={}), replace(plan, parts=parts)]:
                with self.assertRaises(ValueError):
                    HeroPipeline(bad, [master], rig, sequences).build()
            for key in ("../outside", "war3mapImported", "aa\\bb"):
                with self.assertRaises(ValueError):
                    plan_layers([replace(body, base=key)], sequences, "demo")
            tex.write_bytes(b"not a BLP")
            with self.assertRaisesRegex(ValueError, "BLP1"):
                HeroPipeline(plan, [master], rig, sequences).build()

    def test_d7rs_source_precedence(self):
        from import_d7rs_shunguang import MASTERS, resolve_source

        with tempfile.TemporaryDirectory() as temp:
            primary, secondary = Path(temp) / "local", Path(temp) / "fallback"
            with self.assertRaises(FileNotFoundError):
                resolve_source(primary, secondary)
            for root in (secondary, primary):
                root.mkdir()
                for filename, *_ in MASTERS:
                    (root / filename).touch()
                self.assertEqual(resolve_source(primary, secondary), root)


class TestCombatPhrasing(unittest.TestCase):
    """Check the compiled game assets, including the BGR write boundary."""

    def test_hot_iron_and_water_keep_opposite_color_bias(self):
        for rel, hot in (("warlord/forge/SkyRuin.mdx", True),
                         ("dafeiyu/models/WhaleVortexRing.mdx", False)):
            model = parse_mdx_file(RESOURCE_DIR / rel, RESOURCE_DIR)
            ga = next(a for a in model["geosetAnims"] if a["geosetId"] == 1)
            material_id = model["geosets"][1]["materialId"]
            self.assertTrue(model["materials"][material_id]["constantColor"])
            values = np.array([k["v"] for k in ga["kgac"]["keys"]])
            self.assertTrue(np.isfinite(values).all())
            self.assertTrue(np.all((values >= 0) & (values <= 1)))
            self.assertGreater(float(np.ptp(values, axis=0).max()), .08)
            signed = (values[:, 0] - values[:, 2]) * (1 if hot else -1)
            self.assertGreater(float(signed.min()), .035, rel)

    def test_inherited_fox_and_lunar_bones_keep_source_times(self):
        for name, master, following in (
            ("H017_NineTails", "Pearl0_2", "SC_SilkPearl0_1"),
            ("H018_Eclipse", "Rise", "SC_MoonFollow"),
        ):
            model = parse_mdx_file(RESOURCE_DIR / f"wave/vfx/{name}.mdx", RESOURCE_DIR)
            bones = {bone["name"]: bone for bone in model["bones"]}
            self.assertGreater(len(bones[master]["trn"]["keys"]), 3)
            self.assertEqual(bones[master]["trn"], bones[following]["trn"])

    def test_lumina_travel_accelerates_without_sliding_past_the_tip(self):
        model = parse_mdx_file(RESOURCE_DIR / "astral/models/AstralBeamRay.mdx", RESOURCE_DIR)
        pulses = [b["trn"]["keys"] for b in model["bones"] if b["name"].startswith("Sunstroke")]
        self.assertEqual(len(pulses), 7)
        self.assertEqual(pulses[0][0]["t"], 0)
        self.assertLess(pulses[-1][-1]["t"], 4500)
        lengths = []
        for pulse in pulses:
            x = [k["v"][0] for k in pulse]
            self.assertEqual(x, sorted(x))
            self.assertGreater(x[-1] - x[0], 420)
            self.assertLessEqual(x[-1] + 255, 760)
            lengths.append(pulse[-1]["t"] - pulse[0]["t"])
        self.assertTrue(all(a > b for a, b in zip(lengths, lengths[1:])))

    def test_recalled_spear_fins_are_bound_to_the_flying_head(self):
        for name in ("H019_Lance", "H019_Return"):
            model = parse_mdx_file(RESOURCE_DIR / f"wave/vfx/{name}.mdx", RESOURCE_DIR)
            head = next(b for b in model["bones"] if b["name"] == "Arrow")
            barbs = [b for b in model["bones"] if b["name"].startswith("SC_BarbTail")]
            self.assertEqual(len(barbs), 3)
            self.assertTrue(all(b["parentId"] == head["objectId"] for b in barbs))


class TestStarcourt(unittest.TestCase):
    def test_geyser_plume_settles_before_disappearing(self):
        model = parse_mdx_file(RESOURCE_DIR / "dafeiyu/models/WhaleGeyserPlume.mdx")
        release = next(s for s in model["seqs"] if s["name"] == "Death")
        root = next(b for b in model["bones"] if b["name"].startswith("SC+Volume "))
        first = int(root["name"].split()[3])
        layers = [a for a in model["geosetAnims"] if a["geosetId"] >= first]
        self.assertGreaterEqual(len(layers), 4)
        visible = 0
        for layer in layers:
            keys = [p for p in layer["kgao"]["keys"]
                    if release["start"] <= p["t"] <= release["end"]]
            self.assertEqual(keys[-1]["v"], 0)
            if keys[0]["v"] > .05:
                visible += 1
                self.assertTrue(any(.01 < p["v"] < keys[0]["v"] for p in keys))
        self.assertGreaterEqual(visible, 4)
        span = (release["start"], release["end"])
        mats = [eval_node_matrices(model, t, span)[root["objectId"]] for t in span]
        self.assertGreater(mats[0][2, 2], .95)
        self.assertLess(mats[-1][2, 2], .2)

    def test_replay_keeps_death_animation_outside_lua_state(self):
        import shutil, subprocess
        if not shutil.which("node"):
            self.skipTest("Node not available")
        script = (STUDIO_DIR / "web/replay_clock.js").read_text("utf8") + """
import assert from 'node:assert/strict';
const effect = Object.freeze({id:20,modelPath:'spray',speed:2,mat4:[5,1]});
const projectile = {id:18,modelPath:'norelease'};
const rec = {dt:.05,frames:[{effects:[effect, projectile]}, {effects:[effect]}, {}, {}, {}, {}, {}]};
const seqs = [{name:'Stand',start:0,end:750},{name:'Death',start:930,end:1200}];
const runtime = {data:{seqs}};
const raw = JSON.stringify(rec);
const releases = releaseFrames(rec,new Map([['spray',runtime],['norelease',{data:{seqs:seqs.slice(0,1)}}]]));
assert.deepEqual([...releases.keys()],[2,3,4]);
assert.equal(releases.get(2)[0].releaseStart,.1);
assert.ok(Math.abs(releases.get(2)[0].releaseEnd-.235)<1e-8);
assert.deepEqual(releases.get(4)[0].mat4,[5,1]);
assert.equal(JSON.stringify(rec),raw);
const inst = {runtime,seqIndex:0,timeMs:650,selectSequence(s){this.seqIndex=s;this.timeMs=seqs[s].start;},
 currentSeq(){return seqs[this.seqIndex]},step(t){this.timeMs+=1000*t},seekTo(t){this.timeMs=t}};
playEffect(inst,.9,true,false,.02);
assert.deepEqual([inst.seqIndex,inst.timeMs,inst.loop],[1,950,false]);
playEffect(inst,.9,true,false,.07);
assert.equal(inst.timeMs,1000);
playEffect(inst,.9,false,true,.11);
assert.equal(inst.timeMs,1040);
playEffect(inst,.4,false,true);
assert.deepEqual([inst.seqIndex,inst.timeMs,inst.loop],[0,400,true]);
"""
        subprocess.run(["node","--input-type=module"],input=script,text=True,check=True)

    def test_court_scenario_lifetimes_and_timing(self):
        from server import VfxStudioBackend
        backend = VfxStudioBackend(resource_dir=RESOURCE_DIR)
        self.addCleanup(backend.close)
        with self.assertRaises(ValueError):
            backend.run_skill_replay('ARENA','unknown')
        for case, required in {
            'silk': {'WebDash','WebStrike','Edge'}, 'share': {'Share','FrostCage'},
            'rescue': {'RimePrison','FrostCage'}, 'chain': {'Manacle','Tether','ChainBreak'},
            'meteor': {'Haven','Calamity','Cataclysm'}, 'throne': {'VoidTear','MeridianRegent'},
            'rift': {'Rift'+str(i) for i in range(8)}, 'vow': {'VotiveCup','Offering'},
            'hold': {'WardOrbit'}, 'cores': {'Dissonance','MeridianRegent'},
            'aid': {'Wisp','SoulRest','Unseal'}, 'redmoon': {'Nightfall','NightfallImpact'},
            'roses': {'Thorns','RemiShatter'}, 'stars': {'Judgment','RemiTribunal'}
        }.items():
            with self.subTest(case=case):
                rec = backend.run_skill_replay("ARENA", case)
                self.assertTrue(rec['ok'])
                self.assertFalse(rec['errors'] or rec['audit']['errors'])
                tel = rec['telemetry']
                self.assertFalse(tel['leakedEffects'])
                self.assertEqual(tel['totalEffectsCreated'], tel['totalEffectsDestroyed'])
                self.assertTrue(required <= {Path(p).stem for p in rec['modelsUsed']})
                self.assertTrue(all((RESOURCE_DIR/p).is_file() for p in rec['modelsUsed']))
                self.assertEqual(len(rec['frames']), round(rec['duration']/rec['dt'])+1)
                fx = [(a['t'], e) for a in rec['frames'] for e in a['effects']]
                if case == 'chain':
                    widths = [e['scaleX'] for t,e in fx if 'Tether' in e['modelPath']]
                    self.assertGreater(max(widths)-min(widths), .65)
                    self.assertEqual(len({e['id'] for t,e in fx if 'Tether' in e['modelPath']}),1)
                if case == 'vow':
                    self.assertEqual(len({e['id'] for _,e in fx if 'Offering' in e['modelPath']}),2)
                    self.assertEqual(rec['frames'][-1]['units'][0]['hp'],750)
                if case == 'meteor':
                    start = min(t for t,e in fx if 'Cataclysm' in e['modelPath'])
                    self.assertAlmostEqual(start,2.8)
                    self.assertLess(max(t for t,e in fx if 'Haven' in e['modelPath']),start)

    def test_unscaled_fur_and_sword_transfer(self):
        from software_eval import skin_geoset
        tails = parse_mdx_file(RESOURCE_DIR/'wave/vfx/H017_NineTails.mdx',RESOURCE_DIR)
        for t in (123,288,440,559,742):
            mats = eval_node_matrices(tails,t,(0,1480))
            for geo in tails['geosets']:
                vertices,_ = skin_geoset(geo,mats)
                self.assertLess(np.abs(vertices).max(),740,(t,geo['id']))
        def points(path, part, time):
            m = parse_mdx_file(RESOURCE_DIR/path,RESOURCE_DIR)
            mat = eval_node_matrices(m,time,(0,m['seqs'][0]['end']))
            return skin_geoset(m['geosets'][part],mat)[0]
        before=points('starcourt/vfx/DawnBlade.mdx',0,700)
        after=points('wave/vfx/H019_Judgement.mdx',5,0)
        self.assertLess(abs(before[:,2].min()-after[:,2].min()),1.)
        np.testing.assert_allclose(np.ptp(before,axis=0),np.ptp(after,axis=0),rtol=.04,atol=1.5)
        self.assertLess(after[:,2].min(),6)
        self.assertGreater(points('starcourt/vfx/DawnBlade.mdx',0,600)[:,2].min(),160)


class TestReplayCheck(unittest.TestCase):
    def test_gameplay_drift_fails_while_presentation_is_reviewed(self):
        import replay_check as rc
        backend = rc.VfxStudioBackend(resource_dir=RESOURCE_DIR)
        self.addCleanup(backend.close)
        setup = dict(skills=["H009:r"], target=[396, 90], dummy="pack", terrain="slope")
        before = rc.record(backend, setup)
        self.assertEqual(rc.compare(before, copy.deepcopy(before), True), ([], {}))
        for event, field in [("hits", "time"), ("hits", "amount"), ("areas", "radius")]:
            with self.subTest(event=event, field=field):
                after = copy.deepcopy(before)
                after["cases"]["H009:r"][event][0][field] += 1
                errors, _ = rc.compare(before, after)
                self.assertIn(f"H009:r {event} [0]", errors[0])
        after = copy.deepcopy(before)
        rec = after["cases"]["H009:r"]
        rec["models"]["alternate.mdx"] = "new"
        rec["sounds"][0]["t"] += .05
        errors, review = rc.compare(before, after)
        self.assertFalse(errors)
        self.assertCountEqual(review["H009:r"], ["models", "sounds"])
        self.assertIn("H009:r sounds", rc.compare(before, after, True)[0][0])

    def test_capture_rejects_incomplete_frames_or_unbalanced_lifetimes(self):
        import replay_check as rc
        backend = rc.VfxStudioBackend(resource_dir=RESOURCE_DIR)
        self.addCleanup(backend.close)
        raw = backend.run_skill_replay("ARENA", "silk")
        data = rc.Assets(RESOURCE_DIR)
        row = rc.summarize(raw, data)
        self.assertEqual(row["created"], row["destroyed"])
        self.assertTrue(row["models"])
        raw["frames"].pop(2)
        with self.assertRaisesRegex(ValueError, "timeline"):
            rc.summarize(raw, data)
        raw["telemetry"]["totalEffectsDestroyed"] -= 1
        with self.assertRaisesRegex(ValueError, "unreleased"):
            rc.summarize(raw, data)

    def test_catalog_and_inputs_are_part_of_the_comparison(self):
        import replay_check as rc
        choices = rc.catalog([dict(heroId="H005", slots=[{"slot": "r"}]),
                              dict(heroId="H020", slots=[{"slot": "rw"}])])
        self.assertEqual(choices["H005:r-d"], ("H005", "r", True))
        self.assertIn("ARENA:stars", choices)
        self.assertEqual(rc.selection("h020:RW,H020:rw"), ["H020:rw"])
        self.assertNotIn("H020:rw-d", choices)
        old = {"setup": {"dummy": "pack"}, "cases": {"H020:rw": {}}}
        new = {"setup": {"dummy": "pack"}, "cases": {}}
        self.assertIn("H020:rw", rc.compare(old, new)[0][0])
        new["setup"]["dummy"] = "single"
        with self.assertRaisesRegex(ValueError, "incompatible"):
            rc.compare(old, new)

    def test_same_path_texture_edits_mark_models_for_visual_review(self):
        from replay_check import Assets
        path = "astral/models/AstralBeamRay.mdx"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dst = root / path
            dst.parent.mkdir(parents=True)
            dst.write_bytes((RESOURCE_DIR / path).read_bytes())
            texture = root / "astral/textures/CrownAurora.blp"
            texture.parent.mkdir(parents=True)
            texture.write_bytes(b"first version")
            first = Assets(root).model(path)
            self.assertIsNotNone(first)
            texture.write_bytes(b"second version")
            self.assertNotEqual(first, Assets(root).model(path))


if __name__ == "__main__":
    unittest.main(verbosity=2)
