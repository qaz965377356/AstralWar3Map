"""Comprehensive damage cross-verification suite, hero parity audit, and architecture diagnostics."""
from __future__ import annotations

from statistics import median
from typing import Any, Dict, List, Optional

from formula_engine import calculate_damage, cross_verify, get_floor_stats
from sandbox_client import DamageSandboxClient


def build_verification_scenarios(catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build 55+ deterministic scenarios covering all heroes, 10 reactions, hooks, caps, and edge cases."""
    scenarios: List[Dict[str, Any]] = []

    def add(name: str, category: str, req: Dict[str, Any], tolerance: float = 1.0) -> None:
        scenarios.append({"name": name, "category": category, "req": req, "tolerance": tolerance})

    # 1. All heroes × basic Q/W/R & Lv.1 vs Max level
    for hid in catalog["heroOrder"]:
        hcfg = catalog["heroes"][hid]
        skills = hcfg["skills"]
        if skills.get("q") and (skills["q"].get("baseDmg") or 0) > 0:
            add(f"{hid} Q Lv.1 基础伤害", "hero_skills", {"heroId": hid, "level": 1, "slot": "q", "skillLevel": 1, "target": {"floor": 1}})
            add(f"{hid} Q Lv.5 满级+3阶装", "hero_skills", {"heroId": hid, "level": 12, "slot": "q", "skillLevel": 5, "equipTier": 3, "target": {"floor": 10}})
        if skills.get("w") and (skills["w"].get("baseDmg") or 0) > 0:
            add(f"{hid} W Lv.5 满级+3阶装", "hero_skills", {"heroId": hid, "level": 10, "slot": "w", "skillLevel": 5, "equipTier": 3, "target": {"floor": 8}})
        if skills.get("r") and (skills["r"].get("baseDmg") or 0) > 0:
            add(f"{hid} R Lv.3 终极技能+4阶装", "hero_skills", {"heroId": hid, "level": 15, "slot": "r", "skillLevel": 3, "equipTier": 4, "target": {"floor": 14, "kind": "boss"}})
        add(f"{hid} 原生普攻落伤", "auto_attack", {"heroId": hid, "level": 10, "slot": "auto", "equipTier": 3, "relics": ["r_thunder_5"], "target": {"floor": 10}})

    for seals, blessings in [(0, []), (1, []), (2, []), (2, ["b_h011_e"])]:
        add(f"H011 E 双印 {seals} {blessings}", "hero_mechanics", {
            "heroId": "H011", "level": 14, "slot": "e", "skillLevel": 5,
            "heroState": {"seals": seals}, "blessings": blessings, "target": {"floor": 10, "kind": "boss"}})
    for slot, lv, stacks, blessings in [("q", 5, 6, ["b_h012_q"]), ("e", 1, 0, []),
                                        ("e", 5, 6, ["b_h012_e"]), ("r", 1, 0, [])]:
        add(f"H012 {slot.upper()} Lv.{lv} 剑势{stacks}", "hero_mechanics", {
            "heroId": "H012", "level": 14, "slot": slot, "skillLevel": lv,
            "heroState": {"swordForce": stacks}, "blessings": blessings, "target": {"floor": 10, "kind": "boss"}})
    # Cover the first available ranks and the radius breakpoint, including morph and dash variants.
    for hid, key, rank, state in [
        ("H001","w",1,{}), ("H004","q",3,{}), ("H005","q",3,{"dragonForm":True}),
        ("H005","w",1,{"dragonForm":True}), ("H007","w",1,{}), ("H007","e",1,{}),
        ("H008","w",1,{}), ("H009","w",2,{}), ("H009","w",3,{}),
        ("H010","w",2,{}), ("H010","w",3,{}), ("H010","r",2,{}),
        ("H012","w",1,{}), ("H013","w",1,{}), ("H014","q",3,{}),
        ("H019","q",1,{}), ("H019", "w", 1, {}),
        ("H015","w",1,{})
    ]:
        add(f"{hid} {key.upper()} Lv.{rank} 选点命中", "hero_skills", {
            "heroId": hid, "slot": key, "level": 12, "skillLevel": rank, "heroState": state,
            "target": {"x": 200, "floor": 10, "kind": "boss"},
        })

    # 2. Hero-specific mechanics & awakenings
    for hid, slot, title, combo, blessing, x, count in [
        ("H007", "q", "W→Q 碎霜", True, None, 260, 1),
        ("H013", "q", "W→Q 双段回切", True, "b_h013_q", 260, 1),
        ("H013", "r", "合拢中心", False, None, 140, 1),
        ("H014", "w", "Q→W 中心斜照", True, "b_h014_w", 260, 1),
        ("H014", "w", "起手未中，斜照落空", False, "b_h014_w", 260, 1),
        ("H014", "r", "三轮交点不叠伤", False, "b_h014_e", 50, 3),
        ("H018", "e", "穿心棘血印", True, "b_h018_e", 550, 1),
        ("H018", "r", "月蚀光柱", False, "b_h018_r", 550, 1),
        ("H019", "q", "逐星回枪往返", False, None, 330, 1),
        ("H019", "w", "星翼裁断", False, None, 260, 1),
        ("H019", "e", "星陨环基础引爆", False, None, 500, 1),
        ("H019", "r", "天穹圣裁基础落剑", False, None, 550, 1),
        ("H017", "e", "离开近身圈无式神", False, None, 400, 1),
        ("H017", "e", "回契重叠只命中一次", True, None, 150, 1),
        ("H017", "e", "远距绾心", True, "b_h017_e", 510, 1),
        ("H017", "r", "千灯末轮增幅", False, "b_h017_r", 550, 1),
        ("H016", "q", "火种引爆", True, None, 340, 1),
        ("H016", "q", "熔芯引爆", True, "b_h016_q", 140, 1),
        ("H016", "w", "落日震地", False, None, 360, 1),
        ("H016", "e", "三连射", False, None, 800, 3),
        ("H016", "r", "复燃", False, "b_h016_r", 960, 1),
        ("H015", "q", "W→Q 提前侵蚀", True, "b_h015_q", 140, 1),
        ("H015", "e", "风之伤最远端单次命中", False, None, 760, 1),
        ("H015", "r", "末轮孤立增伤", False, "b_h015_r", 260, 1),
        ("H015", "r", "末轮群体不增伤", False, "b_h015_r", 260, 3),
        ("H015", "r", "雷链不回跳主目标", False, "b_mech_chain", 260, 3),
    ]:
        add(f"{hid} {title}", "hero_mechanics", {
            "heroId": hid, "slot": slot, "level": 15, "skillLevel": 3 if slot == "r" else 5,
            "heroState": {"comboReady": combo}, "blessings": [blessing] if blessing else [],
            "target": {"floor": 10, "kind": "boss", "x": x, "targetCount": count},
        })

    for slot, name, hs, blessing, x in (
        ("q", "剪雨近点", {}, None, 124),
        ("q", "双刃交汇", {"comboReady": True}, None, 385),
        ("q", "并流极限距离", {"comboReady": True}, "b_h020_q", 640),
        ("q", "超出主刃", {"comboReady": True}, None, 652),
        ("w", "普通收伞", {}, None, 218),
        ("w", "格挡反击", {"rainParry": True}, None, 294),
        ("e", "踏镜端盖", {}, None, 510),
        ("e", "踏镜界外", {}, None, 529),
        ("r", "天河落瀑", {}, None, 620),
        ("r", "金鲤跃门", {"rainCatch": True}, None, 260),
        ("r", "龙门觉醒", {"rainCatch": True}, "b_h020_r", 580),
    ):
        add(f"H020 {name}", "hero_mechanics", {
            "heroId": "H020", "slot": slot, "level": 15, "skillLevel": 3 if slot == "r" else 5,
            "heroState": hs, "blessings": [blessing] if blessing else [],
            "target": {"floor": 10, "kind": "boss", "x": x},
        })
    add("H019 Q 远距折返只中回程", "hero_mechanics", {
        "heroId": "H019", "slot": "q", "level": 15, "skillLevel": 5,
        "target": {"floor": 10, "kind": "boss", "x": 730}})
    add("H019 E 三星痕+星陨引爆", "hero_mechanics", {
        "heroId": "H019", "slot": "e", "level": 15, "skillLevel": 5,
        "heroState": {"comboReady": True, "starStacks": 3}, "blessings": ["b_h019_e"],
        "target": {"floor": 10, "kind": "boss", "x": 500}})
    add("H019 R 三星痕+天裁", "hero_mechanics", {
        "heroId": "H019", "slot": "r", "level": 15, "skillLevel": 3,
        "heroState": {"starStacks": 3}, "blessings": ["b_h019_r"],
        "target": {"floor": 10, "kind": "boss", "x": 550}})
    add("H001 E Lv.3 破盾反震", "hero_mechanics", {"heroId": "H001", "level": 8, "slot": "e", "skillLevel": 3, "equipTier": 3, "target": {"floor": 8}})
    add("H001 Q+浴血狂澜觉醒 (真伤)", "hero_mechanics", {"heroId": "H001", "level": 13, "slot": "q", "skillLevel": 5, "blessings": ["b_h001_q"], "target": {"floor": 12}})
    add("H001 R Lv.2+目标碎甲(+25%额外)", "hero_mechanics", {"heroId": "H001", "level": 10, "slot": "r", "skillLevel": 2, "target": {"floor": 10, "warlordSunder": 0.38}})
    add("H004 AI伙伴(霍克)缩放", "hero_mechanics", {"heroId": "H004", "isAI": True, "level": 10, "slot": "q", "skillLevel": 4, "target": {"floor": 10}})
    add("H005 龙形态 Q+永燃龙心+双翼风暴", "hero_mechanics", {"heroId": "H005", "level": 12, "slot": "q", "skillLevel": 5, "blessings": ["b_h005_d", "b_h005_q"], "heroState": {"dragonForm": True}, "target": {"floor": 12}})
    for dragon in (False, True):
        form = "龙" if dragon else "人"
        for duration in (.24, .25, .75, 1.24, 1.25, 2.00):
            add(f"H005 {form}形天灾至 {duration}s", "hero_mechanics", {
                "heroId": "H005", "level": 12, "slot": "r", "skillLevel": 2, "simDuration": duration,
                "heroState": {"dragonForm": dragon}, "blessings": ["b_h005_d"] if dragon else [],
                "target": {"floor": 10, "kind": "boss", "attachedElement": "water"}})
        for kind in ("mob", "boss"):
            add(f"H005 {form}形六轮 {kind} 无预附着", "hero_mechanics", {
                "heroId": "H005", "level": 12, "slot": "r", "skillLevel": 3, "heroState": {"dragonForm": dragon},
                "target": {"floor": 10, "kind": kind}})
    add("H007 Q Lv.5必爆+回旋箭羽", "hero_mechanics", {"heroId": "H007", "level": 12, "slot": "q", "skillLevel": 5, "blessings": ["b_h007_q"], "target": {"floor": 11}})
    add("H007 E 贯穿普攻主目标", "auto_attack", {"heroId": "H007", "level": 10, "slot": "auto",
        "heroState": {"windArrow": True}, "target": {"floor": 10, "kind": "boss"}})
    add("H007 E 逐风步(分裂箭+teamDmgAmp)", "hero_mechanics", {"heroId": "H007", "level": 9, "slot": "e", "skillLevel": 3, "blessings": ["b_h007_e"], "target": {"floor": 9}})
    for slot, duration in (("q", .23), ("q", .24), ("e", 3.01), ("r", .45), ("r", 1.05)):
        add(f"H008 {slot.upper()} 追击与剑阵至 {duration}s", "hero_mechanics", {
            "heroId": "H008", "level": 10, "slot": slot, "skillLevel": 2, "simDuration": duration,
            "target": {"floor": 10, "kind": "boss"}})
    add("H008 Q 太虚巨剑(qi=1->2)+一剑破虚", "hero_mechanics", {"heroId": "H008", "level": 10, "slot": "q", "skillLevel": 5, "blessings": ["b_h008_q"], "heroState": {"qiStacks": 1}, "target": {"floor": 10}})
    add("H008 W 太极双刃(双段+离火)", "hero_mechanics", {"heroId": "H008", "level": 10, "slot": "w", "skillLevel": 4, "blessings": ["b_h008_w"], "target": {"floor": 10}})
    add("H009 Q 4层星辉爆发+万花折射", "hero_mechanics", {"heroId": "H009", "level": 12, "slot": "q", "skillLevel": 5, "blessings": ["b_h009_q"], "heroState": {"astralStacks": 4}, "target": {"floor": 12}})
    add("H009 W Lv.5 灼烧星阵(3段)", "hero_mechanics", {"heroId": "H009", "level": 12, "slot": "w", "skillLevel": 5, "blessings": ["b_h009_w"], "target": {"floor": 12}})
    add("H009 R Lv.3+永恒极光+星印(28段蓄能+超新星)", "hero_mechanics", {"heroId": "H009", "level": 15, "slot": "r", "skillLevel": 3, "blessings": ["b_h009_r"], "target": {"floor": 15, "kind": "boss", "astralStarMark": 0.28}})
    add("H010 Q 4层思维链+并行推理+R1回响", "hero_mechanics", {"heroId": "H010", "level": 12, "slot": "q", "skillLevel": 5, "blessings": ["b_h010_q"], "heroState": {"dafeiyuTokens": 4}, "target": {"floor": 12}})
    add("H010 W Lv.5+思维标记+长上下文余波", "hero_mechanics", {"heroId": "H010", "level": 12, "slot": "w", "skillLevel": 5, "blessings": ["b_h010_w"], "target": {"floor": 12, "dafeiyuMark": 0.28}})
    add("H010 R Lv.3 4波巨鲸吞海", "hero_mechanics", {"heroId": "H010", "level": 15, "slot": "r", "skillLevel": 3, "blessings": ["b_h010_r"], "target": {"floor": 15, "kind": "boss", "dafeiyuMark": 0.28}})
    for slot in ("q", "e", "r"):
        add(f"H012 明心境内 {slot.upper()} 剑势0", "hero_mechanics", {
            "heroId": "H012", "slot": slot, "level": 15, "skillLevel": 3 if slot == "r" else 5,
            "heroState": {"mindRealm": True, "swordForce": 0}, "target": {"floor": 10, "kind": "boss"},
        })
    for slot in ("r", "auto"):
        add(f"H015 {slot.upper()} 32% 斩杀临界与首领增伤", "hooks", {
            "heroId": "H015", "slot": slot, "level": 15, "skillLevel": 3,
            "blessings": ["b_mech_execute", "b_mech_bosskiller"],
            "target": {"floor": 10, "kind": "boss", "hpPct": 0.32},
        })
    add("H015 R 终焉锁血分离暴击与普通命中", "hooks", {
        "heroId": "H015", "slot": "r", "level": 15, "skillLevel": 3, "equipTier": 3,
        "target": {"floor": 15, "kind": "boss", "hpPct": 0.505, "bossPhaseShield": True},
    })
    add("H014 R 旧版水晶不额外减伤", "hooks", {
        "heroId": "H014", "slot": "r", "level": 15, "skillLevel": 3,
        "target": {"floor": 15, "kind": "boss", "pylonAlive": True},
    })

    # 3. All 10 two-element reactions + neutral 1.15x + multi-hit ICD
    reaction_cases = [
        ("融化 (冰+火 x2.0)", "H001", "q", "frost"),
        ("蒸发 (水+火 x1.8)", "H001", "q", "water"),
        ("超载 (雷+火 x1.7)", "H001", "q", "thunder"),
        ("燎原 (光+火 x1.6)", "H001", "q", "light"),
        ("冻结 (水+冰 x1.5)", "H007", "w", "water"),
        ("超导 (雷+冰 x1.6)", "H007", "w", "thunder"),
        ("极光 (光+冰 x1.5)", "H007", "w", "light"),
        ("感电 (雷+水 x1.7)", "H010", "q", "thunder"),
        ("圣泉 (光+水 x1.5)", "H010", "q", "light"),
        ("天罚 (光+雷 x1.8)", "H008", "w", "light"),
        ("灵息 (无属性+火 x1.15)", "H007", "q", "fire"),
    ]
    for r_label, hid, sl, att in reaction_cases:
        add(f"元素反应：{r_label}", "reactions", {
            "heroId": hid, "level": 8, "slot": sl, "skillLevel": 3,
            "target": {"floor": 8, "attachedElement": att},
        })

    # 4. 当前 20 分钟模式仍保留的 hooks / 护盾 / 局外加成（旧圣殿水晶、机制祝福与 15F 锁血已移除）
    add("ON_DAMAGE_PRE: 精英元素盾 200 点吸收", "hooks", {
        "heroId": "H008", "level": 9, "slot": "q", "skillLevel": 4,
        "target": {"floor": 9, "kind": "elite", "eliteShield": 200},
    })
    add("局外50次通关 + 5阶满装 + 秘法祝福", "hooks", {
        "heroId": "H009", "level": 15, "slot": "q", "skillLevel": 5, "equipTier": 5,
        "meta": {"clears": 50, "talentHpLv": 10},
        "blessings": ["b_gen_arcane"],
        "relics": ["r_arcane_1", "r_arcane_2", "r_arcane_3", "r_arcane_4", "r_arcane_5", "r_arcane_6"],
        "target": {"floor": 15, "kind": "boss"},
    })
    add("属性上限截断校验 (crit/spellCrit/cdr/dmgReduce)", "caps", {
        "heroId": "H007", "level": 15, "slot": "q", "skillLevel": 4, "equipTier": 5,
        "relics": ["r_thunder_2", "r_thunder_3", "r_thunder_5", "r_thunder_6", "r_arcane_1", "r_arcane_3", "r_arcane_5", "r_arcane_6", "r_dual_3"],
        "blessings": ["b_gen_crit", "b_mech_overclock", "b_mech_mana_surge", "b_gen_aegis"],
        "target": {"floor": 15},
    })

    return scenarios


def run_cross_verification(client: DamageSandboxClient) -> Dict[str, Any]:
    catalog = client.get_catalog()
    scenarios = build_verification_scenarios(catalog)
    reqs = [s["req"] for s in scenarios]
    lua_results = client.batch_simulate(reqs)

    items: List[Dict[str, Any]] = []
    passed = 0
    failed = 0
    max_diff = 0.0

    for sc, lres in zip(scenarios, lua_results):
        fres = calculate_damage(catalog, sc["req"])
        cmp_res = cross_verify(fres, lres, tolerance=sc["tolerance"])
        if cmp_res["matched"]:
            passed += 1
        else:
            failed += 1
        max_diff = max(max_diff, float(cmp_res["maxDiff"]))
        items.append({
            "name": sc["name"],
            "category": sc["category"],
            "matched": cmp_res["matched"],
            "maxDiff": cmp_res["maxDiff"],
            "noCritFormula": cmp_res["noCritFormula"],
            "noCritLua": cmp_res["noCritLua"],
            "critFormula": cmp_res["critFormula"],
            "critLua": cmp_res["critLua"],
            "formulaHitCount": cmp_res["formulaHitCount"],
            "luaHitCount": cmp_res["luaHitCount"],
            "attrDiffs": cmp_res["attrDiffs"],
            "hitDiffs": cmp_res["hitDiffs"],
            "luaErrors": cmp_res["luaErrors"],
        })

    return {
        "total": len(items),
        "passed": passed,
        "failed": failed,
        "maxDiff": round(max_diff, 4),
        "allMatched": (failed == 0),
        "items": items,
    }


def _standard_build_for_floor(catalog: Dict[str, Any], floor_num: int) -> Dict[str, Any]:
    """Construct a deterministic floor-appropriate standard build (equip + relics + blessings)."""
    tier = 1
    if floor_num >= 12:
        tier = 5
    elif floor_num >= 8:
        tier = 4
    elif floor_num >= 5:
        tier = 3
    elif floor_num >= 2:
        tier = 2

    relic_pool = ["r_flame_1", "r_arcane_2", "r_thunder_2", "r_flame_3", "r_arcane_3", "r_frost_5", "r_flame_5", "r_arcane_5", "r_dual_1", "r_flame_6"]
    relic_count = min(len(relic_pool), max(0, int(floor_num * 0.62)))
    bless_pool = ["b_gen_power", "b_gen_arcane", "b_gen_vital", "b_gen_crit", "b_gen_swift", "b_gen_aegis", "b_gen_mastery"]
    bless_count = min(len(bless_pool), floor_num // 2)
    level = min(15, floor_num + (1 if floor_num >= 5 else 0))
    return {
        "level": level,
        "equipTier": tier,
        "relics": relic_pool[:relic_count],
        "blessings": bless_pool[:bless_count],
    }


def run_hero_parity_matrix(
    client: DamageSandboxClient,
    floor_num: int = 10,
    difficulty: int = 1,
    human_count: int = 1,
    has_ai: bool = True,
    target_kind: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare all heroes using Live-Lua + Formula engine on the same floor build."""
    catalog = client.get_catalog()
    fstats = get_floor_stats(catalog, floor_num, difficulty, human_count, has_ai)
    kind = target_kind or ("boss" if fstats.get("boss") else "mob")
    std = _standard_build_for_floor(catalog, floor_num)
    level = std["level"]

    rows: List[Dict[str, Any]] = []
    for hid in catalog["heroOrder"]:
        hcfg = catalog["heroes"][hid]
        slots_to_eval = ["auto"]
        for s in ("q", "w", "e", "r"):
            scfg = hcfg["skills"].get(s)
            unlock_lv = int(catalog["skillProgression"]["unlockLevels"].get(s, 1))
            if scfg and ((scfg.get("baseDmg") or 0) > 0 or hcfg.get("flyingSwords")) and level >= unlock_lv:
                slots_to_eval.append(s)

        # Evaluate each slot with both Formula & Lua
        slot_reqs = []
        for s in slots_to_eval:
            hs: Dict[str, Any] = {}
            if hid == "H005" and level >= 4:
                hs["dragonForm"] = True
            elif hid == "H008" and s == "q":
                hs["qiStacks"] = 1
            elif hid == "H012" and s == "e":
                hs["swordForce"] = 6
            slot_reqs.append({
                "heroId": hid,
                "level": level,
                "slot": s,
                "equipTier": std["equipTier"],
                "relics": std["relics"],
                "blessings": std["blessings"],
                "heroState": hs,
                "target": {"floor": floor_num, "difficulty": difficulty, "humanCount": human_count, "hasAI": has_ai, "kind": kind},
            })

        lua_batch = client.batch_simulate(slot_reqs)
        total_dps_ev = 0.0
        total_dps_post = 0.0
        burst_ev = 0.0
        max_shield = 0.0
        slot_breakdown: Dict[str, Any] = {}
        last_fres: Optional[Dict[str, Any]] = None
        all_matched = True

        for s, req_item, lres in zip(slots_to_eval, slot_reqs, lua_batch):
            fres = calculate_damage(catalog, req_item)
            cmp_res = cross_verify(fres, lres)
            if not cmp_res["matched"]:
                all_matched = False
            last_fres = fres
            total_dps_ev += fres["skillDpsExpected"]
            total_dps_post += fres["skillDpsPostArmor"]
            if s != "auto":
                burst_ev += fres["expectedTotal"]
            max_shield = max(max_shield, fres["shieldGranted"])
            slot_breakdown[s] = {
                "expectedTotal": round(fres["expectedTotal"], 1),
                "noCritTotal": round(fres["noCritTotal"], 1),
                "critTotal": round(fres["critTotal"], 1),
                "effCd": round(fres["effectiveCd"], 2),
                "dpsExpected": round(fres["skillDpsExpected"], 1),
                "luaMatched": cmp_res["matched"],
            }

        assert last_fres is not None
        defense = last_fres["defense"]
        target_hp = fstats["boss"]["hp"] * (1.0 + (fstats["boss"].get("shieldHpPct") or 0.0)) if (kind == "boss" and fstats.get("boss")) else (
            fstats["mobHp"] * fstats["eliteHpMult"] if kind == "elite" else fstats["mobHp"]
        )
        solo_ttk = target_hp / max(1e-6, total_dps_post)
        rows.append({
            "heroId": hid,
            "name": hcfg["name"],
            "roleLabel": hcfg["roleLabel"],
            "primary": hcfg["primary"],
            "level": level,
            "singleTargetDpsEv": round(total_dps_ev, 1),
            "singleTargetDpsPostArmor": round(total_dps_post, 1),
            "fullRotationBurstEv": round(burst_ev, 1),
            "soloTtkSec": round(solo_ttk, 1),
            "hp": round(defense["maxHp"], 0),
            "ehp": round(defense["ehp"], 0),
            "bossHitPct": round(defense["bossHitPct"] * 100.0, 1),
            "bossShockPct": round(defense["bossShockPct"] * 100.0, 1),
            "antiOneShotPass": defense["antiOneShotPass"],
            "allLuaMatched": all_matched,
            "slots": slot_breakdown,
        })

    dps_vals = [r["singleTargetDpsPostArmor"] for r in rows]
    med_dps = median(dps_vals) if dps_vals else 1.0
    for r in rows:
        r["dpsVsMedian"] = round(r["singleTargetDpsPostArmor"] / max(1e-6, med_dps), 3)

    return {
        "floor": floor_num,
        "difficulty": difficulty,
        "humanCount": human_count,
        "hasAI": has_ai,
        "targetKind": kind,
        "floorStats": fstats,
        "standardBuild": std,
        "medianPostArmorDps": round(med_dps, 1),
        "heroes": rows,
    }


def collect_system_diagnostics(catalog: Dict[str, Any]) -> List[Dict[str, str]]:
    """Return concrete, code-verified architectural contracts & diagnostics in the damage system."""
    return [
        {
            "id": "DIAG-01",
            "severity": "info",
            "title": "技能真实伤害 (isSkill + TYPE_TRUE) 已支持触发法术暴击",
            "location": "scripts/core/damage_pipeline.lua:394 & scripts/modules/spire_skills.lua:1146",
            "detail": "H001 Q Lv.5 转为 TYPE_TRUE 后，因携带 isSkill=true，在 Damage.fire 中可正常参与暴击判定；非技能真伤与派生真伤仍不暴击。",
        },
        {
            "id": "DIAG-02",
            "severity": "info",
            "title": "必爆技能 (H007 Q Lv.5) 已联动额外暴伤加成",
            "location": "scripts/modules/spire_skills.lua:2500-2504,2531",
            "detail": "forceCrit=true 时，必爆倍率读取 (baseCritMult*100 + max(spellCritDmg, critDmg)) / 100，完整享受遗物与祝福暴伤词条。",
        },
        {
            "id": "DIAG-03",
            "severity": "info",
            "title": "法术技能统一使用 skipPipelineSpellAmp=true 防双重乘区",
            "location": "scripts/modules/spire_skills.lua:2533 & scripts/core/damage_pipeline.lua:368",
            "detail": "SpireSkills.computeSkillDamage 已计算 spellAmp + dmgPct，再通过 skipPipelineSpellAmp=true 跳过 Damage.fire 的 1.5 步 ampMult，避免平方放大。",
        },
        {
            "id": "DIAG-04",
            "severity": "info",
            "title": "易伤 Debuff 互斥与破军碎甲独立乘算（已含 astral_vuln）",
            "location": "scripts/modules/spire_skills.lua:2037,2425,2508",
            "detail": "hawke_vuln / dafeiyu_vuln / astral_vuln 通过 or 链取首个存在项（不叠加），随后再与 warlord_sunder 独立乘算。",
        },
        {
            "id": "DIAG-05",
            "severity": "info",
            "title": "技能增伤池混乘：spellAmp 与 dmgPct 为相加合并，且技能同时吃 dmgPct",
            "location": "scripts/modules/spire_skills.lua:1045",
            "detail": "computeSkillDamage 使用 1 + (spellAmp + dmgPct)/100，即通用攻击百分比 dmgPct 同时作用于普攻面板与所有技能伤害。",
        },
        {
            "id": "DIAG-06",
            "severity": "info",
            "title": "已启用自定义双抗 (useCustomResist=true) 与 damageTrue 绕过原版甲型",
            "location": "scripts/core/damage_pipeline.lua:474-496 & scripts/modes/astral_spire.lua:1950",
            "detail": "技能伤害按物抗直减 / 魔抗百分比(封顶75%) / 真伤无视双抗结算后走 damageTrue 绕过原版护甲，避免二次减免并彻底消除 War3 护甲类型差异。",
        },
        {
            "id": "DIAG-07",
            "severity": "info",
            "title": "多段高频技能（如 H009 R / H010 R）元素反应受 6 秒内置 ICD 限制",
            "location": "scripts/core/element_system.lua:18,262",
            "detail": "同一目标触发一次反应后立即挂入 6.0s element_react_icd，多段技能只有首段吃到 1.5x~2.0x 反应倍率，其余段均为 1.0x。",
        },
        {
            "id": "DIAG-08",
            "severity": "info",
            "title": "H009 R 觉醒【永恒极光】易伤叠层已修复并可叠满 5 层 (+30%)",
            "location": "scripts/modules/spire_skills.lua:1621-1639",
            "detail": "改用 BuffManager.apply(maxStacks=5, stackDelta=1, onRefresh) 同步层数，每次光束扫射递增 +6% 易伤直至 +30% 上限。",
        },
    ]
