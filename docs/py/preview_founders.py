"""Locked cameras and posed ATCH coordinates read from the exported models."""

import argparse
from math import cos, sin, radians
from pathlib import Path
import json

import numpy as np
from PIL import Image, ImageDraw
from build_founders import FORMS, ROOT
import render_preview as studio
from software_eval import eval_node_matrices

MODELS = {i: f"{f.folder}/models/{f.name}" for i, f in FORMS.items()}
MODELS[7] = "ranger/models/WindKestrel"


def frame(model, cache, clip, t, yaw, pitch, w, scale):
    seq = next(s for s in model["seqs"] if s["name"] == clip)
    if clip != "Portrait":
        a, b = radians(yaw), radians(pitch)
        focus = (
            (24 if "Wyrm" in model["sourcePath"] else -44, 0, 25)
            if clip == "Death"
            else (0, 0, 63)
        )
        if clip.startswith(("Attack", "Spell")) and "Wyrm" not in model["sourcePath"]:
            focus = (20, 0, 65)
        distance = (
            2060
            if clip.startswith(("Attack", "Spell"))
            or "Wyrm" in str(model["sourcePath"])
            else 1760
        )
        eye = tuple(
            x + distance / scale * d
            for x, d in zip(focus, (cos(a) * cos(b), sin(a) * cos(b), sin(b)))
        )
        model["cameras"] = [
            dict(position=eye, target=focus, fovDeg=7.15, nearClip=1, farClip=3000)
        ]
    return studio.render_model_frame(
        model,
        cache,
        seq["start"] + t,
        seq_range=(seq["start"], seq["end"]),
        width=w * 2,
        height=w * 2,
        camera_preset="cams",
    ).resize((w, w), Image.Resampling.LANCZOS)


def record(m, scale):
    data = {"usca": scale, "bind": {}, "posed": {}}
    for a in m["attachments"]:
        data["bind"][a["name"]] = [m["nodesById"][a["parentId"]]["name"], a["pivot"]]
    for seq in m["seqs"]:
        n = seq["name"]
        if not n.startswith(("Stand", "Attack", "Spell")):
            continue
        for t in [0] if n.startswith("Stand") else [220, 285]:
            mats = eval_node_matrices(m, seq["start"] + t, (seq["start"], seq["end"]))
            data["posed"][f"{n} +{t}ms"] = {
                a["name"]: np.round(
                    (mats[a["parentId"]] @ np.r_[a["pivot"], 1])[:3] * scale, 2
                ).tolist()
                for a in m["attachments"]
            }
    return data


def render(root, out, before, w):
    out.mkdir(parents=True, exist_ok=True)
    cache = studio.BlpCache(root)
    old = studio.BlpCache(before) if before else None
    actors = {}
    views = [
        ("Stand", 0, 0, 2),
        ("Stand", 0, 90, 2),
        ("Stand", 0, 180, 2),
        ("Stand", 0, -35, 56),
        ("Walk", 80, 90, 5),
        ("Walk", 310, 90, 5),
        ("Attack - 1", 120, -65, 6),
        ("Attack - 1", 220, -65, 6),
        ("Attack - 1", 285, -65, 6),
        ("Attack - 1", 590, -65, 6),
        ("Attack - 2", 285, 32, 56),
        ("Spell", 220, -45, 8),
        ("Spell Slam", 220, 44, 56),
        ("Spell Channel", 220, -28, 56),
        ("Death", 740, 85, 46),
        ("Portrait", 0, 0, 0),
    ]
    comparison = Image.new("RGB", (6 * w, 6 * (w + 32)), "#101424")

    def tile(page, x, y, label, model, source, view):
        page.paste(frame(model, source, *view, w, scale), (x * w, y * (w + 32) + 32))
        ImageDraw.Draw(page).text(
            (x * w + 8, y * (w + 32) + 4),
            label,
            font=studio._load_font(15),
            fill="#ffd790",
        )

    for j, (h, path) in enumerate(sorted(MODELS.items())):
        key = f"H{h:03d}"
        scale = 1.22 if h in (1, 4) else 1.15
        model, portrait = [
            studio.parse_mdx_file(root / (path + s + ".mdx"), root)
            for s in ("", "_Portrait")
        ]
        actors[key] = record(model, scale)
        sheet = Image.new("RGB", (4 * w, 4 * (w + 32)), "#101424")
        for i, view in enumerate(views):
            if h == 7 and i == 12:
                view = ("Attack - 1", 308, -65, 6)
            if h == 7 and i == 6:
                view = ("Attack - 1", 263, -65, 6)
            label = f"{key}  {view[0]}  {view[1]}"
            tile(
                sheet, i % 4, i // 4, label, portrait if i == 15 else model, cache, view
            )
        sheet.save(out / (key + ".png"))
        if before:
            original = studio.parse_mdx_file(before / (path + ".mdx"), before)
            for i, view in enumerate([("Stand", 0, -30, 4), views[3], views[13]]):
                for b in (0, 1):
                    tile(
                        comparison,
                        i * 2 + b,
                        j,
                        f"{key}   {'新版' if b else '原版'}   {view[0]}",
                        model if b else original,
                        cache if b else old,
                        view,
                    )
    if before:
        comparison.save(out / "Comparison.png")
    (out / "sockets.json").write_text(
        json.dumps(actors, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT / "map/resource")
    parser.add_argument("--before", type=Path)
    parser.add_argument(
        "--out", type=Path, default=ROOT / "docs/art/legacy_heroes/models"
    )
    parser.add_argument("--cell", type=int, default=256)
    args = parser.parse_args()
    render(args.root, args.out, args.before, args.cell)
