"""Review exported geometry, motion timing and VFX layers without writing map assets."""
import argparse
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw
import render_preview as studio
from skill_replay import SkillReplayClient
from software_eval import sample_quat


def face_section(geoset, z):
    """Intersect the selected bind mesh with a horizontal plane. +Y is lateral."""
    vertices = list(struct.iter_unpack("<fff", geoset["_vertsBytes"]))
    points = []
    for i, j, k in struct.iter_unpack("<HHH", geoset["_indicesBytes"]):
        for a, b in ((i, j), (j, k), (k, i)):
            x, y, h = vertices[a]
            u, v, w = vertices[b]
            if h == z:
                points.append((x, y))
            elif min(h, w) < z < max(h, w):
                f = (z - h) / (w - h)
                points.append((x + f * (u - x), y + f * (v - y)))
    if not points:
        raise ValueError(f"No face triangles at Z={z}. Check geoset and bind pose.")
    xs, ys = zip(*points)
    return dict(z=z, width=max(ys)-min(ys), minY=min(ys), maxY=max(ys), frontX=max(xs))


def motion_peaks(model, bounds, step=20):
    """Fastest sampled local rotation interval per bone, in clip-relative ms."""
    start, end = bounds
    result = {}
    for bone in model["bones"]:
        track = bone.get("rot")
        if not track:
            continue
        peak = 0
        last = None
        for t in [*range(start, end, step), end]:
            q = sample_quat(track, t, model["globalSeqs"], bounds)
            if last is not None:
                dot = abs(sum(a*b for a, b in zip(q, last))) / (math.hypot(*q)*math.hypot(*last))
                speed = math.degrees(2 * math.acos(min(1, dot))) * 1000 / (t - prev)
                if speed > max(peak, .01):
                    result[bone["name"]] = dict(ms=[prev-start, t-start], degPerSec=round(speed, 2))
                    peak = speed
            last, prev = q, t
    return result


def sheet(rows):
    width = max(im.width for _, im in rows)
    out = Image.new("RGB", (width, sum(im.height + 30 for _, im in rows)), "#101725")
    draw = ImageDraw.Draw(out)
    y = 0
    for label, image in rows:
        draw.text((9, y+4), label, fill="#bceadf", font=studio._load_font(16))
        out.paste(image, (0, y+30))
        y += image.height + 30
    return out


def character(args, cache):
    model = studio.parse_mdx_file(args.root / args.model, args.root)
    seq = next((s for s in model["seqs"] if s["name"] == args.clip), None)
    if not seq:
        raise ValueError("Select --clip from " + ", ".join(s["name"] for s in model["seqs"]))
    start, end = bounds = (seq["start"], seq["end"])
    times = args.times or [round((end-start)*i/5) for i in range(6)]
    if not 1 <= len(times) <= 12 or sorted(set(times)) != times or min(times) < 0 or max(times) > end-start:
        raise ValueError(f"Use 1–12 increasing timestamps within 0..{end-start} ms")
    report = dict(model=args.model, clip=args.clip, times=times, peaks=motion_peaks(model, bounds))
    report["geosets"] = [
        dict(id=g["id"], z=[g["minExtent"][2], g["maxExtent"][2]],
             textures=[model["textures"][l["textureId"]]["path"]
                       for l in model["materials"][g["materialId"]]["layers"]
                       if 0 <= l.get("textureId", -1) < len(model["textures"])])
        for g in model["geosets"]
    ]
    rows = []
    if args.face is not None:
        geo = next((g for g in model["geosets"] if g["id"] == args.face), None)
        if not geo or not args.levels or not args.center or not args.span > 0:
            raise ValueError("Face review requires a valid --face id, --levels, --center and positive --span")
        sections = [face_section(geo, z) for z in args.levels]
        report.update(face=args.face, sections=sections, center=args.center, span=args.span)
        stand = next((s for s in model["seqs"] if s["name"].lower() == "stand"), None)
        if not stand:
            raise ValueError("Need a Stand sequence for face review")
        for label, target in [("Face only", dict(model, geosets=[geo], emitters=[], ribbons=[])),
                              ("Full head", model)]:
            strip = Image.new("RGB", (4*240, 240))
            for i, yaw in enumerate((0, 40, 90, -40)):
                a = math.radians(yaw)
                eye = [c + 8*args.span*d for c, d in zip(args.center, (math.cos(a), math.sin(a), 0))]
                camera = dict(position=eye, target=args.center, fovDeg=7.15, nearClip=.5, farClip=20*args.span)
                im = studio.render_model_frame(dict(target, cameras=[camera]), cache, stand["start"],
                        seq_range=(stand["start"], stand["end"]), width=240, height=240, camera_preset="cams")
                strip.paste(im, (240*i, 0))
            rows.append((label + "   /   Stand    0°, 40°, 90°, -40°", strip))
    for preset in ("side", "combat"):
        strip = Image.new("RGB", (180*len(times), 180))
        for i, t in enumerate(times):
            im = studio.render_model_frame(model, cache, start+t, seq_range=bounds,
                                           width=180, height=180, camera_preset=preset)
            strip.paste(im, (180*i, 0))
        rows.append((f"{args.clip} · {preset} · ms   " + "   ".join(map(str, times)), strip))
    return report, sheet(rows)


def isolate(model, layer):
    """Keep node ids, texture indices, emitter seeds and the original animation clock."""
    if layer == "particles":
        return dict(model, geosets=[], ribbons=[])
    if layer == "ribbons":
        return dict(model, geosets=[], emitters=[])
    if layer not in ("base", "glow"):
        raise ValueError(layer)
    materials = [dict(mat, layers=[entry for entry in mat["layers"]
                 if (entry["filterMode"] in (3, 4)) == (layer == "glow")])
                 for mat in model["materials"]]
    return dict(model, materials=materials, emitters=[], ribbons=[])


def effects(args, cache):
    hero, slot = args.skill.split(":", 1)
    client = SkillReplayClient(args.root)
    try:
        rec = client.record_skill(hero, slot, terrain_mode=args.terrain, dummy_mode=args.dummy,
                                  target_x=args.target[0], target_y=args.target[1])
    finally:
        client.close()
    paths = sorted({e["modelPath"].replace(chr(92), "/").lstrip("/")
                    for frame in rec["frames"] for e in frame["effects"]})
    missing = [p for p in paths if not (args.root / p).is_file()]
    for path in args.solo:
        if path not in paths or path in missing:
            raise ValueError(f"Cannot isolate {path}. Recorded effects: {paths}, missing: {missing}")
    rows = []

    def add(label, select=None):
        image = studio.render_skill_storyboard(rec, args.root, cache, cell=200, ground=args.ground,
                                               guides=False, effect_filter=select)
        rows.append((label, image))

    for layer, label in (("base", "Base mesh · non-additive"), ("glow", "Glow mesh · FM 3 / 4"),
                         ("particles", "PRE2 · particles"), ("ribbons", "RIBB · trails")):
        add(label, lambda path, model: isolate(model, layer))
    for solo in args.solo:
        add(solo, lambda path, model: model if path == solo else None)
    add("Combined · all available models")
    report = dict(skill=args.skill, terrain=args.terrain, dummy=args.dummy, ground=args.ground,
                  target=args.target, models=paths, missing=missing, solo=args.solo,
                  errors=rec["audit"]["errors"], warnings=rec["audit"]["warnings"])
    print(json.dumps(report, ensure_ascii=False))
    return report, sheet(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=studio.REPO_ROOT / "map/resource")
    parser.add_argument("--out", type=Path, required=True, help="Review output directory")
    modes = parser.add_subparsers(dest="mode", required=True)
    hero = modes.add_parser("hero")
    hero.add_argument("model")
    hero.add_argument("--clip", default="Spell")
    hero.add_argument("--times", type=int, nargs="+", help="Clip-relative milliseconds")
    hero.add_argument("--face", type=int, help="Bind-pose facial skin geoset id")
    hero.add_argument("--center", type=float, nargs=3)
    hero.add_argument("--span", type=float, default=30)
    hero.add_argument("--levels", type=float, nargs="+", help="Horizontal sections at bind-pose Z")
    fx = modes.add_parser("fx")
    fx.add_argument("skill", help="Hero:slot, e.g. H007:q")
    fx.add_argument("--terrain", choices=["flat", "slope"], default="slope")
    fx.add_argument("--dummy", choices=["single", "pack"], default="pack")
    fx.add_argument("--target", type=float, nargs=2, default=[480, 220])
    fx.add_argument("--ground", choices=["slate", "grass"], default="slate")
    fx.add_argument("--solo", action="append", default=[], help="Exact recorded MDX path, repeatable")
    args = parser.parse_args()
    args.root = args.root.resolve()
    if args.mode == "hero" and args.face is None and (args.center or args.levels):
        parser.error("Specify --face for face review")
    review = character if args.mode == "hero" else effects
    report, image = review(args, studio.BlpCache(args.root))
    args.out.mkdir(parents=True, exist_ok=True)
    image.save(args.out / "review.png")
    text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)
    (args.out / "review.json").write_text(text + "\n", encoding="utf-8")
    print(args.out / "review.png", args.out / "review.json")
    if report.get("errors"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
