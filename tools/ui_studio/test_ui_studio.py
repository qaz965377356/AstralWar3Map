#!/usr/bin/env python3
"""Automated verification suite for War3 Live-Lua UI Studio."""
from __future__ import annotations

from http.server import ThreadingHTTPServer
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request

from PIL import Image

STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_DIR.parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_resolver import BlpResolver  # noqa: E402
from layout_audit import audit_snapshot  # noqa: E402
from layout_writer import (  # noqa: E402
    DEFAULT_LAYOUT_CFG,
    generate_lua_snippet,
    read_current_customization,
    save_batch_layouts,
    save_frame_to_config,
    save_theme_config,
)
from render_preview import render_snapshot_to_image  # noqa: E402
from sandbox_client import SandboxClient  # noqa: E402
from server import StudioRuntime, make_handler  # noqa: E402

ALL_SCENES = [
    "lobby", "combat", "combat_coop4", "unit_target", "draft", "portals",
    "equip", "skills", "shop", "event", "talents", "meta", "victory",
]


class TestBlpResolver(unittest.TestCase):
    def test_real_blp_and_placeholder(self) -> None:
        resolver = BlpResolver()
        img, png, is_ph = resolver.resolve(r"ui\fill_obsidian.blp")
        self.assertFalse(is_ph)
        self.assertEqual(img.mode, "RGBA")
        self.assertTrue(png.startswith(b"\x89PNG"))

        img2, png2, is_ph2 = resolver.resolve(r"ReplaceableTextures\CommandButtons\BTNTome.blp")
        self.assertTrue(is_ph2)
        self.assertEqual(img2.size, (64, 64))
        self.assertTrue(png2.startswith(b"\x89PNG"))


class TestLuaSandboxAndInteractions(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = SandboxClient()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()

    def test_all_scenes_clean(self) -> None:
        for sc in ALL_SCENES:
            snap = self.client.set_scene(sc)
            self.assertTrue(snap.get("ok"), f"scene {sc} not ok")
            self.assertEqual(snap["meta"]["luaErrors"], [], f"Lua errors in {sc}: {snap['meta']['luaErrors']}")
            vis = [f for f in snap["frames"] if f["effectiveVisible"]]
            self.assertGreater(len(vis), 20, f"scene {sc} had too few visible frames")
            issues = audit_snapshot(snap)
            self.assertEqual(issues, [], f"Layout audit issues in {sc}: {issues}")

    def test_battle_card_toggle_click(self) -> None:
        snap = self.client.set_scene("combat_coop4")
        card = next(f for f in snap["frames"] if f["name"] == "spire_battle_card")
        quest = next(f for f in snap["frames"] if f["name"] == "spire_quest_card")
        toggle_hit = next(f for f in snap["frames"] if f["name"] == "spire_bc_toggle_hit")
        self.assertAlmostEqual(card["rect"]["h"], 0.172, places=3)
        quest_top_expanded = quest["rect"]["y"] + quest["rect"]["h"]

        snap2 = self.client.click(toggle_hit["id"])
        card2 = next(f for f in snap2["frames"] if f["name"] == "spire_battle_card")
        quest2 = next(f for f in snap2["frames"] if f["name"] == "spire_quest_card")
        self.assertAlmostEqual(card2["rect"]["h"], 0.024, places=3)
        quest_top_collapsed = quest2["rect"]["y"] + quest2["rect"]["h"]
        self.assertGreater(quest_top_collapsed, quest_top_expanded + 0.10, "quest card slides up under collapsed battle card")

        snap3 = self.client.click(toggle_hit["id"])
        card3 = next(f for f in snap3["frames"] if f["name"] == "spire_battle_card")
        self.assertAlmostEqual(card3["rect"]["h"], 0.172, places=3)

    def test_relic_hover_tooltip(self) -> None:
        snap = self.client.set_scene("combat")
        tip = next(f for f in snap["frames"] if f["name"] == "kit_tooltip")
        self.assertFalse(tip["effectiveVisible"])
        relic_hit = next(
            f for f in snap["frames"]
            if f["effectiveVisible"] and f["name"] == "spire_relic_hit_1" and f["hasHover"]
        )
        snap_hover = self.client.hover(relic_hit["id"])
        tip2 = next(f for f in snap_hover["frames"] if f["name"] == "kit_tooltip")
        self.assertTrue(tip2["effectiveVisible"])

        snap_leave = self.client.hover(None)
        tip3 = next(f for f in snap_leave["frames"] if f["name"] == "kit_tooltip")
        self.assertFalse(tip3["effectiveVisible"])

        # Clicking the 1st equipment slot upgrades it with gold (L5 -> L6)
        lv_txt_before = next(f for f in snap["frames"] if f["name"] == "spire_relic_more_1")["text"]
        self.assertIn("L5", lv_txt_before)
        snap_click = self.client.click(relic_hit["id"])
        lv_txt_after = next(f for f in snap_click["frames"] if f["name"] == "spire_relic_more_1")["text"]
        self.assertIn("L6", lv_txt_after)

    def test_lobby_meta_mutex_and_reopen(self) -> None:
        snap = self.client.set_scene("lobby")
        lobby = next(f for f in snap["frames"] if f["name"] == "spire_lobby")
        self.assertTrue(lobby["effectiveVisible"])
        meta_btn = next(
            f for f in snap["frames"]
            if f["effectiveVisible"] and f["name"] == "spire_lobby_meta_hit" and f["hasClick"]
        )
        snap2 = self.client.click(meta_btn["id"])
        lobby2 = next(f for f in snap2["frames"] if f["name"] == "spire_lobby")
        meta2 = next(f for f in snap2["frames"] if f["name"] == "ui_core_meta_modal")
        self.assertFalse(lobby2["effectiveVisible"], "opening meta from lobby must close lobby")
        self.assertTrue(meta2["effectiveVisible"], "meta modal must be visible")
        self.assertEqual(audit_snapshot(snap2), [], "no overlap when opening meta from lobby")

        close_btn = next(
            f for f in snap2["frames"]
            if f["effectiveVisible"] and f["name"] == "ui_core_meta_close_btn_hit" and f["hasClick"]
        )
        snap3 = self.client.click(close_btn["id"])
        lobby3 = next(f for f in snap3["frames"] if f["name"] == "spire_lobby")
        meta3 = next(f for f in snap3["frames"] if f["name"] == "ui_core_meta_modal")
        self.assertFalse(meta3["effectiveVisible"])
        self.assertTrue(lobby3["effectiveVisible"], "closing meta in hub must auto-reopen lobby to avoid soft-lock")

    def test_buff_hover_tooltip(self) -> None:
        snap = self.client.set_scene("combat")
        tip = next(f for f in snap["frames"] if f["name"] == "hero_status_tip")
        self.assertFalse(tip["effectiveVisible"])
        buff_btn = next(
            f for f in snap["frames"]
            if f["effectiveVisible"] and f["name"] == "hero_buff_btn_1" and f["hasHover"]
        )
        snap_hover = self.client.hover(buff_btn["id"])
        tip2 = next(f for f in snap_hover["frames"] if f["name"] == "hero_status_tip")
        self.assertTrue(tip2["effectiveVisible"])

        snap_leave = self.client.hover(None)
        tip3 = next(f for f in snap_leave["frames"] if f["name"] == "hero_status_tip")
        self.assertFalse(tip3["effectiveVisible"])

    def test_unit_target_shows_mob_stats(self) -> None:
        snap = self.client.set_scene("unit_target")
        self.assertEqual(snap["meta"]["luaErrors"], [])
        root = next(f for f in snap["frames"] if f["name"] == "hero_status_root")
        self.assertTrue(root["effectiveVisible"], "selected mob must use the custom unit status dock")
        name = next(f for f in snap["frames"] if f["name"] == "hero_status_name")["text"]
        self.assertIn("骷髅战士", name)
        cls = next(f for f in snap["frames"] if f["name"] == "hero_status_class_txt")["text"]
        self.assertIn("敌军", cls)
        row1 = next(f for f in snap["frames"] if f["name"] == "hero_status_stats")["text"]
        self.assertIn("攻", row1)
        self.assertIn("护甲", row1)
        row2 = next(f for f in snap["frames"] if f["name"] == "hero_status_stats_r2")["text"]
        self.assertIn("攻间", row2)
        self.assertIn("等级", row2)
        row3 = next(f for f in snap["frames"] if f["name"] == "hero_status_stats_r3")["text"]
        self.assertIn("生命", row3)
        mp = next(f for f in snap["frames"] if f["name"] == "hero_status_mp_txt")["text"]
        self.assertEqual(mp, "", "mana-less mob must hide the 0/0 mana text")

    def test_draft_pick_closes_modal(self) -> None:
        snap = self.client.set_scene("draft")
        modal = next(f for f in snap["frames"] if f["name"] == "draft_modal")
        self.assertTrue(modal["effectiveVisible"])
        card1_btn = next(
            f for f in snap["frames"]
            if f["effectiveVisible"] and f["name"].startswith("draft_modal_card_1") and f["hasClick"]
        )
        snap2 = self.client.click(card1_btn["id"])
        modal2 = next(f for f in snap2["frames"] if f["name"] == "draft_modal")
        self.assertFalse(modal2["effectiveVisible"])

    def test_override_syncs_fill_and_clears(self) -> None:
        snap = self.client.set_scene("combat")
        orig = next(f for f in snap["frames"] if f["name"] == "hero_status_root")
        orig_fill = next(f for f in snap["frames"] if f["name"] == "hero_status_root_fill")
        orig_inset_w = orig["rect"]["w"] - orig_fill["rect"]["w"]

        snap2 = self.client.set_override("hero_status_root", x=0.210, y=0.010, w=0.330, h=0.155)
        mod = next(f for f in snap2["frames"] if f["name"] == "hero_status_root")
        mod_fill = next(f for f in snap2["frames"] if f["name"] == "hero_status_root_fill")
        self.assertAlmostEqual(mod["rect"]["x"], 0.210, places=4)
        self.assertAlmostEqual(mod["rect"]["w"], 0.330, places=4)
        self.assertAlmostEqual(mod["rect"]["w"] - mod_fill["rect"]["w"], orig_inset_w, places=4)

        snap3 = self.client.clear_override("hero_status_root")
        restored = next(f for f in snap3["frames"] if f["name"] == "hero_status_root")
        self.assertAlmostEqual(restored["rect"]["x"], orig["rect"]["x"], places=4)

    def test_full_custom_console_and_overhead_bars(self) -> None:
        snap = self.client.set_scene("combat")
        self.assertTrue(snap["meta"].get("nativeInterfaceHidden"), "combat enables full custom HideInterface")
        by_name = {f["name"]: f for f in snap["frames"]}
        for cname in (
            "spire_console_minimap",
            "spire_console_left_tools",
            "hero_status_root",
            "spire_console_inventory",
            "spire_console_command",
            "spire_topleft_bar",
            "overhead_bar_1",
        ):
            self.assertIn(cname, by_name, f"missing custom HUD frame {cname}")
            self.assertTrue(by_name[cname]["effectiveVisible"], f"{cname} must be visible in combat")
        self.assertTrue(by_name["overhead_bar_1"].get("boundToUnit"), "overhead_bar_1 bound to hero via DzFrameBindWidget")
        self.assertEqual(by_name["spire_console_command"].get("layer"), "lower", "command console backdrop must live on LowerLevelFrame")
        self.assertEqual(by_name["spire_console_inventory"].get("layer"), "lower", "inventory console backdrop must live on LowerLevelFrame")
        self.assertEqual(by_name["spire_console_minimap"].get("layer"), "lower", "minimap console backdrop must live on LowerLevelFrame")
        self.assertLessEqual(by_name["overhead_bar_1"]["rect"]["w"], 0.062, "overhead HP bar width must stay compact")
        self.assertLessEqual(by_name["overhead_bar_1"]["rect"]["h"], 0.012, "overhead HP bar track height must stay compact")
        self.assertIsNotNone(by_name["overhead_bar_1"].get("texture"), "overhead HP bar root must use real bar_track texture (no untextured green box)")
        self.assertGreaterEqual(by_name["overhead_bar_hp_1_fill"]["effectiveAlpha"], 220, "child HP bar fill must remain clearly visible")
        tz = next((nf for nf in snap["nativeFrames"] if nf.get("kind") == "tooltip_zone" and nf.get("visible")), None)
        self.assertIsNotNone(tz, "native skill tooltip safe zone must exist in combat")

        cmd_slots = [nf for nf in snap["nativeFrames"] if nf.get("kind") == "command_slot" and nf.get("visible")]
        self.assertEqual(len(cmd_slots), 12, "all 12 native command skill slots must be visible in combat")
        q_slot = next(nf for nf in cmd_slots if nf["id"] == "cmd_btn_2_0")
        self.assertTrue(bool(q_slot.get("icon")), "Q skill slot must expose hero skill icon")

        # Toggle overhead bar off via custom left console checkbox button
        hp_toggle = next(f for f in snap["frames"] if f["name"] == "spire_lt_hpbar_hit")
        snap2 = self.client.click(hp_toggle["id"])
        oh2 = next(f for f in snap2["frames"] if f["name"] == "overhead_bar_1")
        self.assertFalse(oh2["effectiveVisible"], "clicking overhead bar toggle hides overhead_bar_1")

        # Click again to restore
        hp_toggle2 = next(f for f in snap2["frames"] if f["name"] == "spire_lt_hpbar_hit")
        snap3 = self.client.click(hp_toggle2["id"])
        oh3 = next(f for f in snap3["frames"] if f["name"] == "overhead_bar_1")
        self.assertTrue(oh3["effectiveVisible"], "clicking overhead bar toggle restores overhead_bar_1")


class TestLayoutWriterAndAudit(unittest.TestCase):
    def test_surgical_writeback_preserves_comments(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_cfg = Path(td) / "ui_layout_cfg.lua"
            shutil.copy2(DEFAULT_LAYOUT_CFG, tmp_cfg)
            orig_text = tmp_cfg.read_text(encoding="utf-8")

            res = save_frame_to_config(
                "spire_battle_card",
                {"x": 0.590, "y": 0.300, "w": 0.200, "h": 0.220},
                cfg_path=tmp_cfg,
            )
            self.assertTrue(res["ok"])
            self.assertAlmostEqual(res["updates"]["right"], 0.790, places=4)
            self.assertAlmostEqual(res["updates"]["top"], 0.520, places=4)

            res2 = save_frame_to_config(
                "spire_synergy_dock",
                {"x": 0.010, "y": 0.320, "w": 0.100, "h": 0.160},
                cfg_path=tmp_cfg,
            )
            self.assertTrue(res2["ok"])
            self.assertAlmostEqual(res2["updates"]["left"], 0.010, places=4)
            self.assertAlmostEqual(res2["updates"]["top"], 0.480, places=4)

            new_text = tmp_cfg.read_text(encoding="utf-8")
            self.assertIn("-- 右上角自绘战局情报卡", new_text)
            self.assertEqual(len(orig_text.splitlines()), len(new_text.splitlines()))

            # Unbound frame must be rejected cleanly
            with self.assertRaises(ValueError):
                save_frame_to_config("unknown_inline_frame", {"x": 0.1, "y": 0.5, "w": 0.6, "h": 0.04}, cfg_path=tmp_cfg)

            # Theme / OverheadBar & Batch Layout write-back must preserve Lua validity
            res_theme = save_theme_config(
                colors={"gold": "FFE07D"},
                fonts={"body": 0.0120},
                overhead={"w": 0.090, "showResist": False},
                full_custom=True,
                cfg_path=tmp_cfg,
            )
            self.assertTrue(res_theme["ok"])
            cfg_read = read_current_customization(cfg_path=tmp_cfg)
            self.assertEqual(cfg_read["colors"]["gold"], "FFE07D")
            self.assertAlmostEqual(cfg_read["overheadBar"]["w"], 0.090, places=3)
            self.assertFalse(cfg_read["overheadBar"]["showResist"])

            res_batch = save_batch_layouts(
                [
                    {"frameName": "spire_console_minimap", "rect": {"x": 0.010, "y": 0.008, "w": 0.140, "h": 0.140}},
                    {"frameName": "spire_topleft_bar", "rect": {"x": 0.010, "y": 0.548, "w": 0.170, "h": 0.042}},
                ],
                cfg_path=tmp_cfg,
            )
            self.assertEqual(res_batch["count"], 2)

    def test_lua_snippet_export(self) -> None:
        snip = generate_lua_snippet({
            "name": "spire_hud_bar",
            "parentId": 0,
            "sourceTag": "scripts/ui/spire_ui.lua:233",
            "rect": {"x": 0.03, "y": 0.524, "w": 0.74, "h": 0.046},
            "point": {"kind": "abs", "anchor": 1},
        })
        self.assertIn("Bridge.UI.setSize(frame, 0.740, 0.046)", snip)
        self.assertIn("Bridge.UI.Anchor.TOP, 0.400, 0.570", snip)

    def test_audit_catches_all_4_issue_types(self) -> None:
        fake_snap = {
            "nativeFrames": [
                {"id": "inventory", "name": "Inventory", "rect": {"x": 0.514, "y": 0.0, "w": 0.086, "h": 0.146}, "visible": True},
                {"id": "cmd_btn_2_0", "name": "CommandButton_2_0", "kind": "command_slot", "rect": {"x": 0.630, "y": 0.010, "w": 0.036, "h": 0.036}, "visible": True},
            ],
            "frames": [
                # Out of bounds + collides with inventory + occludes command slot on GameUI
                {"id": 1, "name": "bad_panel", "parentId": 0, "layer": "game", "tag": "BACKDROP", "effectiveVisible": True, "effectiveAlpha": 255,
                 "rect": {"x": 0.55, "y": -0.02, "w": 0.30, "h": 0.12}, "hasClick": False},
                # Overlapping buttons
                {"id": 2, "name": "btn_a", "parentId": 0, "tag": "BUTTON", "effectiveVisible": True,
                 "rect": {"x": 0.20, "y": 0.30, "w": 0.08, "h": 0.03}, "hasClick": True},
                {"id": 3, "name": "btn_b", "parentId": 0, "tag": "BUTTON", "effectiveVisible": True,
                 "rect": {"x": 0.22, "y": 0.30, "w": 0.08, "h": 0.03}, "hasClick": True},
                # Overflowing text
                {"id": 4, "name": "tiny_txt", "parentId": 0, "tag": "TEXT", "effectiveVisible": True,
                 "rect": {"x": 0.10, "y": 0.40, "w": 0.06, "h": 0.015}, "fontSize": 0.012,
                 "text": "这是一段非常长而且会折成很多行的中文文本用来验证文本溢出检测规则"},
            ],
        }
        codes = {iss["code"] for iss in audit_snapshot(fake_snap)}
        self.assertIn("OUT_OF_BOUNDS", codes)
        self.assertIn("NATIVE_COLLISION", codes)
        self.assertIn("NATIVE_OCCLUDED", codes)
        self.assertIn("BUTTON_OVERLAP", codes)
        self.assertIn("TEXT_OVERFLOW", codes)


class TestOffscreenRendererAndHttpServer(unittest.TestCase):
    def test_render_aspects_and_server_endpoints(self) -> None:
        runtime = StudioRuntime(initial_scene="combat")
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(runtime))
        port = server.server_address[1]
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1) HTML root
            with urllib.request.urlopen(base + "/") as r:
                self.assertEqual(r.status, 200)
                self.assertIn("War3 UI Studio", r.read().decode("utf-8"))

            # 2) GET /api/state
            with urllib.request.urlopen(base + "/api/state") as r:
                st = json.loads(r.read().decode("utf-8"))
                self.assertEqual(st["meta"]["scene"], "combat")
                self.assertIn("audit", st)
                self.assertIn("bindings", st)

            # 3) GET /api/tex
            tex_url = base + "/api/tex?path=" + urllib.parse.quote(r"ui\fill_obsidian.blp")
            with urllib.request.urlopen(tex_url) as r:
                self.assertEqual(r.status, 200)
                self.assertEqual(r.headers.get("X-Is-Placeholder"), "0")
                self.assertTrue(r.read().startswith(b"\x89PNG"))

            # 4) GET /api/export_png
            with urllib.request.urlopen(base + "/api/export_png?aspect=16:9-fit&nativeHud=1") as r:
                png_bytes = r.read()
                img = Image.open(io.BytesIO(png_bytes))
                self.assertEqual(img.size, (1600, 900))

            # 5) POST /api/scene
            req = urllib.request.Request(
                base + "/api/scene",
                data=json.dumps({"scene": "draft"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as r:
                st2 = json.loads(r.read().decode("utf-8"))
                self.assertEqual(st2["meta"]["scene"], "draft")
                self.assertEqual(st2["meta"]["luaErrors"], [])

            # 6) Direct 4:3 render check
            img43 = render_snapshot_to_image(st2, runtime.resolver, aspect="4:3", native_hud=True)
            self.assertEqual(img43.size, (1280, 960))

            # 7) Full customization endpoints (/api/textures, /api/custom_cfg)
            with urllib.request.urlopen(base + "/api/textures") as r:
                tx = json.loads(r.read().decode("utf-8"))
                self.assertTrue(tx["ok"])
                self.assertGreater(len(tx["textures"]), 10)
            with urllib.request.urlopen(base + "/api/custom_cfg") as r:
                cc = json.loads(r.read().decode("utf-8"))
                self.assertTrue(cc["ok"])
                self.assertIn("overheadBar", cc)
                self.assertIn("colors", cc)
        finally:
            server.shutdown()
            server.server_close()
            runtime.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
