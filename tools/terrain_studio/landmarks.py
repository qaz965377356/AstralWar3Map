"""Native scenery for the editor, WPM, minimap and the standalone JASS walk-through.

Buildings use their actual unit types, so the renderer selects the right upgrade
animation (hcas vs htow, ofrt vs ogre, unp2 vs unpl). No model files are copied.
"""
from __future__ import annotations

import math
import struct
from typing import NamedTuple


class Building(NamedTuple):
    radius: int
    color: int
    triangles: int


# Conservative PVTX totals across all geosets in the installed 1.27a art.
BUILDINGS = {
    "hcas": Building(272, 1, 3220), "ndgt": Building(96, 1, 114),
    "hbar": Building(192, 1, 1671), "hhou": Building(84, 1, 879),
    "ogre": Building(256, 0, 2707), "ofrt": Building(256, 0, 2707),
    "owtw": Building(96, 0, 857), "otrb": Building(128, 0, 588),
    "obar": Building(208, 0, 987), "ofor": Building(192, 0, 1089),
    "osld": Building(192, 0, 903), "nten": Building(128, 0, 124),
    "unpl": Building(256, 3, 1242), "unp2": Building(272, 3, 1242),
    "usep": Building(208, 3, 894), "ugrv": Building(200, 3, 718),
    "uzig": Building(128, 3, 824), "utod": Building(208, 3, 1042),
}
# Native doodad IDs, collision radius and triangles per variation.
DECOR = {
    "YSw0": (68, [6]), "YSw2": (68, [6]), "YSll": (46, [44]),
    "YSaw": (0, [196]), "YSca": (282, [300]), "YOfn": (148, [128]),
    "YS03": (168, [146]), "YS04": (168, [146]), "YS05": (168, [146]),
    "YS12": (248, [301]), "YS14": (248, [301]), "YSta": (138, [48]),
    "LSwm": (120, [296]), "VOfl": (128, [34]), "VOfs": (68, [26]),
    "NOfp": (68, [126]), "LOo1": (48, [56,80]), "LOsk": (50, [286,144,75,98]),
    "LOss": (37, [45,43,37,39,46,46]), "OOst": (35, [12,12]),
    "LOgr": (43, [207]), "YOgr": (65, [40,30,94,42]), "NOgv": (76, [40]),
    "NOfl": (126, [86]), "NObc": (60, [62,42]), "YSr4": (158, [46]),
    "NWi1": (135, [80]), "NWi2": (144, [52]), "NWi3": (76, [40]), "NWi4": (84, [41]),
}
# Local half-widths for elongated props. Shorten collision on the narrow axis.
BOXES = {
    "YSw0": (65, 32), "YSw2": (32, 65), "VOfl": (29, 128),
    "VOfs": (28, 64), "NOfl": (29, 122),
}
for code, spec in BUILDINGS.items():
    BOXES[code] = (spec.radius, spec.radius)


def units_doo(objects):
    """Classic W3do 8/11, fixed units without inventories, drops or random pools."""
    data = bytearray(struct.pack("<4sIII", b"W3do", 8, 11, len(objects)))
    for index, obj in enumerate(objects):
        code = obj["id"]
        scale = obj["scale"]
        data += struct.pack("<4sI7f", code.encode("ascii"), 0, obj["x"], obj["y"], obj["z"],
                            obj["angle"], scale, scale, scale)
        data += struct.pack("<BiH5if", 2, 15, 0, -1, -1, -1, 0, 0, -1.)
        data += struct.pack("<7i4B3i", 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0,
                            BUILDINGS[code].color, -1, index)
    return bytes(data)


def jass(objects):
    """The game spawns units from JASS. The DOO is the editor placement table."""
    if not objects:
        return ""
    lines = ["""function TerrainLandmark takes integer kind, real x, real y, real yaw, real size, integer color returns nothing
    local unit u = CreateUnit(Player(PLAYER_NEUTRAL_PASSIVE), kind, x, y, yaw)
    call SetUnitPathing(u, false)
    call SetUnitX(u, x)
    call SetUnitY(u, y)
    call SetUnitScale(u, size, size, size)
    call SetUnitColor(u, ConvertPlayerColor(color))
    call UnitRemoveAbility(u, 'Abgl')
    call UnitRemoveAbility(u, 'Abgm')
    call UnitRemoveAbility(u, 'Abgs')
    call UnitRemoveAbility(u, 'Agyd')
    call SetUnitInvulnerable(u, true)
    call UnitAddAbility(u, 'Aloc')
    call PauseUnit(u, true)
    set u = null
endfunction

function CreateTerrainLandmarks takes nothing returns nothing"""]
    for obj in objects:
        code = obj["id"]
        lines.append(f"    call TerrainLandmark('{code}', {obj['x']:.3f}, {obj['y']:.3f}, "
                     f"{math.degrees(obj['angle']):.3f}, {obj['scale']:.3f}, {BUILDINGS[code].color})")
    return "\n".join(lines+["endfunction", ""])


def blight_runs(t):
    """Coalesce contiguous WPM blight cells into non-overlapping world rectangles."""
    from .terrain import BLIGHT, STEP
    n = t["wpm_w"]
    active = {}
    for j in range(n+1):
        spans = set()
        if j < n:
            flags = t["wpm"][j*n:(j+1)*n]
            start = None
            for i, value in enumerate(flags+b"\0"):
                if value & BLIGHT:
                    if start is None:
                        start = i
                elif start is not None:
                    spans.add((start, i))
                    start = None
        for key in sorted(active.keys()-spans):
            left, right = key
            yield (t["ox"]+left*STEP, t["oy"]+active.pop(key)*STEP,
                   t["ox"]+right*STEP, t["oy"]+j*STEP)
        for span in spans:
            active.setdefault(span, j)


def blight_jass(t):
    rects = list(blight_runs(t))
    if not rects:
        return ""
    # Repaint after the passive buildings have lost their own blight abilities.
    lines = ["function ApplyTerrainBlight takes nothing returns nothing", "    local rect area"]
    for left, bottom, right, top in rects:
        lines.extend([f"    set area = Rect({left+1:.1f}, {bottom+1:.1f}, {right-1:.1f}, {top-1:.1f})",
                      "    call SetBlightRect(Player(PLAYER_NEUTRAL_PASSIVE), area, true)",
                      "    call RemoveRect(area)"])
    return "\n".join(lines + ["    set area = null", "endfunction", ""])


def files(objects):
    if not objects:
        return {}
    return {"map/war3mapUnits.doo": units_doo(objects),
            "TerrainLandmarks.j": jass(objects).encode("ascii")}
