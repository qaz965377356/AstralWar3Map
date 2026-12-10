"""Automated War3 UI layout auditor operating on resolved 0.80x0.60 frame snapshots."""
from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Set

COLOR_TAG_RE = re.compile(r"\|cff[0-9a-fA-F]{6}|\|r", re.IGNORECASE)


def strip_war3_tags(text: str) -> str:
    if not text:
        return ""
    s = text.replace("|n", "\n").replace("|N", "\n")
    return COLOR_TAG_RE.sub("", s)


def _rect_intersection_area(a: Dict[str, float], b: Dict[str, float]) -> float:
    x1 = max(a["x"], b["x"])
    y1 = max(a["y"], b["y"])
    x2 = min(a["x"] + a["w"], b["x"] + b["w"])
    y2 = min(a["y"] + a["h"], b["y"] + b["h"])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    return (x2 - x1) * (y2 - y1)


def _is_ancestor(ancestor_id: int, node_id: int, parent_map: Dict[int, int]) -> bool:
    cur = parent_map.get(node_id)
    steps = 0
    while cur is not None and steps < 64:
        if cur == ancestor_id:
            return True
        cur = parent_map.get(cur)
        steps += 1
    return False


def _estimate_text_lines(plain_text: str, box_w: float, font_size: float) -> int:
    if not plain_text:
        return 0
    # Empirical War3 font metrics: CJK char width ~0.95*fontSize, ASCII ~0.52*fontSize
    usable_w = max(0.004, box_w * 0.98)
    total_lines = 0
    for para in plain_text.split("\n"):
        if para == "":
            total_lines += 1
            continue
        cur_w = 0.0
        lines = 1
        for ch in para:
            cw = font_size * (0.95 if ord(ch) > 127 else 0.52)
            if cur_w + cw > usable_w and cur_w > 0:
                lines += 1
                cur_w = cw
            else:
                cur_w += cw
        total_lines += lines
    return total_lines


def audit_snapshot(snapshot: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Return structured list of layout issues for a frame tree snapshot."""
    issues: List[Dict[str, Any]] = []
    frames: List[Dict[str, Any]] = snapshot.get("frames") or []
    native_frames: List[Dict[str, Any]] = snapshot.get("nativeFrames") or []

    parent_map: Dict[int, int] = {}
    name_by_id: Dict[int, str] = {}
    for f in frames:
        fid = int(f["id"])
        parent_map[fid] = int(f.get("parentId") or 0)
        name_by_id[fid] = str(f.get("name") or "")

    visible = [f for f in frames if f.get("effectiveVisible")]
    modal_open = any(f.get("name") == "ui_pool_scrim" for f in visible)
    native_hidden = bool((snapshot.get("meta") or {}).get("nativeInterfaceHidden"))

    # Identify hero_status_root and its descendants (intentionally docks over unit_detail)
    hero_root_ids: Set[int] = {int(f["id"]) for f in frames if f.get("name") == "hero_status_root"}
    overhead_ids: Set[int] = {
        int(f["id"]) for f in frames
        if str(f.get("name") or "").startswith("overhead_bar_")
    }
    custom_console_names = {
        "spire_console_minimap",
        "spire_console_left_tools",
        "spire_console_inventory",
        "spire_console_command",
        "hero_status_root",
    }

    def under_hero_status(fid: int) -> bool:
        if fid in hero_root_ids or fid in overhead_ids:
            return True
        for hid in hero_root_ids | overhead_ids:
            if _is_ancestor(hid, fid, parent_map):
                return True
        return False

    # 1) OUT_OF_BOUNDS
    tol = 0.0015
    for f in visible:
        if f.get("name") == "ui_pool_scrim":
            continue
        r = f["rect"]
        left, bottom, w, h = r["x"], r["y"], r["w"], r["h"]
        right, top = left + w, bottom + h
        if left < -tol or right > 0.80 + tol or bottom < -tol or top > 0.60 + tol:
            issues.append({
                "code": "OUT_OF_BOUNDS",
                "severity": "error",
                "frameId": f["id"],
                "frameName": f["name"],
                "sourceTag": f.get("sourceTag", ""),
                "message": (
                    f"控件越出 0.80×0.60 画布: "
                    f"[{left:.3f}..{right:.3f}, {bottom:.3f}..{top:.3f}]"
                ),
            })

    # 2) NATIVE_COLLISION (only when no modal is open; check minimap, inventory, command_bar)
    if not modal_open:
        guarded_native = [
            nf for nf in native_frames
            if nf.get("visible") and nf.get("id") in ("minimap", "inventory", "command_bar")
        ]
        # Only test top-level or root containers to avoid spamming every child pixel inside one box
        top_hud_frames = [
            f for f in visible
            if int(f.get("parentId") or 0) == 0
            and f.get("name") != "ui_pool_scrim"
            and f.get("tag") != "BUTTON"
        ]
        for f in top_hud_frames:
            if native_hidden and f.get("name") in custom_console_names:
                continue
            fr = f["rect"]
            fa = max(1e-9, fr["w"] * fr["h"])
            for nf in guarded_native:
                nr = nf["rect"]
                na = max(1e-9, nr["w"] * nr["h"])
                inter = _rect_intersection_area(fr, nr)
                if inter / min(fa, na) > 0.05:
                    issues.append({
                        "code": "NATIVE_COLLISION",
                        "severity": "warning",
                        "frameId": f["id"],
                        "frameName": f["name"],
                        "sourceTag": f.get("sourceTag", ""),
                        "message": f"与原生 {nf['name']}({nf['id']}) 重叠 {inter / min(fa, na) * 100:.0f}%",
                    })

    # 2B) NATIVE_OCCLUDED: GameUI opaque backdrops must NEVER occlude native skill/item/minimap/tooltip slots
    if not modal_open:
        guarded_slots = [
            nf for nf in native_frames
            if nf.get("visible") and nf.get("kind") in ("minimap", "inventory_slot", "command_slot", "tooltip_zone")
        ]
        game_backdrops = [
            f for f in visible
            if f.get("layer", "game") != "lower"
            and f.get("tag") == "BACKDROP"
            and f.get("name") != "ui_pool_scrim"
            and int(f.get("effectiveAlpha", 255)) >= 40
            and int(f.get("parentId") or 0) != -1
        ]
        for f in game_backdrops:
            fr = f["rect"]
            for nf in guarded_slots:
                nr = nf["rect"]
                na = max(1e-9, nr["w"] * nr["h"])
                inter = _rect_intersection_area(fr, nr)
                if inter / na > 0.10:
                    issues.append({
                        "code": "NATIVE_OCCLUDED",
                        "severity": "error",
                        "frameId": f["id"],
                        "frameName": f["name"],
                        "sourceTag": f.get("sourceTag", ""),
                        "message": f"顶层 GameUI 遮挡物 {f['name']} 盖住了原生控件 {nf['name']} ({inter / na * 100:.0f}%)",
                    })

    # 3) BUTTON_OVERLAP (clickable visible non-ancestor frames)
    clickables = [f for f in visible if f.get("hasClick") and f["rect"]["w"] > 0 and f["rect"]["h"] > 0]
    for i in range(len(clickables)):
        a = clickables[i]
        aid = int(a["id"])
        ar = a["rect"]
        aa = max(1e-9, ar["w"] * ar["h"])
        for j in range(i + 1, len(clickables)):
            b = clickables[j]
            bid = int(b["id"])
            if _is_ancestor(aid, bid, parent_map) or _is_ancestor(bid, aid, parent_map):
                continue
            br = b["rect"]
            ba = max(1e-9, br["w"] * br["h"])
            inter = _rect_intersection_area(ar, br)
            ratio = inter / min(aa, ba)
            if ratio > 0.15:
                issues.append({
                    "code": "BUTTON_OVERLAP",
                    "severity": "error",
                    "frameId": a["id"],
                    "frameName": a["name"],
                    "otherFrameId": b["id"],
                    "otherFrameName": b["name"],
                    "sourceTag": a.get("sourceTag", ""),
                    "message": f"可点击控件 {a['name']} 与 {b['name']} 重叠 {ratio * 100:.0f}%",
                })

    # 4) TEXT_OVERFLOW (heuristic wrapped height vs frame height)
    for f in visible:
        if f.get("tag") != "TEXT":
            continue
        plain = strip_war3_tags(f.get("text") or "").strip()
        if not plain:
            continue
        r = f["rect"]
        fs = float(f.get("fontSize") or 0.0115)
        est_lines = _estimate_text_lines(plain, r["w"], fs)
        line_h = fs * 1.18
        est_h = est_lines * line_h
        if est_h > r["h"] * 1.25 and (est_h - r["h"]) > 0.004:
            # Skip intentional tiny badge counters on buff slots
            if under_hero_status(int(f["id"])) and len(plain) <= 4:
                continue
            issues.append({
                "code": "TEXT_OVERFLOW",
                "severity": "warning",
                "frameId": f["id"],
                "frameName": f["name"],
                "sourceTag": f.get("sourceTag", ""),
                "message": (
                    f"文本可能溢出框高: 估算 {est_lines} 行({est_h:.3f}) > 框高 {r['h']:.3f} "
                    f"[{plain[:18]}{'…' if len(plain) > 18 else ''}]"
                ),
            })

    return issues
