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
    "equip", "bonds", "skills", "shop", "event", "talents", "meta", "victory", "tactics", "field_event", "final_boss",
    "remi_boss",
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

    def test_lobby_selection_font_and_coop(self) -> None:
        def visible(snap):
            self.assertEqual(snap["meta"]["luaErrors"], [])
            self.assertEqual(audit_snapshot(snap), [])
            return {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}

        frames = visible(self.client.set_scene("lobby"))
        self.assertEqual(frames["spire_lobby_brand"]["font"], r"resource\ui\spire_serif.ttf")
        self.assertFalse(frames["spire_lobby_rules"].get("font"))
        self.assertNotIn("spire_lobby_ready_hit", frames)
        for key in ("h_H007", "ai_SOLO", "d_4"):
            frames = visible(self.client.click(frames[f"spire_lobby_{key}_hit"]["id"]))
            self.assertEqual(frames[f"spire_lobby_{key}_fill"]["texture"], r"ui\fill_tab_active.blp")
        self.assertIn("希尔维娅", frames["spire_lobby_sum"]["text"])
        self.assertIn("独行", frames["spire_lobby_ai_info"]["text"])
        self.assertIn("195%", frames["spire_lobby_diff_info"]["text"])
        frames = visible(self.client.call({"cmd": "set_scene", "scene": "lobby", "coop4": True}))
        self.assertNotIn("spire_lobby_ai_SOLO_hit", frames)
        self.assertIn("P4", frames["spire_lobby_roster"]["text"])
        frames = visible(self.client.click(frames["spire_lobby_ready_hit"]["id"]))
        self.assertIn("1 / 4", frames["spire_lobby_ai_info"]["text"])

    def test_hero_text_layout(self) -> None:
        for hid in ("H001", "H004", "H005", "H007", "H008", "H009", "H010", "H011", "H012"):
            for scene in ("skills", "draft"):
                snap = self.client.set_scene(scene, hero_id=hid)
                self.assertEqual(snap["meta"]["luaErrors"], [])
                self.assertEqual(audit_snapshot(snap), [], (scene, hid))
                frames = {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
                self.assertNotIn("spire_top_banner", frames)
                if hid == "H011" and scene == "skills":
                    visible = "\n".join(f.get("text") or "" for f in frames.values())
                    for title in ("踏光斩","游龙护身","贯日龙息","岁龙天降"):
                        self.assertIn(title, visible)
                    self.assertNotIn("技能位待改造", visible)
                if scene == "draft":
                    self.assertEqual(frames["draft_modal_title"]["font"], r"resource\ui\spire_serif.ttf")
                    self.assertIn("oracle.blp", frames["draft_modal_card_1_fill"]["texture"])

    def test_live_motion_does_not_move_hit_targets(self) -> None:
        def frames(snap):
            self.assertEqual(snap["meta"]["luaErrors"], [])
            return {f["name"]: f for f in snap["frames"]}

        first = frames(self.client.set_scene("combat"))
        tick = lambda: frames(self.client.call({"cmd": "tick", "dt": .04}))
        second = tick()
        self.assertEqual(first["spire_boss_now_hit"]["rect"], second["spire_boss_now_hit"]["rect"])
        self.assertNotEqual(first["spire_boss_now_shine"]["rect"], second["spire_boss_now_shine"]["rect"])
        engaged = frames(self.client.click(second["spire_boss_now_hit"]["id"]))
        self.assertTrue(engaged["spire_boss_health"]["effectiveVisible"])
        self.assertFalse(engaged["spire_boss_now_shine"]["effectiveVisible"])
        first = frames(self.client.set_scene("draft"))
        name = "draft_modal_card_1"
        self.client.hover(first[name+"_btn"]["id"])
        middle = tick()
        self.assertGreater(middle["draft_modal"]["alpha"],first["draft_modal"]["alpha"])
        self.assertGreater(middle[name+"_band"]["rect"]["w"],first[name+"_band"]["rect"]["w"])
        self.client.hover(None)
        for _ in range(7):
            last = tick()
        self.assertEqual(last["draft_modal"]["alpha"],255)
        self.assertAlmostEqual(last[name+"_band"]["rect"]["w"],first[name+"_band"]["rect"]["w"])

    def test_combat_sweeps_and_card_arrival(self) -> None:
        def frames(snap):
            self.assertFalse(snap["meta"]["luaErrors"])
            return {f["name"]:f for f in snap["frames"]}

        first = frames(self.client.set_scene("combat",hero_id="H010"))
        for _ in range(10):
            live = frames(self.client.call({"cmd":"tick","dt":0.034}))
        for key in ("hero_status_hp_shine","hero_status_mp_shine","spire_clock_comet",
                    "spire_act_skills_shine","spire_boss_now_shine","spire_qc_bar_shine"):
            self.assertTrue(live[key]["effectiveVisible"],key)
            self.assertTrue(live[key]["ignoreTrack"],key)
            self.assertGreater(live[key]["alpha"],80,key)
            self.assertGreater(live[key]["rect"]["x"],first[key]["rect"]["x"],key)
        draft = frames(self.client.set_scene("draft"))
        for _ in range(4):
            mid = frames(self.client.call({"cmd":"tick","dt":.034}))
        self.assertGreater(mid["draft_modal_card_1_icon"]["rect"]["w"],
                           mid["draft_modal_card_3_icon"]["rect"]["w"])
        self.assertEqual(mid["draft_modal_card_3_btn"]["rect"],draft["draft_modal_card_3_btn"]["rect"])
        self.assertFalse(mid["spire_clock_comet"]["effectiveVisible"])

    def test_boss_challenge_button(self) -> None:
        def visible(snap):
            return {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
        snap = self.client.set_scene("combat")
        hit = visible(snap)["spire_boss_now_hit"]
        active = self.client.click(hit["id"])
        self.assertEqual(active["meta"]["luaErrors"], [])
        self.assertIn("激战", visible(active)["spire_top_txt"]["text"])
        self.assertIn("横向躲避", visible(active)["spire_qc_rew_t"]["text"])
        self.assertEqual(audit_snapshot(active), [])
        self.assertNotIn("spire_boss_now_hit", visible(active))
        self.assertNotIn("spire_boss_now_hit", visible(self.client.set_scene("draft")))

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

    def test_combat_attribute_grid_and_inspection(self) -> None:
        for hero, gems in (("H001", 0), ("H004", 0), ("H005", 0), ("H007", 0),
                           ("H008", 2), ("H009", 4), ("H010", 4), ("H011", 0)):
            with self.subTest(hero=hero):
                snap = self.client.set_scene("combat", hero_id=hero)
                self.assertEqual(audit_snapshot(snap), [])
                frames = {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
                self.assertEqual(frames["hero_status_name"]["font"], r"resource\ui\spire_serif.ttf")
                icon = frames["hero_status_icon"]["rect"]
                self.assertAlmostEqual(icon["w"], icon["h"])
                self.assertEqual(sum(n.startswith("hero_status_prism_") for n in frames), gems)
                for i in range(1, 10):
                    key = frames[f"hero_stat_key_{i}"]["rect"]
                    val = frames[f"hero_stat_value_{i}"]["rect"]
                    self.assertLessEqual(key["x"] + key["w"], val["x"] + 0.00001)
                    self.assertAlmostEqual(val["x"], frames[f"hero_stat_value_{1+(i-1)%3}"]["rect"]["x"])
                tip = self.client.hover(frames["hero_status_inspect"]["id"])
                self.assertEqual(audit_snapshot(tip), [])
                body = {f["name"]: f for f in tip["frames"] if f["effectiveVisible"]}
                self.assertIn("攻击加成", body["hero_status_tip_body"]["text"])
                self.assertIn("护盾", body["hero_status_tip_right"]["text"])
                modal = self.client.click(frames["spire_act_equip_hit"]["id"])
                visible = {f["name"] for f in modal["frames"] if f["effectiveVisible"]}
                self.assertNotIn("hero_status_tip", visible)
                self.assertNotIn("spire_relic_bar", visible)

    def test_bond_progress_and_effects(self) -> None:
        def visible(snap):
            self.assertEqual(snap["meta"]["luaErrors"], [])
            self.assertEqual(audit_snapshot(snap), [])
            return {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}

        combat = visible(self.client.set_scene("combat"))
        empty = visible(self.client.click(combat["spire_act_bonds_hit"]["id"]))
        self.assertIn("尚未获得", empty["spire_bond_owned"]["text"])
        self.assertNotIn("spire_action_dock", empty)
        view = visible(self.client.set_scene("bonds"))
        self.assertIn("已有 5 件", view["spire_bond_header"]["text"])
        self.assertIn("当前生效", view["spire_bond_status_4"]["text"])
        self.assertIn("还差 1 件", view["spire_bond_status_6"]["text"])
        self.assertIn("冰火双生冠", view["spire_bond_owned"]["text"])
        for tag, effect in [("blood","复活"), ("arcane","齐射"), ("thunder","落雷"),
                            ("flame","烈焰爆震"), ("frost","冻结")]:
            view = visible(self.client.click(view["spire_bond_tab_"+tag+"_hit"]["id"]))
            self.assertIn(effect, view["spire_bond_desc_6"]["text"])
        closed = visible(self.client.click(view["spire_bonds_close_hit"]["id"]))
        self.assertIn("spire_act_bonds_hit", closed)

    def test_equipment_readability_and_live_cost(self) -> None:
        snap = self.client.set_scene("combat")
        frames = {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
        for i in range(1, 7):
            icon = frames[f"spire_relic_ico_{i}"]["rect"]
            for key in ("more", "stk"):
                txt = frames[f"spire_relic_{key}_{i}"]["rect"]
                self.assertLessEqual(icon["x"] + icon["w"], txt["x"])
        self.assertIn("满级", frames["spire_relic_stk_5"]["text"])
        self.assertIn("购入", frames["spire_relic_more_6"]["text"])
        hit = frames["spire_relic_hit_1"]["id"]
        self.client.hover(hit)
        after = self.client.click(hit)
        self.assertEqual(audit_snapshot(after), [])
        view = {f["name"]: f for f in after["frames"] if f["effectiveVisible"]}
        self.assertIn("425金", view["spire_relic_stk_1"]["text"])
        self.assertIn("还差 105 金", view["kit_tooltip_body"]["text"])
        denied = self.client.click(hit)
        self.assertIn("L6", next(f["text"] for f in denied["frames"] if f["name"] == "spire_relic_more_1"))

    def test_full_set_shortcut_opens_forge_without_spending(self) -> None:
        shop = self.client.set_scene("shop")
        close = next(f["id"] for f in shop["frames"] if f["name"] == "spire_equip_close_hit")
        combat = self.client.click(close)
        frames = {f["name"]: f for f in combat["frames"] if f["effectiveVisible"]}
        self.assertIn("星铸", frames["spire_relic_stk_1"]["text"])
        reopened = self.client.click(frames["spire_relic_hit_1"]["id"])
        visible = {f["name"]: f for f in reopened["frames"] if f["effectiveVisible"]}
        self.assertIn("金币 5820", visible["spire_equip_title"]["text"])
        self.assertNotIn("draft_modal", visible)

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

    def test_journal_pages(self) -> None:
        snap = self.client.set_scene("meta")
        def frame(name):
            return next(f for f in snap["frames"] if f["effectiveVisible"] and f["name"] == name)
        visited = set()
        for _ in range(10):
            visited.add(frame("ui_core_meta_rule_val")["text"])
            snap = self.client.click(frame("ui_core_meta_next_hit")["id"])
            self.assertEqual(audit_snapshot(snap), [])
            self.assertFalse(snap["meta"].get("luaErrors"))
        self.assertEqual(len(visited), 10)
        self.assertIn("最长生存", frame("ui_core_meta_rule_val")["text"])
        snap = self.client.click(frame("ui_core_meta_prev_hit")["id"])
        self.assertIn("双系传说", frame("ui_core_meta_rule_val")["text"])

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

    def test_forge_pick_returns_to_readable_combat_hud(self) -> None:
        for hero in ("H001", "H004", "H005", "H007", "H008", "H009", "H010", "H011", "H012"):
            with self.subTest(hero=hero):
                self.check_forge_pick(hero)

    def check_forge_pick(self, hero: str) -> None:
        snap = self.client.set_scene("shop", hero_id=hero)
        for prefix in ("spire_eq_btn_weapon", "draft_modal_card_1"):
            button = next(frame for frame in snap["frames"] if frame["effectiveVisible"]
                          and frame["hasClick"] and frame["name"].startswith(prefix))
            snap = self.client.click(button["id"])
            self.assertFalse(snap["meta"]["luaErrors"])
            self.assertEqual(audit_snapshot(snap), [])
        frames = {frame["name"]: frame for frame in snap["frames"]}
        self.assertFalse(frames["draft_modal"]["effectiveVisible"])
        self.assertTrue(frames["hero_status_ext"]["effectiveVisible"])
        self.assertTrue(any("金币 820" in (frame.get("text") or "") and "遗物 11" in frame["text"]
                            for frame in snap["frames"]))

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

    def test_remi_boss_bar_visible(self) -> None:
        snap = self.client.set_scene("remi_boss")
        self.assertEqual(snap["meta"]["luaErrors"], [])
        self.assertEqual(audit_snapshot(snap), [])
        frames = {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
        self.assertIn("spire_boss_bar", frames, "boss bar must be visible for Remilia")
        self.assertIn("红月之主·蕾咪", frames["spire_boss_bar_name"]["text"])
        self.assertIn("66%", frames["spire_boss_bar_pct"]["text"])
        self.assertIn("/", frames["spire_boss_bar_hp"]["text"])
        self.assertGreater(frames["spire_boss_bar_fill"]["rect"]["w"], 0.15)
        self.assertLess(frames["spire_boss_bar_fill"]["rect"]["w"], 0.30)
        self.assertNotIn("spire_top_toggle_hit", frames, "collapse toggle yields to boss bar")

    def test_armory_shop_grid_interaction(self) -> None:
        snap = self.client.set_scene("combat")
        frames = {f["name"]: f for f in snap["frames"] if f["effectiveVisible"]}
        self.assertIn("spire_console_inventory", frames)
        self.assertIn("属性商店", frames["spire_ci_head"]["text"])
        for i in range(1, 7):
            self.assertIn(f"spire_armory_slot_{i}", frames)
            self.assertIn(f"spire_armory_hit_{i}", frames)
        hit1 = frames["spire_armory_hit_1"]["id"]
        hovered = self.client.hover(hit1)
        self.assertEqual(audit_snapshot(hovered), [])
        tip = next(f for f in hovered["frames"] if f["name"] == "kit_tooltip" and f["effectiveVisible"])
        body = next(f for f in hovered["frames"] if f["name"] == "kit_tooltip_body")
        self.assertIn("力量", body["text"])
        after = self.client.click(hit1)
        self.assertEqual(audit_snapshot(after), [])
        view = {f["name"]: f for f in after["frames"] if f["effectiveVisible"]}
        self.assertIn("L1", view["spire_armory_badge_1"]["text"])
        self.assertIn("90金", view["spire_armory_cost_1"]["text"])
        # Kill-growth item purchase shows owned / stacking state after one click.
        hit4 = view["spire_armory_hit_4"]["id"]
        self.client.hover(None)
        after_kill = self.client.click(hit4)
        self.assertEqual(audit_snapshot(after_kill), [])
        view2 = {f["name"]: f for f in after_kill["frames"] if f["effectiveVisible"]}
        self.assertIn("杀", view2["spire_armory_badge_4"]["text"])
        self.assertIn("0/60", view2["spire_armory_cost_4"]["text"])
        self.client.hover(None)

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

            with urllib.request.urlopen(base + "/api/spire_serif.ttf") as r:
                self.assertEqual(r.read(4), b"\x00\x01\x00\x00")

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
