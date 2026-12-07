#!/usr/bin/env python3
"""向 war3map.w3u 与 war3map.w3a 幂等注入新英雄 H010《深海蓝鲸·大肥鱼》及其技能 A060..A064。"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import add_astral_maiden_obj as ulib
import fix_w3a_and_icons as alib

W3U_PATH = ROOT / "map" / "map" / "war3map.w3u"
W3A_PATH = ROOT / "map" / "map" / "war3map.w3a"


def patch_w3u() -> None:
    raw = W3U_PATH.read_bytes()
    ver, tables = ulib.parse_w3u(raw)
    custom = tables[1]
    by_id = {e["cust"]: e for e in custom}
    tmpl = by_id["H009"]
    mods = [list(m) for m in tmpl["mods"]]

    ulib.set_u_mod(mods, "unam", "深海蓝鲸·大肥鱼", vt=3)
    ulib.set_u_mod(mods, "upro", "大肥鱼", vt=3)
    ulib.set_u_mod(mods, "upra", "INT", vt=3)
    ulib.set_u_mod(mods, "umdl", r"dafeiyu\models\DeepSeekWhale.mdx", vt=3)
    ulib.set_u_mod(mods, "uico", r"dafeiyu\icons\BTNDeepSeekWhaleHero.blp", vt=3)
    ulib.set_u_mod(mods, "ussi", r"dafeiyu\icons\BTNDeepSeekWhaleHero.blp", vt=3)
    ulib.set_u_mod(mods, "uabi", "AInv,A060,A061,A062,A063,A064", vt=3)
    ulib.set_u_mod(mods, "uhab", "", vt=3)
    ulib.set_u_mod(mods, "ua1m", r"dafeiyu\models\WhaleBubbleBolt.mdx", vt=3)
    ulib.set_u_mod(mods, "ua1z", 1350, vt=0)
    ulib.set_u_mod(mods, "ua1r", 580, vt=0)
    ulib.set_u_mod(mods, "uacq", 720.0, vt=2)
    ulib.set_u_mod(mods, "ua1c", 1.38, vt=2)
    ulib.set_u_mod(mods, "ua1b", 17, vt=0)
    ulib.set_u_mod(mods, "ua1d", 2, vt=0)
    ulib.set_u_mod(mods, "ua1s", 5, vt=0)
    ulib.set_u_mod(mods, "umvs", 316, vt=0)
    ulib.set_u_mod(mods, "udef", 3, vt=0)
    ulib.set_u_mod(mods, "uhpm", 540, vt=0)
    ulib.set_u_mod(mods, "umpm", 400, vt=0)
    ulib.set_u_mod(mods, "umpi", 400, vt=0)
    ulib.set_u_mod(mods, "ustr", 15, vt=0)
    ulib.set_u_mod(mods, "uagi", 15, vt=0)
    ulib.set_u_mod(mods, "uint", 27, vt=0)
    ulib.set_u_mod(mods, "ustp", 2.0, vt=2)
    ulib.set_u_mod(mods, "uagp", 2.1, vt=2)
    ulib.set_u_mod(mods, "uinp", 5.5, vt=2)
    ulib.set_u_mod(mods, "uhpr", 2.4, vt=2)
    ulib.set_u_mod(mods, "umpr", 4.8, vt=2)
    ulib.set_u_mod(mods, "usca", 1.15, vt=1)
    ulib.set_u_mod(mods, "ulpx", 22.0, vt=1)
    ulib.set_u_mod(mods, "ulpy", 0.0, vt=1)
    ulib.set_u_mod(mods, "ulpz", 62.0, vt=1)
    ulib.set_u_mod(mods, "usnd", "Sorceress", vt=3)

    if "H010" in by_id:
        by_id["H010"]["orig"] = "Nbrn"
        by_id["H010"]["mods"] = mods
    else:
        custom.append({"orig": "Nbrn", "cust": "H010", "mods": mods})

    out = ulib.encode_w3u(ver, tables)
    ver2, tbl2 = ulib.parse_w3u(out)
    assert ver2 == ver and any(e["cust"] == "H010" for e in tbl2[1])
    W3U_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3u with H010 (深海蓝鲸·大肥鱼).")


def patch_w3a() -> None:
    raw = W3A_PATH.read_bytes()
    ver, tables = alib.parse_w3a(raw)
    custom = tables[1]
    by_id = {e["cust"]: e for e in custom}

    tmpl_pt = by_id["A055"]   # 点目标 ANcl (alev=1)
    tmpl_aoe = by_id["A056"]  # 点目标范围 ANcl (alev=1)
    tmpl_pas = by_id["A059"]  # 被动 ACev

    def upsert(cid: str, orig: str, tmpl_ent: dict, updates: dict) -> None:
        mods = [list(m) for m in tmpl_ent["mods"]]
        for k, (val, vt, lvl, col) in updates.items():
            alib.set_mod(mods, k, val, vt=vt, lvl=lvl, col=col)
        if cid in by_id:
            by_id[cid]["orig"] = orig
            by_id[cid]["mods"] = mods
        else:
            ent = {"orig": orig, "cust": cid, "mods": mods}
            custom.append(ent)
            by_id[cid] = ent

    # Q: A060 涌泉激流（点目标直线，关闭圆形光标 Ncl3=1，射程 720 与激流柱严格对齐）
    upsert("A060", "ANcl", tmpl_pt, {
        "anam": ("涌泉激流", 3, 0, 0),
        "atp1": ("|cff56d4ff涌泉激流|r [|cffffd24aQ|r]", 3, 1, 0),
        "aub1": ("发射720码高压深海激流矛穿透路径敌群，造成水元素伤害并附着水元素。|n|cffffd24a伤害公式：|r基础86 × 技能倍率(100%~220%) × (1+智力/65) × (1+技伤%)|n|cff56d4ffLv.3|r 附加潮湿减速并溅射2枚水泡  |cff56d4ffLv.5|r 挂「思维标记」使W/R增伤+28%。", 3, 1, 0),
        "aart": (r"dafeiyu\icons\BTNDeepSeekQ.blp", 3, 0, 0),
        "ahky": ("Q", 3, 0, 0),
        "abpx": (0, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (720.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (4.6, 2, 1, 0),
        "amcs": (22, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl3": (1, 0, 1, 3),
        "Ncl6": ("shockwave", 3, 1, 6),
    })

    # W: A061 思维漩涡（点目标范围聚怪+喷泉爆发）
    upsert("A061", "ANcl", tmpl_aoe, {
        "anam": ("思维漩涡", 3, 0, 0),
        "atp1": ("|cff68b8ff思维漩涡|r [|cffffd24aW|r]", 3, 1, 0),
        "aub1": ("在目标处展开旋转深海思维漩涡，柔滑聚拢敌群并引爆冲天高压水柱。|n|cffffd24a伤害公式：|r基础104 × 技能倍率(100%~220%) × (1+智力/65) × (1+技伤%)|n|cff68b8ffLv.3|r 漩涡范围+25%并泡泡定身  |cff68b8ffLv.5|r 附加3秒22%深渊易伤。", 3, 1, 0),
        "aart": (r"dafeiyu\icons\BTNDeepSeekW.blp", 3, 0, 0),
        "ahky": ("W", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (820.0, 2, 1, 0),
        "aare": (330.0, 2, 1, 0),
        "acdn": (7.8, 2, 1, 0),
        "amcs": (34, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl6": ("blizzard", 3, 1, 6),
    })

    # E: A062 鲸尾潜跃（点目标安全瞬步，关闭圆形光标 Ncl3=1）
    upsert("A062", "ANcl", tmpl_pt, {
        "anam": ("鲸尾潜跃", 3, 0, 0),
        "atp1": ("|cff6ef7e8鲸尾潜跃|r [|cffffd24aE|r]", 3, 1, 0),
        "aub1": ("摆动鱼鳞鲸尾向目标点灵动潜跃，获得深海泡盾与移速+55/法暴+16%(4.5秒)。|n|cffffd24a护盾公式：|r最大生命 × 24% × 技能倍率(100%~220%)|n|cff6ef7e8Lv.3|r 落地280码水爆击退  |cff6ef7e8Lv.5|r 立刻+2层Token并返Q 45%冷却。", 3, 1, 0),
        "aart": (r"dafeiyu\icons\BTNDeepSeekE.blp", 3, 0, 0),
        "ahky": ("E", 3, 0, 0),
        "abpx": (2, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (620.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (9.6, 2, 1, 0),
        "amcs": (22, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl3": (1, 0, 1, 3),
        "Ncl6": ("blink", 3, 1, 6),
    })

    # R: A063 巨鲸吞海·深度共振（点目标范围召唤巨型发光蓝鲸三段砸地！）
    upsert("A063", "ANcl", tmpl_aoe, {
        "anam": ("巨鲸吞海·深度共振", 3, 0, 0),
        "atp1": ("|cffffd24a巨鲸吞海·深度共振|r [|cffffd24aR|r]", 3, 1, 0),
        "aub1": ("浮空咏唱并从目标处召唤巨型发光深海蓝鲸破浪跃起砸地，引发三段连环潮汐喷泉（期间35%减伤+18%护盾）。|n|cffffd24a伤害公式：|r基础290 × 技能倍率(100%~200%) × (1+智力/65) × (1+技伤%)|n|cffffd24aLv.2|r 追加第4波且范围+22%  |cffffd24aLv.3|r 终段冻结1秒并回20%蓝+2层Token。", 3, 1, 0),
        "aart": (r"dafeiyu\icons\BTNDeepSeekR.blp", 3, 0, 0),
        "ahky": ("R", 3, 0, 0),
        "abpx": (3, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell,channel", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (780.0, 2, 1, 0),
        "aare": (450.0, 2, 1, 0),
        "acdn": (25.0, 2, 1, 0),
        "amcs": (75, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl6": ("rainoffire", 3, 1, 6),
    })

    # Passive: A064 深度思考·思维链
    upsert("A064", "ACev", tmpl_pas, {
        "anam": ("深度思考·思维链", 3, 0, 0),
        "atp1": ("|cff7ceeff深度思考·思维链|r (被动)", 3, 1, 0),
        "aub1": ("每次施法积累1层「灵感Token」（上限4层，每层技伤+5%、CDR+3%）；满4层时下次Q/W消耗全部层数触发「R1思维链回响」，0.32秒后追加+42%水系共鸣爆震并回复16%最大法力。", 3, 1, 0),
        "aart": (r"dafeiyu\icons\PASBTNDeepSeekPassive.blp", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (1, 0, 0, 0),
    })

    out = alib.encode_w3a(ver, tables)
    ver2, tbl2 = alib.parse_w3a(out)
    assert ver2 == ver
    ids = {e["cust"] for e in tbl2[1]}
    assert {"A060", "A061", "A062", "A063", "A064"}.issubset(ids)
    W3A_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3a with A060..A064 (Q/W/E/R/Passive for H010).")


def main() -> int:
    patch_w3u()
    patch_w3a()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
