#!/usr/bin/env python3
"""Automated unit & integration test suite for tools/damage_calc/."""
from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
import unittest
from urllib.request import Request, urlopen

CALC_DIR = Path(__file__).resolve().parent
REPO_ROOT = CALC_DIR.parents[1]
if str(CALC_DIR) not in sys.path:
    sys.path.insert(0, str(CALC_DIR))

from damage_audit import (  # noqa: E402
    collect_system_diagnostics,
    run_cross_verification,
    run_hero_parity_matrix,
)
from formula_engine import calculate_damage, cross_verify  # noqa: E402
from sandbox_client import DamageSandboxClient, resolve_lua_bin  # noqa: E402
from server import DamageStudioRuntime, make_handler  # noqa: E402


class TestDamageCalcAndVerification(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = DamageSandboxClient(REPO_ROOT)
        cls.catalog = cls.client.get_catalog()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.close()

    def test_catalog_completeness(self) -> None:
        self.assertEqual(len(self.catalog["heroList"]), 17)
        self.assertIn("H011", self.catalog["heroes"])
        self.assertTrue(any(b.get("hero") == "H011" for b in self.catalog["blessings"]))
        self.assertEqual([hero["id"] for hero in self.catalog["heroList"]], self.catalog["heroOrder"])
        self.assertEqual(len(self.catalog["relics"]), 35)
        self.assertEqual(len(self.catalog["synergyOrder"]), 5)
        self.assertEqual(len(self.catalog["reactions"]), 10)
        self.assertGreaterEqual(len(self.catalog["blessings"]), 36)

    def test_all_cross_verification_scenarios_zero_drift(self) -> None:
        res = run_cross_verification(self.client)
        self.assertGreaterEqual(res["total"], 119)
        self.assertEqual(res["failed"], 0, f"Mismatched scenarios: {[x for x in res['items'] if not x['matched']]}")
        self.assertTrue(res["allMatched"])
        self.assertLessEqual(res["maxDiff"], 1.0)

    def test_attr_caps_and_no_double_spell_amp(self) -> None:
        req = {
            "heroId": "H009",
            "level": 15,
            "slot": "q",
            "skillLevel": 5,
            "equipTier": 5,
            "relics": ["r_arcane_1", "r_arcane_3", "r_arcane_5", "r_arcane_6", "r_thunder_5", "r_thunder_6", "r_dual_4"],
            "blessings": ["b_gen_arcane", "b_mech_overclock", "b_mech_mana_surge", "b_gen_aegis"],
            "target": {"floor": 15, "kind": "boss"},
        }
        fres = calculate_damage(self.catalog, req)
        lres = self.client.simulate(req)
        cmp_res = cross_verify(fres, lres)
        self.assertTrue(cmp_res["matched"], cmp_res)
        self.assertLessEqual(fres["totals"]["crit"], 80.0)
        self.assertLessEqual(fres["totals"]["spellCrit"], 80.0)
        self.assertLessEqual(fres["totals"]["cdr"], 50.0)
        self.assertTrue(lres["noCrit"]["hits"][0]["skipPipelineSpellAmp"])

    def test_hero_parity_matrix_across_tiers(self) -> None:
        for floor_num in (1, 5, 10, 15):
            par = run_hero_parity_matrix(self.client, floor_num=floor_num)
            self.assertEqual(len(par["heroes"]), len(self.catalog["heroOrder"]))
            for h in par["heroes"]:
                self.assertTrue(h["allLuaMatched"], f"Lua mismatch for {h['heroId']} at {floor_num}F")
                self.assertGreater(h["singleTargetDpsPostArmor"], 0.0)
                self.assertTrue(h["antiOneShotPass"], f"Anti-oneshot failed for {h['heroId']} at {floor_num}F")

    def test_wave_timing_geometry_and_combo(self) -> None:
        for hero, slot, combo, target, blessings, times in [
            ("H013", "q", False, {}, [], [0]),
            ("H013", "q", True, {}, [], [0, 0]),
            ("H013", "r", False, {"x": 0, "y": 260}, [], []),
            ("H013", "r", False, {"x": 0, "y": 160}, [], [1]),
            ("H014", "w", False, {}, ["b_h014_w"], [0.2]),
            ("H014", "w", True, {}, ["b_h014_w"], [0.2, 0.6]),
            ("H014", "r", False, {}, [], [0.4, 1.3, 2.2]),
            ("H018", "e", True, {"x": 550}, ["b_h018_e"], [.45]),
            ("H018", "r", False, {"x": 600}, ["b_h018_r"], [0, .95]),
            ("H018", "e", False, {"x": 921}, [], []),
            ("H017", "e", False, {"x": 236}, [], []),
            ("H017", "e", True, {"x": 600}, ["b_h017_e"], [0]),
            ("H017", "e", True, {"x": 731}, [], []),
            ("H017", "r", False, {"x": 720}, ["b_h017_r"], [0, .6, 1.2]),
            ("H016", "q", True, {}, ["b_h016_q"], [.30, .30]),
            ("H016", "w", False, {}, [], [.85]),
            ("H016", "e", False, {}, [], [0, .35, .70]),
            ("H016", "r", False, {}, ["b_h016_r"], [2.35, 2.75]),
            ("H019", "q", False, {}, [], [0, 0.4]),
            ("H019", "w", False, {}, [], [0]),
            ("H019", "e", False, {}, [], [0.4]),
            ("H019", "r", False, {}, [], [0.7]),
            ("H015", "q", False, {}, [], [0, 1, 2]),
            ("H015", "q", True, {}, [], [0, 0, 2]),
            ("H015", "e", False, {"x": 5}, [], [.05]),
            ("H015", "e", False, {"x": 380}, [], [.25]),
            ("H015", "e", False, {"x": 760}, [], [.50]),
            ("H015", "e", False, {"x": 761}, [], []),
            ("H015", "r", False, {"targetCount": 3}, ["b_h015_r"], [0, 0.4, 0.8, 1.2]),
        ]:
            with self.subTest(hero=hero, slot=slot, combo=combo, target=target):
                req = {"heroId": hero, "slot": slot, "level": 15, "skillLevel": 3, "target": target,
                       "heroState": {"comboReady": combo}, "blessings": blessings}
                formula = calculate_damage(self.catalog, req)
                lua = self.client.simulate(req)
                self.assertTrue(lua["noCrit"]["castOk"])
                self.assertTrue(cross_verify(formula, lua)["matched"])
                self.assertEqual([hit["time"] for hit in formula["hits"]], times)
                self.assertEqual([round(hit["time"], 2) for hit in lua["noCrit"]["hits"]], times)

    def test_tinglan(self) -> None:
        # The staged E mirror lies 300 units left of the cursor axis. An echo
        # can reach slightly beyond the tip of the primary blade.
        for slot, state, blessings, target, times in [
            ("q", {}, [], {"x": 128}, [.15]),
            ("q", {}, [], {"x": 640}, [.35]),
            ("q", {"comboReady": True}, [], {"x": 125}, [.15, .25]),
            ("q", {"comboReady": True}, ["b_h020_q"], {"x": 0, "y": 320}, [.25, .30]),
            ("q", {"comboReady": True}, [], {"x": 650}, [.35]),
            ("q", {"comboReady": True}, [], {"x": 690}, []),
            ("w", {}, [], {}, [.55]),
            ("w", {"rainParry": True}, [], {"x": 294}, [.25]),
            ("w", {"rainParry": True}, [], {"x": 295}, []),
            ("e", {}, [], {"x": 528}, [0]),
            ("e", {}, [], {"x": 529}, []),
            ("r", {}, [], {"x": 1075}, [.25,.9,2.25]),
            ("r", {"rainCatch": True}, [], {}, [.25,.9,2.25]),
            ("r", {"rainCatch": True}, ["b_h020_r"], {"x": 0, "y": -400}, [.25,.9,2.25]),
            ("r", {"rainCatch": True}, ["b_h020_r"], {"x": 1076}, []),
        ]:
            with self.subTest(slot=slot,state=state,blessings=blessings,target=target):
                req = {"heroId": "H020", "slot": slot, "level": 15, "skillLevel": 3 if slot == "r" else 5,
                       "target": dict({"floor": 10, "kind": "boss"}, **target),
                       "heroState": state, "blessings": blessings}
                formula = calculate_damage(self.catalog, req)
                lua = self.client.simulate(req)
                self.assertTrue(lua["noCrit"]["castOk"], lua["noCrit"].get("castErr"))
                check = cross_verify(formula, lua)
                self.assertTrue(check["matched"], check)
                self.assertEqual([hit["time"] for hit in formula["hits"]], times)
                self.assertEqual([round(hit["time"], 2) for hit in lua["noCrit"]["hits"]], times)

    def test_serea_star_marks_and_returns(self) -> None:
        for slot, state, blessings, target, times in [
            ("q", {}, [], {"x": 730}, [0.4]),
            ("q", {}, [], {"x": 816}, []),
            ("q", {"starStacks": 2}, [], {}, [0, 0.4]),
            ("w", {"starStacks": 1}, [], {"x": 570}, [0]),
            ("w", {}, [], {"x": 577}, []),
            ("e", {"starStacks": 3}, [], {}, [0.4]),
            ("e", {"starStacks": 3}, ["b_h019_e"], {}, [0.4]),
            ("e", {"starStacks": 2}, ["b_h019_e"], {"x": 900}, [0.4]),
            ("r", {"starStacks": 3}, [], {}, [0.7]),
            ("r", {"starStacks": 3}, ["b_h019_r"], {}, [0.7]),
            ("r", {"starStacks": 3}, ["b_h019_r"], {"x": 1180}, []),
        ]:
            with self.subTest(slot=slot, state=state, blessings=blessings, target=target):
                req = {"heroId": "H019", "slot": slot, "level": 15, "skillLevel": 3 if slot == "r" else 5,
                       "target": dict({"floor": 10, "kind": "boss"}, **target),
                       "heroState": state, "blessings": blessings}
                formula = calculate_damage(self.catalog, req)
                lua = self.client.simulate(req)
                self.assertTrue(lua["noCrit"]["castOk"], lua["noCrit"].get("castErr"))
                check = cross_verify(formula, lua)
                self.assertTrue(check["matched"], check)
                self.assertEqual([hit["time"] for hit in formula["hits"]], times)
                self.assertEqual([round(hit["time"], 2) for hit in lua["noCrit"]["hits"]], times)
        boosted = calculate_damage(self.catalog, {"heroId": "H019", "slot": "e", "level": 15, "skillLevel": 5,
                                                  "heroState": {"starStacks": 3}, "blessings": ["b_h019_e"],
                                                  "target": {"floor": 10, "kind": "boss"}})
        plain = calculate_damage(self.catalog, {"heroId": "H019", "slot": "e", "level": 15, "skillLevel": 5,
                                                "target": {"floor": 10, "kind": "boss"}})
        self.assertGreater(boosted["noCritTotal"], plain["noCritTotal"] * 1.5)

    def test_wave_shield_and_chain(self) -> None:
        for hero in ("H013", "H014", "H015"):
            for ai in (False, True):
                req = {"heroId": hero, "slot": "e", "level": 10, "isAI": ai, "simDuration": 0}
                formula = calculate_damage(self.catalog, req)
                lua = self.client.simulate(req)
                self.assertTrue(lua["noCrit"]["castOk"])
                self.assertEqual(formula["shieldGranted"], lua["heroDerived"]["shieldAfterCast"])
                self.assertEqual(formula["shieldGranted"] > 0, hero == "H013")
                self.assertEqual(lua["noCrit"]["hitCount"], 0)
        for count in (1, 3):
            req = {"heroId": "H015", "slot": "r", "level": 15, "skillLevel": 3,
                   "blessings": ["b_mech_chain"], "target": {"targetCount": count}, "simDuration": 0.39}
            formula = calculate_damage(self.catalog, req)
            lua = self.client.simulate(req)
            self.assertTrue(cross_verify(formula, lua)["matched"])
            self.assertEqual(lua["noCrit"]["hitCount"], 1)
            self.assertEqual(lua["noCrit"]["allHitsCount"], count + int(count > 1))

    def test_existing_hero_combo_and_forms(self) -> None:
        def simulate(hero, slot, state):
            req = {"heroId": hero, "level": 15, "slot": slot, "skillLevel": 5, "heroState": state,
                   "target": {"kind": "boss", "floor": 10}}
            formula = calculate_damage(self.catalog, req)
            lua = self.client.simulate(req)
            self.assertTrue(cross_verify(formula, lua)["matched"])
            self.assertAlmostEqual(formula["effectiveCd"], lua["heroDerived"]["effectiveCd"])
            return formula

        normal = simulate("H007", "q", {})
        marked = simulate("H007", "q", {"comboReady": True})
        self.assertEqual((normal["hitCount"], marked["hitCount"]), (1, 1))
        self.assertGreater(marked["noCritTotal"], normal["noCritTotal"])

        regular = simulate("H012", "q", {})
        entered = simulate("H012", "q", {"mindRealm": True})
        full = simulate("H012", "q", {"swordForce": 6})
        self.assertGreater(entered["noCritTotal"], regular["noCritTotal"])
        self.assertEqual(entered["noCritTotal"], full["noCritTotal"])

    def test_boss_guard_resolves_after_crit_and_resistance(self) -> None:
        req = {"heroId": "H015", "slot": "r", "level": 15, "skillLevel": 3, "equipTier": 3,
               "target": {"floor": 15, "kind": "boss", "hpPct": 0.505, "bossPhaseShield": True}}
        lua = self.client.simulate(req)
        formula = calculate_damage(self.catalog, req)
        check = cross_verify(formula, lua)
        self.assertTrue(check["matched"], check)
        self.assertTrue(lua["target"]["bossPhaseTriggered"])
        self.assertGreater(check["luaHitCount"], check["luaCritHitCount"])
        self.assertAlmostEqual(formula["noCritTotal"], formula["critTotal"])
        self.assertAlmostEqual(lua["target"]["hpAfter"], lua["target"]["realMaxHp"] * 0.5)

    def test_survival_combat_profile(self) -> None:
        proc = subprocess.run(
            [resolve_lua_bin(), str(CALC_DIR / "survival.lua"), "H013", "1", "1", "0", "combat"],
            cwd=REPO_ROOT, text=True, encoding="utf-8", capture_output=True, check=True,
        )
        rows = [line.split() for line in proc.stdout.splitlines() if line.startswith("H013 ")]
        self.assertEqual([r[5] for r in rows[:-1]], ["5", "10", "15", "20"])
        summary = dict(item.split("=", 1) for item in rows[-1][2:])
        offer, kills = summary["firstOffer"].split("s@")
        self.assertGreaterEqual(float(offer), float(summary["threshold"]))
        self.assertGreaterEqual(int(kills), 30)
        self.assertNotIn("H013", summary["choices"].split(","))
        self.assertGreater(int(summary["casts"]), 0)
        self.assertGreater(float(summary["incoming"]), 0)
        self.assertGreater(int(summary["peakFx"]), 0)

    def test_cli_commands_and_json_output(self) -> None:
        cmd_calc = [
            sys.executable, str(CALC_DIR / "cli.py"), "calc",
            "--hero", "H012", "--slot", "e", "--level", "10", "--skill-lv", "5",
            "--sword-force", "6", "--floor", "10", "--target", "boss", "--json",
        ]
        p1 = subprocess.run(cmd_calc, cwd=REPO_ROOT, capture_output=True, text=True, check=True)
        d1 = json.loads(p1.stdout)
        self.assertTrue(d1["crossVerify"]["matched"])

        cmd_cmp = [
            sys.executable, str(CALC_DIR / "cli.py"), "compare",
            "--floor", "10", "--target", "boss", "--json",
        ]
        p2 = subprocess.run(cmd_cmp, cwd=REPO_ROOT, capture_output=True, text=True, check=True)
        d2 = json.loads(p2.stdout)
        self.assertEqual(len(d2["heroes"]), len(self.catalog["heroOrder"]))

    def test_http_server_endpoints(self) -> None:
        runtime = DamageStudioRuntime()
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(runtime))
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/catalog", timeout=10) as r:
                cat_data = json.loads(r.read().decode("utf-8"))
                self.assertTrue(cat_data["ok"])
                self.assertEqual(len(cat_data["catalog"]["heroList"]), len(self.catalog["heroOrder"]))

            req = Request(
                f"http://127.0.0.1:{port}/api/calc",
                data=json.dumps({"heroId": "H008", "level": 10, "slot": "q", "skillLevel": 4}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req, timeout=10) as r:
                calc_data = json.loads(r.read().decode("utf-8"))
                self.assertTrue(calc_data["ok"])
                self.assertTrue(calc_data["crossVerify"]["matched"])

            with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                html = r.read().decode("utf-8")
                self.assertIn("Astral Spire", html)
        finally:
            httpd.shutdown()
            httpd.server_close()
            runtime.close()

    def test_system_diagnostics_present(self) -> None:
        diags = collect_system_diagnostics(self.catalog)
        self.assertGreaterEqual(len(diags), 7)

    def test_damage_fixes_verified_against_live_lua(self) -> None:
        # 1) H009 R eternal shred stacks up to 5 (+30%)
        req_h009 = {
            "heroId": "H009", "level": 15, "slot": "r", "skillLevel": 3,
            "blessings": ["b_h009_r"], "target": {"floor": 15, "kind": "boss"},
        }
        f9 = calculate_damage(self.catalog, req_h009)
        l9 = self.client.simulate(req_h009)
        self.assertTrue(cross_verify(f9, l9)["matched"])
        # Hit #6+ must be strictly larger than hit #1/#2 due to 5-stack shred
        self.assertGreater(f9["hits"][5]["noCritFinal"], f9["hits"][0]["noCritFinal"])

        # 2) H001 Q Lv.5 skill true damage triggers crit
        req_h001 = {
            "heroId": "H001", "level": 13, "slot": "q", "skillLevel": 5,
            "blessings": ["b_gen_crit"], "target": {"floor": 12},
        }
        f1 = calculate_damage(self.catalog, req_h001)
        l1 = self.client.simulate(req_h001)
        self.assertTrue(cross_verify(f1, l1)["matched"])
        self.assertGreater(f1["critTotal"], f1["noCritTotal"])

    def test_custom_resist_phys_mag_and_true(self) -> None:
        # 1) Physical auto-attack flat subtraction + floor=1
        req_phys = {
            "heroId": "H001", "level": 1, "slot": "auto",
            "target": {"floor": 1, "physRes": 200, "magRes": 50},
        }
        fp = calculate_damage(self.catalog, req_phys)
        lp = self.client.simulate(req_phys)
        self.assertTrue(cross_verify(fp, lp)["matched"], cross_verify(fp, lp))
        self.assertEqual(fp["noCritTotal"], 1.0)

        # 2) Magic damage respects 75% magRes cap (input 90% -> clamped to 75% -> 25% taken)
        req_mag = {
            "heroId": "H009", "level": 1, "slot": "q", "skillLevel": 1,
            "target": {"floor": 1, "physRes": 0, "magRes": 90},
        }
        fm = calculate_damage(self.catalog, req_mag)
        lm = self.client.simulate(req_mag)
        self.assertTrue(cross_verify(fm, lm)["matched"], cross_verify(fm, lm))
        self.assertAlmostEqual(fm["noCritTotal"], lm["noCrit"]["primaryTotal"], places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
