"""Read-only previews and isolated native terrain bundles."""
from __future__ import annotations

from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image

import spire_terrain_baker as base
from . import grove, landmarks, navigation, render
from .terrain import check, compile_terrain, slopes


def quality_profile(bp, lite):
    """Return a baked-in profile. Reloading the exported JSON reproduces it as-is."""
    result = deepcopy(bp)
    result["shadows"] = "off"
    if lite and result.get("quality") != "lite":
        result["quality"] = "lite"
        for layer in result["layers"]:
            if layer["op"] != "scatter":
                continue
            if "limit" in layer:
                layer["limit"] = round(layer["limit"]*.58)
            else:
                layer["density"] = layer.get("density", 1)*.58
        budget = result.setdefault("budget", {})
        # A castle cannot be simplified by thinning trees. Leave the manual
        # placement cost intact and restrict only the remaining scatter budget.
        fixed = {**result, "layers": [l for l in result["layers"] if l["op"] != "scatter"]}
        placed = navigation.inspect(compile_terrain(fixed))
        for key, target, field in (("peak", 34, "peak_props"), ("triangles", 1850, "peak_triangles")):
            limit = max(target, placed[field])
            budget[key] = min(limit, budget.get(key, limit))
    return result


def compile_scene(bp):
    if bp.get("format") == "rpg-v1":
        t = compile_terrain(bp)
        return t, navigation.inspect(t)
    check("rooms" in bp and "format" not in bp, "需要 rpg-v1 蓝图或原版房间蓝图")
    t = base.build_terrain(bp)
    if bp.get("art") == "astral_court":
        import build_court_preview as court
        check(bp == json.loads(base.BLUEPRINT_PATH.read_text(encoding="utf-8")), "专用星庭布局仅支持原版蓝图")
        court.decorate(t)
    z = (np.asarray(t["gh"], float)-8192)/4 + (np.asarray(t["layer"], float)-2)*128
    t.update(elevation=z, slope=slopes(z))
    return t, dict(name=bp["name"], cells=t["mx"]-1, height=[float(z.min()), float(z.max())],
                   props=len(t["doodads"]), regions=len(t["regions"]), issues=[])


def native_files(t):
    """Produce a terrain-only overlay. Never replace player/scenario metadata."""
    import war3_art_lib
    files = {"map/war3map."+ext: getattr(base, "encode_"+ext)(t)
             for ext in ("w3e", "wpm", "doo", "w3r")}
    files["map/war3map.shd"] = render.shadows(t)
    files.update(grove.assets(t))
    files.update(landmarks.files(t["buildings"]))
    blight = landmarks.blight_jass(t)
    if blight:
        files["TerrainBlight.j"] = blight.encode("ascii")
    mini = render.map_image(t, size=512).resize((256, 256), Image.Resampling.LANCZOS)
    blp = war3_art_lib.encode_blp1_jpeg(mini, quality=93)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)/"war3mapMap.blp"
        p.write_bytes(blp)
        war3_art_lib.decode_and_verify_blp1(p, mini)
    files["resource/war3mapMap.blp"] = blp
    cells = t["mx"]-1
    half = cells*64 - t["blueprint"]["grid"].get("margin", 512)
    fragment = (f"[镜头]\n镜头范围 = {{{-half}, {-half}, {half}, {half}, {-half}, {half}, {half}, {-half}}}\n"
                f"\n[地形]\n地图宽度 = {cells}\n地图长度 = {cells}\n地形类型 = \"L\"\n")
    files["w3i-terrain.ini"] = fragment.encode("utf-8")
    return files


def as_json(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode("utf-8")


def png(image):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def previews(t):
    for mode in ("terrain", "height", "slope", "pathing"):
        yield mode+".png", png(render.map_image(t, mode))
    yield "perspective.png", png(render.perspective(t))


def destination(out, name):
    path = (out/name).resolve()
    check(out in path.parents and not path.is_relative_to((base.ROOT/"map").resolve()),
          f"输出必须在独立目录内，禁止写入正式地图：{path}")
    return path


def write_files(out, files):
    targets = [(destination(out, k), data) for k, data in files.items()]
    for path, data in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            temp.write(data)
        try:
            Path(temp.name).replace(path)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def verify_files(out, files):
    for name, expected in files.items():
        path = destination(out, name)
        check(path.is_file() and path.read_bytes() == expected, f"回读与当前蓝图不一致：{path}")


def run(bp, args):
    layered = bp.get("format") == "rpg-v1"
    if args.bake:
        check(layered and args.out, "独立烘焙需要 rpg-v1 和 --out；更新正式星庭请单独使用 --bake")
    out = (args.out or base.ROOT/"build/terrain/preview").resolve()
    t, report = compile_scene(bp)
    if args.probe:
        print(json.dumps(navigation.probe(t, *args.probe), ensure_ascii=False))
    if args.preview:
        write_files(out, {**dict(previews(t)), "report.json": as_json(report)})
        print(f"[OK] 5 张预览与 report.json：{out}")
    if report["issues"]:
        print("[FAIL] " + "\n".join(report["issues"]), file=sys.stderr)
        return 1
    if layered:
        if args.bake or (args.verify_only and args.out):
            files = native_files(t)
            if args.bake:
                write_files(out, {**files, "report.json": as_json(report), "blueprint.json": as_json(bp)})
            verify_files(out, files)
            if args.sandbox:
                from .sandbox import pack
                write_files(out, {"TerrainWalk.w3x": pack(t, files)})
                print("[OK] TerrainWalk.w3x HM3W + MPQ verified")
            print(f"[OK] 地形、通行、装饰、区域、阴影、小地图和尺寸片段逐字节回读通过：{out}")
        if args.bake or args.verify_only or args.preview:
            print(f"[OK] {report['cells']}x{report['cells']} | 高度 {report['height']} | 通行 {report['walkable_pct']}% | "
                  f"{report['props']} 个装饰 | {report['regions']} 个区域 | {len(report['routes'])} 条约束通过")
            print(f"[OK] 3072x2304 窗口峰值 {report['peak_props']} 个摆件、{report['peak_triangles']} 个三角面")
    elif args.verify_only:
        check(bp == json.loads(base.BLUEPRINT_PATH.read_text(encoding="utf-8")), "仅支持审计正式房间蓝图")
        errors = base.audit_terrain(bp)
        check(not errors, "\n".join(errors))
        print("[OK] 正式地图地形审计通过")
    return 0
