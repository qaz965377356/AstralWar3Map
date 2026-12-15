"""Decide how to start a terrain study, and compare it with a fixed camera.

The host supplies its *live* inventory. Python cannot infer the current model's
permissions from a model name, an API key or an image already on the disk.
Only the host may invoke a generator. No reference pixels enter the map.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]/"docs/py"), str(HERE.parent)]

from terrain_studio import grove, pipeline
from terrain_studio.terrain import check, number, pair, sample


def preflight(inventory):
    """Select a candidate route, never claim generation before inspecting the output."""
    check(isinstance(inventory, dict), "需传入本次会话的能力清单")
    tools = inventory.get("tools", [])
    check(isinstance(tools, list), "tools 应为数组")
    can_view = inventory.get("can_view_images") is True
    candidates = []
    for tool in tools:
        if not isinstance(tool, dict) or tool.get("callable") is not True:
            continue
        name = tool.get("name")
        if not isinstance(name, str) or not name:
            continue
        if name == "view_image":
            can_view = True
        if tool.get("image_generation") is True or (
                name in ("image_gen__imagegen", "image_gen.imagegen") and "image_generation" not in tool):
            candidates.append(name)
    if can_view and inventory.get("has_reference") is True:
        return {"route":"reference"}
    if can_view and candidates and inventory.get("generation_failed") is not True:
        return {"route":"try_generation", "tool":candidates[0], "fallback":"blockout"}
    return {"route":"blockout"}


def camera(t):
    spec = t["blueprint"].get("concept", {})
    check(isinstance(spec, dict), "concept 应为镜头配置")
    center = pair(spec.get("center", [0,0]))
    check(max(map(abs, center)) < -t["ox"], "概念镜头中心越界")
    span = number(spec.get("span", -2*t["ox"]*1.08), 320, -4*t["ox"])
    pitch = number(spec.get("pitch", 69), 25, 90)
    return center, span, pitch


def frame(t, width=1254, aa=1, blockout=False, game=None):
    from terrain_studio import render_districts as rd
    center, span, pitch = camera(t)
    check(type(width) is int and 128 <= width <= 4096 and aa in (1,2,3)
          and width*aa <= 4096, "取景宽度或超采样过大")
    if blockout:
        # Hide props in this view only. Never overwrite the production DOO / WPM.
        t = dict(t, doodads=[], buildings=[])
    props = grove.objects(t)
    if all(grove.bundled(p["id"]) for p in props):
        game = None  # match the study palette even on a machine with game data
    check(not game or set(t["ground_tiles"]) <= rd.TILES.keys(), "该组合暂不支持原生地砖")
    models, textures = rd.prepare(game, props, t["ground_tiles"], t["blueprint"].get("quality")=="lite",
                                  t["blueprint"].get("compact",False))
    image = rd.render(t, models, textures, center, span, width*aa, pitch, whole=True)
    image.thumbnail((width,width), Image.Resampling.LANCZOS)
    return image


def reference_info(path):
    with Image.open(path) as img:
        check(img.width == img.height, "当前概念镜头为正方形，请提供方形参考图")
        img.load()
        return dict(side=img.width, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def landmarks(t):
    """Reference points are marked by the artist. Project actual compiled placements."""
    from terrain_studio import render_districts as rd
    view = t["blueprint"].get("concept", {})
    center, span, pitch = camera(t)
    size = number(view.get("referenceSize", 1), 1)
    project = rd.projection(t, center, span, size, pitch, True)
    records = []
    for target in view.get("targets", []):
        ref = pair(target["pixel"])
        check(min(ref) >= 0 and max(ref) <= size, "参考点超出画幅")
        if "kind" in target:
            options = sorted((d for d in grove.objects(t) if d["id"] == target["kind"]),
                             key=lambda d:(d["x"], d["y"]))
            index = target.get("index", 0)
            check(type(index) is int and 0 <= index < len(options), "缺少概念锚点 "+target["label"])
            obj = options[index]
            x,y,z = obj["x"],obj["y"],obj["z"]
            if target.get("top"):
                z += grove.STRUCTURES[obj["id"]]["bounds"][1][2]*obj.get("scaleZ",obj["scale"])
        elif "water" in target:
            layers = {layer["id"]:layer for layer in t["blueprint"]["layers"]
                      if layer["op"]=="water" and layer.get("enabled",True) and "center" in layer}
            check(target["water"] in layers, "未找到对应的水面中心")
            x,y = pair(layers[target["water"]]["center"])
            check(max(abs(x),abs(y)) < -t["ox"], "水面锚点越界")
            from terrain_studio.terrain import WATER_OFFSET
            z = (sample(t["wh"],x,y,t["ox"])-8192)/4 + WATER_OFFSET
            check(z > sample(t["elevation"],x,y,t["ox"]), "水面锚点已干涸")
        else:
            regions = {r["id"]:r["center"] for r in t["blueprint"]["regions"]}
            check(target.get("region") in regions, "未找到概念图对应区域")
            x,y = regions[target["region"]]
            z = sample(t["elevation"],x,y,t["ox"])
        u,v,_ = project(x,y,z)
        records.append(dict(label=target["label"], expected=list(ref), projected=[round(u,1),round(v,1)],
                            errorPct=round(100*math.dist(ref,(u,v))/size,3)))
    return records


def main():
    parser = argparse.ArgumentParser(description="读取会话能力清单，或为蓝图渲染固定机位的概念对照")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight", action="store_true", help="从标准输入读取宿主本次暴露的工具清单 JSON")
    group.add_argument("--blueprint", type=Path)
    parser.add_argument("--reference", type=Path, help="仅核对原图尺寸和摘要，不参与建模")
    parser.add_argument("--blockout", action="store_true", help="只渲染地面、水系和通道")
    parser.add_argument("--game", type=Path)
    parser.add_argument("--width", type=int, default=1254)
    parser.add_argument("--aa", type=int, default=1)
    parser.add_argument("--out", type=Path, default=Path("build/terrain/concept"))
    args = parser.parse_args()
    if args.preflight:
        print(json.dumps(preflight(json.load(sys.stdin)), ensure_ascii=False))
        return
    bp = json.loads(args.blueprint.read_text(encoding="utf-8-sig"))
    check(bp.get("format")=="rpg-v1", "概念镜头需要 rpg-v1 蓝图")
    t, report = pipeline.compile_scene(bp)
    files = {}
    if args.reference and not args.blockout:
        info = reference_info(args.reference)
        spec = bp.get("concept", {})
        check(info["side"] == spec.get("referenceSize",info["side"]), "参考图尺寸与标注不符")
        check(info["sha256"] == spec.get("sha256",info["sha256"]), "请核对参考图版本或更新锚点")
        points = landmarks(t)
        files["alignment.json"] = pipeline.as_json(dict(reference=info, targets=points))
        print("锚点", len(points), "最大偏差为画幅宽度的", max((p["errorPct"] for p in points),default=0), "%")
    name = "blockout.png" if args.blockout else "concept-view.png"
    check(not args.reference or (args.out/name).resolve()!=args.reference.resolve(), "不能覆盖参考图")
    files[name] = pipeline.png(frame(t, args.width, args.aa, args.blockout, args.game))
    pipeline.write_files(args.out.resolve(), files)
    print(args.out/name, "通行检查", report["issues"] or "通过")


if __name__ == "__main__":
    main()
