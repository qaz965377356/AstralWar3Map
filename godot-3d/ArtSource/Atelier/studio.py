"""Cen Ji • A winter reed. Portrait maquette in mm, independent of the combat rig."""
import bpy,sys,random
from pathlib import Path
from math import *
from mathutils import Vector as V, Euler
from collections import defaultdict
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent))
from sculpt import curve
from mesh import palette, pieces, build, ball, sweep, loft, grid, bind, mat
random.seed(571)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
review=ROOT/'Review/Atelier'
review.mkdir(exist_ok=True,parents=True)
args=set(sys.argv[sys.argv.index('--')+1:]) if '--' in sys.argv else set()
is_test='draft' in args
proc=defaultdict(dict)
def init():
    for k,c in dict(face='ffffff',skin='efa998',rose='bc6056',nails='ffbdaf',lid='391424',liner='6c1a2c',
         pearl='fef6f7',rim='ffe7b4',gold='df9b53',bronze='7d4432',stitch='fee2b2',onyx='2d1c28',
         garnet='681123',silk='a2162f',poppy='bb1d30',shadow='560f26',lace='441720',
         leather='482127',boot='2d2025',hose='553d44',jade='10959c',white='fffafa',
         roots='928394',moon='e7deef',frost='fff6ff',slate='baadca',pearlgrey='d4c9da',
         light='fffbf7',wisp='f2e8fe',strand='b4a1bc',black='160913').items():
        metal=.83 if k in ['gold','bronze','rim'] else .28 if k in ['stitch','jade'] else 0
        rough=.22 if metal else .33 if k in ['boot','leather','onyx','nails'] else .57
        mat(k,c,metal,rough)
        m=palette[k]
        m.use_backface_culling=False
        bs=m.node_tree.nodes['Principled BSDF']
        if k in ('face','skin'):
            bs.inputs['Subsurface'].default_value=.085
            bs.inputs['Subsurface Radius'].default_value=(.02,.011,.007)
            bs.inputs['Specular'].default_value=.23
        if k in ('silk','pearl','poppy','garnet'):
            bs.inputs['Sheen'].default_value=.21
        hair=k in ('roots','moon','frost','slate','pearlgrey')
        fabric=k in ('silk','pearl','poppy','garnet','leather')
        if hair or fabric or k=='face':
            nodes=m.node_tree.nodes
            links=m.node_tree.links
            tex=nodes.new('ShaderNodeTexImage')
            file='Hair.png' if hair else 'Brocade.png' if fabric else 'Face.png'
            tex.image=bpy.data.images.load(str(HERE.parent/'Textures'/file),check_existing=True)
            tex.location=(-600,270)
            output=tex.outputs[0]
            if k!='face':
                mix=nodes.new('ShaderNodeMixRGB')
                mix.location=(-315,280)
                mix.blend_type='MULTIPLY'
                mix.inputs[0].default_value=1
                mix.inputs[1].default_value=m.diffuse_color
                links.new(output,mix.inputs[2])
                output=mix.outputs[0]
                bump=nodes.new('ShaderNodeBump')
                bump.location=(-300,-100)
                bump.inputs['Strength'].default_value=.25 if hair else .38
                bump.inputs['Distance'].default_value=.00065 if hair else .0011
                links.new(tex.outputs[0],bump.inputs['Height'])
                links.new(bump.outputs[0],bs.inputs['Normal'])
            links.new(output,bs.inputs['Base Color'])
            if hair:
                bs.inputs['Anisotropic'].default_value=.58
                bs.inputs['Roughness'].default_value=.36
    for im in bpy.data.images:
        if im.source=='FILE' and im.has_data:im.pack()
init()
bind('Static')
uvs={}
def sheet(k,rows,uv,loop=True,flip=False):
    start=len(pieces['Static',k][0])
    for i,rr in enumerate(uv):
        for j,co in enumerate(rr):uvs[k,start+i*len(rr)+j]=co
    grid(k,rows,loop,flip)
def finish(name,xf=None):
    if not pieces:return
    coords=[]
    for (_,k),(vv,ff) in pieces.items():
        for i,p in enumerate(vv):
            x,y,z=p
            coords.append(uvs.get((k,i),((x+.42*y)/295,z/295)))
            vv[i]=(xf(V(p)) if xf else V(p))*.001
    obj=build(name)
    mesh=obj.data
    layer=mesh.uv_layers.new(name="Atelier")
    layer.data.foreach_set("uv",[v for l in mesh.loops for v in coords[l.vertex_index]])
    uvs.clear()
    return obj

def path(key,points,r,n=8,flat=1,steps=6,ref=(0,-1,0)):
    line=curve(points,steps)
    if isinstance(r,list):
        rs=[max(.012,p.x) for p in curve([(v,0) for v in r],steps)]
    else:rs=r
    sweep(key,line,rs,n,flat,ref)
def gauss(x,w):return exp(-(x/w)**2)
def interp(profile,x):
    i=next((i for i,p in enumerate(profile) if p.x>=x),len(profile)-1)
    p,q=profile[max(0,i-1)],profile[i]
    return p.lerp(q,min(1,max(0,(x-p.x)/max(.0001,q.x-p.x))))
def beads(k,p,r):
    ball(k,p,(r,r,r),12,9)
