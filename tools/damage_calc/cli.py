#!/usr/bin/env python3
"""Command-line Damage Calculator, Hero Parity Comparator, and Live-Lua Verifier."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
import sys
from typing import Any, Dict, List

CALC_DIR = Path(__file__).resolve().parent
if str(CALC_DIR) not in sys.path:
    sys.path.insert(0, str(CALC_DIR))

from damage_audit import collect_system_diagnostics, run_cross_verification, run_hero_parity_matrix  # noqa: E402
from formula_engine import calculate_damage, cross_verify  # noqa: E402
from sandbox_client import DamageSandboxClient, resolve_lua_bin  # noqa: E402


def _parse_csv(val: str) -> List[str]:
    if not val:
        return []
    return [x.strip() for x in val.split(",") if x.strip()]


def _build_req_from_args(args: argparse.Namespace) -> Dict[str, Any]:
    equip_tier = int(args.equip_tier or 0)
    equip = {}
    for k in ("weapon", "armor", "trinket", "boots"):
        v = getattr(args, f"equip_{k}", None)
        if v is not None:
            equip[k] = int(v)
    req: Dict[str, Any] = {
        "heroId": args.hero,
        "isAI": bool(args.ai),
        "level": int(args.level),
        "slot": args.slot,
        "equipTier": equip_tier,
        "equip": equip,
        "relics": _parse_csv(args.relics),
        "blessings": _parse_csv(args.blessings),
        "meta": {
            "clears": int(args.clears),
            "talentHpLv": int(args.talent_hp),
        },
        "heroState": {
            "dragonForm": bool(args.dragon),
            "qiStacks": int(args.qi),
            "astralStacks": int(args.astral),
            "dafeiyuTokens": int(args.tokens),
            "swordForce": int(args.sword_force),
            "mindRealm": bool(args.mind_realm),
            "comboReady": bool(args.combo_ready),
            "starStacks": int(args.star_stacks),
            "rainParry": bool(args.rain_parry),
            "rainCatch": bool(args.rain_catch),
            "teamDmgAmp": bool(args.team_amp),
            "heroHpPct": float(args.hero_hp_pct),
        },
        "target": {
            "floor": int(args.floor),
            "difficulty": int(args.difficulty),
            "humanCount": int(args.humans),
            "hasAI": not bool(args.no_ai),
            "kind": args.target,
            "targetCount": args.target_count,
            "x": args.distance,
            "armor": args.armor,
            "physRes": args.phys_res,
            "magRes": args.mag_res,
            "hpPct": float(args.target_hp_pct),
            "attachedElement": args.element or "none",
            "hawkeVuln": float(args.hawke_vuln),
            "warlordSunder": float(args.sunder),
            "dafeiyuMark": float(args.dafeiyu_mark),
            "astralStarMark": float(args.astral_mark),
            "pylonAlive": bool(args.pylon),
            "bossStagger": bool(args.boss_stagger),
            "bossVuln": bool(args.boss_vuln),
            "eliteShield": float(args.elite_shield),
            "bossPhaseShield": bool(args.boss_phase_shield),
        },
    }
    if args.skill_lv is not None:
        req["skillLevel"] = int(args.skill_lv)
    if args.w_level is not None:
        req["wLevel"] = int(args.w_level)
    return req


def cmd_calc(args: argparse.Namespace) -> int:
    client = DamageSandboxClient()
    try:
        catalog = client.get_catalog()
        req = _build_req_from_args(args)
        fres = calculate_damage(catalog, req)
        lres = client.simulate(req)
        cmp_res = cross_verify(fres, lres)

        if args.json:
            print(json.dumps({"formula": fres, "lua": lres, "crossVerify": cmp_res}, ensure_ascii=False, indent=2))
            return 0 if cmp_res["matched"] else 1

        t = fres["totals"]
        print(f"=== {fres['heroId']} {fres['heroName']} ({'AI' if fres['isAI'] else '主角'} Lv.{fres['level']}) · 技能 {fres['slot'].upper()} Lv.{fres['skillLevel']} ===")
        print(
            f"[面板] HP={t['hp']:.0f}  ATK={t['dmg']:.0f}  物抗={t.get('physRes', 0):.0f}  魔抗={t.get('magRes', 0):.0f}%  "
            f"STR/AGI/INT={t['str']:.0f}/{t['agi']:.0f}/{t['int']:.0f}  "
            f"SpellAmp={t['spellAmp']:.0f}%  DmgPct={t['dmgPct']:.0f}%  "
            f"Crit={t['crit']:.0f}%  SpellCrit={t['spellCrit']:.0f}%  CDR={fres['cdr']:.0f}%"
        )
        print(
            f"[伤害汇总] 非暴击={fres['noCritTotal']:.1f}  暴击={fres['critTotal']:.1f}  "
            f"期望(EV)={fres['expectedTotal']:.1f}  护甲模型后(EV)={fres['expectedPostArmor']:.1f}  "
            f"有效CD={fres['effectiveCd']:.2f}s  技能DPS(EV/甲后)={fres['skillDpsExpected']:.1f} / {fres['skillDpsPostArmor']:.1f}"
        )
        badge = "PASS" if cmp_res["matched"] else "FAIL"
        print(
            f"[Live-Lua 交叉校验] [{badge}] maxDiff={cmp_res['maxDiff']} | "
            f"非暴击 Formula={cmp_res['noCritFormula']} vs Lua={cmp_res['noCritLua']} | "
            f"暴击 Formula={cmp_res['critFormula']} vs Lua={cmp_res['critLua']} | "
            f"非暴击段数={cmp_res['formulaHitCount']}/{cmp_res['luaHitCount']} | "
            f"暴击段数={cmp_res['formulaCritHitCount']}/{cmp_res['luaCritHitCount']}"
        )
        print("\n[乘区瀑布]")
        for step in fres["waterfall"]:
            print(f"  {step['step']:<42} {step['factor']:>14}  => {step['value']:>10.1f}")
        print("\n[逐段命中明细]")
        for i, h in enumerate(fres["hits"], 1):
            react = f" [{h['reactionName']} x{h['reactionMult']}]" if h.get("reactionName") else ""
            print(
                f"  #{i:<2} t={h['time']:4.2f}s  {h['label']:<24} type={h['damageType']:<8} elem={h['element']:<7}{react} | "
                f"pre={h['preHookAmount']:.1f} -> postPre={h['postPreHookAmount']:.1f} -> "
                f"非暴={h['noCritFinal']:.1f} / 暴击={h['critFinal']:.1f} / 甲后EV={h['expectedPostArmor']:.1f}"
            )
        d = fres["defense"]
        print(
            f"\n[防御与防秒杀] {args.floor}F(N{args.difficulty}) EHP={d['ehp']:.0f}  "
            f"小怪普攻={d['mobHit']:.0f}({d['mobHitPct']*100:.1f}%)  "
            f"Boss普攻={d['bossHit']:.0f}({d['bossHitPct']*100:.1f}%)  "
            f"Boss重击={d['bossShockHit']:.0f}({d['bossShockPct']*100:.1f}%)  "
            f"防秒杀={'PASS' if d['antiOneShotPass'] else 'WARN'}"
        )
        for wmsg in fres["warnings"]:
            print(f"[!] {wmsg}")
        return 0 if cmp_res["matched"] else 1
    finally:
        client.close()


def cmd_compare(args: argparse.Namespace) -> int:
    client = DamageSandboxClient()
    try:
        res = run_hero_parity_matrix(
            client,
            floor_num=int(args.floor),
            difficulty=int(args.difficulty),
            human_count=int(args.humans),
            has_ai=not bool(args.no_ai),
            target_kind=args.target,
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return 0

        print(
            f"=== {res['floor']}F (N{res['difficulty']}, {res['targetKind']}) {len(res['heroes'])} 英雄横向数值对比 | "
            f"标准构筑 Lv.{res['standardBuild']['level']} 装备T{res['standardBuild']['equipTier']} "
            f"遗物x{len(res['standardBuild']['relics'])} 祝福x{len(res['standardBuild']['blessings'])} ==="
        )
        print(f"中位持续 DPS (护甲后): {res['medianPostArmorDps']:.1f}\n")
        print(f"{'ID':<5} {'英雄':<18} {'甲后DPS':>8} {'全套爆发':>9} {'单刷TTK':>8} {'相对中位':>8} {'EHP':>7} {'Boss重击%':>9} {'Lua验算':>7}")
        print("-" * 92)
        for h in res["heroes"]:
            print(
                f"{h['heroId']:<5} {h['name']:<16} {h['singleTargetDpsPostArmor']:>8.1f} "
                f"{h['fullRotationBurstEv']:>9.1f} {h['soloTtkSec']:>7.1f}s {h['dpsVsMedian']:>8.2f}x "
                f"{h['ehp']:>7.0f} {h['bossShockPct']:>8.1f}% {'OK' if h['allLuaMatched'] else 'FAIL':>7}"
            )
        return 0
    finally:
        client.close()


def cmd_defense(args: argparse.Namespace) -> int:
    args.slot = "e"
    client = DamageSandboxClient()
    try:
        catalog = client.get_catalog()
        req = _build_req_from_args(args)
        fres = calculate_damage(catalog, req)
        d = fres["defense"]
        if args.json:
            print(json.dumps(d, ensure_ascii=False, indent=2))
            return 0
        print(f"=== {fres['heroId']} {fres['heroName']} Lv.{fres['level']} · {args.floor}F(N{args.difficulty}) 承伤与防秒杀 ===")
        print(f"  MaxHP={d['maxHp']:.0f}  Armor={d['armor']:.1f} (减伤 {(1-d['armorMitigation'])*100:.1f}%)  伤害减免={d['dmgReducePct']:.0f}%")
        print(f"  总承伤倍率={d['takenMult']:.4f}  等效生命(EHP)={d['ehp']:.0f}  含技能护盾EHP={d['ehpWithShield']:.0f}")
        print(f"  小怪普攻={d['mobHit']:.1f} ({d['mobHitPct']*100:.1f}% HP) | 精英普攻={d['eliteHit']:.1f} ({d['eliteHitPct']*100:.1f}% HP)")
        if d["bossHit"] > 0:
            print(f"  Boss普攻={d['bossHit']:.1f} ({d['bossHitPct']*100:.1f}% HP) | Boss重击={d['bossShockHit']:.1f} ({d['bossShockPct']*100:.1f}% HP)")
        print(f"  防秒杀判定: {'PASS' if d['antiOneShotPass'] else 'FAIL (风险过高)'}")
        return 0
    finally:
        client.close()


def cmd_verify(args: argparse.Namespace) -> int:
    client = DamageSandboxClient()
    try:
        catalog = client.get_catalog()
        cv = run_cross_verification(client)
        diags = collect_system_diagnostics(catalog)
        if args.json:
            print(json.dumps({"crossVerify": cv, "diagnostics": diags}, ensure_ascii=False, indent=2))
            return 0 if cv["allMatched"] else 1

        print(f"=== Live-Lua ↔ 理论公式全量交叉验证: {cv['passed']}/{cv['total']} PASS (maxDiff={cv['maxDiff']}) ===")
        for item in cv["items"]:
            mark = "PASS" if item["matched"] else "FAIL"
            print(f"  [{mark}] [{item['category']:<14}] {item['name']} (noCrit={item['noCritLua']}, crit={item['critLua']}, diff={item['maxDiff']})")
            if not item["matched"]:
                print(f"       attrDiffs={item['attrDiffs']} hitDiffs={item['hitDiffs']} errors={item['luaErrors']}")

        print(f"\n=== 伤害体系代码审计诊断 ({len(diags)} 项) ===")
        for d in diags:
            print(f"  [{d['id']}] ({d['severity']}) {d['title']} @ {d['location']}")
            print(f"      {d['detail']}")
        return 0 if cv["allMatched"] else 1
    finally:
        client.close()


def _add_build_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--hero", default="H008")
    p.add_argument("--ai", action="store_true")
    p.add_argument("--level", type=int, default=10)
    p.add_argument("--slot", default="q", choices=["q", "w", "e", "r", "auto"])
    p.add_argument("--skill-lv", type=int, default=None)
    p.add_argument("--equip-tier", type=int, default=0)
    p.add_argument("--equip-weapon", type=int, default=None)
    p.add_argument("--equip-armor", type=int, default=None)
    p.add_argument("--equip-trinket", type=int, default=None)
    p.add_argument("--equip-boots", type=int, default=None)
    p.add_argument("--relics", default="", help="Comma-separated relic IDs")
    p.add_argument("--blessings", default="", help="Comma-separated blessing IDs")
    p.add_argument("--clears", type=int, default=0)
    p.add_argument("--talent-hp", type=int, default=0)
    p.add_argument("--dragon", action="store_true")
    p.add_argument("--qi", type=int, default=0)
    p.add_argument("--astral", type=int, default=0)
    p.add_argument("--tokens", type=int, default=0)
    p.add_argument("--w-level", type=int, choices=range(1, 6))
    p.add_argument("--sword-force", type=int, choices=range(7), default=0)
    p.add_argument("--mind-realm", action="store_true")
    p.add_argument("--combo-ready", action="store_true", help="H007、H013–H020 起手已中，H020 倒影侧向偏移 300 码，仅算收招")
    p.add_argument("--rain-parry", action="store_true", help="听澜 W 开伞后 0.21 秒受击")
    p.add_argument("--rain-catch", action="store_true", help="听澜 R 后 1.30 秒按 W 接雨，仅算 R")
    p.add_argument("--star-stacks", type=int, choices=range(4), default=0, help="H019 主目标已有的星痕层数 (0~3)")
    p.add_argument("--team-amp", action="store_true")
    p.add_argument("--hero-hp-pct", type=float, default=1.0)
    p.add_argument("--floor", type=int, default=10)
    p.add_argument("--difficulty", type=int, default=1)
    p.add_argument("--humans", type=int, default=1)
    p.add_argument("--no-ai", action="store_true")
    p.add_argument("--target", default="mob", choices=["mob", "elite", "boss", "pylon", "boss_core"])
    p.add_argument("--target-count", type=int, choices=range(1, 11), default=1, help="沿正前方排列的目标数")
    p.add_argument("--distance", type=float, default=260, help="主目标正前方距离")
    p.add_argument("--armor", type=float, default=None)
    p.add_argument("--phys-res", type=float, default=None)
    p.add_argument("--mag-res", type=float, default=None)
    p.add_argument("--target-hp-pct", type=float, default=1.0)
    p.add_argument("--element", default="none")
    p.add_argument("--hawke-vuln", type=float, default=0.0)
    p.add_argument("--sunder", type=float, default=0.0)
    p.add_argument("--dafeiyu-mark", type=float, default=0.0)
    p.add_argument("--astral-mark", type=float, default=0.0)
    p.add_argument("--pylon", action="store_true", help="生成旧版水晶靶，当前生存模式无额外减伤")
    p.add_argument("--boss-stagger", action="store_true")
    p.add_argument("--boss-vuln", action="store_true")
    p.add_argument("--elite-shield", type=float, default=0.0)
    p.add_argument("--boss-phase-shield", action="store_true", help="15/20/25F 首领锁血及二阶段盾，核心已破")
    p.add_argument("--json", action="store_true")


def main() -> int:
    parser = argparse.ArgumentParser(description="Astral Spire Damage Calculator & Verification CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_calc = sub.add_parser("calc", help="Calculate damage waterfall + verify against live Lua")
    _add_build_flags(p_calc)

    p_cmp = sub.add_parser("compare", help="Compare all heroes on a floor")
    p_cmp.add_argument("--floor", type=int, default=10)
    p_cmp.add_argument("--difficulty", type=int, default=1)
    p_cmp.add_argument("--humans", type=int, default=1)
    p_cmp.add_argument("--no-ai", action="store_true")
    p_cmp.add_argument("--target", default=None, choices=["mob", "elite", "boss"])
    p_cmp.add_argument("--json", action="store_true")

    p_def = sub.add_parser("defense", help="Inspect EHP and anti-oneshot thresholds")
    _add_build_flags(p_def)

    p_ver = sub.add_parser("verify", help="Run full 75-scenario Live-Lua cross-verification")
    p_ver.add_argument("--json", action="store_true")

    sim = sub.add_parser("survival", help="Live survival run with scripted kills, shopping and boss rotations")
    sim.add_argument("--difficulty", type=int, choices=range(1, 5), default=1)
    sim.add_argument("--humans", type=int, choices=range(1, 5), default=1)
    sim.add_argument("--hero", default="all")
    sim.add_argument("--no-ai", action="store_true")
    sim.add_argument("--kills-per-minute", type=int, choices=range(1, 601), metavar="1..600", default=90)

    args = parser.parse_args()
    if args.cmd == "survival":
        return subprocess.run([
            resolve_lua_bin(), str(CALC_DIR / "survival.lua"), args.hero,
            str(args.difficulty), str(args.humans), "0" if args.no_ai else "1",
            str(args.kills_per_minute),
        ], cwd=CALC_DIR.parents[1]).returncode
    if args.cmd == "calc":
        return cmd_calc(args)
    if args.cmd == "compare":
        return cmd_compare(args)
    if args.cmd == "defense":
        return cmd_defense(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
