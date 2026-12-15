#!/usr/bin/env python3
"""星庭、封闭房间和分层 RPG 地形的统一烘焙入口。"""
from __future__ import annotations

import argparse
import collections
import json
import math
from pathlib import Path
import re
import struct
import sys
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "docs/py")]
BLUEPRINT_PATH = ROOT / "docs" / "terrain" / "blueprint_astral_spire.json"
MAP_DIR = ROOT / "map" / "map"
W3I_PATH = ROOT / "map" / "table" / "w3i.ini"
MINIMAP_PATH = ROOT / "map" / "resource" / "war3mapMap.blp"
PREVIEW_PATH = ROOT / "docs" / "art" / "spire_terrain_preview.png"

VERIFIED_TILES = {
    "Ldrt", "Ldro", "Ldrg", "Lrok", "Lgrs", "Lgrd",
    "Wsnw", "Wsng", "Wrok", "Nsnr", "Nsnw", "Nrck", "Ddkr",
    "Yhdg", "Ybtl", "Ysqd", "Yrtl", "Ywmb", "Yblm", "Ydrt", "Ydtr", "Ygsb",
    "Vcbp", "Vstp", "Vgrs", "Vgrt", "Vdrt", "Vdrr", "Vrck",
}
VERIFIED_CLIFFS = {"CLdi", "CLgr"}
VERIFIED_DOODADS = {
    "LTlt": (0, 9),
    "NTtw": (0, 9), "WTst": (0, 9), "WTtw": (0, 9),
    "IRrs": (0, 9), "NRrk": (0, 9), "NRic": (0, 9),
    "LPrs": (0, 3), "APct": (0, 0), "LPwh": (0, 0), "ZPsh": (0, 2),
    "LOsp": (0, 0), "LOch": (0, 0), "LOhb": (0, 4), "YOec": (0, 2),
    "YTst": (0, 1),
    "YTft": (0, 1),
    "YOlp": (0, 0),
    "LRrk": (0, 9),
    # Native doodad.ini, Custom. Keep variant indices zero-based.
    "VSvb": (0, 2), "LSeb": (0, 1), "ASv0": (0, 0), "ASx0": (0, 0),
    "LOh1": (0, 1), "YObs": (0, 0), "YSco": (0, 0), "YOks": (0, 0),
    "YOst": (0, 0), "YOsw": (0, 0), "YOws": (0, 0),
}
DOODAD_BLOCK_RADIUS = {
    "LTlt": 80.0,
    "NTtw": 80, "WTst": 80, "WTtw": 80, "IRrs": 72, "NRrk": 68, "NRic": 72,
    "LPrs": 0, "APct": 0, "LPwh": 0, "ZPsh": 0,
    "LOsp": 0, "LOch": 78, "LOhb": 85, "YOec": 48,
    "YTst": 68.0,
    "YTft": 68.0,
    "YOlp": 36.0,
    "LRrk": 64.0,
    "VSvb": 96.0, "LSeb": 144.0, "ASv0": 144.0, "ASx0": 144.0,
    "LOh1": 48.0, "YObs": 96.0, "YSco": 96.0, "YOks": 184.0,
    "YOst": 184.0, "YOsw": 184.0, "YOws": 96.0,
}
TILE_COLORS = {
    "Yblm": (48, 52, 66),
    "Lgrs": (74, 126, 56),
    "Ldrg": (135, 130, 73), "Wsnw": (226, 236, 243), "Wsng": (161, 174, 157),
    "Wrok": (124, 131, 147), "Nsnr": (171, 185, 200), "Nsnw": (210, 229, 244),
    "Nrck": (86, 102, 120),
    "Lgrd": (52, 94, 44),
    "Vcbp": (132, 124, 114),
    "Ysqd": (176, 174, 166),
    "Yrtl": (196, 188, 170),
    "Ywmb": (228, 226, 218),
    "Ybtl": (152, 110, 88),
    "Vrck": (74, 68, 78),
    "Lrok": (88, 92, 96),
    "Ldrt": (122, 96, 68),
    "Ldro": (94, 72, 52),
}

WPM_WALKABLE_UNBUILDABLE = 0x08
WPM_BLOCKED = 0x0A
WPM_UNFLYABLE = 0x04


def build_terrain(bp: Dict[str, Any]) -> Dict[str, Any]:
    if bp.get("format") == "rpg-v1":
        from terrain_studio.terrain import compile_terrain
        return compile_terrain(bp)
    grid = bp["grid"]
    cells = int(grid["cells"])
    ts = float(grid["tile_size"])
    mx, my = cells + 1, cells + 1
    ox = -cells * ts * 0.5
    oy = -cells * ts * 0.5

    gtiles = list(grid["ground_tiles"])
    ctiles = list(grid["cliff_tiles"])
    tile_idx = {t: i for i, t in enumerate(gtiles)}

    for t in gtiles:
        if t not in VERIFIED_TILES:
            raise ValueError(f"未核验地砖: {t}")
    for c in ctiles:
        if c not in VERIFIED_CLIFFS:
            raise ValueError(f"未核验悬崖: {c}")

    # 默认整图都是 layer=3 封闭悬崖墙
    gh = [[8192 for _ in range(mx)] for _ in range(my)]
    wh = [[8192 for _ in range(mx)] for _ in range(my)]
    gt = [[0 for _ in range(mx)] for _ in range(my)]
    var = [[0 for _ in range(mx)] for _ in range(my)]
    layer = [[3 for _ in range(mx)] for _ in range(my)]
    cliff_tex = [[0 for _ in range(mx)] for _ in range(my)]
    water = [[False for _ in range(mx)] for _ in range(my)]
    blight = [[False for _ in range(mx)] for _ in range(my)]

    wpm_w, wpm_h = cells * 4, cells * 4
    wpm = bytearray([WPM_BLOCKED] * (wpm_w * wpm_h))

    doodads: List[Dict[str, Any]] = []
    regions: List[Dict[str, Any]] = []

    for room in bp["rooms"]:
        cx, cy = float(room["cx"]), float(room["cy"])
        hx, hy = float(room["hx"]), float(room["hy"])
        base_i = tile_idx[room["base_tile"]]
        acc_i = tile_idx[room["accent_tile"]]
        bor_i = tile_idx[room["border_tile"]]
        is_blight = bool(room.get("blight", False))
        layout = room.get("layout", "open_plaza")

        # 雕刻房间平面（layer=2，四周自动形成正交悬崖墙）
        for iy in range(my):
            wy = oy + iy * ts
            dy = abs(wy - cy)
            if dy > hy + ts:
                continue
            for ix in range(mx):
                wx = ox + ix * ts
                dx = abs(wx - cx)
                if dx <= hx and dy <= hy:
                    layer[iy][ix] = 2
                    blight[iy][ix] = is_blight
                    # 房间地砖纹理布局
                    if dx > hx - ts * 1.4 or dy > hy - ts * 1.4:
                        gt[iy][ix] = bor_i
                    elif layout == "octagon_ring" and (dx + dy) < hx * 0.85:
                        gt[iy][ix] = acc_i
                    elif layout == "cross_plaza" and (dx < ts * 1.8 or dy < ts * 1.8):
                        gt[iy][ix] = acc_i
                    elif layout == "boss_arena" and math.hypot(dx, dy) < hx * 0.72:
                        gt[iy][ix] = acc_i
                    elif layout == "survival_arena":
                        # 开放大战场：中央星穹圆盘 + 东西南北四向石砖大道 + 四座圣泉石台 + 外围暗金边框
                        radial = math.hypot(dx, dy)
                        near_fountain = False
                        for f in room.get("fountains", []):
                            if math.hypot(wx - float(f["x"]), wy - float(f["y"])) <= 260.0:
                                near_fountain = True
                                break
                        if dx > hx - ts * 2.0 or dy > hy - ts * 2.0:
                            gt[iy][ix] = bor_i
                        elif near_fountain or radial <= 560.0:
                            gt[iy][ix] = acc_i
                        elif dx <= ts * 1.4 or dy <= ts * 1.4:
                            gt[iy][ix] = acc_i
                        else:
                            gt[iy][ix] = base_i
                    elif layout == "hub_plaza" and math.hypot(dx, dy) < hx * 0.65:
                        gt[iy][ix] = acc_i
                    elif layout == "canal_bridge":
                        # 东西方向装饰性水渠，南北宽桥保持 560 码以上畅通
                        if abs(wy - cy) < ts * 1.15 and abs(wx - cx) > ts * 2.2:
                            water[iy][ix] = True
                            gh[iy][ix] = 8064
                            wh[iy][ix] = 8192
                            gt[iy][ix] = bor_i
                        elif abs(wx - cx) <= ts * 2.2:
                            gt[iy][ix] = acc_i
                        else:
                            gt[iy][ix] = base_i
                    else:
                        if math.hypot(dx, dy) < ts * 2.4:
                            gt[iy][ix] = acc_i
                        else:
                            gt[iy][ix] = base_i

                    # 轻微确定性纹理变化
                    var[iy][ix] = (ix * 7 + iy * 13) & 3

        # 房间内 WPM 通行区域（向内缩进 96 码避开悬崖边缘）
        pad = 96.0
        for py in range(wpm_h):
            wy = oy + (py + 0.5) * 32.0
            if abs(wy - cy) > hy - pad:
                continue
            for px in range(wpm_w):
                wx = ox + (px + 0.5) * 32.0
                if abs(wx - cx) <= hx - pad:
                    # 水渠不可走
                    if layout == "canal_bridge" and abs(wy - cy) < ts * 1.15 and abs(wx - cx) > ts * 2.2:
                        continue
                    wpm[py * wpm_w + px] = WPM_WALKABLE_UNBUILDABLE

        # 装饰物（全部对称放置，避开出生点 (cx, cy-640)、中心 (cx, cy)、北侧传送门 (cx, cy+680)）
        room_doodads = room.get("doodads", ["YOlp"])
        lamp_id = "YOlp"
        pillar_id = room_doodads[0] if room_doodads else "LRrk"

        # 四角对称灯柱
        for sx in (-1, 1):
            for sy in (-1, 1):
                doodads.append({
                    "id": lamp_id, "var": 0,
                    "x": cx + sx * (hx - 240), "y": cy + sy * (hy - 240),
                    "z": 0.0, "angle": 0.0, "scale": 1.0,
                })

        if layout == "four_pillars":
            for sx in (-1, 1):
                for sy in (-1, 1):
                    doodads.append({
                        "id": pillar_id, "var": 0,
                        "x": cx + sx * 420.0, "y": cy + sy * 360.0,
                        "z": 0.0, "angle": 0.78, "scale": 1.15,
                    })
        elif layout == "statue_gallery":
            for sx in (-1, 1):
                for oy_off in (-320.0, 320.0):
                    doodads.append({
                        "id": "YTst", "var": 0,
                        "x": cx + sx * 560.0, "y": cy + oy_off,
                        "z": 0.0, "angle": math.pi if sx > 0 else 0.0, "scale": 1.0,
                    })
        elif layout == "survival_arena":
            # 大战场对称灯柱与四隅雕像石柱（彻底避开中心、四圣泉与 8 方向刷潮通道）
            for sx in (-1, 1):
                for sy in (-1, 1):
                    doodads.append({
                        "id": "YTst", "var": 0,
                        "x": cx + sx * 960.0, "y": cy + sy * 960.0,
                        "z": 0.0, "angle": math.atan2(-sy, -sx), "scale": 1.15,
                    })
                    doodads.append({
                        "id": lamp_id, "var": 0,
                        "x": cx + sx * 1240.0, "y": cy + sy * 1240.0,
                        "z": 0.0, "angle": 0.0, "scale": 1.0,
                    })
            for f in room.get("fountains", []):
                fx, fy = float(f["x"]), float(f["y"])
                for side in (-1, 1):
                    ox_l = side * 220.0 if abs(fx) < 100 else 0.0
                    oy_l = side * 220.0 if abs(fy) < 100 else 0.0
                    doodads.append({
                        "id": lamp_id, "var": 0,
                        "x": fx + ox_l, "y": fy + oy_l,
                        "z": 0.0, "angle": 0.0, "scale": 0.95,
                    })
        elif layout in ("hub_plaza", "boss_arena"):
            for sx in (-1, 1):
                doodads.append({
                    "id": pillar_id, "var": 0,
                    "x": cx + sx * (hx - 320), "y": cy,
                    "z": 0.0, "angle": 0.0, "scale": 1.1,
                })

        # 区域标记（W3R）
        regions.append({
            "name": room["id"],
            "bounds": [cx - hx + pad, cy - hy + pad, cx + hx - pad, cy + hy - pad],
            "color": [90, 180, 255, 255] if room["kind"] != "boss" else [255, 80, 80, 255],
        })

    # 将装饰物阻挡半径写入 WPM（绝不置 0x04 禁飞位）
    for d in doodads:
        r = DOODAD_BLOCK_RADIUS.get(d["id"], 0.0)
        if r <= 0:
            continue
        dx_c, dy_c = d["x"], d["y"]
        px0 = max(0, int((dx_c - r - ox) // 32))
        px1 = min(wpm_w - 1, int((dx_c + r - ox) // 32))
        py0 = max(0, int((dy_c - r - oy) // 32))
        py1 = min(wpm_h - 1, int((dy_c + r - oy) // 32))
        for py in range(py0, py1 + 1):
            wy = oy + (py + 0.5) * 32.0
            for px in range(px0, px1 + 1):
                wx = ox + (px + 0.5) * 32.0
                if math.hypot(wx - dx_c, wy - dy_c) <= r:
                    wpm[py * wpm_w + px] = WPM_BLOCKED

    return {
        "blueprint": bp,
        "mx": mx, "my": my, "ox": ox, "oy": oy,
        "ground_tiles": gtiles, "cliff_tiles": ctiles,
        "gh": gh, "wh": wh, "gt": gt, "var": var,
        "layer": layer, "cliff_tex": cliff_tex,
        "water": water, "blight": blight,
        "wpm_w": wpm_w, "wpm_h": wpm_h, "wpm": bytes(wpm),
        "doodads": doodads, "regions": regions,
    }


def encode_w3e(t: Dict[str, Any]) -> bytes:
    grid = t["blueprint"]["grid"]
    buf = bytearray(b"W3E!")
    buf.extend(struct.pack("<I", 11))
    buf.extend(grid["tileset"].encode("ascii")[:1])
    buf.extend(struct.pack("<II", 1, len(t["ground_tiles"])))
    for gt in t["ground_tiles"]:
        buf.extend(gt.encode("ascii"))
    buf.extend(struct.pack("<I", len(t["cliff_tiles"])))
    for ct in t["cliff_tiles"]:
        buf.extend(ct.encode("ascii"))
    buf.extend(struct.pack("<IIff", t["mx"], t["my"], t["ox"], t["oy"]))
    for iy in range(t["my"]):
        for ix in range(t["mx"]):
            gh = t["gh"][iy][ix]
            wh = t["wh"][iy][ix] & 0x3FFF
            f1 = (t["gt"][iy][ix] & 0x0F) | (0x20 if t["blight"][iy][ix] else 0) | (0x40 if t["water"][iy][ix] else 0)
            f2 = t["var"][iy][ix] & 0x1F
            f3 = (t["layer"][iy][ix] & 0x0F) | ((t["cliff_tex"][iy][ix] & 0x0F) << 4)
            buf.extend(struct.pack("<HHBBB", gh, wh, f1, f2, f3))
    return bytes(buf)


def encode_wpm(t: Dict[str, Any]) -> bytes:
    return b"MP3W" + struct.pack("<III", 0, t["wpm_w"], t["wpm_h"]) + t["wpm"]


def encode_doo(t: Dict[str, Any]) -> bytes:
    doodads = t["doodads"]
    buf = bytearray(b"W3do" + struct.pack("<III", 8, 11, len(doodads)))
    for idx, d in enumerate(doodads, start=1):
        buf.extend(d["id"].encode("ascii"))
        buf.extend(struct.pack(
            "<IfffffffBBiiI",
            int(d["var"]), float(d["x"]), float(d["y"]), float(d["z"]),
            float(d["angle"]), float(d["scale"]), float(d["scale"]), float(d.get("scaleZ", d["scale"])),
            2, 100, -1, 0, idx,
        ))
    buf.extend(struct.pack("<II", 0, 0))
    return bytes(buf)


def encode_w3r(t: Dict[str, Any]) -> bytes:
    regions = t["regions"]
    buf = bytearray(struct.pack("<II", 5, len(regions)))
    for idx, r in enumerate(regions):
        l, b, ri, top = [float(v) for v in r["bounds"]]
        buf.extend(struct.pack("<ffff", l, b, ri, top))
        buf.extend(r["name"].encode("utf-8") + b"\x00")
        buf.extend(struct.pack("<I", idx))
        buf.extend(b"\x00\x00\x00\x00\x00")
        cr, cg, cb, ca = [int(v) & 0xFF for v in r["color"]]
        buf.extend(struct.pack("<4B", cb, cg, cr, ca))
    return bytes(buf)


def encode_shd(t: Dict[str, Any]) -> bytes:
    # WPM 同尺寸柔和阴影图（悬崖暗，房间亮）
    out = bytearray(t["wpm_w"] * t["wpm_h"])
    for i, v in enumerate(t["wpm"]):
        out[i] = 0xFF if v == WPM_BLOCKED else 0x00
    return bytes(out)


def sync_w3i(cells: int) -> None:
    if not W3I_PATH.is_file():
        return
    txt = W3I_PATH.read_text(encoding="utf-8", errors="replace")
    txt = re.sub(r'地图名称\s*=\s*".*?"', '地图名称 = "碎渊高塔 · Astral Spire"', txt)
    txt = re.sub(r'作者名字\s*=\s*".*?"', '作者名字 = "Astral Spire Team"', txt)
    txt = re.sub(r'地图描述\s*=\s*".*?"', '地图描述 = "1-4人 20分钟无限刷潮生存进化 · 杀敌三选一转职 · 金币直升装备"', txt)
    txt = re.sub(r'推荐玩家\s*=\s*".*?"', '推荐玩家 = "1-4人（单人自动配AI伙伴）"', txt)
    txt = re.sub(r'地图宽度\s*=\s*\d+', f'地图宽度 = {cells}', txt)
    txt = re.sub(r'地图长度\s*=\s*\d+', f'地图长度 = {cells}', txt)
    half = cells * 64.0 - 512.0
    cam_block = (
        "镜头范围 = {\n"
        f"{-half:.4f},\n{-half:.4f},\n{half:.4f},\n{half:.4f},\n"
        f"{-half:.4f},\n{half:.4f},\n{half:.4f},\n{-half:.4f}\n"
        "}"
    )
    txt = re.sub(r'镜头范围\s*=\s*\{[^}]*\}', cam_block, txt, flags=re.S)
    W3I_PATH.write_text(txt, encoding="utf-8")


def render_preview_and_minimap(t: Dict[str, Any]) -> None:
    from PIL import Image, ImageDraw
    sys.path.insert(0, str(ROOT / "docs" / "py"))
    import war3_art_lib

    wpm_w, wpm_h = t["wpm_w"], t["wpm_h"]
    gtiles = t["ground_tiles"]
    img = Image.new("RGB", (wpm_w, wpm_h), (24, 26, 34))
    px = img.load()

    for py in range(wpm_h):
        iy = min(t["my"] - 1, py // 4)
        img_y = wpm_h - 1 - py  # 北上南下
        for px_i in range(wpm_w):
            ix = min(t["mx"] - 1, px_i // 4)
            if t["layer"][iy][ix] >= 3:
                px[px_i, img_y] = (28, 30, 38)
            elif t["water"][iy][ix]:
                px[px_i, img_y] = (46, 118, 178)
            else:
                rgb = TILE_COLORS.get(gtiles[t["gt"][iy][ix]], (120, 120, 120))
                if t["blight"][iy][ix]:
                    rgb = (int(rgb[0] * 0.72 + 22), int(rgb[1] * 0.65 + 10), int(rgb[2] * 0.85 + 28))
                if t["wpm"][py * wpm_w + px_i] == WPM_BLOCKED:
                    rgb = (int(rgb[0] * 0.55), int(rgb[1] * 0.55), int(rgb[2] * 0.55))
                px[px_i, img_y] = rgb

    # 256x256 BLP1 小地图
    mini = img.resize((256, 256), Image.Resampling.BILINEAR)
    MINIMAP_PATH.parent.mkdir(parents=True, exist_ok=True)
    MINIMAP_PATH.write_bytes(war3_art_lib.encode_blp1_jpeg(mini, quality=85, has_alpha=False))

    # 1024x1024 带房间标注的高清预览图
    preview = img.resize((1024, 1024), Image.Resampling.NEAREST)
    draw = ImageDraw.Draw(preview)
    span = t["blueprint"]["grid"]["cells"] * float(t["blueprint"]["grid"]["tile_size"])
    for r in t["blueprint"]["rooms"]:
        u = int((r["cx"] - t["ox"]) / span * 1024)
        v = 1024 - int((r["cy"] - t["oy"]) / span * 1024)
        draw.rectangle([u - 56, v - 14, u + 56, v + 14], fill=(15, 18, 28))
        draw.text((u - 48, v - 6), r["id"], fill=(255, 226, 140))
    PREVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    preview.save(PREVIEW_PATH)


def audit_terrain(bp: Dict[str, Any]) -> List[str]:
    issues: List[str] = []
    for name in ("war3map.w3e", "war3map.wpm", "war3map.doo", "war3map.w3r", "war3map.shd"):
        if not (MAP_DIR / name).is_file():
            issues.append(f"缺少地形文件: {name}")
    if issues:
        return issues

    if bp.get("art") == "astral_court":
        # 只读检查原生底面。不能让局部相机视野重新露出旧版混合地砖。
        cells = int(bp["grid"]["cells"])
        raw = (MAP_DIR / "war3map.w3e").read_bytes()
        points = (cells+1)**2
        offset = 37 + 4*(len(bp["grid"]["ground_tiles"])+len(bp["grid"]["cliff_tiles"]))
        if len(raw) != offset + 7*points or raw[:4] != b"W3E!" or raw[17:21] != b"Yblm":
            issues.append("星庭 W3E 尺寸或底层地砖不匹配")
        elif any(x & 15 for x in raw[offset+4::7]) or max(raw[offset+5::7]) > 15:
            issues.append("星庭出现非原生底面或地砖变体越界")
        elif any((x & 15) != 2 for x in raw[offset+6::7]):
            issues.append("星庭不允许生成原生悬崖，避免门槛露土")
        else:
            for index, (height,) in enumerate(struct.iter_unpack("<H5x", raw[offset:])):
                y,x = divmod(index,cells+1)
                radius = max(abs(x-cells//2),abs(y-cells//2))
                if radius >= 20 and height != (8192 if radius <= 21 else 7680):
                    issues.append(f"星庭外环与台阶高度不匹配: {x},{y}")
                    break

    wpm_raw = (MAP_DIR / "war3map.wpm").read_bytes()
    if len(wpm_raw) < 16 or wpm_raw[:4] != b"MP3W":
        return ["war3map.wpm 文件头无效"]
    _, wpm_w, wpm_h = struct.unpack_from("<III", wpm_raw, 4)
    wpm = wpm_raw[16:]
    cells_expected = int(bp["grid"]["cells"]) * 4
    if wpm_w != cells_expected or wpm_h != cells_expected or len(wpm) != wpm_w * wpm_h:
        return ["war3map.wpm 尺寸或长度异常"]

    # 禁止 0x04 禁飞位
    if any((b & WPM_UNFLYABLE) != 0 for b in wpm):
        issues.append("war3map.wpm 含非法 0x04 禁飞位")

    # 房间蓝图单独审计。RPG 蓝图按显式连通和隔离约束检查。
    cells = int(bp["grid"]["cells"])
    ox = -cells * float(bp["grid"]["tile_size"]) * 0.5
    oy = ox

    def world_to_cell(wx: float, wy: float) -> Tuple[int, int]:
        return int((wx - ox) // 32), int((wy - oy) // 32)

    def bfs_component(sx: int, sy: int) -> set:
        if not (0 <= sx < wpm_w and 0 <= sy < wpm_h) or wpm[sy * wpm_w + sx] != WPM_WALKABLE_UNBUILDABLE:
            return set()
        vis = {(sx, sy)}
        q = collections.deque([(sx, sy)])
        while q:
            x, y = q.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < wpm_w and 0 <= ny < wpm_h and (nx, ny) not in vis:
                    if wpm[ny * wpm_w + nx] == WPM_WALKABLE_UNBUILDABLE:
                        vis.add((nx, ny))
                        q.append((nx, ny))
        return vis

    comps: Dict[str, set] = {}
    for r in bp["rooms"]:
        cx, cy = float(r["cx"]), float(r["cy"])
        c_cell = world_to_cell(cx, cy)
        comp = bfs_component(*c_cell)
        if not comp:
            issues.append(f"房间 {r['id']} 中心点不可通行")
            continue
        if r.get("layout") == "survival_arena":
            h_cell = world_to_cell(cx, cy - 220.0)
            if h_cell not in comp:
                issues.append(f"场地 {r['id']} 英雄出生点与中心不连通")
            for f in r.get("fountains", []):
                f_cell = world_to_cell(float(f["x"]), float(f["y"]))
                if f_cell not in comp:
                    issues.append(f"场地 {r['id']} 圣泉 {f['id']} 与中心不连通")
            for idx, sp in enumerate(r.get("spawn_rings", [])):
                sp_cell = world_to_cell(float(sp["x"]), float(sp["y"]))
                if sp_cell not in comp:
                    issues.append(f"场地 {r['id']} 刷怪点 #{idx + 1} 与中心不连通")
        else:
            s_cell = world_to_cell(cx, cy - 640.0)
            p_cell = world_to_cell(cx, cy + 680.0)
            if s_cell not in comp:
                issues.append(f"房间 {r['id']} 出生点与中心不连通")
            if p_cell not in comp:
                issues.append(f"房间 {r['id']} 北侧传送门与中心不连通")
        comps[r["id"]] = comp

    room_ids = list(comps.keys())
    for i in range(len(room_ids)):
        for j in range(i + 1, len(room_ids)):
            r1, r2 = room_ids[i], room_ids[j]
            sample = next(iter(comps[r2]))
            if sample in comps[r1]:
                issues.append(f"房间隔离泄露: {r1} 与 {r2} 互相连通")

    # 检查 w3i 尺寸一致性
    if W3I_PATH.is_file():
        w3i = W3I_PATH.read_text(encoding="utf-8", errors="replace")
        if f"地图宽度 = {cells}" not in w3i or f"地图长度 = {cells}" not in w3i:
            issues.append(f"w3i.ini 地图尺寸与蓝图 {cells}x{cells} 不一致")

    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="星庭与分层 RPG 地形烘焙、预览和审计")
    parser.add_argument("--blueprint", type=Path, help="rpg-v1 JSON 蓝图，省略时使用正式星庭")
    parser.add_argument("--out", type=Path, help="独立输出目录，RPG 烘焙必填")
    parser.add_argument("--probe", nargs=2, type=float, metavar=("X", "Y"), help="查询世界坐标的地形与通行状态")
    parser.add_argument("--sandbox", action="store_true", help="另打包隔离的单人地形试玩图，需要 w3x2lni 和 --out")
    parser.add_argument("--sandbox-source", action="store_true", help="同时导出独立试玩工程 ZIP，可转交 Windows 打包")
    parser.add_argument("--lite", action="store_true", help="降低自动装饰密度，关闭静态接地阴影")
    parser.add_argument("--compact", action="store_true", help="精简 RPG 纹理，烘焙时另输出不含预览的 Terrain.zip")
    parser.add_argument("--no-shadows", action="store_true", help="单独关闭 RPG 静态接地阴影，便于实机对比")
    parser.add_argument("--bake", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()

    if args.sandbox or args.sandbox_source:
        if not args.blueprint or not args.out:
            parser.error("--sandbox 或 --sandbox-source 需要 --blueprint 和 --out")
        if args.sandbox or not args.verify_only:
            args.bake = True
    if not (args.bake or args.preview or args.verify_only or args.probe):
        parser.error("请指定 --preview、--bake、--probe 或 --verify-only")
    bp = json.loads((args.blueprint or BLUEPRINT_PATH).read_text(encoding="utf-8-sig"))
    if args.compact:
        if not args.blueprint or bp.get("format") != "rpg-v1":
            parser.error("--compact 仅用于显式指定的 rpg-v1 蓝图")
        bp["compact"] = True
    if args.lite or args.no_shadows:
        if bp.get("format") != "rpg-v1":
            parser.error("低负载和阴影选项仅用于 rpg-v1")
        from terrain_studio.pipeline import quality_profile
        bp = quality_profile(bp, args.lite)
    if args.blueprint or args.out or args.probe or (args.preview and not args.bake):
        from terrain_studio.pipeline import run
        return run(bp, args)
    if args.bake and bp.get("art") == "astral_court":
        import build_court_preview as court
        court.bake(ROOT/"map", court.PLAN)
    elif args.bake:
        t = build_terrain(bp)
        MAP_DIR.mkdir(parents=True, exist_ok=True)
        (MAP_DIR / "war3map.w3e").write_bytes(encode_w3e(t))
        (MAP_DIR / "war3map.wpm").write_bytes(encode_wpm(t))
        (MAP_DIR / "war3map.doo").write_bytes(encode_doo(t))
        (MAP_DIR / "war3map.w3r").write_bytes(encode_w3r(t))
        (MAP_DIR / "war3map.shd").write_bytes(encode_shd(t))
        sync_w3i(int(bp["grid"]["cells"]))
        if args.preview:
            render_preview_and_minimap(t)
        print(f"[OK] Baked {len(bp['rooms'])} rooms ({t['mx']-1}x{t['my']-1}), {len(t['doodads'])} doodads, {len(t['regions'])} regions.")

    if args.verify_only or args.bake:
        issues = audit_terrain(bp)
        if issues:
            print("[FAIL] 地形审计未通过:\n" + "\n".join(issues), file=sys.stderr)
            return 1
        print(f"[OK] Terrain audit passed: {len(bp['rooms'])} room(s), internal connectivity OK, 0 unflyable bits, w3i synced.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"[FAIL] {exc}")
