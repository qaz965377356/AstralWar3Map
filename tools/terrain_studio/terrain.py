"""Compile world-space layers to the native baker's arrays. South is row zero."""
from __future__ import annotations

import hashlib
import json
import math
import random
import zlib
from collections import defaultdict

import numpy as np

import spire_terrain_baker as base
from . import grove, landmarks

TILE = 128
STEP = 32
# Lordaeron Summer Water.slk height = -0.7 tiles.
WATER_OFFSET = -0.7 * TILE
BLOCKED = base.WPM_BLOCKED
OPEN = base.WPM_WALKABLE_UNBUILDABLE
BLIGHT = 0x20


def walkable(flags):
    return (flags & 0x02) == 0


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(value, minimum=-math.inf, maximum=math.inf):
    check(type(value) in (int, float) and math.isfinite(value)
          and minimum <= value <= maximum, f"数值超出范围 [{minimum}, {maximum}]：{value}")
    return value


def layer_seed(seed, layer):
    value = layer.get("seed", 0)
    check(type(value) is int and 0 <= value < 2**32, "图层 seed 需要 32 位无符号整数")
    return seed + value


def pair(point):
    check(isinstance(point, list) and len(point) == 2, f"需要 [x, y]：{point}")
    return tuple(number(x) for x in point)


def smooth(x):
    v = np.clip(x, 0, 1)
    return v * v * (3 - 2 * v)


def noise(x, y, scale, seed):
    """Smooth value noise sampled at fixed world coordinates across layers."""
    rng = np.random.default_rng(seed)
    result = np.zeros(np.broadcast_shapes(x.shape, y.shape))
    for amp in (1, .5, .25, .125):
        a, b = x / scale, y / scale
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        u, v = smooth(a - i), smooth(b - j)
        i, j = i - i.min(), j - j.min()
        field = rng.uniform(-1, 1, (j.max() + 2, i.max() + 2))
        result += amp * ((field[j, i] * (1-u) + field[j, i+1] * u) * (1-v)
                         + (field[j+1, i] * (1-u) + field[j+1, i+1] * u) * v)
        scale *= .5
    return result / 1.875


def path_points(layer):
    """Return X, Y, elevation and radius at each sampled path node."""
    points = [pair(p) for p in layer["points"]]
    check(len(points) >= 2, "折线至少需要两个点")
    heights = layer.get("heights", [0] * len(points))
    check(isinstance(heights, list) and len(heights) == len(points), "heights 需要与道路控制点一一对应")
    check(("width" in layer) != ("widths" in layer), "路径须指定 width 或 widths，二选一")
    widths = layer.get("widths", [layer.get("width")] * len(points))
    check(isinstance(widths, list) and len(widths) == len(points), "widths 需要与路径控制点一一对应")
    nodes = np.array([(x, y, number(z), number(w, 1)/2)
                      for (x, y), z, w in zip(points, heights, widths)], float)
    check(np.all(np.any(np.diff(nodes[:, :2], axis=0), axis=1)), "相邻控制点重复")
    if not layer.get("smooth"):
        return nodes
    # Curve only XY. Linear elevation and radius keep narrow passes from overshooting.
    curve = []
    for i, (b, c) in enumerate(zip(nodes, nodes[1:])):
        a, d = nodes[max(0, i-1)], nodes[min(i+2, len(nodes)-1)]
        for t in np.arange(8) / 8:
            p = b + .5*t*((c-a) + t*(2*a-5*b+4*c-d + t*(-a+3*b-3*c+d)))
            p[2:] = b[2:] + t*(c[2:]-b[2:])
            curve.append(p)
    return np.array(curve + [nodes[-1]])


def tapered_edge(u, v, dx, dy, r0, r1):
    """Minimum distance to a moving disc, including its round end caps."""
    length2 = dx*dx + dy*dy
    dr = r1 - r0
    if dr*dr >= length2:  # One end disc contains the entire segment.
        return np.hypot(u-dx, v-dy)-r1 if dr > 0 else np.hypot(u, v)-r0
    # Minimise |(u,v) - t*(dx,dy)| - (r0 + t*dr). Projecting only onto
    # the centreline leaves notches where the radius changes quickly.
    shift = dr * np.abs(u*dy - v*dx) / math.sqrt(length2 - dr*dr)
    t = np.clip((u*dx + v*dy + shift) / length2, 0, 1)
    return np.hypot(u-t*dx, v-t*dy) - (r0 + t*dr)


def distance(layer, x, y):
    """Signed distance to the core footprint and optional nearest road elevation."""
    kind = layer.get("shape", "all")
    check(kind == "path" or "widths" not in layer, "widths 仅适用于 path")
    shape = np.broadcast_shapes(x.shape, y.shape)
    if kind == "all":
        return np.full(shape, -np.inf), None
    if kind in ("ellipse", "rect"):
        cx, cy = pair(layer["center"])
        w, h = pair(layer["size"])
        check(min(w, h) > 0, "尺寸必须为正")
        a = math.radians(number(layer.get("angle", 0)))
        u = (x-cx)*math.cos(a) + (y-cy)*math.sin(a)
        v = (y-cy)*math.cos(a) - (x-cx)*math.sin(a)
        if kind == "ellipse":
            return (np.hypot(2*u/w, 2*v/h)-1)*min(w, h)/2, None
        dx, dy = np.abs(u)-w/2, np.abs(v)-h/2
        return np.hypot(dx.clip(0), dy.clip(0)) + np.minimum(np.maximum(dx, dy), 0), None
    check(kind in ("path", "polygon"), f"未知形状 {kind}")
    polygon = kind == "polygon"
    if polygon:
        points = [(*pair(p), 0, 0) for p in layer["points"]]
        check(len(points) >= 3, "多边形至少需要三个顶点")
        points.append(points[0])
        inside = np.zeros(shape, bool)
    else:
        points = path_points(layer)
    tapered = not polygon and np.any(points[:, 3] != points[0, 3])
    if tapered:
        edge = np.full(shape, np.inf)
    dist2 = np.full(shape, np.inf)
    profile = np.zeros(shape)
    for (ax, ay, az, ar), (bx, by, bz, br) in zip(points, points[1:]):
        dx, dy = bx-ax, by-ay
        if dx == dy == 0:
            continue
        if tapered:
            np.minimum(edge, tapered_edge(x-ax, y-ay, dx, dy, ar, br), out=edge)
            # Road elevation still follows the nearest centreline, even on a flare.
            if "heights" not in layer:
                continue
        t = np.clip(((x-ax)*dx + (y-ay)*dy) / (dx*dx + dy*dy), 0, 1)
        d2 = (x-ax-t*dx)**2 + (y-ay-t*dy)**2
        if polygon and dy:
            inside ^= ((ay > y) != (by > y)) & (x < ax + (y-ay)*dx/dy)
        if "heights" in layer:
            profile = np.where(d2 < dist2, az + (bz-az)*t, profile)
        np.minimum(dist2, d2, out=dist2)
    if polygon:
        return np.where(inside, -1, 1)*np.sqrt(dist2), None
    return (edge if tapered else np.sqrt(dist2) - points[0, 3]), profile


def corners(a):
    return a[:-1, :-1], a[1:, :-1], a[:-1, 1:], a[1:, 1:]


def slopes(z):
    a, b, c, d = corners(z)
    return np.hypot(np.maximum(abs(a-c), abs(b-d)), np.maximum(abs(a-b), abs(c-d))) / TILE


def within(a, limits):
    low, high = pair(limits)
    check(low <= high, "范围下限大于上限")
    return (a >= low) & (a <= high)


def draw_layers(bp, x, y, tiles, seed):
    n = x.size
    grid = bp["grid"]
    z = np.full((n, n), number(grid.get("height", 0)), float)
    tile = np.zeros_like(z, dtype=np.uint8)
    water = np.full_like(z, -np.inf)
    roads = np.zeros_like(z, bool)
    reserve = np.zeros_like(z, bool)
    blight = np.zeros_like(z, bool)
    blocks, scatters = [], []
    ids = set()
    for layer in bp["layers"]:
        name = layer["id"]
        check(isinstance(name, str) and name and name not in ids, f"图层名称缺失或重复 {name}")
        ids.add(name)
        if layer.get("enabled", True) is False:
            continue
        op = layer["op"]
        if "liteOnly" in layer:
            check(op == "reserve" and type(layer["liteOnly"]) is bool,
                  f"图层 {name}：liteOnly 只接受散布留白层的布尔值")
            if layer["liteOnly"] and bp.get("quality") != "lite":
                continue
        check(op == "road" or "verge" not in layer, f"图层 {name}：verge 仅适用于道路")
        if op == "block":
            blocks.append(layer)
            continue
        if op == "scatter":
            scatters.append(layer)
            continue
        try:
            dist, profile = distance(layer, x, y)
            feather = number(layer.get("feather", 0), 0)
            field = 0
            if "noise" in layer or "jitter" in layer or "patch" in layer:
                field = noise(x, y, number(layer.get("scale", 1024), 128), layer_seed(seed, layer))
                dist += field * number(layer.get("jitter", 0))
            # Grade and reserve the verge, but leave its original ground texture.
            verge = number(layer.get("verge", 0), 0)
            grade = dist - verge if verge else dist
            weight = smooth(1 - grade/feather) if feather else (grade <= 0).astype(float)
            if "patch" in layer:
                weight *= within(field, layer["patch"])
            if "altitude" in layer:
                weight *= within(z, layer["altitude"])
            if "slope" in layer:
                weight *= within(np.pad(slopes(z), ((0, 1), (0, 1)), mode="edge"), layer["slope"])
            core = weight >= .5
            if op == "reserve":
                # Keep a sightline clear without painting, grading or blocking it.
                reserve |= core
                continue
            if op == "raise":
                target = z + number(layer.get("height", 0))
            elif op == "level":
                target = number(layer["height"])
            elif op == "terrace":
                step = number(layer["step"], 1)
                fraction = z / step
                target = step * (np.floor(fraction) + smooth((fraction % 1 - .32) / .36))
            elif op == "water":
                level = number(layer["level"])
                target = level - number(layer["depth"], 1)
                water[weight > 0] = level
            elif op == "road":
                check(layer.get("shape") == "path", "道路必须使用 path")
                check("heights" not in layer or "height" not in layer, "道路只能选 height 或 heights")
                target = profile if "heights" in layer else z
                if "height" in layer:
                    target = number(layer["height"])
                roads |= core
                if verge:
                    core &= dist <= feather/2
            else:
                check(op == "paint", f"未知操作 {op}")
                target = z
            z += (target + field * number(layer.get("noise", 0)) - z) * weight
            if "shoulder" in layer:
                check(op == "road", "shoulder 仅适用于道路")
                tile[core] = tiles.index(layer["shoulder"])
                core &= dist <= 0
            if "tile" in layer:
                tile[core] = tiles.index(layer["tile"])
            if "blight" in layer:
                blight[core] = layer["blight"]
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"图层 {name}：{e}") from e
    # Quantize before computing slope, water, scenery and walkability.
    z = np.rint(z * 4) / 4
    check(np.all((-2048 <= z) & (z < 2048)), "地表高度超出 [-2048, 2048)")
    raw_water = np.rint((water - WATER_OFFSET) * 4) + 8192
    check(np.all(~np.isfinite(water) | ((raw_water >= 0) & (raw_water < 16384))), "水位超出 W3E 范围")
    surface = (raw_water - 8192) / 4 + WATER_OFFSET
    wet = surface > z
    # Carry the water plane one vertex under the banks to avoid seams at the shore.
    padded = np.pad(raw_water, 1, constant_values=-np.inf)
    shore = np.maximum.reduce([padded[j:j+n, i:i+n] for j in range(3) for i in range(3)])
    wh = np.where(np.isfinite(raw_water), raw_water, np.where(np.isfinite(shore), shore, 8192))
    return z, tile, blight, wet, wh.astype(int), roads, reserve, blocks, scatters


def sample(z, x, y, origin):
    u, v = (x-origin)/TILE, (y-origin)/TILE
    i, j = int(u), int(v)
    a, b, c, d = z[j, i], z[j+1, i], z[j, i+1], z[j+1, i+1]
    return float((a*(1-u+i) + c*(u-i))*(1-v+j) + (b*(1-u+i) + d*(u-i))*(v-j))


def regions(bp, half):
    result = []
    for r in bp["regions"]:
        name = r["id"]
        check(isinstance(name, str) and name and "\0" not in name and
              all(p["name"] != name for p in result), f"区域名称无效或重复 {name}")
        x, y = pair(r["center"])
        w, h = pair(r.get("size", [384, 384]))
        check(min(w, h) > 0 and max(abs(x)+w/2, abs(y)+h/2) <= half, f"区域越界 {name}")
        color = r.get("color", [90, 180, 255, 255])
        check(len(color) == 4 and all(type(c) is int and 0 <= c <= 255 for c in color), f"区域颜色无效 {name}")
        number(r.get("clear", 224), 0)
        result.append(dict(name=name, bounds=[x-w/2, y-h/2, x+w/2, y+h/2], color=color))
    return result


class ViewBudget:
    """Counts per 3072 x 2304 window, evaluated on a 128-unit lattice."""

    def __init__(self, bp, origin):
        self.origin = origin
        size = bp["grid"]["cells"]
        self.count = np.zeros((size-18+1, size-24+1), np.int32)
        self.tris = np.zeros_like(self.count)
        budget = bp.get("budget", {})
        self.tri_limit = number(budget.get("triangles", 100000000), 1)
        self.peak = number(budget.get("peak", 100000), 1)
        self.total = number(budget.get("total", 100000), 1)

    def windows(self, x, y):
        i, j = int((x-self.origin)//TILE), int((y-self.origin)//TILE)
        rect = np.s_[max(0, j-17):j+1, max(0, i-23):i+1]
        return self.count[rect], self.tris[rect]


def planting_key(bp, layer):
    """Keep an accepted distribution stable across unrelated district edits."""
    controls = {key: value for key, value in layer.items() if key not in ("enabled", "limit")}
    payload = json.dumps([bp["grid"]["cells"], bp["seed"], controls], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()[:20]


def pin_plantings(bp, compiled):
    """Capture the accepted order, type, position and appearance for each scatter layer."""
    plans = {l["id"]: dict(key=planting_key(bp,l), items=[]) for l in bp["layers"]
             if l["op"]=="scatter" and l.get("enabled", True)}
    for obj in compiled["doodads"]:
        if obj.get("source") in plans:
            plans[obj["source"]]["items"].append([obj[k] for k in ("id","x","y","scale","angle","var")])
    return plans


def scatter_candidates(bp, layer, origin, seed, z, tile, slope):
    kinds = layer["kinds"]
    check(kinds and all(k in grove.TRIANGLES and k not in landmarks.BUILDINGS for k in kinds),
          f"图层 {layer['id']} 装饰物未核验")
    spacing = number(layer["spacing"], 96)
    lo, hi = pair(layer.get("sizes", [.8, 1.2]))
    check(.25 <= lo <= hi <= 3, "装饰物缩放范围无效")
    rate = number(layer.get("density", 1), 0, 1)
    check(set(layer.get("tiles", [])) <= set(bp["grid"]["ground_tiles"]), f"装饰地砖无效 {layer['id']}")
    plan = bp.get("plantings", {}).get(layer["id"])
    if plan and plan["key"] == planting_key(bp, layer):
        for kind, x, y, size, angle, variant in plan["items"]:
            check(kind in kinds, f"散布记录与图层不一致 {layer['id']}")
            x,y = number(x, origin, -origin), number(y, origin, -origin)
            check(x < -origin and y < -origin, "散布坐标越界")
            i, j = int((x-origin)//TILE), int((y-origin)//TILE)
            if "tiles" in layer and bp["grid"]["ground_tiles"][int(tile[j,i])] not in layer["tiles"]:
                continue
            if "slope" in layer and not within(slope[j,i], layer["slope"]):
                continue
            if "altitude" in layer and not within(sample(z,x,y,origin),layer["altitude"]):
                continue
            yield kind,x,y,number(size,lo,hi),number(angle),spacing*.65,variant
        return
    axis = np.arange(origin+spacing/2, -origin, spacing)
    if not axis.size:
        return
    scatter_seed = layer_seed(seed, layer) + zlib.crc32(layer["id"].encode("utf-8"))
    gen = np.random.default_rng(scatter_seed)
    choices = random.Random(scatter_seed)
    xx, yy = np.meshgrid(axis, axis)
    xx, yy = [a + gen.uniform(-.38, .38, a.shape)*spacing for a in (xx, yy)]
    if "cluster" in layer:
        field = noise(xx, yy, number(layer["cluster"], 128), scatter_seed)
        rate = rate * smooth(.58 + 2.7*field)
    mask = (distance(layer, xx, yy)[0] <= 0) & (gen.random(xx.shape) < rate)
    mask &= (np.abs(xx) < -origin) & (np.abs(yy) < -origin)
    # Shuffle first to avoid exhausting a layer budget from south to north.
    for pos in gen.permutation(np.flatnonzero(mask)):
        x, y = float(xx.flat[pos]), float(yy.flat[pos])
        i, j = int((x-origin)//TILE), int((y-origin)//TILE)
        if "tiles" in layer and bp["grid"]["ground_tiles"][int(tile[j, i])] not in layer["tiles"]:
            continue
        if "altitude" in layer and not within(sample(z, x, y, origin), layer["altitude"]):
            continue
        if "slope" in layer and not within(slope[j, i], layer["slope"]):
            continue
        yield choices.choice(kinds), x, y, choices.uniform(lo, hi), choices.random()*math.tau, spacing*.65


def resolve_props(bp, z, origin):
    """Bake local assemblies to ordinary DOO placements in authoring order."""
    library = bp.get("assemblies", {})
    check(isinstance(library, dict), "assemblies 应为名称到摆件数组的映射")

    def validate(part, member):
        check(isinstance(part, dict) and "assembly" not in part, "组合内只能放单件，不能嵌套组合")
        kind = part.get("id")
        check(kind in grove.TRIANGLES, f"装饰物未核验 {kind}")
        pair(part.get("at"))
        number(part.get("angle", 0))
        number(part.get("dz", 0))
        number(part.get("scale", 1), .25, 3)
        if "scaleZ" in part:
            number(part["scaleZ"], .25, 3)
        if "ground" in part:
            check(member and type(part["ground"]) is bool, "ground 只适用于组合成员，须为布尔值")
        if kind in landmarks.BUILDINGS:
            check(not member and "dz" not in part and "scaleZ" not in part, "原生建筑仅支持单独贴地摆放")
        if "blocking" in part:
            check(type(part["blocking"]) is bool and grove.bundled(kind),
                  "只能为工坊自带的静态装饰设置布尔值 blocking")
            check(not part["blocking"] or kind in grove.GATES or grove.radius(kind, base.DOODAD_BLOCK_RADIUS),
                  f"{kind} 没有阻挡足迹，请使用 block 层")

    for name, parts in library.items():
        check(isinstance(name, str) and name.strip() and isinstance(parts, list) and parts,
              "组合需要非空名称和成员数组")
        for part in parts:
            validate(part, True)
    for prop in bp.get("props", []):
        if "assembly" not in prop:
            validate(prop, False)
            yield prop
            continue
        name = prop["assembly"]
        check(isinstance(name, str) and name in library, f"未知组合 {name}")
        check(set(prop) <= {"assembly", "at", "angle", "scale", "dz"}, f"组合 {name} 的实例字段不合法")
        x, y = pair(prop["at"])
        check(max(abs(x), abs(y)) < -origin, f"组合中心越界 {name}")
        pivot = sample(z, x, y, origin)
        angle = number(prop.get("angle", 0))
        size = number(prop.get("scale", 1), .25, 3)
        dz = number(prop.get("dz", 0))
        cs, sn = math.cos(math.radians(angle))*size, math.sin(math.radians(angle))*size
        for part in library[name]:
            u, v = part["at"]
            at = [x + cs*u - sn*v, y + sn*u + cs*v]
            check(max(map(abs, at)) < -origin, f"组合 {name} 成员越界")
            local_z = sample(z, *at, origin)
            offset = dz + size*part.get("dz", 0)
            if not part.get("ground", False):
                offset += pivot - local_z
            item = dict(part, at=at, angle=angle+part.get("angle", 0), dz=offset,
                        scale=number(size*part.get("scale", 1), .25, 3))
            if "scaleZ" in part:
                item["scaleZ"] = number(size*part["scaleZ"], .25, 3)
            item.pop("ground", None)
            yield item


def place_props(bp, z, tile, wet, roads, slope, layers, wpm, origin, seed):
    rng = random.Random(seed)
    items, buckets = [], defaultdict(list)
    budget = ViewBudget(bp, origin)
    n = len(wpm)

    def place(kind, x, y, size, angle, spacing, variant=None, *, fixed=False, source=None,
              dz=0, scale_z=None, blocking=True):
        check(kind in grove.TRIANGLES, f"装饰物未核验 {kind}")
        r = grove.radius(kind, base.DOODAD_BLOCK_RADIUS)*size
        # Understory has a visual footprint but does not create a collision circle.
        gate = grove.GATES.get(kind)
        footprint = max(r, size*36, (gate[0]+gate[1])*size if gate else 0)
        if max(abs(x), abs(y))+footprint >= -origin:
            check(not fixed, f"装饰物越界 {kind} ({x}, {y})")
            return
        i, j = int((x-origin)//TILE), int((y-origin)//TILE)
        windows, triangles = budget.windows(x, y)
        variation = rng.randrange(len(grove.TRIANGLES[kind]))
        if variant is not None:
            check(type(variant) is int and 0 <= variant < len(grove.TRIANGLES[kind]), f"变体无效 {kind}")
            variation = variant
        cost = grove.cost(kind, variation, bp.get("quality")=="lite")
        bx, by = math.floor(x/512), math.floor(y/512)
        if not fixed:
            if windows.max() >= budget.peak or len(items) >= budget.total or triangles.max()+cost > budget.tri_limit:
                return
            k = math.ceil(r/TILE)
            area = np.s_[max(0,j-k):j+k+2, max(0,i-k):i+k+2]
            if roads[area].any() or wet[j:j+2, i:i+2].any():
                return
            if any(math.dist((x, y), p["center"]) < footprint + p.get("clear", 224) for p in bp["regions"]):
                return
            reach = min(math.ceil(-origin/256), max(2, math.ceil(spacing/512)))
            if any(math.hypot(x-u, y-v) < max(footprint+s, spacing)
                   for a in range(bx-reach, bx+reach+1) for b in range(by-reach, by+reach+1)
                   for u, v, s in buckets.get((a, b), ())):
                return
        windows += 1
        triangles += cost
        buckets[bx, by].append((x, y, footprint))
        items.append(dict(id=kind, var=variation, x=x, y=y, z=sample(z, x, y, origin),
                          angle=angle, scale=size, source=source))
        if dz:
            items[-1]["dz"] = dz
        if scale_z is not None:
            items[-1]["scaleZ"] = scale_z
        if not blocking:
            items[-1]["blocking"] = False
            return
        if not r and not gate:
            return
        box = grove.DISTRICT_BOXES.get(kind, landmarks.BOXES.get(kind))
        if gate:
            offset, hx, hy = gate
            r = math.hypot(offset+hx, hy)*size
        elif box:
            r = math.hypot(*box)*size
        x0, y0 = max(0, int((x-r-origin)//STEP)), max(0, int((y-r-origin)//STEP))
        x1, y1 = min(n, int((x+r-origin)//STEP)+1), min(n, int((y+r-origin)//STEP)+1)
        dy, dx = np.ogrid[y0:y1, x0:x1]
        u, v = (dx+.5)*STEP+origin-x, (dy+.5)*STEP+origin-y
        if box or gate:
            cs, sn = math.cos(angle), math.sin(angle)
            dx, dy = abs(u*cs+v*sn), abs(v*cs-u*sn)
            if gate:
                hit = (abs(dx-offset*size) <= hx*size) & (dy <= hy*size)
            else:
                hit = (dx <= box[0]*size) & (dy <= box[1]*size)
        else:
            hit = u*u + v*v <= r*r
        wpm[y0:y1, x0:x1][hit] = BLOCKED

    for prop in resolve_props(bp, z, origin):
        place(prop["id"], *pair(prop["at"]), number(prop.get("scale", 1), .25, 3),
              math.radians(number(prop.get("angle", 270 if prop["id"] in landmarks.BUILDINGS else 0))),
              0, prop.get("var"), fixed=True, dz=prop.get("dz", 0),
              scale_z=prop.get("scaleZ"), blocking=prop.get("blocking", True))
    for layer in layers:
        count = len(items)
        limit = number(layer.get("limit", budget.total), 0)
        for args in scatter_candidates(bp, layer, origin, seed, z, tile, slope):
            if len(items)-count >= limit or len(items) >= budget.total:
                break
            place(*args, source=layer["id"])
    return items


def compile_terrain(bp):
    check(isinstance(bp["name"], str) and bp["name"], "需要蓝图名称")
    check(bp.get("shadows", "contact") in ("contact", "off"), "shadows 仅支持 contact 或 off")
    for key in ("layers", "regions", "props", "routes", "separate"):
        check(isinstance(bp.get(key, []), list), f"{key} 应为数组")
    grid = bp["grid"]
    cells = grid["cells"]
    check(type(cells) is int and 32 <= cells <= 256 and cells % 32 == 0, "cells 应为 32 到 256 的 32 倍数")
    check(grid["tile_size"] == TILE and grid["tileset"] == "L", "rpg-v1 使用 128 码和 L 地形组")
    tiles, cliffs = grid["ground_tiles"], grid["cliff_tiles"]
    for codes, known in [(tiles, base.VERIFIED_TILES), (cliffs, base.VERIFIED_CLIFFS)]:
        check(1 <= len(codes) <= 16 and len(set(codes)) == len(codes)
              and set(codes) <= known, f"调色板为空、重复、超量或含未核验的 ID：{codes}")
    seed = bp["seed"]
    check(type(seed) is int and 0 <= seed < 2**32, "seed 需要 32 位无符号整数")
    origin = -cells*TILE//2
    axis = np.arange(origin, -origin+1, TILE, dtype=float)
    regions_out = regions(bp, -origin)
    z, tile, blight, wet, wh, roads, reserve, blocks, scatters = draw_layers(bp, axis[None], axis[:, None], tiles, seed)
    slope = slopes(z)
    blocked = (slope > number(grid.get("max_slope", .65), .01)) | np.logical_or.reduce(corners(wet))
    wpm = np.repeat(np.repeat(np.where(blocked, BLOCKED, OPEN), 4, 0), 4, 1).astype(np.uint8)
    margin = number(grid.get("margin", 512), 32, -origin-STEP)
    pos = origin + (np.arange(len(wpm))+.5)*STEP
    wpm[np.abs(pos) > -origin-margin, :] = BLOCKED
    wpm[:, np.abs(pos) > -origin-margin] = BLOCKED
    for layer in blocks:
        wpm[distance(layer, pos[None], pos[:, None])[0] <= 0] = BLOCKED
    props = place_props(bp, z, tile, wet, roads | reserve, slope, scatters, wpm, origin, seed)
    # W3E vertices and WPM cells carry separate blight bits. Preserve collision.
    blight &= ~wet
    cursed = blight[:-1,:-1] & ~np.logical_or.reduce(corners(wet))
    wpm[np.repeat(np.repeat(cursed, 4, axis=0), 4, axis=1)] |= BLIGHT
    # Floating ice must sit on the quantized water plane, not on the riverbed.
    surface = (wh.astype(float)-8192)/4 + WATER_OFFSET
    for item in props:
        if item["id"].startswith("NWi") or item["id"] == "Fflo":
            item["z"] = max(item["z"], sample(surface, item["x"], item["y"], origin))
        item["z"] += item.get("dz", 0)
    variation = np.random.default_rng(seed).integers(0, 4, z.shape)
    return dict(blueprint=bp, mx=cells+1, my=cells+1, ox=origin, oy=origin,
                ground_tiles=tiles, cliff_tiles=cliffs, gh=(8192+4*z).astype(int), wh=wh,
                gt=tile, var=variation, layer=np.full_like(tile, 2), cliff_tex=np.zeros_like(tile),
                water=wet, blight=blight, wpm_w=len(wpm), wpm_h=len(wpm), wpm=wpm.tobytes(),
                doodads=[p for p in props if p["id"] not in landmarks.BUILDINGS],
                buildings=[p for p in props if p["id"] in landmarks.BUILDINGS],
                regions=regions_out, elevation=z, slope=slope, roads=roads)
