"""Blender source library for H012. Export in object space, +Z from point to pommel."""
import json
import sys
from pathlib import Path
from math import sin, cos, pi
import bpy

cache, blend = map(Path, sys.argv[sys.argv.index("--")+1:])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
palette = [("Indigo",0x142240),("Pearl",0xfffaf0),("Celadon",0x8deeff),("Gold",0xffbc63),
           ("Bronze",0x874a36),("Opal",0x8186e5),("Ice",0xc3deff),("Light",0xf4ffff)]
materials = []
for name, rgb in palette:
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = [((rgb >> n & 255)/255)**2.2 for n in (16,8,0)] + [1.]
    mat.metallic = .76
    mat.roughness = .21
    materials.append(mat)

library = {}
verts, faces, tones = [], [], []
def loft(rows, colors):
    # Closed cross sections; single points at the ends form triangle fans.
    prev = []
    for row in rows:
        ids = list(range(len(verts),len(verts)+len(row)))
        verts.extend(row)
        if prev:
            for i in range(len(colors)):
                f = list(dict.fromkeys([prev[i%len(prev)],prev[(i+1)%len(prev)],
                                        ids[(i+1)%len(ids)],ids[i%len(ids)]]))
                if len(f)>=3:
                    faces.append(f)
                    tones.append(colors[i])
        prev = ids

def jewel(rows, colors, x=0):
    loft([[(x+d,y,z),(x,y+w,z),(x-d,y,z),(x,y-w,z)] if w else [(x,y,z)]
          for z,y,w,d in rows],colors)

def finish(name, shift):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts,[],faces)
    for m in materials:
        data.materials.append(m)
    for face,t in zip(data.polygons,tones):
        face.material_index=t
    data.update()
    assert not data.validate()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=shift
    library[name]=[[[*p.co] for p in data.vertices],
                   [[f.material_index,*f.vertices] for f in data.polygons]]
    verts.clear()
    faces.clear()
    tones.clear()

def regalia(full):
    # The dark fuller, silver bevel and gilt spine have independent faces so that
    # the solid pass silhouettes against both pale terrain and the blue wake.
    outline = [(0,-1),(.75,-.71),(1,-.31),(.94,.31),(.66,.71),(0,1),
               (-.75,.71),(-1,.31),(-.94,-.31),(-.66,-.71)]
    # Long parallel edges. Only the terminal 10% draws into a point.
    section = [(.082,.016,.005),(.22,.019,.007),(.58,.021,.008),
               (.666,.022,.008),(.716,.023,.008),(.742,.014,.007)]
    if not full:
        section = [(.089,.019,.006),(.62,.024,.008),(.735,.025,.008)]
    loft([[(0,0,0)]]+ [[(x*d,y*w,z) for x,y in outline] for z,w,d in section]
         + [[(0,0,.78)]], [7,2,0,5,6,7,2,0,5,6])
    for s in (-1,1):
        # Open swallowtail guard with narrow gold rails and an inset gem.
        jewel([(.69,s*.012,0,0),(.72,s*.029,.019,.01),
               (.741,s*.059,.013,.008),(.715,s*.093,0,0)], [3,1,4,3])
        jewel([(.636,s*.044,0,0),(.71,s*.029,.007,.005),(.738,s*.009,0,0)], [2,6,3,0])
        if not full:
            continue
        jewel([(.717,s*.029,0,0),(.747,s*.041,.008,.005),
               (.792,s*.071,0,0)], [3,7,3,4])
        jewel([(.104,0,0,0),(.59,0,.0024,.003),(.644,0,.006,.004),(.716,0,0,0)],
              [2,7,2,6],s*.008)
        for z,w in ((.577,.013),(.616,.016),(.655,.019)):
            jewel([(z-.026,0,0,0),(z,s*w,.003,.003),(z+.005,s*w,0,0)], [3,1,3,3],s*.009)
        jewel([(.66,0,0,0),(.727,0,.03,.014),(.79,0,0,0)], [3,4,3,1],s*.009)
        jewel([(.676,0,0,0),(.727,0,.024,.011),(.782,0,0,0)], [0,5,0,0],s*.016)
        jewel([(.692,0,0,0),(.727,0,.013,.01),(.762,0,0,0)], [7,2,2,6],s*.023)
    jewel([(.72,0,0,0),(.751,0,.012,.011),(.952,0,.01,.009),(.97,0,0,0)], [5,0,5,0])
    jewel([(.926,0,0,0),(.956,0,.019,.014),(1,0,0,0)], [3,1,3,4])
    if full:
        for z in (.78,.859,.924):
            jewel([(z-.008,0,0,0),(z,0,.014,.014),(z+.009,0,0,0)], [3,1,3,4])
    # Lengthen the cutting portion while retaining a distinct grip and pommel.
    for i,(x,y,z) in enumerate(verts):
        z = z*1.073 if z <= .72 else .77256+(z-.72)*.8122857143
        verts[i] = (x,y,z)
    finish("Qingming" if full else "Edict",(0 if full else -1.15,0,0))


regalia(True)
regalia(False)
# Sweep a twisting four-sided section along an eccentric crescent.
rows = []
for i in range(37):
    u = i/36
    t = -2.38 + 3.78*u
    r = .75+.26*u
    w = sin(pi*u)**.72*(.07+.20*u)
    z = .42+.27*sin(t)+.19*(u-.5)
    rows.append([((r+w*k)*cos(t),(r+w*k)*sin(t),z+w*(q+k*(u-.42)))
                for k,q in ([(-1,0),(.33,.39),(1,0),(.25,-.36)] if i not in (0,36) else [(0,0)])])
loft(rows,[4,1,7,3])
finish("Crescent",(2,0,0))
jewel([(0,0,0,0),(.19,-.075,.145,.056),(.78,.075,.19,.082),(1,-.034,0,0)], [0,6,5,2])
finish("Mirror",(-.56,0,0))
for screen in bpy.data.screens:
    for a in screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.shading.color_type='MATERIAL'
            a.spaces.active.region_3d.view_distance=4
            a.spaces.active.region_3d.view_location=(1.,0.,.48)
cache.parent.mkdir(parents=True,exist_ok=True)
cache.write_text(json.dumps(library))
bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
