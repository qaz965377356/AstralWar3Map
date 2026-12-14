"""H015 guides and reusable local targeting meshes. Dimensions are world-space XY."""
from math import cos, radians, sin, ceil
from pathlib import Path
import subprocess
from check_gameplay import resolve_lua_tools

import mdx800_codec as codec

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ROOT / "map/resource/wave/vfx"
ACCENTS = {"q": (.22,1,.60), "qWide": (.53,1,.29), "w": (1,.77,.22),
           "e": (.33,.89,1), "r": (1,.52,.95)}


def profiles():
    lua = """
local b = dofile("scripts/config/spire_balance_cfg.lua")
for _, k in ipairs(b.fangAimOrder) do
    local key, reach, half, width = b.fangAim(k)
    print(key, reach, half or 0, width or 0)
end
"""
    raw = subprocess.run([resolve_lua_tools()[0],"-"], input=lua, cwd=ROOT, check=True,
                         encoding="utf-8", capture_output=True)
    for line in raw.stdout.splitlines():
        key, reach, half, width = line.split()
        yield key, float(reach), float(half), float(width)


def outline(reach, half, width):
    if width:
        return [(0,-width), (reach,-width), (reach,width), (0,width)]
    # Sample the centre as well as both ends. Sagitta stays below 0.05 world units.
    n = 2 * ceil(half)
    return [(0,0)] + [(reach*cos(a), reach*sin(a))
                      for a in [radians(half*(2*i/n-1)) for i in range(n+1)]]


def border(r, half, width, inset):
    if width:
        return [(inset,-width+inset),(r-inset,-width+inset),
                (r-inset,width-inset),(inset,width-inset)]
    a = radians(half)
    # Inset every edge. The visible outside edge never adds a hit beyond the spell.
    x = inset/sin(a)
    n = 2 * ceil(half)
    b = a - inset/(r-inset)
    return [(x,0)] + [((r-inset)*cos(t), (r-inset)*sin(t))
                      for t in [b*(2*i/n-1) for i in range(n+1)]]


def mesh(name, reach):
    layers, geos, anims = [], [], []
    def add(points, faces, color, alpha, glow=False):
        index = len(layers)
        layers.append(dict(tex_id=0, filter_mode="AddAlpha" if glow else "Blend",
                           unshaded=True, unfogged=True, two_sided=True, no_depth_set=True,
                           no_depth_test=True, priority_plane=index))
        geo = ([(x,y,6+index*.3) for x,y in points], faces, [[(.5,.5)]*len(f) for f in faces])
        geos.append(dict(geo=geo,bone_id=0,material_id=index,unselectable=True))
        anims.append(dict(geoset_id=index,color=color,
                          alpha=[(0,alpha),(1200,alpha),(1210,0),(1300,0)]))
    def finish():
        spec = dict(name=name, bounds_radius=reach+60, preview_ortho=reach,
                    sequences=[("Stand",0,1200,False),("Death",1210,1300,True)],
                    textures=[r"common\textures\CommonRibbonTrail.blp"], materials=layers,
                    geosets=geos, geoset_anims=anims, bones=[dict(name="Root",pivot=(0,0,0))])
        return codec.compile_model(spec)[1]
    return add, finish


def guide(key, reach, half, width, name=None):
    add, finish = mesh(name or "H015_Aim_" + key, reach)
    perimeter = outline(reach,half,width)
    n = len(perimeter)
    add(perimeter,[(0,j,j+1) for j in range(1,n-1)],(.055,.47,.69),.17)

    def rim(outside,inside,color,alpha,glow=False):
        outer = border(reach,half,width,outside)
        inner = border(reach,half,width,inside)
        faces = [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
        add(outer+inner, faces, color, alpha, glow)
    rim(0,8,(.008,.04,.085),.79)
    rim(.4,4.3,(.34,.86,1),.93,True)

    # An inset arrow indicates forward direction. No cursor-centred marker or impact radius.
    x = .74*reach
    arrow = [(x,0),(x-36,26),(x-26,0),(x-36,-26)]
    faces = [(0,1,2),(0,2,3)]
    for j in range(4):
        start = (.19+j*.095)*reach
        end = start+.053*reach
        i = len(arrow)
        arrow.extend([(start,-1.7),(end,-1.7),(end,1.7),(start,1.7)])
        faces.append((i,i+1,i+2,i+3))
    add(arrow,faces,ACCENTS[key],.91,True)

    return finish()


def cast_dimensions():
    lua = """
local b = dofile("scripts/config/spire_balance_cfg.lua")
local wing, dragon = b.heroes.H013.skills.q, b.heroes.H005.skills.q
print(wing.castRange, wing.halfAngle, dragon.dragonRange, dragon.dragonStartWidth, dragon.dragonWidth)
"""
    result = subprocess.run([resolve_lua_tools()[0], "-"], input=lua, cwd=ROOT, check=True,
                            encoding="utf-8", capture_output=True)
    return tuple(map(float, result.stdout.split()))


def shared(name, length, start_width, end_width):
    # Unit circle/cap and the open-sided strip are combined into a variable-length
    # capsule. The strip never gains rounded corners from nonuniform XYZ scaling.
    circular = name in ("Area", "Cap", "Point")
    add, finish = mesh("Aim" + name, 320 if circular else (length if name == "Breath" else 450))
    if circular:
        steps = 96 if name == "Cap" else 192
        def edge(d):
            r = 320-d
            return [(r*cos(radians(i*360/192-90)),r*sin(radians(i*360/192-90)))
                    for i in range(steps+1)]
        faces = [(0,i+1,i+2) for i in range(steps)]
        if name != "Point":
            add([(0,0)]+edge(0),faces,(.055,.47,.69),.14)
        sides = [(i,i+1) for i in range(steps)]
    else:
        def edge(d):
            if name == "Breath":
                # Dragon Q grows linearly from the caster to the far edge.
                inset = d*(1+(end_width-start_width)/length)
                return [(d,-start_width+d),(length-d,-end_width+inset),
                        (length-d,end_width-inset),(d,start_width-d)]
            return [(0,-100+d),(400,-100+d),(400,100-d),(0,100-d)]
        sides = [(0,1),(2,3)] if name == "Trail" else [(0,1),(1,2),(2,3),(3,0)]
        add(edge(0),[(0,1,2,3)],(.055,.47,.69),.16)
    for d, thickness, color, alpha, glow in [
            (0,8,(.008,.04,.085),.79,False),(.4,4,(.34,.86,1),.93,True)]:
        scale = {"Cap":3.2,"Point":5,"Trail":1.1}.get(name,1)
        outer, inner = edge(d*scale), edge((d+thickness)*scale)
        n = len(outer)
        add(outer+inner,[(a,b,n+b,n+a) for a,b in sides],color,alpha,glow)
    if name in ("Area","Point"):
        # Cardinal ticks lie inside the hit rim. The tiny diamond marks the target.
        verts, faces = [], []
        for j in range(4):
            a = radians(90*j)
            i = len(verts)
            for x,y in [(306,-3),(306,3),(285,3),(269,0),(285,-3),
                        (14,0),(0,14),(0,9),(9,0)]:
                verts.append((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)))
            faces.extend([(i,i+1,i+2,i+4),(i+2,i+3,i+4),(i+5,i+6,i+7,i+8)])
        add(verts,faces,(1,.80,.32),.93,True)
    elif name == "Breath":
        x = length*.73
        add([(x,0),(x-44,30),(x-32,0),(x-44,-30)],[(0,1,2),(0,2,3)],(1,.74,.25),.94,True)
    return finish()


def assets():
    common = ROOT / "map/resource/common/models"
    reach, angle, length, start, end = cast_dimensions()
    yield common / "AimWing.mdx", guide("q", reach, angle, 0, "AimWing")
    for name in ("Area", "Point", "Cap", "Trail", "Breath"):
        yield common / f"Aim{name}.mdx", shared(name, length, start, end)
    for key, reach, angle, width in profiles():
        yield GUIDES / f"H015_Aim_{key}.mdx", guide(key, reach, angle, width)


def build():
    for path, data in assets():
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
        print(path.name, len(data))


if __name__=="__main__":
    build()
