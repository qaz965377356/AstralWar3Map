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
from . import grove, landmarks, navigation, packing, render
from .terrain import check, compile_terrain, number, slopes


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
        lite_triangles = number(budget.get("liteTriangles", 1850), 1)
        for key, target, field in (("peak", 34, "peak_props"), ("triangles", lite_triangles, "peak_triangles")):
            limit = max(target, placed[field])
            budget[key] = min(limit, budget.get(key, limit))
    return result


def compile_scene(bp):
    if bp.get("format") == "rpg-v1":
        check(type(bp.get("compact",False)) is bool, "compact 必须为布尔值")
        packing.limit(bp, "zipKiB")
        limit = packing.limit(bp, "assetsKiB")
        t = compile_terrain(bp)
        report = navigation.inspect(t)
        if bp.get("compact") or limit:
            # Measure the actual compressed BLP and selected MDX once per scene.
            t["delivery_assets"] = resource_files(t)
            report["assets"] = packing.stats(t["delivery_assets"])
            try:
                packing.check_size(bp, "assetsKiB", report["assets"]["total_bytes"])
            except ValueError as exc:
                report["issues"].append(str(exc))
        return t, report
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


def resource_files(t):
    files = grove.assets(t)
    compact = t["blueprint"].get("compact")
    mini = render.map_image(t, "minimap" if compact else "terrain", 512).resize((256, 256), Image.Resampling.LANCZOS)
    files["resource/war3mapMap.blp"] = packing.checked_jpeg(mini, 45 if compact else 93)
    return files


def native_files(t):
    """Produce a terrain-only overlay. Never replace player/scenario metadata."""
    files = {"map/war3map."+ext: getattr(base, "encode_"+ext)(t)
             for ext in ("w3e", "wpm", "doo", "w3r")}
    files["map/war3map.shd"] = render.shadows(t)
    files.update(t["delivery_assets"] if "delivery_assets" in t else resource_files(t))
    if "assetsKiB" in t["blueprint"].get("budget", {}):
        packing.check_size(t["blueprint"], "assetsKiB", packing.stats(files)["total_bytes"])
    files.update(landmarks.files(t["buildings"]))
    blight = landmarks.blight_jass(t)
    if blight:
        files["TerrainBlight.j"] = blight.encode("ascii")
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
    if t["blueprint"].get("format") == "rpg-v1":
        yield "overview.png", png(render.map_image(t, "overview", 1600))
    yield "perspective.png", png(render.perspective(t))


def terrain_archive(t, report, native):
    bp = t["blueprint"]
    check(not report["issues"], "请先修复地形检查问题")
    files = {**native, "blueprint.json":as_json(bp), "report.json":as_json(report)}
    if not bp.get("compact"):
        files.update(previews(t))
    return packing.archive(files, bp)


def walk_archive(t, report, native):
    """One copy of the runtime assets, plus editable sidecars outside the packer's root."""
    from .sandbox import source_files
    bp = t["blueprint"]
    check(not report["issues"], "请先修复地形检查问题")
    source, _ = source_files(t, native)
    files = {"TerrainWalk/"+key:value for key,value in source.items()}
    if bp.get("compact"):
        files.update({key:data for key,data in native.items() if not key.startswith(("map/","resource/"))})
        files["blueprint.json"] = as_json(bp)
        files["report.json"] = as_json(report)
        cameras = " ".join("-"+key for key in ["home",*bp.get("views",{})])
        files["README.txt"] = (
            f"{bp['name']} · 地形工坊单人试玩源工程\r\n"
            "用地形工坊打开 blueprint.json 继续编辑。资源体积见 report.json 的 assets。\r\n"
            "解压后保留隐藏文件 .w3x，在 Windows 使用 w3x2lni 的 obj 模式打包 TerrainWalk 子目录。\r\n"
            "源工程不能直接当作游戏地图加载。地图和资源仅在 TerrainWalk/map 与 TerrainWalk/resource 中各存一份。\r\n"
            "移植时核对物编 ID 并合并导入表，勿整包覆盖已有地图。\r\n"
            f"试玩镜头命令　{cameras}\r\n").encode("utf-8-sig")
    return packing.archive(files,bp)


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
        images = dict(previews(t))
        write_files(out, {**images, "report.json": as_json(report)})
        print(f"[OK] {len(images)} 张预览与 report.json：{out}")
    if report["issues"]:
        print("[FAIL] " + "\n".join(report["issues"]), file=sys.stderr)
        return 1
    if layered:
        if "assets" in report:
            stats = report["assets"]
            print(f"[OK] 资源 {stats['total_bytes']/1024:.1f} KiB，"
                  f"MDX {stats['model_bytes']/1024:.1f} KiB，BLP {stats['texture_bytes']/1024:.1f} KiB")
        if args.bake or (args.verify_only and (args.out or bp.get("compact"))):
            files = native_files(t)
            exports = {}
            if bp.get("compact"):
                exports["Terrain.zip"] = terrain_archive(t,report,files)
            if args.sandbox_source:
                exports["TerrainWalk-source.zip"] = walk_archive(t,report,files)
            if args.bake:
                write_files(out, {**files, **exports, "report.json": as_json(report), "blueprint.json": as_json(bp)})
            if args.out:
                verify_files(out, {**files, **exports})
            for name,data in exports.items():
                print(f"[OK] {out/name if args.out else name} 逐项回读通过，{len(data)/1024:.1f} KiB")
            if args.sandbox:
                from .sandbox import pack
                write_files(out, {"TerrainWalk.w3x": pack(t, files)})
                print("[OK] TerrainWalk.w3x HM3W + MPQ verified")
            if args.out:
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
