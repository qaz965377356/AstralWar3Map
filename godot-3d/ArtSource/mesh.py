"""Small procedural modeling toolkit. Metres, Z up, character faces -Y."""
import bpy
from math import sin, cos, pi, tau
from mathutils import Vector
from collections import defaultdict

V = Vector
palette = {}
pieces = defaultdict(lambda: ([], []))
strand_coords = {}
joint = 'Root'


def mat(key, hex_color, metal=0, rough=.54, glow=0):
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    rgb = tuple((int(hex_color[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
    m.diffuse_color = rgb
    for k, v in [('Base Color', rgb), ('Metallic', metal), ('Roughness',rough)]:
        bs.inputs[k].default_value = v
    if glow:
        (bs.inputs.get("Emission Color") or bs.inputs["Emission"]).default_value=rgb
        bs.inputs["Emission Strength"].default_value=glow
    palette[key] = m


def bind(name):
    global joint
    joint=name


def geo(key, points, faces):
    v,f = pieces[joint,key]
    off=len(v)
    v.extend(points)
    f.extend(tuple(i+off for i in face) for face in faces)


def grid(key, rows, loop=True, flip=False, cap=False):
    n=len(rows[0])
    faces=[]
    for i in range(len(rows)-1):
        for j in range(n if loop else n-1):
            a=i*n+j
            b=i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    if cap:
        faces.extend([tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))])
    geo(key,[p for row in rows for p in row],[face[::-1] if flip else face for face in faces])


def loft(key, rings, n=24):
    # ring tuple = z, width, depth, optional center x,y
    rows=[]
    for z,w,d,*offset in rings:
        x,y=(offset+[0,0])[:2]
        rows.append([(x+w*cos(i*tau/n),y+d*sin(i*tau/n),z) for i in range(n)])
    grid(key,rows,cap=True)


def ball(key, center, size, n=12, steps=8):
    x,y,z=center
    a,b,c=size
    loft(key,[(z+c*sin(t),a*cos(t),b*cos(t),x,y) for t in
              [pi*(i/steps-.5)*.994 for i in range(steps+1)]],n)


def sweep(key, pts, r, n=8, flat=1, ref=(0,-1,0)):
    pts=list(map(V,pts))
    widths=r if isinstance(r,(tuple,list)) else [r]*len(pts)
    rows=[]
    last=None
    for i,p in enumerate(pts):
        t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
        a=t.cross(ref) if last is None else last-t*last.dot(t)
        if a.length<.00001: a=t.orthogonal()
        a.normalize()
        last=a
        b=t.cross(a)
        rows.append([p+widths[i]*(a*cos(tau*j/n)+flat*b*sin(tau*j/n)) for j in range(n)])
    if key in {'lavender','silver','hair','snow','ash'}:
        offset=len(pieces[joint,key][0])
        for i,row in enumerate(rows):
            for j,p in enumerate(row):
                strand_coords[tuple(V(p))]=(.5+.27*cos(j*tau/n)+.21*sin(offset),1-i/(len(rows)-1))
    grid(key,rows,cap=True)


def arc(key,center,rx,ry,r,z=0,n=32):
    x,y,h=center
    sweep(key,[(x+rx*cos(tau*i/n),y+ry*sin(tau*i/n),h+z*sin(tau*i/n))
               for i in range(n+1)],r,6,ref=(0,0,1))


def build(name, arm=None):
    verts,faces,slots,groups=[],[],[],defaultdict(list)
    materials=[]
    for (bone,key),(vv,ff) in pieces.items():
        if key not in materials: materials.append(key)
        off=len(verts)
        groups[bone].extend(range(off,off+len(vv)))
        verts.extend(vv)
        faces.extend(tuple(i+off for i in f) for f in ff)
        slots.extend([materials.index(key)]*len(ff))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    for m in materials: mesh.materials.append(palette[m])
    for p,s in zip(mesh.polygons,slots):
        p.material_index=s
        p.use_smooth=len(p.vertices)==4
    if arm:
        obj.parent=arm
        for k,inds in groups.items():
            assert k in arm.data.bones,k
            obj.vertex_groups.new(name=k).add(inds,1,'REPLACE')
        obj.modifiers.new("Skin",'ARMATURE').object=arm
    pieces.clear()
    return obj
