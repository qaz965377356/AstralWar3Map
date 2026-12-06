#!/usr/bin/env python3
"""修复 Astral Spire 物编 war3map.w3a 技能模板/蓝耗/冷却对齐，以及 ReplaceableTextures 叠套禁用图标。"""
from __future__ import annotations

from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "docs" / "py"))

import build_map
import check_resource_imports
import war3_art_lib as art

RES_DIR = ROOT / "map" / "resource"
W3A_PATH = ROOT / "map" / "map" / "war3map.w3a"


def fix_disabled_icons() -> tuple[int, int]:
    """修正 ReplaceableTextures/ReplaceableTextures/CommandButtonsDisabled 叠套，并补齐任意缺失的 DISBTN/DISPASBTN。"""
    bad_dir = RES_DIR / "ReplaceableTextures" / "ReplaceableTextures" / "CommandButtonsDisabled"
    good_dir = RES_DIR / "ReplaceableTextures" / "CommandButtonsDisabled"
    good_dir.mkdir(parents=True, exist_ok=True)

    moved = 0
    if bad_dir.is_dir():
        for src in sorted(bad_dir.glob("*.blp")):
            dst = good_dir / src.name
            if not dst.exists():
                shutil.move(str(src), str(dst))
                moved += 1
            else:
                src.unlink()
        shutil.rmtree(RES_DIR / "ReplaceableTextures" / "ReplaceableTextures", ignore_errors=True)

    # 扫描所有自定义 BTN* / PASBTN* 图标，确保 ReplaceableTextures/CommandButtonsDisabled 下存在对应 DISBTN/DISPASBTN
    generated = 0
    for icon_path in sorted(RES_DIR.rglob("*.blp")):
        rel = icon_path.relative_to(RES_DIR).as_posix()
        if rel.startswith("ReplaceableTextures/"):
            continue
        name = icon_path.name
        if name.startswith("BTN") or name.startswith("PASBTN"):
            dis_name = "DIS" + name
            dis_path = good_dir / dis_name
            if not dis_path.is_file():
                rgba = art.decode_blp1_to_rgba(icon_path)
                dis_img = art.make_disabled_icon(rgba)
                dis_bytes = art.encode_blp1_jpeg(dis_img, quality=art.ICON_JPEG_QUALITY_DISABLED, has_alpha=False)
                dis_path.write_bytes(dis_bytes)
                generated += 1
    return moved, generated


def parse_w3a(raw: bytes):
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
                lvl, col = struct.unpack_from("<2I", raw, pos)
                pos += 8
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
                    raise ValueError(f"Unsupported vtype {vt}")
                tail = raw[pos : pos + 4]
                pos += 4
                mods.append([mid, vt, lvl, col, val, tail])
            entries.append({"orig": orig, "cust": cust, "mods": mods})
        tables.append(entries)
    assert pos == len(raw), f"w3a trailing bytes: {len(raw) - pos}"
    return ver, tables


def encode_w3a(ver: int, tables) -> bytes:
    out = bytearray(struct.pack("<I", ver))
    for entries in tables:
        out.extend(struct.pack("<I", len(entries)))
        for ent in entries:
            out.extend(ent["orig"].encode("latin1"))
            out.extend(ent["cust"].encode("latin1"))
            mods = ent["mods"]
            out.extend(struct.pack("<I", len(mods)))
            for mid, vt, lvl, col, val, tail in mods:
                out.extend(mid.encode("latin1"))
                out.extend(struct.pack("<III", vt, lvl, col))
                if vt == 0:
                    out.extend(struct.pack("<i", int(val)))
                elif vt in (1, 2):
                    out.extend(struct.pack("<f", float(val)))
                elif vt == 3:
                    out.extend(str(val).encode("utf-8") + b"\x00")
                else:
                    raise ValueError(f"Unsupported vtype {vt}")
                out.extend(tail)
    return bytes(out)


def set_mod(mods: list, mid: str, val, *, vt: int | None = None, lvl: int = 0, col: int = 0, tail: bytes = b"\x00\x00\x00\x00"):
    for m in mods:
        if m[0] == mid:
            m[4] = val
            return
    assert vt is not None, f"Missing vt for new mod {mid}"
    mods.append([mid, vt, lvl, col, val, tail])


def fix_w3a() -> int:
    raw = W3A_PATH.read_bytes()
    ver, tables = parse_w3a(raw)
    custom = tables[1]
    by_id = {ent["cust"]: ent for ent in custom}

    # 1) 将 A048（青莲剑仙 E 青莲剑心）从被动 ACev 修正为主动即时 ANcl（克隆 A007 模板）
    a007 = by_id["A007"]
    a048 = by_id["A048"]
    a048["orig"] = "ANcl"
    a048["mods"] = [list(m) for m in a007["mods"]]
    set_mod(a048["mods"], "aart", r"swordimmortal\icons\BTNSwordImmortalE.blp")
    set_mod(a048["mods"], "abpx", 2)
    set_mod(a048["mods"], "abpy", 2)
    set_mod(a048["mods"], "ahky", "E")
    set_mod(a048["mods"], "anam", "青莲剑心")
    set_mod(a048["mods"], "Ncl6", "berserk")
    set_mod(a048["mods"], "aord", "berserk")
    set_mod(a048["mods"], "acdn", 11.0)
    set_mod(a048["mods"], "amcs", 24)
    set_mod(a048["mods"], "atp1", "青莲剑心 [|cffffcc00E|r]")
    set_mod(
        a048["mods"],
        "aub1",
        "运转青莲剑心 5 秒：获得护体剑盾，高血获极速攻速移速、低血获大幅技能增伤。|n|n|cffffcc00冷却：11秒  耗蓝：24|r",
    )

    # 2) 将 A050（青莲剑意被动）图标对齐为被动图标 PASBTNSwordImmortalPassive.blp
    if "A050" in by_id:
        set_mod(by_id["A050"]["mods"], "aart", r"swordimmortal\icons\PASBTNSwordImmortalPassive.blp")

    # 3) 对齐全部 5 位首发英雄主动技能的耗蓝 (amcs) 与冷却 (acdn) 以匹配 spire_balance_cfg.lua
    sync_specs = {
        # H001 斗神·破军
        "A005": (25, 5.5),
        "A006": (35, 8.0),
        "A007": (20, 12.0),
        "A008": (70, 26.0),
        # H004 铁幕统帅·霍克
        "A017": (25, 6.0),
        "A018": (40, 9.5),
        "A019": (30, 10.5),
        "A020": (75, 28.0),
        # H005/H006 赤龙骑士（人态 + 龙态）
        "A029": (24, 5.0),
        "A030": (34, 7.5),
        "A031": (30, 11.5),
        "A032": (80, 28.0),
        "A033": (0, 4.0),
        "A035": (24, 5.0),
        "A036": (34, 7.5),
        "A037": (30, 11.5),
        "A038": (80, 28.0),
        # H007 逐风游侠·希尔维娅
        "A041": (20, 4.5),
        "A042": (35, 7.5),
        "A043": (22, 9.5),
        "A044": (68, 24.0),
        # H008 青莲剑仙·清玄
        "A046": (26, 5.2),
        "A047": (32, 6.8),
        "A048": (24, 11.0),
        "A049": (75, 27.0),
    }
    updated = 0
    for aid, (mp, cd) in sync_specs.items():
        ent = by_id.get(aid)
        if ent is None:
            continue
        set_mod(ent["mods"], "amcs", int(mp))
        set_mod(ent["mods"], "acdn", float(cd))
        updated += 1

    new_raw = encode_w3a(ver, tables)
    # 往返解析验证
    ver2, tables2 = parse_w3a(new_raw)
    assert ver2 == ver and len(tables2[1]) == len(tables[1])
    W3A_PATH.write_bytes(new_raw)
    return updated


def main() -> int:
    moved, generated = fix_disabled_icons()
    print(f"[OK] DISBTN icons fixed: moved={moved}, generated={generated}")
    updated = fix_w3a()
    print(f"[OK] war3map.w3a patched & roundtrip-verified ({updated} hero abilities synced, A048 -> ANcl active E).")
    imp_count = build_map.sync_imp_ini()
    print(f"[OK] Synced map/table/imp.ini ({imp_count} entries).")
    rc = check_resource_imports.main()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
