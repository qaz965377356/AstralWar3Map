"""Safe, comment-preserving write-back to scripts/config/ui_layout_cfg.lua and Lua snippet export."""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LAYOUT_CFG = REPO_ROOT / "scripts" / "config" / "ui_layout_cfg.lua"

ANCHOR_NAMES = {
    0: "Bridge.UI.Anchor.TOP_LEFT",
    1: "Bridge.UI.Anchor.TOP",
    2: "Bridge.UI.Anchor.TOP_RIGHT",
    3: "Bridge.UI.Anchor.LEFT",
    4: "Bridge.UI.Anchor.CENTER",
    5: "Bridge.UI.Anchor.RIGHT",
    6: "Bridge.UI.Anchor.BOTTOM_LEFT",
    7: "Bridge.UI.Anchor.BOTTOM",
    8: "Bridge.UI.Anchor.BOTTOM_RIGHT",
}


# Explicit binding registry: Lua frame name -> config path inside UiLayoutCfg & field mapping
# Mapping modes:
#   "right_top_wh":   right = x + w, top = y + h, w = w, fullH/h = h
#   "left_top_wh":    left = x, top = y + h, w = w, fullH/h = h
#   "left_bottom_wh": left = x, bottom = y, w = w, h = h
#   "center_xy_wh":   x = x + w/2, y = y + h/2, w = w, h = h
#   "top_center_wh":  x = x + w/2, y = y + h, w = w, h = h
LAYOUT_BINDINGS: Dict[str, Dict[str, Any]] = {
    "spire_lobby": {
        "path": ["lobby"],
        "mode": "center_xy_wh",
        "label": "UiLayoutCfg.lobby",
        "fields": {"x": "x", "y": "y", "w": "w", "h": "h"},
    },
    "spire_top_banner": {
        "path": ["hud", "spireTopBanner"],
        "mode": "top_center_wh",
        "label": "UiLayoutCfg.hud.spireTopBanner",
        "fields": {"x": "x", "y": "y", "w": "w", "h": "h"},
    },
    "spire_top_toggle": {
        "path": ["hud", "spireTopToggle"],
        "mode": "top_center_wh",
        "label": "UiLayoutCfg.hud.spireTopToggle",
        "fields": {"x": "x", "y": "y", "w": "w", "h": "h"},
    },
    "spire_boss_now": {
        "path": ["hud", "spireBossNow"],
        "mode": "top_center_wh",
        "label": "UiLayoutCfg.hud.spireBossNow",
        "fields": {"x": "x", "y": "y", "w": "w", "h": "h"},
    },
    "spire_boss_bar": {
        "path": ["hud", "bossBar"],
        "mode": "top_center_wh",
        "label": "UiLayoutCfg.hud.bossBar",
        "fields": {"x": "x", "y": "y", "w": "w", "h": "h"},
    },
    "spire_res_strip": {
        "path": ["hud", "spireResStrip"],
        "mode": "right_top_wh",
        "label": "UiLayoutCfg.hud.spireResStrip",
        "fields": {"right": "right", "top": "top", "w": "w", "h": "h"},
    },
    "spire_battle_card": {
        "path": ["hud", "battleCard"],
        "mode": "right_top_wh",
        "label": "UiLayoutCfg.hud.battleCard",
        "fields": {"right": "right", "top": "top", "w": "w", "h": "fullH"},
    },
    "spire_quest_card": {
        "path": ["hud", "questCard"],
        "mode": "right_top_wh",
        "label": "UiLayoutCfg.hud.questCard",
        "fields": {"right": "right", "top": "top", "w": "w", "h": "fullH"},
    },
    "spire_synergy_dock": {
        "path": ["hud", "synergyDock"],
        "mode": "left_top_wh",
        "label": "UiLayoutCfg.hud.synergyDock",
        "fields": {"left": "left", "top": "top", "w": "w", "h": "fullH"},
    },
    "spire_relic_bar": {
        "path": ["hud", "relicBar"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.relicBar",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "spire_action_dock": {
        "path": ["hud", "actionDock"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.actionDock",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "hero_status_root": {
        "path": ["hud", "heroStatus", "dock"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.heroStatus.dock",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "spire_topleft_bar": {
        "path": ["hud", "topLeftBar"],
        "mode": "left_top_wh",
        "label": "UiLayoutCfg.hud.topLeftBar",
        "fields": {"left": "left", "top": "top", "w": "w", "h": "h"},
    },
    "spire_console_minimap": {
        "path": ["hud", "consoleMinimap"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.consoleMinimap",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "spire_console_left_tools": {
        "path": ["hud", "consoleLeftTools"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.consoleLeftTools",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "spire_console_inventory": {
        "path": ["hud", "consoleInventory"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.consoleInventory",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "spire_console_command": {
        "path": ["hud", "consoleCommand"],
        "mode": "left_bottom_wh",
        "label": "UiLayoutCfg.hud.consoleCommand",
        "fields": {"left": "left", "bottom": "bottom", "w": "w", "h": "h"},
    },
    "overhead_bar_1": {
        "path": ["hud", "overheadBar"],
        "mode": "size_wh",
        "label": "UiLayoutCfg.hud.overheadBar",
        "fields": {"w": "w", "h": "h"},
    },
}


def get_binding(frame_name: str) -> Optional[Dict[str, Any]]:
    return LAYOUT_BINDINGS.get(frame_name)


def list_bindings() -> Dict[str, Dict[str, Any]]:
    return dict(LAYOUT_BINDINGS)


def _format_num(val: float) -> str:
    s = f"{float(val):.4f}".rstrip("0")
    if s.endswith("."):
        s += "000"
    else:
        frac = s.split(".")[1]
        if len(frac) < 3:
            s = f"{float(val):.3f}"
    if s in ("-0.000", "-0.0000"):
        s = "0.000"
    return s


def compute_config_values(frame_name: str, rect: Dict[str, float]) -> Dict[str, float]:
    binding = get_binding(frame_name)
    if not binding:
        raise ValueError(f"Frame '{frame_name}' is not bound to ui_layout_cfg.lua")
    x = float(rect["x"])
    y = float(rect["y"])
    w = float(rect["w"])
    h = float(rect["h"])
    mode = binding["mode"]
    fmap = binding["fields"]

    if mode == "right_top_wh":
        return {
            fmap["right"]: round(x + w, 4),
            fmap["top"]: round(y + h, 4),
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    if mode == "left_top_wh":
        return {
            fmap["left"]: round(x, 4),
            fmap["top"]: round(y + h, 4),
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    if mode == "left_bottom_wh":
        return {
            fmap["left"]: round(x, 4),
            fmap["bottom"]: round(y, 4),
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    if mode == "center_xy_wh":
        return {
            fmap["x"]: round(x + w * 0.5, 4),
            fmap["y"]: round(y + h * 0.5, 4),
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    if mode == "top_center_wh":
        return {
            fmap["x"]: round(x + w * 0.5, 4),
            fmap["y"]: round(y + h, 4),
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    if mode == "size_wh":
        return {
            fmap["w"]: round(w, 4),
            fmap["h"]: round(h, 4),
        }
    raise ValueError(f"Unsupported binding mode: {mode}")


def _find_matching_brace(text: str, open_idx: int) -> int:
    """Find matching '}' for '{' at open_idx, skipping Lua comments and strings."""
    n = len(text)
    i = open_idx
    depth = 0
    while i < n:
        ch = text[i]
        # Line or long comment
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            if i + 2 < n and text[i + 2] == "[":
                m = re.match(r"--\[(=*)\[", text[i:])
                if m:
                    end_tok = "]" + m.group(1) + "]"
                    end_pos = text.find(end_tok, i + len(m.group(0)))
                    i = (end_pos + len(end_tok)) if end_pos != -1 else n
                    continue
            nl = text.find("\n", i + 2)
            i = (nl + 1) if nl != -1 else n
            continue
        # Quoted string
        if ch in ('"', "'"):
            q = ch
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == q:
                    i += 1
                    break
                else:
                    i += 1
            continue
        # Long string [[ ... ]]
        if ch == "[":
            m = re.match(r"\[(=*)\[", text[i:])
            if m:
                end_tok = "]" + m.group(1) + "]"
                end_pos = text.find(end_tok, i + len(m.group(0)))
                i = (end_pos + len(end_tok)) if end_pos != -1 else n
                continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("Unmatched '{' in Lua config file")


def _locate_table_block(text: str, path: List[str]) -> Tuple[int, int]:
    """Locate (open_brace_idx, close_brace_idx) of UiLayoutCfg.<path[0]>.<path[1]>..."""
    if not path:
        raise ValueError("Empty config path")

    # Root top-level assignment: UiLayoutCfg.<path[0]> = {
    root_pat = re.compile(r"\bUiLayoutCfg\." + re.escape(path[0]) + r"\s*=\s*\{")
    m = root_pat.search(text)
    if not m:
        raise ValueError(f"Could not find 'UiLayoutCfg.{path[0]} = {{' in config")
    start = m.end() - 1
    end = _find_matching_brace(text, start)

    for seg in path[1:]:
        sub = text[start : end + 1]
        seg_pat = re.compile(r"\b" + re.escape(seg) + r"\s*=\s*\{")
        # Scan top-level inside current block (depth == 1)
        found_open = -1
        for sm in seg_pat.finditer(sub):
            # Verify brace depth at sm.start() is exactly 1
            prefix = sub[: sm.start()]
            # Quick clean count ignoring comments/strings via helper walk
            depth = 0
            idx = 0
            pn = len(prefix)
            while idx < pn:
                c = prefix[idx]
                if c == "-" and idx + 1 < pn and prefix[idx + 1] == "-":
                    nl = prefix.find("\n", idx + 2)
                    idx = (nl + 1) if nl != -1 else pn
                    continue
                if c in ('"', "'"):
                    q = c
                    idx += 1
                    while idx < pn:
                        if prefix[idx] == "\\":
                            idx += 2
                        elif prefix[idx] == q:
                            idx += 1
                            break
                        else:
                            idx += 1
                    continue
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                idx += 1
            if depth == 1:
                found_open = start + sm.end() - 1
                break
        if found_open < 0:
            raise ValueError(f"Could not locate nested table '{seg}' in path {'.'.join(path)}")
        start = found_open
        end = _find_matching_brace(text, start)

    return start, end


def _validate_lua_config(lua_text: str, path: List[str], expected: Dict[str, float]) -> None:
    lua_bin = shutil.which(os.environ.get("LUA", "lua"))
    if not lua_bin:
        raise RuntimeError("lua interpreter not found for validation")

    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False, encoding="utf-8") as tf:
        tf.write(lua_text)
        tmp_path = tf.name

    try:
        path_expr = "".join(f"[{repr(seg)}]" for seg in path)
        checks = []
        for k, v in expected.items():
            checks.append(
                f"assert(math.abs((tbl[{repr(k)}] or -9999) - ({float(v):.6f})) < 1e-4, 'mismatch {k}')"
            )
        verify_code = (
            f"local cfg = assert(dofile({repr(tmp_path)})); "
            f"local tbl = cfg{path_expr}; "
            f"assert(type(tbl) == 'table', 'target path is not a table'); "
            + " ".join(checks)
        )
        res = subprocess.run([lua_bin, "-e", verify_code], capture_output=True, text=True, timeout=5)
        if res.returncode != 0:
            raise ValueError(f"Lua validation failed: {res.stderr.strip() or res.stdout.strip()}")
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def save_frame_to_config(
    frame_name: str,
    rect: Dict[str, float],
    cfg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Surgically update numeric layout fields in ui_layout_cfg.lua, preserving comments and formatting."""
    target = Path(cfg_path) if cfg_path else DEFAULT_LAYOUT_CFG
    binding = get_binding(frame_name)
    if not binding:
        raise ValueError(f"控件 {frame_name} 未绑定到 ui_layout_cfg.lua，请使用「复制 Lua 定位补丁」")

    updates = compute_config_values(frame_name, rect)
    orig_text = target.read_text(encoding="utf-8")
    b_start, b_end = _locate_table_block(orig_text, binding["path"])
    block = orig_text[b_start : b_end + 1]

    new_block = block
    for key, val in updates.items():
        pat = re.compile(r"(\b" + re.escape(key) + r"\s*=\s*)(-?\d+(?:\.\d+)?)")
        if not pat.search(new_block):
            raise ValueError(f"字段 '{key}' 未在 {binding['label']} 中找到")
        new_block = pat.sub(r"\g<1>" + _format_num(val), new_block, count=1)

    new_text = orig_text[:b_start] + new_block + orig_text[b_end + 1 :]
    _validate_lua_config(new_text, binding["path"], updates)

    tmp_out = target.with_suffix(".lua.tmp")
    tmp_out.write_text(new_text, encoding="utf-8")
    os.replace(tmp_out, target)

    return {
        "ok": True,
        "file": str(target),
        "label": binding["label"],
        "updates": updates,
    }


def generate_lua_snippet(frame: Dict[str, Any], rect: Optional[Dict[str, float]] = None) -> str:
    """Generate clean, copy-pasteable Bridge.UI Lua code for any frame's current geometry."""
    r = rect or frame["rect"]
    x, y, w, h = float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"])
    name = frame.get("name", "frame")
    pt = frame.get("point") or {}
    kind = pt.get("kind", "abs")
    anchor = int(pt.get("anchor", 6)) if pt.get("anchor") is not None else 6
    anchor_expr = ANCHOR_NAMES.get(anchor, "Bridge.UI.Anchor.BOTTOM_LEFT")

    # Compute anchor point in 0.80x0.60 space matching the frame's existing anchor
    ax_map = {0: 0.0, 1: 0.5, 2: 1.0, 3: 0.0, 4: 0.5, 5: 1.0, 6: 0.0, 7: 0.5, 8: 1.0}
    ay_map = {0: 1.0, 1: 1.0, 2: 1.0, 3: 0.5, 4: 0.5, 5: 0.5, 6: 0.0, 7: 0.0, 8: 0.0}
    px = x + ax_map.get(anchor, 0.0) * w
    py = y + ay_map.get(anchor, 0.0) * h

    lines = [
        f"-- {name} ({frame.get('sourceTag') or 'Lua UI'})",
        f"-- rect: x={_format_num(x)}, y={_format_num(y)}, w={_format_num(w)}, h={_format_num(h)}",
        f"Bridge.UI.setSize(frame, {_format_num(w)}, {_format_num(h)})",
    ]
    if kind == "abs" or int(frame.get("parentId") or 0) == 0:
        lines.append(
            f"Bridge.UI.setAbsPos(frame, {anchor_expr}, {_format_num(px)}, {_format_num(py)})"
        )
    else:
        rel_anchor = int(pt.get("relAnchor", anchor))
        rel_expr = ANCHOR_NAMES.get(rel_anchor, anchor_expr)
        ox = float(pt.get("ox", 0.0))
        oy = float(pt.get("oy", 0.0))
        lines.append(
            f"-- 绝对坐标参考: Bridge.UI.setAbsPos(frame, Bridge.UI.Anchor.BOTTOM_LEFT, {_format_num(x)}, {_format_num(y)})"
        )
        lines.append(
            f"Bridge.UI.setRelPos(frame, {anchor_expr}, parent, {rel_expr}, {_format_num(ox)}, {_format_num(oy)})"
        )
    return "\n".join(lines)


def _locate_top_table_block(text: str, name: str) -> Tuple[int, int]:
    return _locate_table_block(text, [name])


def read_current_customization(cfg_path: Optional[Path] = None) -> Dict[str, Any]:
    """Evaluate ui_layout_cfg.lua and return editable theme, font, and overheadBar settings."""
    import json as _json
    target = Path(cfg_path) if cfg_path else DEFAULT_LAYOUT_CFG
    lua_bin = shutil.which(os.environ.get("LUA", "lua"))
    if not lua_bin:
        raise RuntimeError("lua interpreter not found")
    json_mod_path = (Path(__file__).resolve().parent / "json_codec.lua").as_posix()
    code = (
        f"local json = dofile({repr(json_mod_path)}); "
        f"local cfg = assert(dofile({repr(str(target))})); "
        f"io.write(json.encode({{ fullCustomHud = cfg.fullCustomHud == true, colors = cfg.colors, fonts = cfg.fonts, overheadBar = cfg.hud and cfg.hud.overheadBar or {{}} }}))"
    )
    res = subprocess.run([lua_bin, "-e", code], capture_output=True, text=True, timeout=5)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to read ui_layout_cfg.lua: {res.stderr.strip()}")
    return _json.loads(res.stdout)


def save_batch_layouts(
    items: List[Dict[str, Any]],
    cfg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Atomically write back multiple bound frames to ui_layout_cfg.lua."""
    target = Path(cfg_path) if cfg_path else DEFAULT_LAYOUT_CFG
    text = target.read_text(encoding="utf-8")
    applied: List[Dict[str, Any]] = []
    checks: List[Tuple[List[str], Dict[str, float]]] = []

    for item in items:
        frame_name = str(item.get("frameName") or "")
        rect = item.get("rect")
        binding = get_binding(frame_name)
        if not binding or not isinstance(rect, dict):
            continue
        updates = compute_config_values(frame_name, rect)
        b_start, b_end = _locate_table_block(text, binding["path"])
        block = text[b_start : b_end + 1]
        new_block = block
        for key, val in updates.items():
            pat = re.compile(r"(\b" + re.escape(key) + r"\s*=\s*)(-?\d+(?:\.\d+)?)")
            if not pat.search(new_block):
                raise ValueError(f"字段 '{key}' 未在 {binding['label']} 中找到")
            new_block = pat.sub(r"\g<1>" + _format_num(val), new_block, count=1)
        text = text[:b_start] + new_block + text[b_end + 1 :]
        applied.append({"frameName": frame_name, "label": binding["label"], "updates": updates})
        checks.append((binding["path"], updates))

    for path, updates in checks:
        _validate_lua_config(text, path, updates)

    tmp_out = target.with_suffix(".lua.tmp")
    tmp_out.write_text(text, encoding="utf-8")
    os.replace(tmp_out, target)
    return {"ok": True, "count": len(applied), "applied": applied}


def save_theme_config(
    colors: Optional[Dict[str, str]] = None,
    fonts: Optional[Dict[str, float]] = None,
    overhead: Optional[Dict[str, Any]] = None,
    full_custom: Optional[bool] = None,
    cfg_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Surgically update colors, fonts, overheadBar, and fullCustomHud in ui_layout_cfg.lua."""
    target = Path(cfg_path) if cfg_path else DEFAULT_LAYOUT_CFG
    text = target.read_text(encoding="utf-8")

    if full_custom is not None:
        pat_fc = re.compile(r"(\bUiLayoutCfg\.fullCustomHud\s*=\s*)(true|false)")
        if pat_fc.search(text):
            text = pat_fc.sub(r"\g<1>" + ("true" if full_custom else "false"), text, count=1)

    if isinstance(colors, dict) and colors:
        b_start, b_end = _locate_table_block(text, ["colors"])
        block = text[b_start : b_end + 1]
        for key, hex_val in colors.items():
            clean = str(hex_val).strip().lstrip("#").upper()
            if not re.fullmatch(r"[0-9A-F]{6}", clean):
                raise ValueError(f"非法颜色值 {key}={hex_val}")
            pat = re.compile(r'(\b' + re.escape(key) + r'\s*=\s*")([0-9a-fA-F]{6})(")')
            if pat.search(block):
                block = pat.sub(r"\g<1>" + clean + r"\g<3>", block, count=1)
        text = text[:b_start] + block + text[b_end + 1 :]

    font_checks: Dict[str, float] = {}
    if isinstance(fonts, dict) and fonts:
        b_start, b_end = _locate_table_block(text, ["fonts"])
        block = text[b_start : b_end + 1]
        for key, val in fonts.items():
            fval = float(val)
            pat = re.compile(r"(\b" + re.escape(key) + r"\s*=\s*)(-?\d+(?:\.\d+)?)")
            if pat.search(block):
                block = pat.sub(r"\g<1>" + _format_num(fval), block, count=1)
                font_checks[key] = fval
        text = text[:b_start] + block + text[b_end + 1 :]

    oh_checks: Dict[str, float] = {}
    if isinstance(overhead, dict) and overhead:
        b_start, b_end = _locate_table_block(text, ["hud", "overheadBar"])
        block = text[b_start : b_end + 1]
        for key, val in overhead.items():
            if isinstance(val, bool):
                pat_b = re.compile(r"(\b" + re.escape(key) + r"\s*=\s*)(true|false)")
                if pat_b.search(block):
                    block = pat_b.sub(r"\g<1>" + ("true" if val else "false"), block, count=1)
            elif isinstance(val, (int, float)):
                fval = float(val)
                pat_n = re.compile(r"(\b" + re.escape(key) + r"\s*=\s*)(-?\d+(?:\.\d+)?)")
                if pat_n.search(block):
                    fmt = str(int(round(fval))) if key == "zOffset" else _format_num(fval)
                    block = pat_n.sub(r"\g<1>" + fmt, block, count=1)
                    oh_checks[key] = float(int(round(fval))) if key == "zOffset" else fval
        text = text[:b_start] + block + text[b_end + 1 :]

    if font_checks:
        _validate_lua_config(text, ["fonts"], font_checks)
    if oh_checks:
        _validate_lua_config(text, ["hud", "overheadBar"], oh_checks)
    if not font_checks and not oh_checks:
        _validate_lua_config(text, ["hud", "overheadBar"], {})

    tmp_out = target.with_suffix(".lua.tmp")
    tmp_out.write_text(text, encoding="utf-8")
    os.replace(tmp_out, target)
    return {"ok": True, "file": str(target)}
