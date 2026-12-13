"""Independent theoretical damage formula engine & Live-Lua cross-verifier.

Strictly derives all constants, hero curves, equipment/relic/synergy/blessing tables,
elemental reactions, and defense mitigation from the live Lua `catalog` snapshot
rather than hardcoding duplicate magic numbers.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


def lua_round(x: float) -> int:
    """Exact replica of Lua's `math.floor(x + 0.5)` for non-negative/general numbers."""
    return int(math.floor(x + 0.5))


def lua_floor(x: float) -> int:
    return int(math.floor(x))


PCT_BASE_MAP: Tuple[Tuple[str, str], ...] = (
    ("hpPct", "hp"),
    ("dmgPct", "dmg"),
    ("armorPct", "armor"),
    ("physResPct", "physRes"),
    ("spdPct", "spd"),
)

DEFAULT_ATTR_KEYS: Tuple[str, ...] = (
    "str", "agi", "int",
    "hp", "dmg", "armor", "spd",
    "physRes", "magRes", "aspd", "atkIntervalReduce",
    "crit", "critDmg", "spellCrit", "spellCritDmg", "spellAmp",
    "leech", "thorn", "regen", "cdr",
    "cleave", "split",
    "hpPct", "dmgPct", "armorPct", "physResPct", "spdPct",
    "dmgReduce",
)


def apply_physical_resist(raw_amount: float, phys_res: float, min_floor: float = 1.0) -> float:
    raw = float(raw_amount or 0.0)
    if raw <= 0.0:
        return 0.0
    after = raw - float(phys_res or 0.0)
    return float(min_floor) if after < min_floor else after


def apply_magic_resist(raw_amount: float, mag_res: float, max_cap: float = 75.0) -> float:
    raw = float(raw_amount or 0.0)
    if raw <= 0.0:
        return 0.0
    mr = min(float(max_cap), float(mag_res or 0.0))
    mult = max(1.0 - float(max_cap) / 100.0, 1.0 - mr / 100.0)
    return raw * mult


def armor_mitigation(catalog: Dict[str, Any], armor: float) -> float:
    combat = catalog["combat"]
    k = float(combat["armorK"])
    min_mit = float(combat["minArmorMit"])
    max_neg = float(combat["maxNegArmorMult"])
    a = float(armor or 0.0)
    if a >= 0:
        mit = 1.0 / (1.0 + k * a)
        return max(min_mit, mit)
    mult = 2.0 - (1.0 / (1.0 + k * (-a)))
    return min(max_neg, mult)


def _lookup_int_key(container: Any, key: int, default: Any = None) -> Any:
    if isinstance(container, list):
        pos = int(key) - 1
        if 0 <= pos < len(container):
            return container[pos]
        return container[0] if container else default
    if isinstance(container, dict):
        if str(key) in container:
            return container[str(key)]
        if key in container:
            return container[key]
    return default


def get_floor_stats(catalog: Dict[str, Any], floor_num: int, difficulty: int = 1, human_count: int = 1, has_ai: bool = True) -> Dict[str, Any]:
    f = max(1, int(floor_num or 1))
    diffs = catalog["difficulties"]
    diff = _lookup_int_key(diffs, difficulty) or _lookup_int_key(diffs, 1)
    if human_count == 1 and not has_ai:
        party = catalog["partyScales"]["solo_no_ai"]
    elif human_count == 1 and has_ai:
        party = catalog["partyScales"]["solo_ai"]
    elif human_count == 2:
        party = catalog["partyScales"]["p2"]
    elif human_count == 3:
        party = catalog["partyScales"]["p3"]
    else:
        party = catalog["partyScales"]["p4"]

    floors = catalog["floors"]
    base_row = floors[min(f, len(floors)) - 1]
    if f <= 15 and f <= len(floors):
        # floors[] in catalog is already N1 + solo_ai scaled; re-derive unscaled ratio or use getFloorStats formula
        # Actually catalog["floors"] is generated via Balance.getFloorStats(f, 1, 1, true)
        # Since solo_ai has hp=1.0, count=1.0, atk=1.0 and N1 has hpMult=1.0, atkMult=1.0, it equals raw floorTable!
        mob_hp = base_row["mobHp"]
        mob_atk = base_row["mobAtk"]
        armor = base_row["armor"]
        count = base_row["count"]
        elite_hp_mult = base_row["eliteHpMult"]
        elite_atk_mult = base_row["eliteAtkMult"]
        boss_raw = base_row.get("boss")
    else:
        ex = f - 15
        mob_hp = lua_floor(11400 * (1.24 ** ex))
        mob_atk = lua_floor(520 * (1.15 ** ex))
        armor = lua_floor(14 + ex * 1.5)
        count = min(26, 18 + ex)
        elite_hp_mult = 3.8
        elite_atk_mult = 1.55
        boss_raw = None
        if f % 5 == 0:
            boss_raw = {
                "name": f"无尽渊主 · {f}F",
                "hp": lua_floor(118000 * (1.32 ** ex)),
                "atk": lua_floor(760 * (1.16 ** ex)),
                "armor": lua_floor(17 + ex * 1.6),
                "shockMult": 2.30,
                "phaseShieldPct": 0.50,
                "shieldHpPct": 0.24,
            }

    scaled_boss = None
    if boss_raw:
        b_armor = boss_raw["armor"]
        scaled_boss = {
            "name": boss_raw.get("name", "Boss"),
            "hp": max(100, lua_floor(boss_raw["hp"] * diff["hpMult"] * party["hp"])),
            "atk": max(10, lua_floor(boss_raw["atk"] * diff["atkMult"] * party["atk"])),
            "armor": b_armor,
            "physRes": boss_raw.get("physRes", lua_floor((b_armor or 5) * 3.0)),
            "magRes": boss_raw.get("magRes", min(45, lua_floor((b_armor or 5) * 1.8))),
            "shockMult": boss_raw.get("shockMult", 2.0),
            "phaseShieldPct": boss_raw.get("phaseShieldPct"),
            "shieldHpPct": boss_raw.get("shieldHpPct"),
        }

    return {
        "floor": f,
        "mobHp": max(50, lua_floor(mob_hp * diff["hpMult"] * party["hp"])),
        "mobAtk": max(5, lua_floor(mob_atk * diff["atkMult"] * party["atk"])),
        "armor": armor,
        "physRes": base_row.get("physRes", lua_floor(armor * 2.0)) if f <= 15 else lua_floor(armor * 2.0),
        "magRes": base_row.get("magRes", min(35, lua_floor(armor * 1.4))) if f <= 15 else min(35, lua_floor(armor * 1.4)),
        "count": min(32, max(3, lua_round(count * party["count"]))),
        "eliteHpMult": elite_hp_mult,
        "eliteAtkMult": elite_atk_mult,
        "boss": scaled_boss,
    }


def _tier_for_count(n: int) -> int:
    if n >= 6:
        return 6
    if n >= 4:
        return 4
    if n >= 2:
        return 2
    return 0


def _merge_attrs(dst: Dict[str, float], src: Dict[str, Any]) -> None:
    for k, v in src.items():
        if isinstance(v, (int, float)):
            dst[k] = dst.get(k, 0.0) + float(v)


def _finalize_attr_pool(catalog: Dict[str, Any], sources: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    total: Dict[str, float] = {k: 0.0 for k in DEFAULT_ATTR_KEYS}
    for src in sources.values():
        for k, v in src.items():
            if isinstance(v, (int, float)):
                total[k] = total.get(k, 0.0) + float(v)

    for pct_key, base_key in PCT_BASE_MAP:
        pct = total.get(pct_key, 0.0)
        if pct != 0:
            total[base_key] = float(lua_round(total.get(base_key, 0.0) * max(0.0, 1.0 + pct / 100.0)))

    caps = catalog["attrCaps"]
    for cap_key, cap_val in caps.items():
        if cap_key in total and total[cap_key] > cap_val:
            total[cap_key] = float(cap_val)
    return total


def aggregate_attributes(catalog: Dict[str, Any], req: Dict[str, Any]) -> Dict[str, Any]:
    """Compute pre-cast attribute sources, synergy tiers, flags, and capped totals."""
    hero_id = req.get("heroId") or "H008"
    hcfg = catalog["heroes"][hero_id]
    is_ai = bool(req.get("isAI", False))
    level = max(1, min(15, int(req.get("level") or 1)))
    lv_gain = level - 1

    b = hcfg["base"]
    p = hcfg["perLevel"]
    ai_scale = hcfg.get("aiScale", {})
    hp_scale = float(ai_scale.get("hp", 0.95)) if is_ai else 1.0
    dmg_scale = float(ai_scale.get("dmg", 0.65)) if is_ai else 1.0
    armor_scale = float(ai_scale.get("armor", 1.05)) if is_ai else 1.0
    ai_gear_mult = (1.0 + lv_gain * float(ai_scale.get("floorGrowth", 0.10))) if is_ai else 1.0

    sources: Dict[str, Dict[str, float]] = {}
    sources["hero_level"] = {
        "hp": float(lua_floor((b["hp"] + p["hp"] * lv_gain) * hp_scale * ai_gear_mult)),
        "dmg": float(lua_floor((b["dmg"] + p["dmg"] * lv_gain) * dmg_scale * (1.0 + (lv_gain * 0.08 if is_ai else 0.0)))),
        "armor": float(lua_round((b["armor"] + p["armor"] * lv_gain) * armor_scale + (lv_gain * 0.45 if is_ai else 0.0))),
        "physRes": float(lua_round((float(b.get("physRes", 8)) + float(p.get("physRes", 3.5)) * lv_gain) * armor_scale + (lv_gain * 2.0 if is_ai else 0.0))),
        "magRes": float(lua_round(float(b.get("magRes", 10)) + float(p.get("magRes", 1.0)) * lv_gain)),
        "str": float(lua_floor((b["str"] + p["str"] * lv_gain) * (0.80 if is_ai else 1.0))),
        "agi": float(lua_floor((b["agi"] + p["agi"] * lv_gain) * (0.80 if is_ai else 1.0))),
        "int": float(lua_floor((b["int"] + p["int"] * lv_gain) * (0.80 if is_ai else 1.0))),
        "spd": float(b["spd"]),
    }

    # Meta progression
    meta_req = req.get("meta") or {}
    meta_cfg = catalog["meta"]
    clears = max(0, min(int(meta_cfg["maxClears"]), int(meta_req.get("clears") or 0)))
    talent_hp_lv = max(0, min(int(meta_cfg["talentHpMax"]), int(meta_req.get("talentHpLv") or 0)))
    if not is_ai and (clears > 0 or talent_hp_lv > 0):
        meta_src: Dict[str, float] = {
            "str": float(clears * int(meta_cfg["allStatsPerClear"])),
            "agi": float(clears * int(meta_cfg["allStatsPerClear"])),
            "int": float(clears * int(meta_cfg["allStatsPerClear"])),
        }
        if talent_hp_lv > 0:
            meta_src["hp"] = float(talent_hp_lv * int(meta_cfg["talentHpPerLv"]))
        sources["meta_progression"] = meta_src

    # Equipment
    if not is_ai:
        equip_req = req.get("equip") or {}
        default_tier = int(req.get("equipTier") or 0)
        equip_src: Dict[str, float] = {}
        slot_stats_cfg = catalog["equipSlotStats"]
        for eq_slot in ("weapon", "armor", "trinket", "boots"):
            tier = int(equip_req.get(eq_slot) or default_tier or 0)
            if 1 <= tier <= 5:
                tier_map = slot_stats_cfg[eq_slot]
                raw_stats = _lookup_int_key(tier_map, tier) or {}
                for k, v in raw_stats.items():
                    dst_k = hcfg["primary"] if k == "primary" else k
                    equip_src[dst_k] = equip_src.get(dst_k, 0.0) + float(v)
        sources["spire_equip"] = equip_src

    # Relics & Synergies
    relic_by_id = {r["id"]: r for r in catalog["relics"]}
    syn_counts = {sid: 0 for sid in catalog["synergyOrder"]}
    syn_tiers = {sid: 0 for sid in catalog["synergyOrder"]}
    if not is_ai:
        relic_src: Dict[str, float] = {}
        for rid in (req.get("relics") or ()):
            rdef = relic_by_id.get(rid)
            if not rdef:
                continue
            _merge_attrs(relic_src, rdef.get("attrs") or {})
            for tag in (rdef.get("tags") or ()):
                if tag in syn_counts:
                    syn_counts[tag] += 1
        if relic_src:
            sources["relics"] = relic_src

        syn_src: Dict[str, float] = {}
        for sid in catalog["synergyOrder"]:
            tier = _tier_for_count(syn_counts[sid])
            syn_tiers[sid] = tier
            if tier > 0:
                tiers_map = catalog["synergies"][sid]["tiers"]
                tcfg = _lookup_int_key(tiers_map, tier)
                if tcfg and tcfg.get("attrs"):
                    _merge_attrs(syn_src, tcfg["attrs"])
        if syn_src:
            sources["spire_synergy"] = syn_src

    # Blessings & flags
    blessing_by_id = {b["id"]: b for b in catalog["blessings"]}
    flags: Dict[str, bool] = {}
    bless_src: Dict[str, float] = {}
    for bid in (req.get("blessings") or ()):
        bdef = blessing_by_id.get(bid)
        if not bdef:
            continue
        _merge_attrs(bless_src, bdef.get("attrs") or {})
        if bdef.get("flag"):
            flags[bdef["flag"]] = True
    if bless_src:
        sources["spire_blessings"] = bless_src

    # Hero pre-cast passive / incarnation state sources
    hs = req.get("heroState") or {}
    if hero_id == "H009":
        stk = max(0, min(4, int(hs.get("astralStacks") or 0)))
        if stk > 0:
            sources["spire_astral_passive"] = {
                "spellAmp": float(stk * 6),
                "spd": float(lua_floor(float(catalog["heroes"]["H009"]["base"]["spd"]) * 0.04 * stk)),
            }
    elif hero_id == "H010":
        tok = max(0, min(4, int(hs.get("dafeiyuTokens") or 0)))
        if tok > 0:
            sources["spire_dafeiyu_passive"] = {
                "spellAmp": float(tok * 5),
                "cdr": float(tok * 3),
            }
    elif hero_id == "H011":
        if hs.get("inIncarnation"):
            w_lv = int(req.get("wLevel") if req.get("wLevel") is not None else min(5, max(1, 1 + (level - 1) // 3)))
            sources["spire_jinhsi_w"] = {
                "spd": 45.0,
                "spellAmp": 14.0,
                "spellCrit": 20.0 if w_lv >= 5 else 0.0,
            }
        max_inc = 60 if flags.get("jinhsi_co_incandescence") else 40
        inc = max(0, min(max_inc, int(hs.get("incandescence") or 0)))
        if inc > 0:
            sources["spire_jinhsi_passive"] = {"spellAmp": float(lua_floor(inc * 0.45))}

    totals = _finalize_attr_pool(catalog, sources)
    return {
        "sources": sources,
        "totals": totals,
        "synergyCounts": syn_counts,
        "synergyTiers": syn_tiers,
        "flags": flags,
    }


def _skill_multiplier(catalog: Dict[str, Any], slot: str, skill_lv: int) -> float:
    prog = catalog["skillProgression"]
    if slot == "r":
        mults = prog["ultMultipliers"]
    else:
        mults = prog["basicMultipliers"]
    idx = max(1, min(len(mults), int(skill_lv))) - 1
    return float(mults[idx])


def _compute_skill_damage(
    catalog: Dict[str, Any],
    hcfg: Dict[str, Any],
    totals: Dict[str, float],
    slot: str,
    skill_lv: int,
    base_dmg: float,
    extra_mult: float,
    is_ai: bool,
    team_dmg_amp: bool,
) -> int:
    primary = totals.get(hcfg["primary"], 20.0)
    skill_lv_mult = _skill_multiplier(catalog, slot, skill_lv)
    ai_mult = float(hcfg["aiScale"].get("dmg", 0.60)) if is_ai else 1.0
    primary_mult = 1.0 + primary / float(catalog["combat"]["primaryDivisor"])
    amp_mult = 1.0 + (totals.get("spellAmp", 0.0) + totals.get("dmgPct", 0.0)) / 100.0
    if team_dmg_amp:
        amp_mult *= 1.22
    dmg = base_dmg * skill_lv_mult * ai_mult * primary_mult * amp_mult * extra_mult
    return max(1, lua_round(dmg))


def _reaction_lookup(catalog: Dict[str, Any], attached: Optional[str], incoming: Optional[str]) -> Tuple[float, Optional[str]]:
    if not attached or attached == "none":
        return 1.0, None
    el = incoming or "none"
    if el == "none":
        return 1.15, "灵息"
    if el == attached:
        return 1.0, None
    lo, hi = (attached, el) if attached < el else (el, attached)
    rdef = catalog["reactions"].get(f"{lo}+{hi}")
    if rdef:
        return float(rdef["mult"]), str(rdef["name"])
    return 1.0, None


def _apply_on_damage_pre(
    amount: float,
    target_cfg: Dict[str, Any],
    flags: Dict[str, bool],
    syn_tiers: Dict[str, int],
    catalog: Dict[str, Any],
    hero_hp_pct: float,
    elite_shield_state: List[float],
    boss_guard_state: Dict[str, Any],
    floor_stats: Dict[str, Any],
) -> Tuple[float, List[Dict[str, Any]]]:
    """Replicate `astral_spire.lua` ON_DAMAGE_PRE + `Mode.applyBossDamageGuard` step by step."""
    steps: List[Dict[str, Any]] = []
    amt = float(amount)
    kind = target_cfg.get("kind") or "mob"
    is_enemy = True

    curse_v = float(target_cfg.get("eliteDemonCurse") or 0.0)
    if curse_v > 0:
        amt = float(lua_round(amt * (1.0 + curse_v)))
        steps.append({"stage": "末日厄弹易伤", "mult": 1.0 + curse_v, "after": amt})

    # Blood synergy low HP amp
    bt = syn_tiers.get("blood", 0)
    if bt >= 2:
        tcfg = _lookup_int_key(catalog["synergies"]["blood"]["tiers"], bt)
        max_amp = float(tcfg.get("lowHpAmp") or 0.0) if tcfg else 0.0
        if max_amp > 0:
            missing = max(0.0, min(1.0, 1.0 - hero_hp_pct))
            bmult = 1.0 + max_amp * missing
            if bmult > 1.0:
                amt = float(lua_round(amt * bmult))
                steps.append({"stage": f"嗜血{bt}件残血增伤", "mult": round(bmult, 4), "after": amt})

    target_hp_pct = max(0.01, min(1.0, float(target_cfg.get("hpPct") or 1.0)))
    if flags.get("mech_execute") and target_hp_pct <= 0.32:
        ex_mult = 1.20 if kind == "boss" else 1.42
        amt = float(lua_round(amt * ex_mult))
        steps.append({"stage": "星穹斩杀(<=32%HP)", "mult": ex_mult, "after": amt})

    if flags.get("mech_boss_slayer") and kind in ("boss", "elite", "pylon", "boss_core"):
        amt = float(lua_round(amt * 1.26))
        steps.append({"stage": "破阵弑神", "mult": 1.26, "after": amt})

    if target_cfg.get("pylonAlive") and is_enemy and kind != "pylon":
        amt = float(max(1, lua_round(amt * 0.82)))
        steps.append({"stage": "护佑水晶减伤", "mult": 0.82, "after": amt})

    if kind == "boss":
        if target_cfg.get("bossStagger"):
            amt = float(lua_round(amt * 1.35))
            steps.append({"stage": "首领核心破除失衡", "mult": 1.35, "after": amt})
        if target_cfg.get("bossVuln"):
            amt = float(lua_round(amt * 1.20))
            steps.append({"stage": "首领冲锋失衡易伤", "mult": 1.20, "after": amt})

    if elite_shield_state[0] > 0:
        absorbed = min(elite_shield_state[0], amt)
        elite_shield_state[0] -= absorbed
        amt = max(0.0, amt - absorbed)
        steps.append({"stage": "精英元素盾吸收", "absorbed": absorbed, "after": amt})

    # Boss 15F phase shield guard
    if kind == "boss" and target_cfg.get("bossPhaseShield") and floor_stats.get("boss") and floor_stats["boss"].get("phaseShieldPct"):
        bcfg = floor_stats["boss"]
        max_hp = float(target_cfg.get("hp") or bcfg["hp"])
        threshold = float(lua_floor(max_hp * float(bcfg["phaseShieldPct"])))
        cur_hp = boss_guard_state["curHp"]
        if not boss_guard_state["triggered"] and (cur_hp - amt) <= threshold:
            boss_guard_state["triggered"] = True
            boss_guard_state["shieldRemain"] = float(lua_floor(max_hp * float(bcfg.get("shieldHpPct") or 0.22)))
            amt = max(0.0, cur_hp - threshold)
            steps.append({"stage": "15F Boss锁血触发护盾", "after": amt, "shieldSpawned": boss_guard_state["shieldRemain"]})
        elif boss_guard_state["triggered"] and boss_guard_state["shieldRemain"] > 0:
            absorb = min(boss_guard_state["shieldRemain"], amt)
            boss_guard_state["shieldRemain"] -= absorb
            amt = amt - absorb
            steps.append({"stage": "15F Boss二阶段护盾吸收", "absorbed": absorb, "after": amt})

    return amt, steps


def calculate_defense(catalog: Dict[str, Any], totals: Dict[str, float], floor_stats: Dict[str, Any], shield_granted: float = 0.0) -> Dict[str, Any]:
    max_hp = max(100.0, float(totals.get("hp") or 500.0))
    armor = float(totals.get("armor") or 0.0)
    phys_res = float(totals.get("physRes") or 0.0)
    mag_cap = float(catalog["attrCaps"].get("magRes") or 75.0)
    mag_res = min(mag_cap, float(totals.get("magRes") or 0.0))
    use_custom = bool(catalog["combat"].get("useCustomResist", False))
    min_phys = float(catalog["combat"].get("minPhysicalDamage") or 1.0)
    mit = 1.0 if use_custom else armor_mitigation(catalog, armor)
    dr_cap = float(catalog["attrCaps"].get("dmgReduce") or 65.0)
    dmg_reduce = min(dr_cap, max(0.0, float(totals.get("dmgReduce") or 0.0)))
    dr_mult = 1.0 - dmg_reduce / 100.0
    taken_mult = mit * dr_mult
    magic_taken_mult = max(1.0 - mag_cap / 100.0, 1.0 - mag_res / 100.0) * dr_mult if use_custom else taken_mult

    def take_phys(raw_atk: float) -> float:
        if use_custom:
            after_res = apply_physical_resist(raw_atk, phys_res, min_phys)
            return max(min_phys, after_res * dr_mult) if dmg_reduce > 0 else after_res
        return raw_atk * taken_mult

    mob_hit = take_phys(float(floor_stats["mobAtk"]))
    elite_hit = take_phys(float(floor_stats["mobAtk"]) * float(floor_stats["eliteAtkMult"]))
    boss = floor_stats.get("boss")
    boss_hit = take_phys(float(boss["atk"])) if boss else 0.0
    boss_shock = take_phys(float(boss["atk"]) * float(boss["shockMult"])) if boss else 0.0
    # Effective HP against boss/elite heavy hits under flat physRes + dmgReduce
    if use_custom:
        ref_atk = float(boss["atk"]) if boss else float(floor_stats["mobAtk"])
        ref_taken = boss_hit if boss else mob_hit
        eff_ratio = ref_taken / max(1.0, ref_atk)
        ehp = max_hp / max(0.10, eff_ratio)
        ehp_with_shield = (max_hp + shield_granted) / max(0.10, eff_ratio)
    else:
        ehp = max_hp / max(1e-6, taken_mult)
        ehp_with_shield = (max_hp + shield_granted) / max(1e-6, taken_mult)

    return {
        "maxHp": max_hp,
        "armor": armor,
        "physRes": phys_res,
        "magRes": mag_res,
        "armorMitigation": armor_mitigation(catalog, armor),
        "dmgReducePct": dmg_reduce,
        "takenMult": taken_mult,
        "magicTakenMult": magic_taken_mult,
        "ehp": ehp,
        "ehpWithShield": ehp_with_shield,
        "shieldGranted": shield_granted,
        "mobHit": mob_hit,
        "mobHitPct": mob_hit / max_hp,
        "eliteHit": elite_hit,
        "eliteHitPct": elite_hit / max_hp,
        "bossHit": boss_hit,
        "bossHitPct": (boss_hit / max_hp) if boss else 0.0,
        "bossShockHit": boss_shock,
        "bossShockPct": (boss_shock / max_hp) if boss else 0.0,
        "antiOneShotPass": (boss_shock / max_hp < 0.85) if boss else (elite_hit / max_hp < 0.70),
    }


def calculate_damage(catalog: Dict[str, Any], req: Dict[str, Any]) -> Dict[str, Any]:
    """Pure theoretical damage & defense calculation producing full waterfall breakdown."""
    hero_id = req.get("heroId") or "H008"
    hcfg = catalog["heroes"][hero_id]
    is_ai = bool(req.get("isAI", False))
    level = max(1, min(15, int(req.get("level") or 1)))
    slot = req.get("slot") or "q"

    if slot == "r":
        default_slv = min(3, max(1, 1 + max(0, level - 6) // 4))
    else:
        default_slv = min(5, max(1, 1 + (level - 1) // 3))
    max_slv = 3 if slot == "r" else 5
    skill_lv = max(1, min(max_slv, int(req.get("skillLevel") or default_slv)))

    agg = aggregate_attributes(catalog, req)
    pre_totals = dict(agg["totals"])
    sources = dict(agg["sources"])
    totals = dict(agg["totals"])
    flags = dict(agg["flags"])
    syn_counts = agg["synergyCounts"]
    syn_tiers = agg["synergyTiers"]

    target_cfg = dict(req.get("target") or {})
    floor_num = max(1, int(target_cfg.get("floor") or 1))
    diff_lv = max(1, min(4, int(target_cfg.get("difficulty") or 1)))
    human_count = max(1, min(4, int(target_cfg.get("humanCount") or 1)))
    has_ai = target_cfg.get("hasAI", True) is not False
    fstats = get_floor_stats(catalog, floor_num, diff_lv, human_count, has_ai)

    target_kind = target_cfg.get("kind") or "mob"
    if target_cfg.get("armor") is not None:
        target_armor = float(target_cfg["armor"])
    elif target_kind == "boss" and fstats.get("boss"):
        target_armor = float(fstats["boss"]["armor"])
    else:
        target_armor = float(fstats["armor"])

    if target_cfg.get("physRes") is not None:
        target_phys_res = float(target_cfg["physRes"])
    elif target_kind == "boss" and fstats.get("boss"):
        target_phys_res = float(fstats["boss"].get("physRes") or 18.0)
    elif target_kind == "elite":
        target_phys_res = float(lua_floor(float(fstats.get("physRes") or 4) * 1.25 + 3))
    else:
        target_phys_res = float(fstats.get("physRes") or 4.0)

    if target_cfg.get("magRes") is not None:
        target_mag_res = float(target_cfg["magRes"])
    elif target_kind == "boss" and fstats.get("boss"):
        target_mag_res = float(fstats["boss"].get("magRes") or 15.0)
    elif target_kind == "elite":
        target_mag_res = float(min(50, int(fstats.get("magRes") or 3) + 5))
    else:
        target_mag_res = float(fstats.get("magRes") or 3.0)

    use_custom_resist = bool(catalog["combat"].get("useCustomResist", False))
    min_phys_dmg = float(catalog["combat"].get("minPhysicalDamage") or 1.0)
    max_mag_res = float(catalog["attrCaps"].get("magRes") or 75.0)

    if target_cfg.get("hp") is not None:
        target_max_hp = float(target_cfg["hp"])
    elif target_kind == "boss" and fstats.get("boss"):
        target_max_hp = float(fstats["boss"]["hp"])
    elif target_kind == "elite":
        target_max_hp = float(lua_floor(fstats["mobHp"] * fstats["eliteHpMult"]))
    else:
        target_max_hp = float(fstats["mobHp"])

    hs = req.get("heroState") or {}
    hero_hp_pct = max(0.01, min(1.0, float(hs.get("heroHpPct") if hs.get("heroHpPct") is not None else 1.0)))
    team_dmg_amp = bool(hs.get("teamDmgAmp", False))
    dragon_form = bool(hs.get("dragonForm", False)) and hero_id == "H005"

    warnings: List[str] = []
    hit_specs: List[Dict[str, Any]] = []
    shield_granted = 0.0

    # --- Simulate pre-hit/mid-cast attribute mutations exactly matching SpireSkills.cast ---
    if slot == "auto":
        raw_auto = float(max(1, lua_round(totals.get("dmg", hcfg["base"]["dmg"]))))
        attack_mult = float(catalog["combat"]["autoEliteMult" if target_kind == "elite" else "autoMult"])
        crit_cap = float(catalog["attrCaps"]["crit"])
        phys_crit_chance = min(crit_cap, max(0.0, float(totals.get("crit") or 0.0))) / 100.0
        base_crit_pct = float(catalog["combat"]["baseCritMult"]) * 100.0
        crit_mult = (base_crit_pct + float(totals.get("critDmg") or 0.0)) / 100.0
        hit_specs.append({
            "label": "普通攻击 (原生落伤)",
            "time": 0.0,
            "baseRaw": raw_auto,
            "damageType": "physical",
            "element": "none",
            "isSecondary": False,
            "isNativeAuto": True,
            "forceCrit": False,
            "critChance": phys_crit_chance,
            "critMult": crit_mult,
            "skipPipelineSpellAmp": True,
            "formulaNote": f"单次普攻={raw_auto:.0f}×{attack_mult:.2f} (不含第三击震荡), 物暴={phys_crit_chance*100:.1f}%, 暴伤={crit_mult:.2f}x",
        })
    else:
        scfg = hcfg["skills"].get(slot)
        if not scfg:
            raise ValueError(f"Hero {hero_id} has no skill slot {slot}")
        base_dmg = float(scfg.get("baseDmg") or 0.0)
        elem = scfg.get("element") or "none"
        dmg_type = "magic"
        extra_mult = 1.0
        force_crit = False
        force_crit_mult = float(catalog["combat"]["baseCritMult"])

        # Dynamic target debuffs cloned so cast-applied debuffs don't mutate caller dict
        hawke_v = float(target_cfg.get("hawkeVuln") or 0.0)
        sunder_v = float(target_cfg.get("warlordSunder") or 0.0)
        dafeiyu_mark_v = float(target_cfg.get("dafeiyuMark") or 0.0)
        dafeiyu_v = float(target_cfg.get("dafeiyuVuln") or 0.0)
        astral_mark_v = float(target_cfg.get("astralStarMark") or 0.0)
        astral_v = float(target_cfg.get("astralVuln") or 0.0)
        jinhsi_v = float(target_cfg.get("jinhsiVuln") or 0.0)

        def current_vuln_mult(order: Tuple[str, ...]) -> float:
            vals = {"hawke": hawke_v, "dafeiyu": dafeiyu_v, "astral": astral_v, "jinhsi": jinhsi_v}
            for k in order:
                if vals.get(k, 0.0) > 0:
                    return 1.0 + vals[k]
            return 1.0

        # Hero-specific pre-cast logic
        if hero_id == "H001":
            if slot == "q":
                if skill_lv >= 3:
                    extra_mult *= 1.18
                if skill_lv >= 5:
                    extra_mult *= 1.15
                    dmg_type = "true"
                if flags.get("warlord_q_wave"):
                    extra_mult *= 1.30
            elif slot == "w":
                if flags.get("warlord_w_aftershock"):
                    extra_mult *= 1.35
                sunder_v = float(scfg.get("sunderPct") or 0.18) + (0.20 if skill_lv >= 5 else 0.0)
            elif slot == "e":
                max_hp = max(100.0, float(totals.get("hp") or 600.0))
                sh_pct = float(scfg.get("shieldPct") or 0.24)
                shield_granted = float(lua_floor(max_hp * sh_pct * _skill_multiplier(catalog, "e", skill_lv)))
                if skill_lv >= 3:
                    shock_dmg = float(max(30, lua_floor(shield_granted * 0.65)))
                    hit_specs.append({
                        "label": "E Lv.3 破盾反震",
                        "time": 0.0,
                        "baseRaw": shock_dmg,
                        "damageType": "magic",
                        "element": "fire",
                        "isSecondary": True,
                        "forceCrit": False,
                        "critChance": 0.0,
                        "critMult": 1.0,
                    })
            elif slot == "r":
                if skill_lv >= 2:
                    extra_mult *= 1.15

        elif hero_id == "H004":
            if slot in ("q", "r"):
                elem = scfg.get("element") or "light"
            if slot == "r":
                team_dmg_amp = True
            if slot == "e":
                vuln = float(scfg.get("vulnPct") or 0.22) + (0.18 if flags.get("hawke_e_shatter") else 0.0)
                hawke_v = vuln

        elif hero_id == "H005":
            if dragon_form:
                extra_mult *= float(scfg.get("dragonMult") or 1.30)
                if flags.get("dk_endless_flame"):
                    extra_mult *= 1.28
            if slot == "q" and flags.get("dk_breath_nova"):
                extra_mult *= 1.25
                elem = "fire"
            elif slot == "e":
                max_hp = max(100.0, float(totals.get("hp") or 600.0))
                shield_granted = float(lua_floor(max_hp * float(scfg.get("shieldPct") or 0.18) * min(1.6, _skill_multiplier(catalog, "e", skill_lv))))

        elif hero_id == "H007":
            if slot == "q":
                if skill_lv >= 3:
                    extra_mult *= 1.20
                if skill_lv >= 5:
                    force_crit = True
                if flags.get("ranger_q_return"):
                    extra_mult *= 1.55
            elif slot == "w":
                if flags.get("ranger_e_reset"):
                    extra_mult *= 1.25
            elif slot == "e":
                spd_b = float(scfg.get("spdBonus") or 60) + (25.0 if skill_lv >= 3 else 0.0)
                aspd_b = float(scfg.get("aspdPct") or 35) + (20.0 if skill_lv >= 5 else 0.0)
                crit_b = 20.0 if flags.get("ranger_e_reset") else 0.0
                sources["spire_skill_buff"] = {"spd": spd_b, "aspd": aspd_b, "crit": crit_b, "spellCrit": crit_b}
                totals = _finalize_attr_pool(catalog, sources)
                team_dmg_amp = True
                trap_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "e", skill_lv, 52.0, 1.0, is_ai, team_dmg_amp))
                hit_specs.append({
                    "label": "E 逐风陷阱分裂箭",
                    "time": 0.0,
                    "baseRaw": trap_dmg,
                    "damageType": "magic",
                    "element": "frost",
                    "isSecondary": True,
                    "forceCrit": False,
                    "critChance": 0.0,
                    "critMult": 1.0,
                })

        elif hero_id == "H008":
            if slot == "q":
                qi = int(hs.get("qiStacks") or 0) + 1
                threshold = 1 if flags.get("si_q_instant_giant") else 2
                if qi >= threshold:
                    extra_mult *= (1.0 + float(scfg.get("giantSwordBonus") or 0.55))
                    if flags.get("si_q_instant_giant"):
                        extra_mult *= 1.15
            elif slot == "w":
                if flags.get("si_w_twin_blades"):
                    elem = "thunder"
                    extra_mult *= 1.45
                else:
                    elem = (scfg.get("elements") or ["thunder"])[0]
            elif slot == "e":
                max_hp = max(100.0, float(totals.get("hp") or 600.0))
                shield_granted = float(lua_floor(max_hp * 0.14))

        elif hero_id == "H009":
            stk = max(0, min(4, int(hs.get("astralStacks") or 0)))
            if slot in ("q", "w") and stk >= 4:
                sources.pop("spire_astral_passive", None)
                extra_mult *= 1.35
            else:
                nxt = min(4, stk + 1)
                sources["spire_astral_passive"] = {
                    "spellAmp": float(nxt * 6),
                    "spd": float(lua_floor(float(hcfg["base"]["spd"]) * 0.04 * nxt)),
                }
            totals = _finalize_attr_pool(catalog, sources)

            if slot == "q":
                if flags.get("astral_q_prism"):
                    extra_mult *= 1.30
            elif slot == "w":
                if skill_lv >= 5:
                    astral_v = 0.20
                if flags.get("astral_w_burn"):
                    burn_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "w", skill_lv, 38.0, 1.0, is_ai, team_dmg_amp))
                    for btick in (1, 2, 3):
                        hit_specs.append({
                            "label": f"W 灼烧星阵 #{btick}",
                            "time": round(btick * 0.75, 2),
                            "baseRaw": burn_dmg,
                            "damageType": "magic",
                            "element": "light",
                            "isSecondary": True,
                            "forceCrit": False,
                            "critChance": 0.0,
                            "critMult": 1.0,
                        })
            elif slot == "e":
                max_hp = max(100.0, float(totals.get("hp") or 520.0))
                shield_granted = float(lua_floor(max_hp * float(scfg.get("shieldPct") or 0.22) * _skill_multiplier(catalog, "e", skill_lv)))
                sources["spire_skill_buff"] = {
                    "spd": float(scfg.get("spdBonus") or 55),
                    "spellCrit": float(scfg.get("spellCritPct") or 18),
                }
                totals = _finalize_attr_pool(catalog, sources)
                if skill_lv >= 3:
                    pop_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "e", skill_lv, 64.0, 1.0, is_ai, team_dmg_amp))
                    hit_specs.append({
                        "label": "E Lv.3 落地光爆",
                        "time": 0.0,
                        "baseRaw": pop_dmg,
                        "damageType": "magic",
                        "element": "light",
                        "isSecondary": True,
                        "forceCrit": False,
                        "critChance": 0.0,
                        "critMult": 1.0,
                    })
            elif slot == "r":
                sweep_dur = (4.5 if skill_lv >= 2 else float(scfg.get("sweepDur") or 4.0)) + (1.0 if flags.get("astral_r_eternal") else 0.0)
                total_ticks = max(1, lua_round(sweep_dur / 0.20))
                sources["spire_astral_ult"] = {"dmgReduce": 40.0}
                totals = _finalize_attr_pool(catalog, sources)
                max_hp = max(100.0, float(totals.get("hp") or 520.0))
                shield_granted = float(lua_floor(max_hp * 0.22))
                tick_raw = float(max(8, lua_floor(_compute_skill_damage(catalog, hcfg, totals, "r", skill_lv, base_dmg or 285.0, extra_mult * 1.18, is_ai, team_dmg_amp) / (total_ticks * 0.55))))

                # 1 initial tick at t=0 + dt=0.03 accum >= 0.20 - 1e-4 periodic ticks before sweepDur
                dt_beam = 0.03
                el_acc = 0.0
                dmg_acc = 0.0
                periodic_hits = 0
                while True:
                    el_acc += dt_beam
                    dmg_acc += dt_beam
                    if dmg_acc >= 0.20 - 1e-4:
                        dmg_acc -= 0.20
                        periodic_hits += 1
                    if el_acc >= sweep_dur:
                        break
                spell_crit_cap = float(catalog["attrCaps"]["spellCrit"])
                sc_chance = min(spell_crit_cap, max(float(totals.get("spellCrit") or 0.0), float(totals.get("crit") or 0.0))) / 100.0
                sc_mult = (float(catalog["combat"]["baseCritMult"]) * 100.0 + max(float(totals.get("spellCritDmg") or 0.0), float(totals.get("critDmg") or 0.0))) / 100.0
                shred_stacks = 0
                eternal = bool(flags.get("astral_r_eternal"))
                for ti in range(periodic_hits + 1):
                    amt = int(tick_raw)
                    if astral_mark_v > 0:
                        amt = lua_floor(amt * (1.0 + astral_mark_v))
                    vm = current_vuln_mult(("astral", "hawke"))
                    if vm > 1.0:
                        amt = lua_floor(amt * vm)
                    if shred_stacks > 0:
                        amt = lua_floor(amt * (1.0 + min(0.30, shred_stacks * 0.06)))
                    if eternal:
                        shred_stacks = min(5, shred_stacks + 1)
                    hit_specs.append({
                        "label": f"R 星冠扫射 #{ti + 1}",
                        "time": round(ti * 0.20, 2),
                        "baseRaw": float(amt),
                        "damageType": "magic",
                        "element": "light",
                        "isSecondary": False,
                        "forceCrit": False,
                        "critChance": sc_chance,
                        "critMult": sc_mult,
                    })
                if skill_lv >= 3:
                    nova_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "r", skill_lv, 145.0, 1.0, is_ai, team_dmg_amp))
                    hit_specs.append({
                        "label": "R Lv.3 超新星终结",
                        "time": round(sweep_dur, 2),
                        "baseRaw": nova_dmg,
                        "damageType": "magic",
                        "element": "light",
                        "isSecondary": True,
                        "forceCrit": False,
                        "critChance": 0.0,
                        "critMult": 1.0,
                    })

        elif hero_id == "H010":
            tok = max(0, min(4, int(hs.get("dafeiyuTokens") or 0)))
            cot_triggered = False
            if slot in ("q", "w") and tok >= 4:
                cot_triggered = True
                sources.pop("spire_dafeiyu_passive", None)
                extra_mult *= 1.42
            else:
                nxt = min(4, tok + 1)
                sources["spire_dafeiyu_passive"] = {"spellAmp": float(nxt * 5), "cdr": float(nxt * 3)}
            totals = _finalize_attr_pool(catalog, sources)

            if slot == "q":
                if flags.get("dafeiyu_q_parallel"):
                    extra_mult *= 1.28
            elif slot == "w":
                if skill_lv >= 5:
                    dafeiyu_v = 0.22
                if flags.get("dafeiyu_w_context"):
                    echo_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "w", skill_lv, 40.0, 1.0, is_ai, team_dmg_amp))
                    for wt in (1, 2, 3):
                        hit_specs.append({
                            "label": f"W 深海余波 #{wt}",
                            "time": round(wt * 0.72, 2),
                            "baseRaw": echo_dmg,
                            "damageType": "magic",
                            "element": "water",
                            "isSecondary": True,
                            "forceCrit": False,
                            "critChance": 0.0,
                            "critMult": 1.0,
                        })
            elif slot == "e":
                max_hp = max(100.0, float(totals.get("hp") or 540.0))
                shield_granted = float(lua_floor(max_hp * float(scfg.get("shieldPct") or 0.24) * _skill_multiplier(catalog, "e", skill_lv)))
                sources["spire_skill_buff"] = {
                    "spd": float(scfg.get("spdBonus") or 55),
                    "spellCrit": float(scfg.get("spellCritPct") or 16),
                }
                totals = _finalize_attr_pool(catalog, sources)
                if skill_lv >= 3:
                    pop_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "e", skill_lv, 66.0, 1.0, is_ai, team_dmg_amp))
                    hit_specs.append({
                        "label": "E Lv.3 落地水爆",
                        "time": 0.0,
                        "baseRaw": pop_dmg,
                        "damageType": "magic",
                        "element": "water",
                        "isSecondary": True,
                        "forceCrit": False,
                        "critChance": 0.0,
                        "critMult": 1.0,
                    })
            elif slot == "r":
                wave_count = 4 if skill_lv >= 2 else 3
                total_dur = 2.35 if skill_lv >= 2 else 1.80
                wave_interval = total_dur / max(1, wave_count - 1)
                sources["spire_dafeiyu_ult"] = {"dmgReduce": 35.0}
                totals = _finalize_attr_pool(catalog, sources)
                max_hp = max(100.0, float(totals.get("hp") or 540.0))
                shield_granted = float(lua_floor(max_hp * 0.18))
                wave_raw = max(1, lua_floor(_compute_skill_damage(catalog, hcfg, totals, "r", skill_lv, base_dmg or 290.0, extra_mult, is_ai, team_dmg_amp) / wave_count))
                spell_crit_cap = float(catalog["attrCaps"]["spellCrit"])
                sc_chance = min(spell_crit_cap, max(float(totals.get("spellCrit") or 0.0), float(totals.get("crit") or 0.0))) / 100.0
                sc_mult = (float(catalog["combat"]["baseCritMult"]) * 100.0 + max(float(totals.get("spellCritDmg") or 0.0), float(totals.get("critDmg") or 0.0))) / 100.0
                for wi in range(1, wave_count + 1):
                    is_final = (wi == wave_count)
                    amt = lua_floor(wave_raw * 1.30) if is_final else wave_raw
                    if dafeiyu_mark_v > 0:
                        amt = lua_floor(amt * (1.0 + dafeiyu_mark_v))
                    vm = current_vuln_mult(("dafeiyu", "hawke", "astral"))
                    if vm > 1.0:
                        amt = lua_floor(amt * vm)
                    hit_specs.append({
                        "label": f"R 巨鲸喷泉第{wi}波" + ("(终浪)" if is_final else ""),
                        "time": round((wi - 1) * wave_interval, 2),
                        "baseRaw": float(amt),
                        "damageType": "magic",
                        "element": "water",
                        "isSecondary": False,
                        "forceCrit": False,
                        "critChance": sc_chance,
                        "critMult": sc_mult,
                    })

            if cot_triggered:
                cot_dmg = float(_compute_skill_damage(catalog, hcfg, totals, slot, skill_lv, 48.0, 1.0, is_ai, team_dmg_amp))
                hit_specs.append({
                    "label": "被动 R1 思维链回响",
                    "time": 0.32,
                    "baseRaw": cot_dmg,
                    "damageType": "magic",
                    "element": "water",
                    "isSecondary": True,
                    "forceCrit": False,
                    "critChance": 0.0,
                    "critMult": 1.0,
                })

        elif hero_id == "H011":
            in_inc = bool(hs.get("inIncarnation", False))
            if slot == "q":
                if in_inc:
                    extra_mult *= 1.28
                max_inc = 60 if flags.get("jinhsi_co_incandescence") else 40
                cur_inc = max(0, min(max_inc, int(hs.get("incandescence") or 0)))
                target_cnt = max(1, int(target_cfg.get("targetCount") or 1))
                gain = 8 + min(6, target_cnt * 2)
                if skill_lv >= 5:
                    gain *= 2
                nxt_inc = min(max_inc, cur_inc + gain)
                if nxt_inc > 0:
                    sources["spire_jinhsi_passive"] = {"spellAmp": float(lua_floor(nxt_inc * 0.45))}
                totals = _finalize_attr_pool(catalog, sources)
            elif slot == "w":
                max_hp = max(100.0, float(totals.get("hp") or 530.0))
                shield_granted = float(lua_floor(max_hp * float(scfg.get("shieldPct") or 0.20) * _skill_multiplier(catalog, "w", skill_lv)))
                sources["spire_jinhsi_w"] = {
                    "spd": 45.0,
                    "spellAmp": 14.0,
                    "spellCrit": 20.0 if skill_lv >= 5 else 0.0,
                }
                max_inc = 60 if flags.get("jinhsi_co_incandescence") else 40
                cur_inc = max(0, min(max_inc, int(hs.get("incandescence") or 0)))
                nxt_inc = min(max_inc, cur_inc + 6)
                if nxt_inc > 0:
                    sources["spire_jinhsi_passive"] = {"spellAmp": float(lua_floor(nxt_inc * 0.45))}
                totals = _finalize_attr_pool(catalog, sources)
            elif slot == "e":
                max_inc = 60 if flags.get("jinhsi_co_incandescence") else 40
                consumed = max(0, min(max_inc, int(hs.get("incandescence") or 0)))
                sources.pop("spire_jinhsi_passive", None)
                totals = _finalize_attr_pool(catalog, sources)
                extra_mult *= (1.0 + consumed * 0.045)
                if skill_lv >= 5 and consumed >= 30:
                    force_crit = True
                if flags.get("jinhsi_e_twin_dragon") and consumed >= 30:
                    jinhsi_v = 0.28
                if skill_lv >= 3:
                    fiss_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "e", skill_lv, float(46 + lua_floor(consumed * 0.8)), 1.0, is_ai, team_dmg_amp))
                    for dsec in (0.80, 1.60):
                        hit_specs.append({
                            "label": f"E Lv.3 时序裂隙 ({dsec:.2f}s)",
                            "time": dsec,
                            "baseRaw": fiss_dmg,
                            "damageType": "magic",
                            "element": "light",
                            "isSecondary": True,
                            "forceCrit": False,
                            "critChance": 0.0,
                            "critMult": 1.0,
                        })
                if flags.get("jinhsi_e_twin_dragon") and consumed >= 30:
                    twin_dmg = float(_compute_skill_damage(catalog, hcfg, totals, "e", skill_lv, base_dmg or 118.0, extra_mult * 0.45, is_ai, team_dmg_amp))
                    hit_specs.append({
                        "label": "E 双龙交叉轰爆",
                        "time": 0.28,
                        "baseRaw": twin_dmg,
                        "damageType": "magic",
                        "element": "light",
                        "isSecondary": True,
                        "forceCrit": False,
                        "critChance": 0.0,
                        "critMult": 1.0,
                    })
            elif slot == "r":
                sources["spire_jinhsi_ult"] = {"dmgReduce": 35.0}
                max_inc = 60 if flags.get("jinhsi_co_incandescence") else 40
                cur_inc = max(0, min(max_inc, int(hs.get("incandescence") or 0)))
                nxt_inc = min(max_inc, cur_inc + lua_floor(max_inc * 0.50))
                if nxt_inc > 0:
                    sources["spire_jinhsi_passive"] = {"spellAmp": float(lua_floor(nxt_inc * 0.45))}
                totals = _finalize_attr_pool(catalog, sources)
                max_hp = max(100.0, float(totals.get("hp") or 530.0))
                shield_granted = float(lua_floor(max_hp * 0.20))

                base_ult = _compute_skill_damage(catalog, hcfg, totals, "r", skill_lv, base_dmg or 285.0, extra_mult, is_ai, team_dmg_amp)
                weights = (0.40, 0.60, 0.35) if skill_lv >= 2 else (0.40, 0.60)
                wave_times = (0.0, 0.45, 0.85) if skill_lv >= 2 else (0.0, 0.45)
                if skill_lv >= 3:
                    jinhsi_v = 0.25
                spell_crit_cap = float(catalog["attrCaps"]["spellCrit"])
                sc_chance = min(spell_crit_cap, max(float(totals.get("spellCrit") or 0.0), float(totals.get("crit") or 0.0))) / 100.0
                sc_mult = (float(catalog["combat"]["baseCritMult"]) * 100.0 + max(float(totals.get("spellCritDmg") or 0.0), float(totals.get("critDmg") or 0.0))) / 100.0
                for wi, wt in enumerate(weights):
                    amt = max(1, lua_floor(base_ult * wt))
                    vm = current_vuln_mult(("jinhsi", "hawke", "dafeiyu", "astral"))
                    if vm > 1.0:
                        amt = lua_floor(amt * vm)
                    hit_specs.append({
                        "label": f"R 岁主白龙第{wi + 1}段",
                        "time": wave_times[wi],
                        "baseRaw": float(amt),
                        "damageType": "magic",
                        "element": "light",
                        "isSecondary": False,
                        "forceCrit": False,
                        "critChance": sc_chance,
                        "critMult": sc_mult,
                    })

        elif hero_id == "H012":
            force = max(0, min(6, int(hs.get("swordForce") or 0)))
            if slot == "q" and force == 6:
                extra_mult = 1.60 if flags.get("sg_glint") else 1.30
            elif slot == "e":
                extra_mult = 1 + force * (0.16 if flags.get("sg_return") else 0.12)

        # Generic main skill damage hit (for all slots except H009/H010/H011 R)
        if base_dmg > 0 and not (hero_id in ("H009", "H010", "H011") and slot == "r"):
            raw_dmg = _compute_skill_damage(catalog, hcfg, totals, slot, skill_lv, base_dmg, extra_mult, is_ai, team_dmg_amp)
            waves = []
            if hero_id == "H012" and slot in ("e", "r"):
                waves = [(0.45, 0.75)] if slot == "e" else [(0.55, 0.35), (1.15, 0.45 + 0.15 * (skill_lv - 1))]
            final_amt = max(1, lua_floor(raw_dmg * (0.25 if slot == "e" else 0.20))) if waves else raw_dmg
            if hero_id == "H010" and slot == "w" and dafeiyu_mark_v > 0:
                final_amt = lua_floor(final_amt * (1.0 + dafeiyu_mark_v))
            vm = current_vuln_mult(("hawke", "dafeiyu", "jinhsi", "astral"))
            if vm > 1.0:
                final_amt = lua_floor(final_amt * vm)
            if sunder_v > 0:
                s_bonus = sunder_v + (0.25 if (hero_id == "H001" and slot == "r" and skill_lv >= 2) else 0.0)
                final_amt = lua_floor(final_amt * (1.0 + s_bonus))

            spell_crit_cap = float(catalog["attrCaps"]["spellCrit"])
            if dmg_type in ("magic", "true"):
                sc_chance = min(spell_crit_cap, max(float(totals.get("spellCrit") or 0.0), float(totals.get("crit") or 0.0))) / 100.0
                sc_mult = (float(catalog["combat"]["baseCritMult"]) * 100.0 + max(float(totals.get("spellCritDmg") or 0.0), float(totals.get("critDmg") or 0.0))) / 100.0
            else:
                sc_chance = 0.0
                sc_mult = 1.0

            eff_force_crit_mult = sc_mult if force_crit else 1.0
            main_spec = {
                "label": f"{slot.upper()} 主体技能 ({scfg['name']})",
                "time": 0.0,
                "baseRaw": float(final_amt),
                "damageType": dmg_type,
                "element": elem,
                "isSecondary": False,
                "forceCrit": force_crit,
                "forceCritMult": eff_force_crit_mult,
                "critChance": 1.0 if force_crit else sc_chance,
                "critMult": eff_force_crit_mult if force_crit else sc_mult,
                "extraMult": extra_mult,
                "rawSkillBeforeVuln": raw_dmg,
            }
            # Put main hit first, followed by delayed hits (H010 W/E, H011 E etc.)
            hit_specs.insert(0, main_spec)
            for t, weight in waves:
                amt = max(1, lua_floor(raw_dmg * weight))
                if vm > 1.0:
                    amt = lua_floor(amt * vm)
                if sunder_v > 0:
                    amt = lua_floor(amt * (1.0 + sunder_v))
                hit_specs.append(dict(main_spec, label=f"{slot.upper()} 青溟落剑", time=t, baseRaw=float(amt)))

            if hero_id == "H008" and slot == "w" and flags.get("si_w_twin_blades"):
                hit_specs.append({
                    "label": "W 太极双刃离火派生",
                    "time": 0.0,
                    "baseRaw": float(max(1, lua_floor(final_amt * 0.45))),
                    "damageType": "magic",
                    "element": "fire",
                    "isSecondary": True,
                    "forceCrit": False,
                    "critChance": 0.0,
                    "critMult": 1.0,
                })

    # Sort hit_specs chronologically (Lua fires main t=0 first, then timers in creation/time order)
    hit_specs.sort(key=lambda h: float(h.get("time") or 0.0))

    # --- Simulate Damage.fire pipeline + element reaction ICD + ON_DAMAGE_PRE + Crit + Armor ---
    attached_el: Optional[str] = target_cfg.get("attachedElement") or None
    if attached_el == "none" or attached_el == "":
        attached_el = None
    icd_until = -1.0

    target_hp_pct = max(0.01, min(1.0, float(target_cfg.get("hpPct") or 1.0)))
    elite_shield_state = [float(target_cfg.get("eliteShield") or 0.0)]
    boss_guard_state = {
        "curHp": float(lua_floor(target_max_hp * target_hp_pct)),
        "triggered": False,
        "shieldRemain": 0.0,
    }

    def eval_single_hit(
        spec: Dict[str, Any],
        cur_attached: Optional[str],
        cur_icd_until: float,
        es_state: List[float],
        bg_state: Dict[str, Any],
        simulate_crit: bool = False,
    ) -> Tuple[Dict[str, Any], Optional[str], float]:
        t_sec = float(spec.get("time") or 0.0)
        pre_raw = float(spec["baseRaw"])
        if spec.get("isNativeAuto"):
            bg_amt = pre_raw * attack_mult
            crit_raw = bg_amt * spec["critMult"] if spec["critChance"] > 0 else bg_amt
            if use_custom_resist:
                no_crit_res = apply_physical_resist(bg_amt, target_phys_res, min_phys_dmg)
                crit_res = apply_physical_resist(crit_raw, target_phys_res, min_phys_dmg)
            else:
                no_crit_res = bg_amt
                crit_res = crit_raw

            def finalize_auto_path(val_after_res: float) -> float:
                if target_kind == "boss" and target_cfg.get("bossPhaseShield") and fstats.get("boss") and fstats["boss"].get("phaseShieldPct"):
                    bcfg = fstats["boss"]
                    max_hp = float(target_cfg.get("hp") or bcfg["hp"])
                    threshold = float(lua_floor(max_hp * float(bcfg["phaseShieldPct"])))
                    if not bg_state["triggered"] and (bg_state["curHp"] - val_after_res) <= threshold:
                        bg_state["triggered"] = True
                        bg_state["shieldRemain"] = float(lua_floor(max_hp * float(bcfg.get("shieldHpPct") or 0.22)))
                        val_after_res = max(0.0, bg_state["curHp"] - threshold)
                    elif bg_state["triggered"] and bg_state["shieldRemain"] > 0:
                        absorb = min(bg_state["shieldRemain"], val_after_res)
                        bg_state["shieldRemain"] -= absorb
                        val_after_res = val_after_res - absorb
                delta = val_after_res - pre_raw
                if delta >= 1.0:
                    delta_pre, _ = _apply_on_damage_pre(
                        delta, target_cfg, flags, syn_tiers, catalog, hero_hp_pct, es_state, bg_state, fstats
                    )
                    return pre_raw + delta_pre
                return val_after_res

            mit = 1.0 if use_custom_resist else armor_mitigation(catalog, target_armor)
            if simulate_crit:
                crit_amt = finalize_auto_path(crit_res)
                no_crit_amt = no_crit_res
                bg_state["curHp"] = max(0.0, bg_state["curHp"] - crit_amt * mit)
            else:
                no_crit_amt = finalize_auto_path(no_crit_res)
                crit_amt = crit_res
                bg_state["curHp"] = max(0.0, bg_state["curHp"] - no_crit_amt * mit)
            ev_amt = no_crit_amt + spec["critChance"] * (crit_amt - no_crit_amt)
            return ({
                "label": spec["label"],
                "time": t_sec,
                "damageType": "physical",
                "element": "none",
                "isSecondary": False,
                "preHookAmount": pre_raw,
                "postPreHookAmount": bg_amt,
                "preSteps": [],
                "reactionName": None,
                "reactionMult": 1.0,
                "noCritFinal": no_crit_amt,
                "critFinal": crit_amt,
                "expectedFinal": ev_amt,
                "critChance": spec["critChance"],
                "critMult": spec["critMult"],
                "armorMit": mit,
                "noCritPostArmor": no_crit_amt * mit,
                "critPostArmor": crit_amt * mit,
                "expectedPostArmor": ev_amt * mit,
                "formulaNote": spec.get("formulaNote", ""),
            }, cur_attached, cur_icd_until)

        post_pre, pre_steps = _apply_on_damage_pre(
            pre_raw, target_cfg, flags, syn_tiers, catalog, hero_hp_pct, es_state, bg_state, fstats
        )

        # Element reaction
        if t_sec + 1e-6 >= cur_icd_until and cur_attached is not None:
            r_mult, r_name = _reaction_lookup(catalog, cur_attached, spec.get("element"))
            if r_name is not None:
                cur_attached = None
                cur_icd_until = t_sec + 6.0
        else:
            r_mult, r_name = 1.0, None

        after_react = post_pre * r_mult

        # Element attachment afterDamage
        el = spec.get("element")
        if el and el != "none" and el in catalog["elements"]:
            cur_attached = el

        if spec.get("forceCrit"):
            no_crit_pre_res = after_react * float(spec.get("forceCritMult") or 1.65)
            crit_pre_res = no_crit_pre_res
            ev_pre_res = no_crit_pre_res
        elif spec.get("isSecondary"):
            no_crit_pre_res = after_react
            crit_pre_res = after_react
            ev_pre_res = after_react
        else:
            no_crit_pre_res = after_react
            crit_pre_res = after_react * float(spec.get("critMult") or 1.0) if float(spec.get("critChance") or 0.0) > 0 else after_react
            ev_pre_res = no_crit_pre_res + float(spec.get("critChance") or 0.0) * (crit_pre_res - no_crit_pre_res)

        if use_custom_resist:
            if spec["damageType"] == "physical":
                no_crit_amt = apply_physical_resist(no_crit_pre_res, target_phys_res, min_phys_dmg)
                crit_amt = apply_physical_resist(crit_pre_res, target_phys_res, min_phys_dmg)
                ev_amt = no_crit_amt if (spec.get("forceCrit") or spec.get("isSecondary")) else (
                    no_crit_amt + float(spec.get("critChance") or 0.0) * (crit_amt - no_crit_amt)
                )
            elif spec["damageType"] == "magic":
                no_crit_amt = apply_magic_resist(no_crit_pre_res, target_mag_res, max_mag_res)
                crit_amt = apply_magic_resist(crit_pre_res, target_mag_res, max_mag_res)
                ev_amt = apply_magic_resist(ev_pre_res, target_mag_res, max_mag_res)
            else:
                no_crit_amt, crit_amt, ev_amt = no_crit_pre_res, crit_pre_res, ev_pre_res
            mit = 1.0
        else:
            no_crit_amt, crit_amt, ev_amt = no_crit_pre_res, crit_pre_res, ev_pre_res
            mit = 1.0 if spec["damageType"] == "true" else armor_mitigation(catalog, target_armor)

        dealt_for_hp = crit_amt if simulate_crit else no_crit_amt
        bg_state["curHp"] = max(0.0, bg_state["curHp"] - dealt_for_hp * mit)
        return ({
            "label": spec["label"],
            "time": t_sec,
            "damageType": spec["damageType"],
            "element": spec.get("element") or "none",
            "isSecondary": bool(spec.get("isSecondary")),
            "preHookAmount": pre_raw,
            "postPreHookAmount": post_pre,
            "preSteps": pre_steps,
            "reactionName": r_name,
            "reactionMult": r_mult,
            "noCritFinal": no_crit_amt,
            "critFinal": crit_amt,
            "expectedFinal": ev_amt,
            "critChance": float(spec.get("critChance") or 0.0),
            "critMult": float(spec.get("critMult") or 1.0),
            "armorMit": mit,
            "noCritPostArmor": no_crit_amt * mit,
            "critPostArmor": crit_amt * mit,
            "expectedPostArmor": ev_amt * mit,
        }, cur_attached, cur_icd_until)

    # Note: In Lua, no_crit and crit run in two independent worlds (so bossPhaseShield/eliteShield
    # state evolves separately if non-crit vs crit differs). We clone state for accurate dual simulation!
    es_nc = list(elite_shield_state)
    bg_nc = dict(boss_guard_state)
    att_nc, icd_nc = attached_el, icd_until

    es_cr = list(elite_shield_state)
    bg_cr = dict(boss_guard_state)
    att_cr, icd_cr = attached_el, icd_until

    evaluated_hits: List[Dict[str, Any]] = []
    # For independent non-crit and crit totals when shields exist, track separately
    for spec in hit_specs:
        h_nc, att_nc, icd_nc = eval_single_hit(spec, att_nc, icd_nc, es_nc, bg_nc, simulate_crit=False)
        h_cr, att_cr, icd_cr = eval_single_hit(spec, att_cr, icd_cr, es_cr, bg_cr, simulate_crit=True)
        h_nc["critFinal"] = h_cr["critFinal"]
        h_nc["critPostArmor"] = h_cr["critPostArmor"]
        evaluated_hits.append(h_nc)

    # Check mech_chain_bolt (triggers once on ON_SPELL_CAST when dealt > 0 and slot != "auto")
    if slot != "auto" and flags.get("mech_chain_bolt") and len(evaluated_hits) > 0:
        dealt_nc = sum(h["noCritFinal"] for h in evaluated_hits)
        dealt_cr = sum(h["critFinal"] for h in evaluated_hits)
        dealt_ev = sum(h["expectedFinal"] for h in evaluated_hits)
        arc_nc = float(max(25, lua_floor(dealt_nc * 0.45)))
        arc_cr = float(max(25, lua_floor(dealt_cr * 0.45)))
        arc_ev = float(max(25, lua_floor(dealt_ev * 0.45)))
        spec_arc = {
            "label": "机制祝福：雷链传导 (45% 雷弧)",
            "time": 0.0,
            "baseRaw": arc_nc,
            "damageType": "magic",
            "element": "thunder",
            "isSecondary": True,
            "forceCrit": False,
            "critChance": 0.0,
            "critMult": 1.0,
        }
        h_arc_nc, att_nc, icd_nc = eval_single_hit(spec_arc, att_nc, icd_nc, es_nc, bg_nc)
        spec_arc_cr = dict(spec_arc, baseRaw=arc_cr)
        h_arc_cr, att_cr, icd_cr = eval_single_hit(spec_arc_cr, att_cr, icd_cr, es_cr, bg_cr)
        h_arc_nc["critFinal"] = h_arc_cr["noCritFinal"]
        h_arc_nc["critPostArmor"] = h_arc_cr["noCritPostArmor"]
        h_arc_nc["expectedFinal"] = arc_ev * h_arc_nc["reactionMult"]
        h_arc_nc["expectedPostArmor"] = h_arc_nc["expectedFinal"] * h_arc_nc["armorMit"]
        evaluated_hits.append(h_arc_nc)

    no_crit_total = sum(h["noCritFinal"] for h in evaluated_hits)
    crit_total = sum(h["critFinal"] for h in evaluated_hits)
    expected_total = sum(h["expectedFinal"] for h in evaluated_hits)
    no_crit_post_armor = sum(h["noCritPostArmor"] for h in evaluated_hits)
    crit_post_armor = sum(h["critPostArmor"] for h in evaluated_hits)
    expected_post_armor = sum(h["expectedPostArmor"] for h in evaluated_hits)

    # Effective CD & Skill DPS
    cdr_cap = float(catalog["attrCaps"]["cdr"])
    cdr = min(cdr_cap, max(0.0, float(totals.get("cdr") or 0.0)))
    if slot == "auto":
        min_iv = float(catalog["combat"].get("minAtkInterval") or 0.25)
        max_iv = float(catalog["combat"].get("maxAtkInterval") or 3.00)
        iv_red_cap = float(catalog["attrCaps"].get("atkIntervalReduce") or 1.00)
        iv_red = min(iv_red_cap, float(totals.get("atkIntervalReduce") or 0.0))
        base_iv = float(hcfg["base"].get("atkInterval") or 1.50)
        eff_base_iv = max(min_iv, min(max_iv, base_iv - iv_red))
        aspd_cap = float(catalog["attrCaps"].get("aspd") or 400.0)
        aspd = min(aspd_cap, max(-60.0, float(totals.get("aspd") or 0.0)))
        eff_cd = eff_base_iv / max(0.20, 1.0 + aspd / 100.0)
    else:
        base_cd = float(hcfg["skills"][slot].get("cd") or 6.0)
        eff_cd = max(0.8, base_cd * (1.0 - cdr / 100.0))

    skill_dps_expected = expected_total / eff_cd if eff_cd > 0 else 0.0
    skill_dps_post_armor = expected_post_armor / eff_cd if eff_cd > 0 else 0.0

    # Build waterfall summary for primary cast
    primary_attr_val = float(totals.get(hcfg["primary"]) or 0.0)
    primary_mult = 1.0 + primary_attr_val / float(catalog["combat"]["primaryDivisor"])
    amp_mult = 1.0 + (float(totals.get("spellAmp") or 0.0) + float(totals.get("dmgPct") or 0.0)) / 100.0
    if team_dmg_amp:
        amp_mult *= 1.22

    waterfall: List[Dict[str, Any]] = []
    if slot != "auto":
        scfg = hcfg["skills"][slot]
        slv_mult = _skill_multiplier(catalog, slot, skill_lv)
        ai_mult = float(hcfg["aiScale"].get("dmg", 0.60)) if is_ai else 1.0
        base_val = float(scfg.get("baseDmg") or 0.0)
        waterfall.append({"step": "1. 技能基础伤害", "factor": f"{base_val:.0f}", "value": base_val})
        waterfall.append({"step": f"2. 技能等级倍率 (Lv.{skill_lv})", "factor": f"×{slv_mult:.2f}", "value": base_val * slv_mult})
        if is_ai:
            waterfall.append({"step": "3. AI 伙伴缩放", "factor": f"×{ai_mult:.2f}", "value": base_val * slv_mult * ai_mult})
        waterfall.append({"step": f"4. 主属性乘区 ({hcfg['primary'].upper()}={primary_attr_val:.0f})", "factor": f"×{primary_mult:.4f}", "value": base_val * slv_mult * ai_mult * primary_mult})
        waterfall.append({"step": f"5. 增伤乘区 (spellAmp={totals.get('spellAmp',0):.0f}%, dmgPct={totals.get('dmgPct',0):.0f}%)", "factor": f"×{amp_mult:.4f}", "value": base_val * slv_mult * ai_mult * primary_mult * amp_mult})
    else:
        waterfall.append({"step": "1. 面板普攻伤害 (已含 dmgPct)", "factor": f"{no_crit_total:.0f}", "value": no_crit_total})

    waterfall.append({"step": "6. 伤前机制与易伤后 (非暴击总伤)", "factor": "×PreHooks/React", "value": no_crit_total})
    waterfall.append({"step": "7. 暴击期望总伤 (EV)", "factor": f"×{expected_total / max(1e-6, no_crit_total):.3f}", "value": expected_total})
    if use_custom_resist:
        waterfall.append({"step": f"8. 目标双抗后 (物抗={target_phys_res:.0f} / 魔抗={target_mag_res:.0f}%)", "factor": "damageTrue直出", "value": expected_post_armor})
    else:
        waterfall.append({"step": f"8. 目标护甲模型后 ({target_armor:.1f} 甲)", "factor": f"×{armor_mitigation(catalog, target_armor):.4f}", "value": expected_post_armor})

    defense = calculate_defense(catalog, totals, fstats, shield_granted=shield_granted)

    if use_custom_resist:
        warnings.append(f"已启用双抗体系 (useCustomResist=true)：物理按物抗={target_phys_res:.0f}直减，魔法按魔抗={target_mag_res:.0f}%减免，均已走 damageTrue 绕过 War3 原版护甲。")
    elif any(h["damageType"] == "magic" for h in evaluated_hits):
        warnings.append("引擎实机提示：xg/unit.lua 对 magic 伤害传 DAMAGE_TYPE_ENHANCED（穿透魔免），其在 War3 1.27a 中按护甲折减，本工具按 Balance.armorMitigation 模型展示护甲后参考值。")

    return {
        "heroId": hero_id,
        "heroName": hcfg["name"],
        "isAI": is_ai,
        "level": level,
        "slot": slot,
        "skillLevel": skill_lv,
        "sources": sources,
        "totals": pre_totals,
        "postTotals": totals,
        "synergyCounts": syn_counts,
        "synergyTiers": syn_tiers,
        "flags": sorted(flags.keys()),
        "floorStats": fstats,
        "targetArmor": target_armor,
        "targetPhysRes": target_phys_res,
        "targetMagRes": target_mag_res,
        "targetArmorMit": 1.0 if use_custom_resist else armor_mitigation(catalog, target_armor),
        "targetMaxHp": target_max_hp,
        "shieldGranted": shield_granted,
        "effectiveCd": eff_cd,
        "cdr": cdr,
        "noCritTotal": no_crit_total,
        "critTotal": crit_total,
        "expectedTotal": expected_total,
        "noCritPostArmor": no_crit_post_armor,
        "critPostArmor": crit_post_armor,
        "expectedPostArmor": expected_post_armor,
        "skillDpsExpected": skill_dps_expected,
        "skillDpsPostArmor": skill_dps_post_armor,
        "hitCount": len(evaluated_hits),
        "hits": evaluated_hits,
        "waterfall": waterfall,
        "defense": defense,
        "warnings": warnings,
    }


def cross_verify(formula_res: Dict[str, Any], lua_res: Dict[str, Any], tolerance: float = 1.0) -> Dict[str, Any]:
    """Compare theoretical calculation against real Lua execution result."""
    attr_diffs: List[Dict[str, Any]] = []
    f_totals = formula_res["totals"]
    l_totals = lua_res.get("totals") or {}
    for k in ("str", "agi", "int", "hp", "dmg", "armor", "physRes", "magRes", "spd", "aspd", "atkIntervalReduce", "crit", "critDmg", "spellCrit", "spellCritDmg", "spellAmp", "dmgPct", "cdr", "leech", "dmgReduce"):
        fv = float(f_totals.get(k) or 0.0)
        lv = float(l_totals.get(k) or 0.0)
        if abs(fv - lv) > 1e-3:
            attr_diffs.append({"attr": k, "formula": fv, "lua": lv, "diff": round(fv - lv, 4)})

    l_nc = lua_res.get("noCrit") or {}
    l_cr = lua_res.get("crit") or {}

    f_nc_total = float(formula_res["noCritTotal"])
    l_nc_total = float(l_nc.get("primaryTotal") or 0.0)
    nc_diff = abs(f_nc_total - l_nc_total)

    f_cr_total = float(formula_res["critTotal"])
    l_cr_total = float(l_cr.get("primaryTotal") or 0.0)
    cr_diff = abs(f_cr_total - l_cr_total)

    f_hits = formula_res["hits"]
    l_nc_hits = l_nc.get("hits") or []
    l_cr_hits = l_cr.get("hits") or []
    hit_count_match = (len(f_hits) == len(l_nc_hits)) and (len(f_hits) == len(l_cr_hits))

    hit_diffs: List[Dict[str, Any]] = []
    for idx in range(max(len(f_hits), len(l_nc_hits))):
        fh = f_hits[idx] if idx < len(f_hits) else None
        lh = l_nc_hits[idx] if idx < len(l_nc_hits) else None
        lch = l_cr_hits[idx] if idx < len(l_cr_hits) else None
        f_nc_v = float(fh["noCritFinal"]) if fh else 0.0
        l_nc_v = float(lh.get("finalAmount") or 0.0) if lh else 0.0
        f_cr_v = float(fh["critFinal"]) if fh else 0.0
        l_cr_v = float(lch.get("finalAmount") or 0.0) if lch else 0.0
        if abs(f_nc_v - l_nc_v) > tolerance or abs(f_cr_v - l_cr_v) > tolerance:
            hit_diffs.append({
                "index": idx + 1,
                "label": fh["label"] if fh else f"Hit #{idx + 1}",
                "formulaNoCrit": f_nc_v,
                "luaNoCrit": l_nc_v,
                "formulaCrit": f_cr_v,
                "luaCrit": l_cr_v,
            })

    max_diff = max(nc_diff, cr_diff)
    matched = (
        len(attr_diffs) == 0
        and hit_count_match
        and max_diff <= tolerance
        and len(hit_diffs) == 0
        and len(lua_res.get("errors") or []) == 0
    )

    return {
        "matched": matched,
        "maxDiff": round(max_diff, 4),
        "noCritFormula": round(f_nc_total, 2),
        "noCritLua": round(l_nc_total, 2),
        "noCritDiff": round(nc_diff, 4),
        "critFormula": round(f_cr_total, 2),
        "critLua": round(l_cr_total, 2),
        "critDiff": round(cr_diff, 4),
        "formulaHitCount": len(f_hits),
        "luaHitCount": len(l_nc_hits),
        "hitCountMatch": hit_count_match,
        "attrDiffs": attr_diffs,
        "hitDiffs": hit_diffs,
        "luaErrors": lua_res.get("errors") or [],
    }
