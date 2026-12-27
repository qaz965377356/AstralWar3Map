#!/usr/bin/env python3
"""Offscreen War3 UI PNG Renderer & Layout Audit CLI (shares live Lua sandbox)."""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_resolver import BlpResolver, load_font  # noqa: E402
from layout_audit import audit_snapshot  # noqa: E402
from sandbox_client import SandboxClient  # noqa: E402

WAR3_W = 0.80
WAR3_H = 0.60

DEFAULT_TEXT_COLOR = (245, 242, 235)
TAG_TOKEN_RE = re.compile(r"(\|cff[0-9a-fA-F]{6}|\|r|\|n|\n)", re.IGNORECASE)

# Bridge.UI.Align mapping:
#   LEFT_TOP=0, TOP=16, RIGHT_TOP=32
#   LEFT=2, CENTER=18, RIGHT=34
#   LEFT_BOTTOM=4, BOTTOM=20, RIGHT_BOTTOM=36
ALIGN_MAP = {
    0: ("left", "top"),
    16: ("center", "top"),
    32: ("right", "top"),
    2: ("left", "middle"),
    18: ("center", "middle"),
    34: ("right", "middle"),
    4: ("left", "bottom"),
    20: ("center", "bottom"),
    36: ("right", "bottom"),
}


def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    return (int(hex_str[0:2], 16), int(hex_str[2:4], 16), int(hex_str[4:6], 16))


def parse_war3_paragraphs(text: str) -> List[List[Tuple[str, Tuple[int, int, int]]]]:
    """Parse War3 |cffRRGGBB...|r and \\n/|n into paragraphs of (char, rgb) or (chunk, rgb)."""
    if not text:
        return []
    paragraphs: List[List[Tuple[str, Tuple[int, int, int]]]] = [[]]
    color_stack: List[Tuple[int, int, int]] = [DEFAULT_TEXT_COLOR]

    for tok in TAG_TOKEN_RE.split(text):
        if not tok:
            continue
        low = tok.lower()
        if low.startswith("|cff") and len(tok) == 10:
            color_stack.append(_hex_to_rgb(tok[4:10]))
        elif low == "|r":
            if len(color_stack) > 1:
                color_stack.pop()
        elif low == "|n" or tok == "\n":
            paragraphs.append([])
        else:
            paragraphs[-1].append((tok, color_stack[-1]))
    return paragraphs


def _wrap_paragraphs(
    paragraphs: List[List[Tuple[str, Tuple[int, int, int]]]],
    font: ImageFont.ImageFont,
    max_w: float,
) -> List[List[Tuple[str, Tuple[int, int, int]]]]:
    """Wrap colored spans into visual lines constrained by max_w pixels."""
    lines: List[List[Tuple[str, Tuple[int, int, int]]]] = []
    limit = max(12.0, float(max_w))

    for para in paragraphs:
        if not para:
            lines.append([])
            continue
        cur_line: List[Tuple[str, Tuple[int, int, int]]] = []
        cur_w = 0.0
        for chunk, color in para:
            # Fast path: chunk fits completely
            cw = font.getlength(chunk)
            if cur_w + cw <= limit:
                cur_line.append((chunk, color))
                cur_w += cw
                continue
            # Character-wise wrap (ideal for CJK + mixed ASCII)
            buf = []
            for ch in chunk:
                chw = font.getlength(ch)
                if cur_w + chw > limit and (cur_line or buf):
                    if buf:
                        cur_line.append(("".join(buf), color))
                        buf = []
                    lines.append(cur_line)
                    cur_line = []
                    cur_w = 0.0
                buf.append(ch)
                cur_w += chw
            if buf:
                cur_line.append(("".join(buf), color))
        lines.append(cur_line)
    return lines


def _viewport_geometry(aspect: str) -> Tuple[int, int, Tuple[int, int, int, int]]:
    """Return (canvas_w, canvas_h, (ui_x, ui_y, ui_w, ui_h))."""
    if aspect in ("16:9", "16:9-stretch"):
        return 1600, 900, (0, 0, 1600, 900)
    if aspect == "16:9-fit":
        return 1600, 900, (200, 0, 1200, 900)
    return 1280, 960, (0, 0, 1280, 960)


def _make_arena_backdrop(cw: int, ch: int, ui_box: Tuple[int, int, int, int]) -> Image.Image:
    """Create a subtle dark stone arena backdrop so HUD opacity and contrast read clearly."""
    img = Image.new("RGBA", (cw, ch), (18, 22, 29, 255))
    draw = ImageDraw.Draw(img)
    # Subtle floor tile grid
    step = 48
    for x in range(0, cw, step):
        draw.line([(x, 0), (x, ch)], fill=(28, 34, 44, 255), width=1)
    for y in range(0, ch, step):
        draw.line([(0, y), (cw, y)], fill=(28, 34, 44, 255), width=1)
    # Soft central spotlight ring (composited properly so alpha stays 255)
    glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    cx, cy = cw // 2, int(ch * 0.48)
    for r, col in ((320, (34, 46, 68, 42)), (210, (46, 62, 92, 48)), (110, (62, 82, 118, 52))):
        gdraw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    img.alpha_composite(glow)

    ux, uy, uw, uh = ui_box
    if ux > 0:
        draw.rectangle([0, 0, ux - 1, ch], fill=(10, 12, 16, 255))
        draw.rectangle([ux + uw, 0, cw, ch], fill=(10, 12, 16, 255))
        draw.line([(ux, 0), (ux, ch)], fill=(70, 84, 110, 200), width=1)
        draw.line([(ux + uw, 0), (ux + uw, ch)], fill=(70, 84, 110, 200), width=1)
    return img


def _war3_to_px(rect: Dict[str, float], ui_box: Tuple[int, int, int, int]) -> Tuple[int, int, int, int]:
    ux, uy, uw, uh = ui_box
    x = float(rect["x"])
    y = float(rect["y"])
    w = float(rect["w"])
    h = float(rect["h"])
    px_x = ux + int(round((x / WAR3_W) * uw))
    px_y = uy + int(round((1.0 - (y + h) / WAR3_H) * uh))
    px_w = max(1, int(round((w / WAR3_W) * uw)))
    px_h = max(1, int(round((h / WAR3_H) * uh)))
    return px_x, px_y, px_w, px_h


def _draw_native_hud(
    canvas: Image.Image,
    native_frames: List[Dict[str, Any]],
    ui_box: Tuple[int, int, int, int],
    resolver: Optional[BlpResolver] = None,
    *,
    native_hidden: bool = False,
) -> None:
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = load_font(12)
    small = load_font(10)

    labels = {
        "top_bar": "原生顶部资源条 (0.00~0.80, y=0.576)",
        "minimap": "小地图",
        "unit_detail": "原生信息槽",
        "portrait": "原生3D头像",
        "inventory": "原生6格背包",
        "command_bar": "原生12格技能栏",
    }

    # Subtle bottom console bar silhouette (omitted when DzFrameHideInterface is active)
    if not native_hidden:
        ux, uy, uw, uh = ui_box
        console_y = uy + int(round((1.0 - 0.158 / WAR3_H) * uh))
        draw.rectangle([ux, console_y, ux + uw, uy + uh], fill=(14, 16, 20, 145))
        draw.line([(ux, console_y), (ux + uw, console_y)], fill=(120, 102, 66, 120), width=1)

    for nf in native_frames:
        if not nf.get("visible"):
            continue
        nid = nf.get("id", "")
        kind = nf.get("kind", nid)
        px, py, pw, ph = _war3_to_px(nf["rect"], ui_box)

        if kind in ("inventory_slot", "command_slot"):
            icon_path = nf.get("icon")
            if icon_path and resolver is not None and pw > 4 and ph > 4:
                tex_img, _, _ = resolver.resolve(icon_path)
                resized = tex_img.resize((pw, ph), Image.LANCZOS)
                overlay.alpha_composite(resized, dest=(px, py))
                draw.rectangle([px, py, px + pw, py + ph], outline=(165, 138, 78, 220), width=1)
            else:
                draw.rectangle([px, py, px + pw, py + ph], fill=(32, 38, 50, 175), outline=(92, 104, 126, 180), width=1)
            hk = nf.get("hotkey") or ""
            if hk:
                draw.rectangle([px + 1, py + 1, min(px + pw - 1, px + 15), min(py + ph - 1, py + 14)], fill=(10, 14, 20, 200))
                draw.text((px + 3, py + 1), hk, fill=(255, 209, 102, 240), font=small)
            continue

        if nid == "minimap" and native_hidden:
            # Render dark radar terrain guide inside repositioned minimap
            draw.rectangle([px, py, px + pw, py + ph], fill=(18, 28, 38, 225), outline=(92, 120, 150, 180), width=1)
            cx, cy = px + pw // 2, py + ph // 2
            draw.ellipse([cx - pw // 4, cy - ph // 4, cx + pw // 4, cy + ph // 4], outline=(56, 189, 248, 120), width=1)
            draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(74, 222, 128, 230))
            continue

        if kind == "tooltip_zone":
            draw.rectangle([px, py, px + pw, py + ph], fill=(16, 26, 38, 70), outline=(56, 189, 248, 120), width=1)
            draw.text((px + 6, py + 4), "技能悬浮提示安全区 (Tooltip)", fill=(125, 211, 252, 175), font=small)
            continue

        fill = (24, 30, 40, 155)
        outline = (145, 126, 84, 185)
        draw.rectangle([px, py, px + pw, py + ph], fill=fill, outline=outline, width=1)

        if nid == "inventory":
            for r in range(3):
                for c in range(2):
                    sx = px + int(c * pw / 2) + 4
                    sy = py + int(r * ph / 3) + 4
                    sw = int(pw / 2) - 8
                    sh = int(ph / 3) - 8
                    draw.rectangle([sx, sy, sx + sw, sy + sh], fill=(32, 38, 50, 170), outline=(92, 104, 126, 170), width=1)
        elif nid == "command_bar":
            hotkeys = ["Q", "W", "E", "R", "A", "S", "D", "F", "Z", "X", "C", "V"]
            for r in range(3):
                for c in range(4):
                    sx = px + int(c * pw / 4) + 4
                    sy = py + int(r * ph / 3) + 4
                    sw = int(pw / 4) - 8
                    sh = int(ph / 3) - 8
                    draw.rectangle([sx, sy, sx + sw, sy + sh], fill=(32, 38, 50, 170), outline=(92, 104, 126, 170), width=1)
                    draw.text((sx + 4, sy + 2), hotkeys[r * 4 + c], fill=(165, 176, 196, 180), font=small)

        lbl = labels.get(nid, nf.get("name", nid))
        draw.text((px + 6, py + 4), lbl, fill=(195, 180, 140, 210), font=font)

    canvas.alpha_composite(overlay)


def _render_frame_list(
    canvas: Image.Image,
    frames: List[Dict[str, Any]],
    ui_box: Tuple[int, int, int, int],
    resolver: BlpResolver,
    cw: int,
    ch: int,
    get_font: Any,
) -> None:
    for f in frames:
        if not f.get("effectiveVisible"):
            continue
        alpha = int(f.get("effectiveAlpha", 255))
        if alpha <= 0:
            continue
        r = f["rect"]
        if r["w"] <= 0 or r["h"] <= 0:
            continue
        px, py, pw, ph = _war3_to_px(r, ui_box)
        tag = f.get("tag", "")

        if tag == "BACKDROP":
            tex = f.get("texture")
            if not tex:
                continue
            tex_img, _, _ = resolver.resolve(tex)
            resized = tex_img.resize((pw, ph), Image.LANCZOS)
            if alpha < 255:
                a_band = resized.getchannel("A").point(lambda p: int(p * alpha / 255))
                resized = resized.copy()
                resized.putalpha(a_band)
            if px + pw <= 0 or py + ph <= 0 or px >= cw or py >= ch:
                continue
            canvas.alpha_composite(resized, dest=(px, py))

        elif tag == "TEXT":
            raw_text = f.get("text") or ""
            if not raw_text:
                continue
            fs = float(f.get("fontSize") or 0.0115)
            font = get_font(fs, f.get("font"))
            h_align, v_align = ALIGN_MAP.get(int(f.get("align") or 2), ("left", "middle"))
            paragraphs = parse_war3_paragraphs(raw_text)
            lines = _wrap_paragraphs(paragraphs, font, pw)

            ascent, descent = font.getmetrics() if hasattr(font, "getmetrics") else (12, 3)
            line_h = max(10, int(round((ascent + descent) * 1.16)))
            total_h = len(lines) * line_h

            patch = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
            draw = ImageDraw.Draw(patch)

            if v_align == "top":
                y_cursor = 1
            elif v_align == "bottom":
                y_cursor = max(0, ph - total_h - 1)
            else:
                y_cursor = max(0, (ph - total_h) // 2)

            for line in lines:
                if y_cursor > ph:
                    break
                line_w = sum(font.getlength(ch) for ch, _ in line)
                if h_align == "center":
                    x_cursor = max(0.0, (pw - line_w) * 0.5)
                elif h_align == "right":
                    x_cursor = max(0.0, pw - line_w - 1.0)
                else:
                    x_cursor = 1.0

                for chunk, rgb in line:
                    draw.text((x_cursor + 1, y_cursor + 1), chunk, fill=(0, 0, 0, min(220, alpha)), font=font)
                    draw.text((x_cursor, y_cursor), chunk, fill=(rgb[0], rgb[1], rgb[2], alpha), font=font)
                    x_cursor += font.getlength(chunk)
                y_cursor += line_h

            if px + pw > 0 and py + ph > 0 and px < cw and py < ch:
                canvas.alpha_composite(patch, dest=(px, py))


def render_snapshot_to_image(
    snapshot: Dict[str, Any],
    resolver: BlpResolver,
    *,
    aspect: str = "4:3",
    native_hud: bool = True,
    bg_path: Optional[Path] = None,
    debug_audit: bool = False,
    issues: Optional[List[Dict[str, Any]]] = None,
) -> Image.Image:
    cw, ch, ui_box = _viewport_geometry(aspect)
    ux, uy, uw, uh = ui_box

    if bg_path and Path(bg_path).is_file():
        bg_img = Image.open(bg_path).convert("RGBA").resize((cw, ch), Image.LANCZOS)
        canvas = bg_img
    else:
        canvas = _make_arena_backdrop(cw, ch, ui_box)

    frames = snapshot.get("frames") or []
    font_cache: Dict[Tuple[int, bool], ImageFont.ImageFont] = {}

    def get_font(war3_font_size: float, face: Optional[str]) -> ImageFont.ImageFont:
        px = max(9, int(round((war3_font_size / WAR3_H) * uh * 0.86)))
        display = face == r"resource\ui\spire_serif.ttf"
        fnt = font_cache.get((px, display))
        if fnt is None:
            path = STUDIO_DIR.parents[1] / "map/resource/ui/spire_serif.ttf"
            fnt = ImageFont.truetype(str(path), px) if display else load_font(px)
            font_cache[px, display] = fnt
        return fnt

    # Authentic 3-layer War3 compositing: LowerLevelFrame -> Native ConsoleUI -> GameUI
    lower_frames = [f for f in frames if f.get("layer") == "lower"]
    game_frames = [f for f in frames if f.get("layer") != "lower"]

    _render_frame_list(canvas, lower_frames, ui_box, resolver, cw, ch, get_font)

    if native_hud:
        native_hidden = bool((snapshot.get("meta") or {}).get("nativeInterfaceHidden"))
        _draw_native_hud(canvas, snapshot.get("nativeFrames") or [], ui_box, resolver=resolver, native_hidden=native_hidden)

    # Draw subtle glowing hero markers beneath bound overhead HP bars for realistic preview
    bound_bars = [f for f in frames if f.get("effectiveVisible") and f.get("boundToUnit")]
    if bound_bars:
        hero_overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(hero_overlay)
        for bf in bound_bars:
            bx, by, bw, bh = _war3_to_px(bf["rect"], ui_box)
            cx = bx + bw // 2
            cy = by + bh + 18
            hdraw.ellipse([cx - 20, cy - 9, cx + 20, cy + 9], outline=(74, 222, 128, 210), width=2)
            hdraw.ellipse([cx - 9, cy - 16, cx + 9, cy + 2], fill=(56, 189, 248, 175), outline=(255, 209, 102, 220), width=2)
        canvas.alpha_composite(hero_overlay)

    _render_frame_list(canvas, game_frames, ui_box, resolver, cw, ch, get_font)

    if debug_audit:
        issue_list = issues if issues is not None else audit_snapshot(snapshot)
        by_id = {int(f["id"]): f for f in frames}
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        tag_font = load_font(11)
        for iss in issue_list:
            f = by_id.get(int(iss.get("frameId", -1)))
            if not f:
                continue
            px, py, pw, ph = _war3_to_px(f["rect"], ui_box)
            col = (248, 113, 113, 240) if iss["severity"] == "error" else (251, 146, 60, 230)
            draw.rectangle([px, py, px + pw, py + ph], outline=col, width=2)
            draw.rectangle([px, max(0, py - 15), min(cw, px + 115), py], fill=(20, 12, 14, 210))
            draw.text((px + 3, max(0, py - 14)), iss["code"], fill=col, font=tag_font)
        canvas.alpha_composite(overlay)

    return canvas


def render_snapshot_to_png_bytes(
    snapshot: Dict[str, Any],
    resolver: BlpResolver,
    **kwargs: Any,
) -> bytes:
    img = render_snapshot_to_image(snapshot, resolver, **kwargs)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Render War3 Lua UI scenes to PNG and audit layout.")
    parser.add_argument(
        "--scenes",
        default="lobby,combat,combat_coop4,unit_target,draft,portals,equip,bonds,skills,shop,event,talents,meta,victory,tactics,field_event,final_boss,remi_boss",
        help="Comma-separated scene IDs to render",
    )
    parser.add_argument("--hero", default=None, help="Optional hero ID override (e.g. H001, H003, H008)")
    parser.add_argument("--aspect", choices=("4:3", "16:9", "16:9-stretch", "16:9-fit"), default="4:3")
    parser.add_argument("--native-hud", action="store_true", help="Overlay War3 native bottom/top HUD guides")
    parser.add_argument("--no-native-hud", action="store_true", help="Hide native HUD reference guides")
    parser.add_argument("--bg", default=None, help="Optional background screenshot image path")
    parser.add_argument("--debug-audit", action="store_true", help="Highlight layout audit warnings on PNG")
    parser.add_argument("--out", required=True, help="Output directory for PNGs and audit_report.json")
    parser.add_argument("--json-report", action="store_true", help="Write audit_report.json (enabled by default)")
    args = parser.parse_args(argv)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    native_hud = not args.no_native_hud if (args.native_hud or args.no_native_hud) else True
    bg_path = Path(args.bg) if args.bg else None
    scenes = [s.strip() for s in args.scenes.split(",") if s.strip()]

    resolver = BlpResolver()
    client = SandboxClient()
    report: Dict[str, Any] = {"aspect": args.aspect, "scenes": {}}
    total_errors = 0
    total_warnings = 0

    try:
        for sc in scenes:
            snap = client.set_scene(sc, hero_id=args.hero)
            issues = audit_snapshot(snap)
            errs = [x for x in issues if x["severity"] == "error"]
            warns = [x for x in issues if x["severity"] == "warning"]
            total_errors += len(errs)
            total_warnings += len(warns)

            img = render_snapshot_to_image(
                snap,
                resolver,
                aspect=args.aspect,
                native_hud=native_hud,
                bg_path=bg_path,
                debug_audit=args.debug_audit,
                issues=issues,
            )
            png_path = out_dir / f"{sc}.png"
            img.save(png_path, format="PNG")

            lua_errs = snap.get("meta", {}).get("luaErrors") or []
            vis_count = sum(1 for f in (snap.get("frames") or []) if f.get("effectiveVisible"))
            report["scenes"][sc] = {
                "png": str(png_path),
                "visibleFrames": vis_count,
                "luaErrors": lua_errs,
                "issueCount": len(issues),
                "errors": len(errs),
                "warnings": len(warns),
                "issues": issues,
            }
            print(
                f"[render] {sc:14s} -> {png_path.name:18s} "
                f"vis={vis_count:3d} luaErr={len(lua_errs)} auditErr={len(errs)} auditWarn={len(warns)}"
            )
    finally:
        client.close()

    report_path = out_dir / "audit_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[summary] rendered {len(scenes)} scenes -> {out_dir} (errors={total_errors}, warnings={total_warnings})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
