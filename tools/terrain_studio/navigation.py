"""Check the final WPM, including terrain, water, designer masks and prop footprints."""
from collections import deque
import math

import numpy as np

from . import grove
from .terrain import BLIGHT, STEP, TILE, ViewBudget, check, number, sample, walkable


def erode(mask, radius):
    """Square unit footprint, conservative at corners. One pass per axis."""
    k = int(np.ceil(radius/STEP))
    if not k:
        return mask
    for axis in (0, 1):
        padded = np.pad(mask, [(k, k) if d == axis else (0, 0) for d in range(2)])
        mask = np.lib.stride_tricks.sliding_window_view(padded, 2*k+1, axis=axis).all(-1)
    return mask


def search(mask, start, end):
    """Four-neighbour shortest path. Padding prevents row wraps at either edge."""
    n = len(mask) + 2
    src, dst = [(y+1)*n+x+1 for x, y in (start, end)]
    remaining = bytearray(np.pad(mask, 1).tobytes())
    if not remaining[src] or not remaining[dst]:
        return []
    previous = bytearray(len(remaining))
    steps = (1, n, -1, -n)
    queue = deque([src])
    remaining[src] = 0
    while queue:
        node = queue.popleft()
        if node == dst:
            path = []
            while True:
                path.append((node % n-1, node//n-1))
                if node == src:
                    return path[::-1]
                node -= steps[previous[node]]
        for direction, step in enumerate(steps):
            nxt = node + step
            if remaining[nxt]:
                remaining[nxt] = 0
                previous[nxt] = direction
                queue.append(nxt)
    return []


def support_warnings(t):
    """Approximate vertical contacts for the modular stonework. Never changes pathing."""
    blocks = []
    for obj in t["doodads"]:
        kind = obj["id"]
        if kind not in grove.RUINS and kind not in ("Fped","Fgem","Ffin","Fcol","Flin","Fbra","Fpos","Ften"):
            continue
        if kind in grove.COVER or kind in grove.TREES:
            continue
        lo, hi = grove.STRUCTURES[kind]["bounds"]
        sz = obj.get("scaleZ",obj["scale"])
        # The gold retaining claws rise above the flat face of the socket.
        support = 222 if kind == "Fped" else hi[2]
        blocks.append((obj,obj["z"]+sz*lo[2],obj["z"]+sz*support,
                       math.cos(obj["angle"]),math.sin(obj["angle"])))

    def contact(item, x, y, bottom):
        if max(abs(x),abs(y)) >= -t["ox"]:
            return False
        if bottom <= sample(t["elevation"],x,y,t["ox"])+5:
            return True
        for other, low, high, cs, sn in blocks:
            if other is item or low >= bottom or high < bottom-5:
                continue
            if other["id"] in ("Jarc","Jsun"):
                continue  # Their bounding boxes include large openings.
            dx,dy = x-other["x"],y-other["y"]
            hx,hy = grove.STRUCTURES[other["id"]]["bounds"][1][:2]
            if (abs(cs*dx+sn*dy) <= hx*other["scale"]+5 and
                    abs(cs*dy-sn*dx) <= hy*other["scale"]+5):
                return True
        return False

    warnings = []
    for obj, bottom, _, cs, sn in blocks:
        kind = obj["id"]
        if kind not in ("Jarc","Jlin","Jbas","Jcol","Jcap","Jbrk","Jtab","Jurn",
                        "Fped","Fgem","Ffin","Fcol","Flin","Fbra","Fpos","Ften"):
            continue
        points = {"Jarc":(-352,352), "Jlin":(-174,0,174), "Flin":(-218,218)}.get(kind,(0,))
        hits = [contact(obj,obj["x"]+u*cs*obj["scale"],obj["y"]+u*sn*obj["scale"],bottom)
                for u in points]
        if not (all(hits) if kind in ("Jarc","Flin") else any(hits)):
            warnings.append(dict(id=kind, x=round(obj["x"],1), y=round(obj["y"],1),
                                 bottom=round(bottom,1)))
    return warnings


def inspect(t):
    bp = t["blueprint"]
    n = t["wpm_w"]
    flags = np.frombuffer(t["wpm"], np.uint8).reshape(n, n)
    mask = walkable(flags)
    clear = erode(mask, number(bp.get("radius", 32), 0, 256))
    z = t["elevation"]
    errors, routes = [], []
    points = {}
    for r in bp["regions"]:
        name = r["id"]
        x, y = r["center"]
        i, j = int((x-t["ox"])//STEP), int((y-t["oy"])//STEP)
        points[name] = (i, j)
        if r.get("playable", True) and not clear[j, i]:
            errors.append(f"区域 {name} 中心 ({x}, {y}) 被阻挡或净宽不足")
    for key in ("routes", "separate"):
        for a, b in bp.get(key, []):
            check(a in points and b in points and a != b, f"{key} 端点无效：{a} / {b}")
            must_connect = key == "routes"
            path = search(clear if must_connect else mask, points[a], points[b])
            ok = bool(path) == must_connect
            if not ok:
                errors.append(f"{a} → {b} " + ("道路中断或净宽不足" if must_connect else "存在隔离泄漏"))
            route = dict(start=a, end=b, rule=key, ok=ok)
            if path:
                route["length"] = STEP*(len(path)-1)
            routes.append(route)
    view = ViewBudget(bp, t["ox"])
    trees = steep = total_triangles = 0
    objects = grove.objects(t)
    for prop in objects:
        windows, tris = view.windows(prop["x"], prop["y"])
        windows += 1
        cost = grove.cost(prop["id"], prop["var"], bp.get("quality")=="lite")
        tris += cost
        total_triangles += cost
        trees += prop["id"] in grove.TREES
        i, j = int((prop["x"]-t["ox"])//TILE), int((prop["y"]-t["oy"])//TILE)
        steep += int(t["slope"][j, i] > .8)
    peak = int(view.count.max())
    if peak > view.peak or len(objects) > view.total or view.tris.max() > view.tri_limit:
        errors.append("固定摆件数量超过 budget 预算，请移动摆件或调整上限")
    return dict(name=bp["name"], cells=n//4, height=[float(z.min()), float(z.max())],
                support_warnings=support_warnings(t),
                assemblies=sum("assembly" in p for p in bp.get("props", [])),
                raised=sum(p.get("dz", 0) > .01 for p in objects),
                sunk=sum(p.get("dz", 0) < -.01 for p in objects),
                trees=trees, steep_props=steep, peak_props=peak, p95_props=int(np.percentile(view.count, 95)),
                window=[3072, 2304], shadows=bp.get("shadows", "contact"),
                blight_cells=int(np.count_nonzero(flags & BLIGHT)),
                triangles=total_triangles, peak_triangles=int(view.tris.max()),
                p95_triangles=int(np.percentile(view.tris, 95)),
                walkable_pct=round(float(mask.mean())*100, 2), water_vertices=int(np.sum(t["water"])),
                steep_cells=int(np.sum(t["slope"] > bp["grid"].get("max_slope", .65))),
                props=len(objects), buildings=len(t["buildings"]), regions=len(points), radius=bp.get("radius", 32),
                routes=routes, issues=errors)


def probe(t, x, y):
    origin = t["ox"]
    check(origin <= x < -origin and origin <= y < -origin, "查询点超出地图")
    i, j = int((x-origin)//TILE), int((y-origin)//TILE)
    u, v = int((x-origin)//STEP), int((y-origin)//STEP)
    return dict(x=x, y=y, height=round(sample(t["elevation"], x, y, origin), 2),
                slope=round(float(t["slope"][j, i]), 3),
                tile=t["ground_tiles"][int(t["gt"][j][i])],
                water=bool(np.any(np.asarray(t["water"])[j:j+2, i:i+2])),
                blight=bool(t["wpm"][v*t["wpm_w"]+u] & BLIGHT),
                walkable=walkable(t["wpm"][v*t["wpm_w"]+u]))
