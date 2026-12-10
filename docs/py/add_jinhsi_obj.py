#!/usr/bin/env python3
"""向 war3map.w3u 与 war3map.w3a 幂等注入新英雄 H011《岁华令尹·今汐》及其技能 A065..A069。"""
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
    tmpl = by_id.get("H010") or by_id["H009"]
    mods = [list(m) for m in tmpl["mods"]]

    ulib.set_u_mod(mods, "unam", "岁华令尹·今汐", vt=3)
    ulib.set_u_mod(mods, "upro", "今汐", vt=3)
    ulib.set_u_mod(mods, "upra", "INT", vt=3)
    ulib.set_u_mod(mods, "umdl", r"jinhsi\models\Jinhsi.mdx", vt=3)
    ulib.set_u_mod(mods, "uico", r"jinhsi\icons\BTNJinhsiHero.blp", vt=3)
    ulib.set_u_mod(mods, "ussi", r"jinhsi\icons\BTNJinhsiHero.blp", vt=3)
    ulib.set_u_mod(mods, "uabi", "AInv,A065,A066,A067,A068,A069", vt=3)
    ulib.set_u_mod(mods, "uhab", "", vt=3)
    ulib.set_u_mod(mods, "ua1m", r"jinhsi\models\JinhsiSwordBolt.mdx", vt=3)
    ulib.set_u_mod(mods, "ua1z", 1400, vt=0)
    ulib.set_u_mod(mods, "ua1r", 560, vt=0)
    ulib.set_u_mod(mods, "uacq", 720.0, vt=2)
    ulib.set_u_mod(mods, "ua1c", 1.35, vt=2)
    ulib.set_u_mod(mods, "ua1b", 18, vt=0)
    ulib.set_u_mod(mods, "ua1d", 2, vt=0)
    ulib.set_u_mod(mods, "ua1s", 5, vt=0)
    ulib.set_u_mod(mods, "umvs", 318, vt=0)
    ulib.set_u_mod(mods, "udef", 3, vt=0)
    ulib.set_u_mod(mods, "uhpm", 530, vt=0)
    ulib.set_u_mod(mods, "umpm", 390, vt=0)
    ulib.set_u_mod(mods, "umpi", 390, vt=0)
    ulib.set_u_mod(mods, "ustr", 15, vt=0)
    ulib.set_u_mod(mods, "uagi", 17, vt=0)
    ulib.set_u_mod(mods, "uint", 27, vt=0)
    ulib.set_u_mod(mods, "ustp", 2.0, vt=2)
    ulib.set_u_mod(mods, "uagp", 2.3, vt=2)
    ulib.set_u_mod(mods, "uinp", 5.5, vt=2)
    ulib.set_u_mod(mods, "uhpr", 2.4, vt=2)
    ulib.set_u_mod(mods, "umpr", 4.8, vt=2)
    ulib.set_u_mod(mods, "usca", 1.15, vt=1)
    ulib.set_u_mod(mods, "ulpx", 20.0, vt=1)
    ulib.set_u_mod(mods, "ulpy", 0.0, vt=1)
    ulib.set_u_mod(mods, "ulpz", 86.0, vt=1)
    ulib.set_u_mod(mods, "usnd", "Sorceress", vt=3)

    if "H011" in by_id:
        by_id["H011"]["orig"] = "Nbrn"
        by_id["H011"]["mods"] = mods
    else:
        custom.append({"orig": "Nbrn", "cust": "H011", "mods": mods})

    out = ulib.encode_w3u(ver, tables)
    ver2, tbl2 = ulib.parse_w3u(out)
    assert ver2 == ver and any(e["cust"] == "H011" for e in tbl2[1])
    W3U_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3u with H011 (岁华令尹·今汐).")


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

    # Q: A065 流光剑舞（点目标直线横扫，关闭圆形光标 Ncl3=1）
    upsert("A065", "ANcl", tmpl_pt, {
        "anam": ("流光剑舞", 3, 0, 0),
        "atp1": ("|cfffef08a流光剑舞|r [|cffffd24aQ|r]", 3, 1, 0),
        "aub1": ("御使浮游宽刃「时和岁稔」挥出新月流光剑气，命中积攒「韶光」；岁华浮空态下进化为660码穿透龙辉剑气(+28%伤害)。|n|cffffd24a伤害公式：|r基础84 × 技能倍率(100%~220%) × (1+智力/65) × (1+技伤%)|n|cff7ceeffLv.3|r 减速28%并聚拢星痕  |cff7ceeffLv.5|r 韶光获取翻倍且返W/E 1秒CD。", 3, 1, 0),
        "aart": (r"jinhsi\icons\BTNJinhsiQ.blp", 3, 0, 0),
        "ahky": ("Q", 3, 0, 0),
        "abpx": (0, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("attack", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (660.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (4.6, 2, 1, 0),
        "amcs": (22, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl3": (1, 0, 1, 3),
        "Ncl6": ("shockwave", 3, 1, 6),
    })

    # W: A066 岁华凌空（无目标瞬发升空进入「岁华」态，Ncl2=0, Ncl3=1）
    upsert("A066", "ANcl", tmpl_pt, {
        "anam": ("岁华凌空", 3, 0, 0),
        "atp1": ("|cff7ceeff岁华凌空|r [|cffffd24aW|r]", 3, 1, 0),
        "aub1": ("踏虹升空展开月华时序法阵，进入5.5秒「岁华」浮空态：获得护盾、移速+45、技伤+14%且每秒回复3点韶光，强化Q为远程剑气。|n|cffffd24a护盾公式：|r最大生命 × 20% × 技能倍率(100%~220%)|n|cff7ceeffLv.3|r 升空震退280码敌人  |cff7ceeffLv.5|r 浮空期间法暴+20%且释放E不退出浮空。", 3, 1, 0),
        "aart": (r"jinhsi\icons\BTNJinhsiW.blp", 3, 0, 0),
        "ahky": ("W", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell,channel", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (0.0, 2, 1, 0),
        "aare": (280.0, 2, 1, 0),
        "acdn": (9.2, 2, 1, 0),
        "amcs": (30, 0, 1, 0),
        "Ncl2": (0, 0, 1, 2),
        "Ncl3": (1, 0, 1, 3),
        "Ncl6": ("fanofknives", 3, 1, 6),
    })

    # E: A067 惊龙破空（点目标一次性核爆 3D 龙息光柱！Ncl2=2, Ncl3=1）
    upsert("A067", "ANcl", tmpl_pt, {
        "anam": ("惊龙破空", 3, 0, 0),
        "atp1": ("|cffffd24a惊龙破空|r [|cffffd24aE|r]", 3, 1, 0),
        "aub1": ("召唤岁主白龙「角」俯冲，消耗全部「韶光」轰出一次性贯穿战场的3D白金龙息光柱与终段爆破（每层韶光+4.5%伤害并加粗光柱）。|n|cffffd24a伤害公式：|r基础118 × 技能倍率 × (1+韶光×4.5%) × (1+智力/65) × (1+技伤%)|n|cffffd24aLv.3|r 落点残留2段「时序裂隙」  |cffffd24aLv.5|r 消耗≥30层必爆并返还30%冷却。", 3, 1, 0),
        "aart": (r"jinhsi\icons\BTNJinhsiE.blp", 3, 0, 0),
        "ahky": ("E", 3, 0, 0),
        "abpx": (2, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (760.0, 2, 1, 0),
        "aare": (280.0, 2, 1, 0),
        "acdn": (11.0, 2, 1, 0),
        "amcs": (38, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl3": (1, 0, 1, 3),
        "Ncl6": ("carrionswarm", 3, 1, 6),
    })

    # R: A068 移岁诛邪·岁主降临（点目标范围，Ncl2=2, Ncl3=17）
    upsert("A068", "ANcl", tmpl_aoe, {
        "anam": ("移岁诛邪·岁主降临", 3, 0, 0),
        "atp1": ("|cffffd24a移岁诛邪·岁主降临|r [|cffffd24aR|r]", 3, 1, 0),
        "aub1": ("升空凝结月华日蚀纹章并召唤岁主白龙「角」绕场俯冲炸裂，立刻回复50%上限「韶光」并施加1.2秒「时停凝滞」（期间35%减伤+20%护盾）。|n|cffffd24a伤害公式：|r基础285 × 技能倍率(100%~200%) × (1+智力/65) × (1+技伤%)|n|cffffd24aLv.2|r 追加第3段苍穹剑雨(+35%伤)  |cffffd24aLv.3|r 附加4秒25%易伤且击杀返25%冷却。", 3, 1, 0),
        "aart": (r"jinhsi\icons\BTNJinhsiR.blp", 3, 0, 0),
        "ahky": ("R", 3, 0, 0),
        "abpx": (3, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell,channel", 3, 0, 0),
        "alev": (1, 0, 0, 0),
        "aran": (800.0, 2, 1, 0),
        "aare": (460.0, 2, 1, 0),
        "acdn": (26.0, 2, 1, 0),
        "amcs": (75, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl3": (17, 0, 1, 3),
        "Ncl6": ("rainoffire", 3, 1, 6),
    })

    # Passive: A069 韶光积蕴
    upsert("A069", "ACev", tmpl_pas, {
        "anam": ("韶光积蕴", 3, 0, 0),
        "atp1": ("|cfffef08a韶光积蕴|r (被动)", 3, 1, 0),
        "aub1": ("今汐自身攻击/施法以及队友或AI伙伴释放技能时，均会为今汐积攒「韶光」（上限40层，每层技伤+0.45%）；释放E【惊龙破空】消耗全部韶光，至高打出2.8倍核爆龙息！", 3, 1, 0),
        "aart": (r"jinhsi\icons\PASBTNJinhsiPassive.blp", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (1, 0, 0, 0),
    })

    out = alib.encode_w3a(ver, tables)
    ver2, tbl2 = alib.parse_w3a(out)
    assert ver2 == ver
    ids = {e["cust"] for e in tbl2[1]}
    assert {"A065", "A066", "A067", "A068", "A069"}.issubset(ids)
    W3A_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3a with A065..A069 (Q/W/E/R/Passive for H011).")


def main() -> int:
    patch_w3u()
    patch_w3a()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
