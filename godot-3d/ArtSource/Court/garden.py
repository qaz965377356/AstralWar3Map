"""Static courtyard set. Blender Z up, rear toward +Y. Bake colour into the scenery."""
import bpy, random, math
from mathutils import Vector as V
from math import sin,cos,pi,tau
from pathlib import Path
from collections import defaultdict
from functools import lru_cache

rng=random.Random(713)
uniform=rng.uniform
scene=bpy.context.scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
# Mesh batches share one surface each. The lantern paper uses a separate
# emissive surface so it can glow without adding a shadowed light per lantern.
sets=defaultdict(lambda:([],[],[]))
lights=[]
wood='612837'
bark='392638'
brass='d7a966'
dark='202437'
roof='285060'
stone='45506a'
silk='ffcd78'

@lru_cache(None)
def rgb(c):
    return V([((int(c[j:j+2],16)/255+.055)/1.055)**2.4 for j in (0,2,4)])

def face(points,c,k=1,layer='Garden'):
    vs,fs,cs=sets[layer]
    start=len(vs)
    vs.extend(points)
    fs.append(tuple(range(start,len(vs))))
    tint=rgb(c)*k
    cs.append(tint)

def column(p,q,w,r,c,n=8,layer='Garden',angle=0):
    p,q=V(p),V(q)
    basis=V((0,0,1)).rotation_difference(q-p)
    ring=[basis@V((cos(angle+tau*j/n),sin(angle+tau*j/n),0)) for j in range(n)]
    bottom=[p+w*u for u in ring]
    top=[q+r*u for u in ring]
    for j in range(n):face((bottom[j-1],bottom[j],top[j],top[j-1]),c,1,layer)
    face(top,c,1,layer)
    face(bottom[::-1],c,1,layer)

def block(p,x,y,z,c,angle=0,layer='Garden'):
    u=V((cos(angle),sin(angle),0))*x/2
    v=V((-sin(angle),cos(angle),0))*y/2
    w=V((0,0,z/2))
    b=[V(p)+a*u+d*v for a,d in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    for j in range(4):face((b[j-1]-w,b[j]-w,b[j]+w,b[j-1]+w),c,1,layer)
    face([q+w for q in b],c,1,layer)
    face([q-w for q in b[::-1]],c,1,layer)

def lantern(p,s):
    def ring(z1,z2,r1,r2,col,layer='Garden'):
        column(p+V((0,0,z1*s)),p+V((0,0,z2*s)),r1*s,r2*s,col,10,layer)
    ring(0,.09,.145,.145,brass)
    ring(.09,.22,.15,.242,'ff9d44','Lanterns')
    ring(.22,.49,.242,.242,silk,'Lanterns')
    ring(.49,.61,.242,.15,'ff9d44','Lanterns')
    for h in (.22,.34,.49):ring(h,h+.009,.244,.244,wood)
    ring(.61,.685,.145,.145,brass)
    for i in range(6):
        a=i*tau/6
        v=V((.241*s*cos(a),.241*s*sin(a),0))
        column(p+v+V((0,0,.22*s)),p+v+V((0,0,.49*s)),.008,.008,wood,4)
    lights.append(p+V((0,0,.34*s)))

def balustrade():
    for i in range(36):
        a=i*tau/36
        b=a+tau/36
        center=V((9.68*sin(a),9.68*cos(a),0))
        near=cos(a)<-.36
        for z,w,h,c in [(.065,.35,.13,stone),(.175,.26,.11,dark),(.253,.23,.046,brass)]:
            block(center+V((0,0,z)),w,w,h,c,-a)
        height=.35 if near else .64
        block(center+V((0,0,height/2)),.173,.173,height,wood,-a)
        block(center+V((0,0,height)),.226,.226,.066,brass,-a)
        if i%3==0:
            lantern(center+V((0,0,height+.036)),.63 if near else .87)
            if not near:column(center+V((0,0,height+.625)),center+V((0,0,height+.71)),.32,.073,roof,4,angle=pi/4-a)
        # Leave open bays for steps and the near side of the court.
        if cos(a+.08)<-.38 or i in (0,35):continue
        middle=V((9.644*sin((a+b)/2),9.644*cos((a+b)/2),0))
        for z,w,c in [(.14,.072,wood),(.43,.095,wood),(.50,.038,brass)]:
            block(middle+V((0,0,z)),1.68,.078,w,c,-(a+b)/2)
        for j in range(-2,3):block(middle+V((cos(a+.087)*.266*j,-sin(a+.087)*.266*j,.284)),.042,.041,.28,wood,-a-.087)
    for i in range(5):block((0,10+i*.39,-.12-i*.127),3.5,.43,.19,stone)
    for i in range(690):
        a=uniform(0,tau)
        r=uniform(6.55,9.88) if i<550 else uniform(.45,6.55)
        p=V((r*cos(a),r*sin(a),.005))
        u=V((uniform(-.03,.03),uniform(-.03,.03),0))
        v=V((-u.y,u.x,0))*.62
        face([p-u,p-v,p+1.4*u,p+v],rng.choice(['fcafc2','fdced3','df769b']),uniform(.7,1.2))

def eave(x,y,z,w,depth):
    # Pitched ceramic tiles with a raised hip at either end.
    def point(t,s,d):
        return V((x+t*w*(.85+.15*d),y+s*depth*d,z+depth*(.62*(1-d)**2+.2*abs(t)**5-.04*d)))
    n=32
    for s in [-1,1]:
        for j in range(n):
            a,b=2*j/n-1,2*(j+1)/n-1
            for i in range(4):
                f,g=i/4,(i+1)/4
                face([point(a,s,f),point(b,s,f),point(b,s,g),point(a,s,g)][::s],roof,uniform(.8,1.28))
                column(point(a,s,f),point(a,s,g),.032,.032,'407080',5)
            p,q=point(a,s,1),point(b,s,1)
            column(p,q,.064,.064,brass,6)
            column(p-V((0,0,.13)),q-V((0,0,.13)),.085,.085,wood,6)
    column(point(-1,1,0),point(1,1,0),.101,.101,brass)
    for s in [-1,1]:
        p=point(s,1,0)
        column(p,p+V((s*.36,0,.27)),.106,.014,brass)

def gate(x,y):
    for s in [-1,1]:
        p=V((x+s*2.43,y,-.5))
        column(p,p+V((0,0,4.3)),.209,.161,wood,12)
        for z,w,h,c in [(0,.49,.5,stone),(.48,.384,.23,dark),(.78,.28,.12,brass),
                         (3.27,.237,.058,brass),(3.61,.375,.2,wood),(3.91,.522,.23,wood)]:
            block(p+V((0,0,z)),w*2,w*1.5,h,c)
        lantern(V((x+s*2.98,y-.29,1.94)),1.21)
        column((x+s*2.98,y-.29,2.76),(x+s*2.98,y-.29,3.38),.019,.019,brass)
        block((x+s*1.85,y,1.96),.43,.056,1.91,'923648')
        block((x+s*1.85,y-.033,1.17),.41,.06,.05,brass)
    block((x,y,3.17),6.79,.57,.31,wood)
    block((x,y-.32,3.18),6.69,.04,.038,brass)
    block((x,y,3.52),6.98,1.21,.21,dark)
    eave(x,y,3.79,3.85,1.48)
    block((x,y-.34,3.16),1.63,.095,.63,brass)
    block((x,y-.41,3.16),1.55,.05,.56,roof)
    for i in range(-1,2):
        p=V((x+i*.36,y-.45,3.16))
        column(p,p+V((0,-.04,0)),.14,.14,brass,4)
    block((x,y,-.58),7,6,.54,stone)

def tree(p,s):
    def branch(a,b,r):
        column(a,b,r,r*.61,bark,7)
    origin=V(p)
    mid=origin+V((.32,0,1.84))*s
    branch(origin,mid,.29*s)
    for j in range(11):
        a=j*2.4
        end=mid+V((1.54*cos(a),1.37*sin(a),uniform(.6,2.01)))*s
        branch(mid,end,.12*s)
        for k in range(4):
            h=a+uniform(-1.36,1.36)
            tip=end+V((1.25*cos(h),1.34*sin(h),uniform(.24,1.24)))*s
            branch(end,tip,.056*s)
            for i in range(140):
                delta=V((rng.gauss(0,.46),rng.gauss(0,.39),rng.gauss(0,.21)))
                q=tip+delta*s
                u=V((uniform(-1,1),uniform(-1,1),uniform(-.97,.97)))*s*uniform(.048,.165)
                v=u.orthogonal().normalized()*u.length*.82
                tint=rng.choice(['cb7392','faacc0','fbd4d8','e18aa4','f5b8cf'])
                # Full UV cards for the five-petal blossom shader. Keep branch positions
                # and canopy density deterministic across the selection and combat shots.
                face([q-u*1.37,q-v*1.44,q+u*1.4,q+v*1.44],tint,max(.35,1+delta.z*1.47),'Sakura')

balustrade()
gate(-5.65,13.7)
for p,s in [((5.35,11.24,-.92),1.04),((-9.46,8.04,-1),1.49),((11.92,4,-1),1.26),
            ((-12,1,-1),1.18),((10,15,-1),1.72),((-9,20,-1),1.17)]:tree(p,s)
for i in range(46):
    x,y=uniform(-46,46),uniform(24,53)
    h=uniform(3,11)
    column((x,y,-2),(x+1,y,h),uniform(4,9),uniform(.33,1.98),rng.choice(['365475','284668','315576']),8)
for x,y,h in [(4.4,26,4),(-12,28,6),(15,26,8)]:
    for i in range(4):
        w=3.7-i*.54
        block((x,y,h+i*1.55-1),w*1.23,w*.92,1.75,wood)
        for j in range(-2,3):
            block((x+j*w*.217,y-w*.47,h+i*1.55-.82),w*.125,.06,.6,silk,layer='Lanterns')
        eave(x,y,h+i*1.55,w,w*.61)
    column((x,y,h+4.65),(x,y,h+7.3),.15,.03,brass)

for layer,(points,polys,tints) in sets.items():
    mesh=bpy.data.meshes.new(layer)
    mesh.from_pydata(points,[],polys)
    mesh.update()
    data=mesh.vertex_colors.new(name='Baked').data
    if layer=='Sakura':
        uv=mesh.uv_layers.new(name='Bloom').data
        for poly in mesh.polygons:
            for i,st in zip(poly.loop_indices,[(0,0),(0,1),(1,1),(1,0)]):uv[i].uv=st
        data=mesh.vertex_colors['Baked'].data
    for poly,tint in zip(mesh.polygons,tints):
        if layer=='Garden' and poly.center.length<18:
            # Bake short-range lantern bounce and contact onto the rail, gate and stairs.
            tint=tint+V((.48,.143,.033))*sum(max(0,1-(poly.center-p).length/1.32)**2 for p in lights)
        for i in poly.loop_indices:data[i].color=(*tint,1)
    scene.collection.objects.link(bpy.data.objects.new(layer,mesh))
dest=Path(__file__).resolve().parents[2]/'Game/Assets/Garden.glb'
bpy.ops.export_scene.gltf(filepath=str(dest),export_format='GLB',export_animations=False,export_colors=True)
print('GARDEN',dest,len(lights),'lights')
