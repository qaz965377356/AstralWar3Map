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
from sandbox_client import DamageSandboxClient  # noqa: E402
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
        self.assertEqual(len(self.catalog["heroList"]), 8)
        self.assertEqual(len(self.catalog["relics"]), 35)
        self.assertEqual(len(self.catalog["synergyOrder"]), 5)
        self.assertEqual(len(self.catalog["reactions"]), 10)
        self.assertGreaterEqual(len(self.catalog["blessings"]), 36)

    def test_all_75_cross_verification_scenarios_zero_drift(self) -> None:
        res = run_cross_verification(self.client)
        self.assertGreaterEqual(res["total"], 70)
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
            self.assertEqual(len(par["heroes"]), 8)
            for h in par["heroes"]:
                self.assertTrue(h["allLuaMatched"], f"Lua mismatch for {h['heroId']} at {floor_num}F")
                self.assertGreater(h["singleTargetDpsPostArmor"], 0.0)
                self.assertTrue(h["antiOneShotPass"], f"Anti-oneshot failed for {h['heroId']} at {floor_num}F")

    def test_cli_commands_and_json_output(self) -> None:
        cmd_calc = [
            sys.executable, str(CALC_DIR / "cli.py"), "calc",
            "--hero", "H011", "--slot", "e", "--level", "10", "--skill-lv", "5",
            "--incandescence", "40", "--floor", "10", "--target", "boss", "--json",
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
        self.assertEqual(len(d2["heroes"]), 8)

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
                self.assertEqual(len(cat_data["catalog"]["heroList"]), 8)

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

        # 3) H011 E Lv.5 forced crit scales with spellCritDmg (+28% from b_h011_e -> 1.93x)
        req_h011 = {
            "heroId": "H011", "level": 14, "slot": "e", "skillLevel": 5,
            "blessings": ["b_h011_e"], "heroState": {"incandescence": 40},
            "target": {"floor": 14, "kind": "boss"},
        }
        f11 = calculate_damage(self.catalog, req_h011)
        l11 = self.client.simulate(req_h011)
        self.assertTrue(cross_verify(f11, l11)["matched"])
        self.assertAlmostEqual(f11["hits"][0]["critMult"], 1.93, places=2)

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
