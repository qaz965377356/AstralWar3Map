#!/usr/bin/env python3
"""向 war3map.w3u 与 war3map.w3a 幂等注入二次元新英雄 H009《星穹圣女·露米娜》及其技能 A055..A059。"""
from __future__ import annotations

from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import fix_w3a_and_icons as w3a_lib

W3U_PATH = ROOT / "map" / "map" / "war3map.w3u"
W3A_PATH = ROOT / "map" / "map" / "war3map.w3a"


def parse_w3u(raw: bytes):
    pos = 0
    ver = struct.unpack_from("<I", raw, pos)[0]
    pos += 4
    tables = []
    for _ in range(2):
        cnt = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        entries = []
        for _i in range(cnt):
            orig = raw[pos : pos + 4].decode("latin1")
            pos += 4
            cust = raw[pos : pos + 4].decode("latin1")
            pos += 4
            nmod = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            mods = []
            for _m in range(nmod):
                mid = raw[pos : pos + 4].decode("latin1")
                pos += 4
                vt = struct.unpack_from("<I", raw, pos)[0]
                pos += 4
                if vt == 0:
                    val = struct.unpack_from("<i", raw, pos)[0]
                    pos += 4
                elif vt in (1, 2):
                    val = struct.unpack_from("<f", raw, pos)[0]
                    pos += 4
                elif vt == 3:
                    end = raw.index(b"\x00", pos)
                    val = raw[pos:end].decode("utf-8")
                    pos = end + 1
                else:
                    raise ValueError(f"Unsupported w3u vtype {vt}")
                tail = raw[pos : pos + 4]
                pos += 4
                mods.append([mid, vt, val, tail])
            entries.append({"orig": orig, "cust": cust, "mods": mods})
        tables.append(entries)
    assert pos == len(raw), f"w3u trailing bytes: {len(raw) - pos}"
    return ver, tables


def encode_w3u(ver: int, tables) -> bytes:
    out = bytearray(struct.pack("<I", ver))
    for entries in tables:
        out.extend(struct.pack("<I", len(entries)))
        for ent in entries:
            out.extend(ent["orig"].encode("latin1"))
            out.extend(ent["cust"].encode("latin1"))
            mods = ent["mods"]
            out.extend(struct.pack("<I", len(mods)))
            for mid, vt, val, tail in mods:
                out.extend(mid.encode("latin1"))
                out.extend(struct.pack("<I", vt))
                if vt == 0:
                    out.extend(struct.pack("<i", int(val)))
                elif vt in (1, 2):
                    out.extend(struct.pack("<f", float(val)))
                elif vt == 3:
                    out.extend(str(val).encode("utf-8") + b"\x00")
                else:
                    raise ValueError(f"Unsupported w3u vtype {vt}")
                out.extend(tail)
    return bytes(out)


def set_u_mod(mods: list, mid: str, val, *, vt: int | None = None, tail: bytes = b"\x00\x00\x00\x00"):
    for m in mods:
        if m[0] == mid:
            m[2] = val
            return
    assert vt is not None, f"Missing vt for new w3u mod {mid}"
    mods.append([mid, vt, val, tail])


def patch_w3u() -> None:
    raw = W3U_PATH.read_bytes()
    ver, tables = parse_w3u(raw)
    custom = tables[1]
    by_id = {e["cust"]: e for e in custom}
    tmpl = by_id["H007"]
    mods = [list(m) for m in tmpl["mods"]]

    set_u_mod(mods, "unam", "星穹圣女·露米娜", vt=3)
    set_u_mod(mods, "upro", "露米娜", vt=3)
    set_u_mod(mods, "upra", "INT", vt=3)
    set_u_mod(mods, "umdl", r"astral\models\AstralMaiden.mdx", vt=3)
    set_u_mod(mods, "uico", r"astral\icons\BTNAstralMaidenHero.blp", vt=3)
    set_u_mod(mods, "ussi", r"astral\icons\BTNAstralMaidenHero.blp", vt=3)
    set_u_mod(mods, "uabi", "AInv,A055,A056,A057,A058,A059", vt=3)
    set_u_mod(mods, "uhab", "", vt=3)
    set_u_mod(mods, "ua1m", r"astral\models\AstralBolt.mdx", vt=3)
    set_u_mod(mods, "ua1z", 1350, vt=0)
    set_u_mod(mods, "ua1r", 580, vt=0)
    set_u_mod(mods, "uacq", 720.0, vt=2)
    set_u_mod(mods, "ua1c", 1.38, vt=2)
    set_u_mod(mods, "ua1b", 18, vt=0)
    set_u_mod(mods, "ua1d", 2, vt=0)
    set_u_mod(mods, "ua1s", 5, vt=0)
    set_u_mod(mods, "umvs", 315, vt=0)
    set_u_mod(mods, "udef", 3, vt=0)
    set_u_mod(mods, "uhpm", 520, vt=0)
    set_u_mod(mods, "umpm", 380, vt=0)
    set_u_mod(mods, "umpi", 380, vt=0)
    set_u_mod(mods, "ustr", 14, vt=0)
    set_u_mod(mods, "uagi", 16, vt=0)
    set_u_mod(mods, "uint", 26, vt=0)
    set_u_mod(mods, "ustp", 1.9, vt=2)
    set_u_mod(mods, "uagp", 2.2, vt=2)
    set_u_mod(mods, "uinp", 5.4, vt=2)
    set_u_mod(mods, "uhpr", 2.2, vt=2)
    set_u_mod(mods, "umpr", 4.5, vt=2)
    set_u_mod(mods, "usca", 1.15, vt=1)
    set_u_mod(mods, "ulpx", 24.0, vt=1)
    set_u_mod(mods, "ulpy", 0.0, vt=1)
    set_u_mod(mods, "ulpz", 85.0, vt=1)
    set_u_mod(mods, "usnd", "Sorceress", vt=3)

    if "H009" in by_id:
        by_id["H009"]["orig"] = "Nbrn"
        by_id["H009"]["mods"] = mods
    else:
        custom.append({"orig": "Nbrn", "cust": "H009", "mods": mods})

    out = encode_w3u(ver, tables)
    ver2, tbl2 = parse_w3u(out)
    assert ver2 == ver and any(e["cust"] == "H009" for e in tbl2[1])
    W3U_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3u with H009 (星穹圣女·露米娜).")


def patch_w3a() -> None:
    raw = W3A_PATH.read_bytes()
    ver, tables = w3a_lib.parse_w3a(raw)
    custom = tables[1]
    by_id = {e["cust"]: e for e in custom}

    tmpl_pt = by_id["A046"]   # 点目标 ANcl
    tmpl_inst = by_id["A048"] # 即时 ANcl
    tmpl_pas = by_id["A050"]  # 被动 ACev

    def upsert(cid: str, orig: str, tmpl_ent: dict, updates: dict) -> None:
        mods = [list(m) for m in tmpl_ent["mods"]]
        for k, (val, vt, lvl, col) in updates.items():
            w3a_lib.set_mod(mods, k, val, vt=vt, lvl=lvl, col=col)
        if cid in by_id:
            by_id[cid]["orig"] = orig
            by_id[cid]["mods"] = mods
        else:
            ent = {"orig": orig, "cust": cid, "mods": mods}
            custom.append(ent)
            by_id[cid] = ent

    # Q: A055 星芒折射 (点目标)
    upsert("A055", "ANcl", tmpl_pt, {
        "anam": ("星芒折射", 3, 0, 0),
        "atp1": ("|cff7ceeff星芒折射|r [|cffffd24aQ|r]", 3, 1, 0),
        "aub1": ("向目标方向发射穿透星光射线，并对附近敌人折射 2 道光束。|n|cff7ceeffLv.3|r 折射光束+2  |cff7ceeffLv.5|r 附加星印使大招扫射增伤+28%。", 3, 1, 0),
        "aart": (r"astral\icons\BTNAstralQ.blp", 3, 0, 0),
        "ahky": ("Q", 3, 0, 0),
        "abpx": (0, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "aran": (880.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (4.8, 2, 1, 0),
        "amcs": (24, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl6": ("shockwave", 3, 1, 6),
    })

    # W: A056 星穹引力环 (点目标范围)
    upsert("A056", "ANcl", tmpl_pt, {
        "anam": ("星穹引力环", 3, 0, 0),
        "atp1": ("|cffb892ff星穹引力环|r [|cffffd24aW|r]", 3, 1, 0),
        "aub1": ("降下璀璨八芒星环，将范围内敌人柔滑牵引聚拢，0.45秒后引爆星穹冲击。|n|cffb892ffLv.3|r 聚怪范围+25%  |cffb892ffLv.5|r 引爆附加2秒20%易伤。", 3, 1, 0),
        "aart": (r"astral\icons\BTNAstralW.blp", 3, 0, 0),
        "ahky": ("W", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "aran": (820.0, 2, 1, 0),
        "aare": (320.0, 2, 1, 0),
        "acdn": (8.0, 2, 1, 0),
        "amcs": (34, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl6": ("blizzard", 3, 1, 6),
    })

    # E: A057 光翼瞬步 (点目标瞬步)
    upsert("A057", "ANcl", tmpl_pt, {
        "anam": ("光翼瞬步", 3, 0, 0),
        "atp1": ("|cff78fadc光翼瞬步|r [|cffffd24aE|r]", 3, 1, 0),
        "aub1": ("展开星光羽翼向目标点灵动瞬步，获得22%最大生命星盾与移速/法暴加成(4.5秒)。|n|cff78fadcLv.3|r 落地星爆击退敌群  |cff78fadcLv.5|r 瞬步返还Q 50%冷却。", 3, 1, 0),
        "aart": (r"astral\icons\BTNAstralE.blp", 3, 0, 0),
        "ahky": ("E", 3, 0, 0),
        "abpx": (2, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell", 3, 0, 0),
        "aran": (760.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (10.0, 2, 1, 0),
        "amcs": (22, 0, 1, 0),
        "Ncl2": (2, 0, 1, 2),
        "Ncl6": ("blink", 3, 1, 6),
    })

    # R: A058 天穹极光·星冠扫射 (无目标瞬发升空扫射 4.0~5.0 秒!)
    upsert("A058", "ANcl", tmpl_inst, {
        "anam": ("天穹极光·星冠扫射", 3, 0, 0),
        "atp1": ("|cffffd24a天穹极光·星冠扫射|r [|cffffd24aR|r]", 3, 1, 0),
        "aub1": ("展翼升空并从头部星冠持续发射立体高能光波，自动追踪横扫周边敌人持续4.0秒（期间获40%减伤与护盾）。|n|cffffd24aLv.2|r 持续4.5秒且光束加宽  |cffffd24aLv.3|r 终段引爆全范围星穹超新星。", 3, 1, 0),
        "aart": (r"astral\icons\BTNAstralR.blp", 3, 0, 0),
        "ahky": ("R", 3, 0, 0),
        "abpx": (3, 0, 0, 0),
        "abpy": (2, 0, 0, 0),
        "aani": ("spell,channel", 3, 0, 0),
        "aran": (0.0, 2, 1, 0),
        "aare": (0.0, 2, 1, 0),
        "acdn": (26.0, 2, 1, 0),
        "amcs": (75, 0, 1, 0),
        "Ncl2": (0, 0, 1, 2),
        "Ncl6": ("starfall", 3, 1, 6),
    })

    # Passive: A059 星辉过载
    upsert("A059", "ACev", tmpl_pas, {
        "anam": ("星辉过载", 3, 0, 0),
        "atp1": ("|cff8ce8ff星辉过载|r (被动)", 3, 1, 0),
        "aub1": ("每次施放技能叠1层「星辉」（上限4层，每层法强+6%、移速+4%）；满4层时下次Q/W额外引爆光元素星爆并回复15%最大法力。", 3, 1, 0),
        "aart": (r"astral\icons\PASBTNAstralPassive.blp", 3, 0, 0),
        "abpx": (1, 0, 0, 0),
        "abpy": (1, 0, 0, 0),
    })

    out = w3a_lib.encode_w3a(ver, tables)
    ver2, tbl2 = w3a_lib.parse_w3a(out)
    assert ver2 == ver
    ids = {e["cust"] for e in tbl2[1]}
    assert {"A055", "A056", "A057", "A058", "A059"}.issubset(ids)
    W3A_PATH.write_bytes(out)
    print("[OK] Patched war3map.w3a with A055..A059 (Q/W/E/R/Passive for H009).")


def main() -> int:
    patch_w3u()
    patch_w3a()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
