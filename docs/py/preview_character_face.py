"""Repeatable head close-ups from a packaged-format model, independent of portrait zoom."""
import argparse
from math import sin, cos, radians
from pathlib import Path

from PIL import Image, ImageDraw
import sys

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT/"map/resource"
sys.path.insert(0, str(ROOT/"tools/vfx_studio"))
import render_preview as studio


def roster(output, tile=184):
    """Show each actual portrait alongside the matching unit at two action phases."""
    cache = studio.BlpCache(RES)
    paths = sorted(RES.rglob("*_Portrait.mdx"))
    if not paths:
        raise ValueError("No portrait models found")
    sheet = Image.new("RGB", (tile*6+12, ((len(paths)+1)//2)*(tile+36)), "#171329")
    draw = ImageDraw.Draw(sheet)
    for i, path in enumerate(paths):
        name = path.stem.removesuffix("_Portrait")
        unit = studio.parse_mdx_file(path.with_name(name+".mdx"), RES)
        portrait = studio.parse_mdx_file(path, RES)
        spells = {s["name"] for s in unit["seqs"]}
        spell = next(k for k in ("Spell Channel", "Spell Slam", "Spell") if k in spells)
        x, y = i%2*(3*tile+12), i//2*(tile+36)
        for j, (model, key, preset, phase) in enumerate([
                (portrait,"Portrait","cams",.02), (unit,"Stand","front",.02),
                (unit,spell,"combat",.4)]):
            seq = next(s for s in model["seqs"] if s["name"] == key)
            a, b = seq["start"], seq["end"]
            im = studio.render_model_frame(model, cache, a+(b-a)*phase, seq_range=(a,b),
                                           width=tile*2, height=tile*2, ground="slate", camera_preset=preset)
            sheet.paste(im.resize((tile,tile), Image.Resampling.LANCZOS), (x+j*tile,y))
        draw.text((x+10,y+tile+4), name+"     /     "+spell, font=studio._load_font(17),fill="#eadeff")
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


def contact(model, center, span, output, tile=360):
    cache = studio.BlpCache(RES)
    unit = studio.parse_mdx_file(model, RES)
    portrait = studio.parse_mdx_file(model.with_name(model.stem+"_Portrait.mdx"), RES)
    sheet = Image.new("RGB", (tile*3, (tile+40)*2), "#171329")
    draw = ImageDraw.Draw(sheet)
    for i, (label, yaw, pitch, phase) in enumerate([
            ("正面", 0, 0, 0), ("左转", 42, 0, 0), ("侧面", 90, 0, 0),
            ("右转", -42, 0, 0), ("俯视", -15, 33, 0), ("头像 · 4∶5", 0, 0, .02)]):
        is_cam = i == 5
        m = portrait if is_cam else unit
        if not is_cam:
            a, b = radians(yaw), radians(pitch)
            axis = (cos(a)*cos(b), sin(a)*cos(b), sin(b))
            eye = tuple(c+8*span*d for c, d in zip(center, axis))
            m["cameras"] = [dict(position=eye, target=center, fovDeg=7.15,
                                 nearClip=.01*span, farClip=20*span)]
        key = "Portrait" if is_cam else "Stand"
        seq = next(s for s in m["seqs"] if s["name"].lower()==key.lower())
        a, b = seq["start"], seq["end"]
        w = tile*4//5 if is_cam else tile
        im = studio.render_model_frame(m, cache, a+(b-a)*phase, seq_range=(a,b),
                                       width=w*2, height=tile*2, ground="slate", camera_preset="cams")
        x, y = i%3*tile, i//3*(tile+40)
        sheet.paste(im.resize((w,tile), Image.Resampling.LANCZOS), (x+(tile-w)//2,y))
        draw.text((x+15,y+tile+4), label, font=studio._load_font(20), fill="#eadeff")
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path("astra/models/AstraDragon.mdx"),
                        help="Path under map/resource, or absolute MDX path")
    parser.add_argument("--center", type=float, nargs=3, default=(0,0,106))
    parser.add_argument("--span", type=float, default=29, help="Height of close-up in model units")
    parser.add_argument("--roster", action="store_true", help="Compare all unit/portrait pairs")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    cache = ROOT/"tools/vfx_toolkit/cache"
    if args.roster:
        roster(args.out or cache/"roster.png")
    else:
        contact(RES/args.model, args.center, args.span, args.out or cache/"face.png")
