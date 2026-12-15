#!/usr/bin/env python3
"""向 war3map.w3u 与 war3map.w3a 写入 H011 今汐与技能 A065..A069。"""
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
    mods = [list(m) for m in by_id.get("H011", tmpl)["mods"]]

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

    from build_spire_regalia import kits
    rows = [row for row in kits() if row[0] == "H011"]
    assert [r[3] for r in rows] == ["A065", "A066", "A067", "A068"]
    for i in range(5):
        cid = f"A{65+i:03d}"
        passive = i == 4
        template = by_id["A059" if passive else "A056"]
        mods = [list(m) for m in template["mods"]]
        if passive:
            fields = dict(anam="岁华双印", atp1="岁华双印（被动）", aart=r"jinhsi\icons\PASBTNJinhsiPassive.blp",
                          aub1="Q、W 命中分别点亮光印、龙印，R 命中补满。E 消耗所有印，每枚增伤 25%。",
                          ahky="", aani="", amcs=0, acdn=0.0, abpx=1, abpy=1, Eev1=0.0)
        else:
            _, _, slot, _, art, name, tip, cd, mp, reach, _, radius, anim = rows[i]
            order = ("blink", "thunderclap", "shockwave", "rainoffire")[i]
            fields = dict(anam=name, atp1=f"{name} [|cffffd880{slot.upper()}|r]",
                          aub1=tip+f"|n|n|cff8fcaff法力 {mp}    冷却 {float(cd):g} 秒|r",
                          aart=art, ahky=slot.upper(), aani=anim.replace(" ",","),
                          amcs=int(mp), acdn=float(cd), abpx=i, abpy=2, aran=float(reach),
                          aare=float(radius), Ncl2=2 if float(reach) else 0, Ncl3=17, aord=order, Ncl6=order)
        for mod in mods:
            if mod[0] in fields:
                mod[4] = fields.pop(mod[0])
        assert not fields, (cid, fields)
        if cid not in by_id:
            by_id[cid] = {"cust": cid}
            custom.append(by_id[cid])
        by_id[cid].update(orig=template["orig"], mods=mods)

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
