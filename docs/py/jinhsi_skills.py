"""H011. World-unit meshes, +X forward, origin at the open jaws or ground contact."""
from math import sin, cos, pi, tau, radians
from pathlib import Path
import argparse

import build_astral_maiden as mesh
import mdx800_codec as codec
from mdx_animated_bounds import animated_bounds

ROOT = Path(__file__).resolve().parents[2]
GOLD, PEARL, AQUA = (1,.67,.23), (1,.94,.75), (.22,.94,1)
INK = (.09,.19,.28)
TEX = ["Porcelain","BeamTex","TemporalHalo","Spark","ShockRipple","Crater","DragonScale"]
# The atlas is shared with the costume. Give solid scales depth and keep light out of Z.
LAYERS = [(0,2),(6,2),(1,2),(1,4),(2,4),(3,4),(4,4),(5,2),(0,4),(2,2)]


class Effect:
    def __init__(self, name, end):
        self.end = end
        self.spec = dict(name=name, bounds_radius=1200,
            sequences=[("Birth",0,end,True),("Death",end+10,end+110,True)],
            textures=[rf"jinhsi\textures\Jinhsi{t}.blp" for t in TEX],
            materials=[dict(tex_id=t,filter_mode="Blend" if f==2 else "AddAlpha",
                            unshaded=True,two_sided=True,no_depth_set=i not in (0,1))
                       for i,(t,f) in enumerate(LAYERS)],
            bones=[dict(name="Root",pivot=(0,0,0))],geosets=[],geoset_anims=[])

    def node(self, name, **tracks):
        nodes = self.spec["bones"]
        nodes.append(dict(name=name,pivot=(0,0,0),parent=0,**tracks))
        return len(nodes)-1

    def add(self, geo, layer, bone, color, *alpha):
        parts = self.spec["geosets"]
        keys = sorted({0:0, **dict(alpha), self.end:0, self.end+10:0,self.end+110:0}.items())
        self.spec["geoset_anims"].append(dict(geoset_id=len(parts),color=color,alpha=keys))
        parts.append(dict(geo=geo,material_id=layer,bone_id=bone))

    def write(self, folder):
        raw = animated_bounds(codec.compile_model(self.spec)[1])
        path = folder/(self.spec["name"]+".mdx")
        path.write_bytes(raw)
        print(path.name,len(raw))


def chart(i):
    return ((32*i+3)/512,.03,(32*i+29)/512,.97)


def tube(points, dye=8, sides=6):
    return mesh.make_curved_tube([(p[:3],p[3]) for p in points],chart(dye),sides)


def panel(r,z):
    return mesh.make_quad_panel((-r,-r,z),(r,-r,z),(r,r,z),(-r,r,z))


def arc(r,w,start,stop,z,rise=0,steps=36):
    verts,faces,uvs=[],[],[]
    for i in range(steps+1):
        u=i/steps
        a=radians(start+(stop-start)*u)
        half=w*(.01+sin(pi*u)**.62)
        for side in (-1,1):
            verts.append(((r+half*side)*cos(a),(r+half*side)*sin(a),z+rise*u+side*half*.26))
        if i:
            faces.append((2*i-2,2*i,2*i+1,2*i-1))
            uvs.append([(u-1/steps,0),(u,0),(u,1),(u-1/steps,1)])
    return verts,faces,uvs


def jade_dragon(fx,node,phase,coil=False):
    """Sculpt in head space. W bends into a helix, E and R share a long curved neck."""
    porcelain,bronze,scales,light=[],[],[],[]
    def oval(at,size,dye):
        return mesh.make_ellipsoid(at,size,chart(dye),5,10)
    def spine(t):
        if coil:
            return (-94-184*sin(6.06*t),184*(1-cos(6.06*t)),27-196*t+23*sin(10*t))
        return (-94-535*t,105*sin(6.9*t)*sin(pi*t),26+122*sin(5.2*t)+40*t)
    def radius(t):
        return 33*(1-t**1.6)+1
    body=mesh.make_curved_tube([(spine(i/48),radius(i/48)) for i in range(49)],(.02,.02,.98,.98),12)
    scales.extend([oval((-78,0,24),(53,39,37),9),oval((-31,0,16),(36,22,14),6),
                   tube([(-79,0,9,24),(-44,0,-12,15),(-18,0,-22,10),(0,0,-19,4)],9,9)])
    # A plated brow, ivory fangs, forked gilt antlers and paired streamers.
    for s in (-1,1):
        bronze.append(tube([(1,12*s,13,2),(-34,20*s,27,4),(-68,28*s,51,8),
                            (-102,31*s,66,9),(-117,47*s,92,6),(-160,54*s,109,.4)],5,8))
        bronze.append(tube([(-102,33*s,67,6),(-136,56*s,74,5),(-176,74*s,91,.3)],5))
        bronze.append(tube([(-115,46*s,90,4),(-119,44*s,109,3),(-138,44*s,128,.2)],10))
        light.append(tube([(-31,22*s,21,.3),(-53,36*s,31,5),(-76,38*s,43,.5)],8))
        scales.append(tube([(-24,18*s,16,4),(-60,37*s,42,9),(-117,56*s,54,.1)],4))
        bronze.append(tube([(-12,17*s,11,2.3),(4,43*s,8,2),(-37,76*s,1,1.6),
                            (-89,96*s,15,1.3),(-123,120*s,11,.2)],5,5))
        for j in range(4):
            x=-12-j*10
            porcelain.append(tube([(x,12*s,8,3),(x-2,12*s,-3-j%2*5,.15)],8,5))
        for j in range(5):
            y,z=s*(18+6*j),54-j*12
            porcelain.append(tube([(-46,y*.54,z-8,3),(-96,y,z,13),(-136,y*1.46,z+24,9),
                                   (-193+j*11,y*2,z+26-j*6,.2)],2 if j%2 else 1))
    for i in range(18):
        t=i/20
        x,y,z=spine(t)
        xx,yy,zz=spine(t+.05)
        r=radius(t)
        porcelain.append(tube([(x,y,z+r*.62,r*.29),(xx,yy,zz+r*1.36,r*.24),
                               (2*xx-x,2*yy-y,zz+r*1.9,.2)],2,5))
        for s in (-1,1):
            light.append(tube([(x,y,z+r,.3),(x,y+s*r*.8,z+r*.68,2.3),
                               (xx,yy+s*r,zz,.15)],8,4))
    # Keep the snout pinned to the contact point, broaden the crest at battle scale.
    def crown(part):
        vs,fs,uvs=part
        return [(x,y*1.19,z*1.14) for x,y,z in vs],fs,uvs
    scales=list(map(crown,scales))
    bronze=list(map(crown,bronze))
    light[:2]=map(crown,light[:2])
    porcelain[:18]=map(crown,porcelain[:18])
    for parts,layer,tint in [([body],1,(.13,.46,.53)),(scales,0,(.62,.85,.97)),
                             (porcelain,0,(.91,.97,1)),(bronze,0,(1,.89,.71)),(light,8,AQUA)]:
        fx.add(mesh.merge_meshes(parts),layer,node,tint,*phase)


def seal(fx,radius,finish):
    node=fx.node("Orrery",rot=[(0,0,0,-51),(finish,0,0,14),(fx.end,0,0,90)],
                 scl=[(0,.20),(125,.97),(finish,1),(fx.end,1.08)])
    fx.add(panel(radius,5),9,node,INK,(90,1),(finish,.96))
    fx.add(panel(radius,7),4,node,GOLD,(90,.92),(finish,1))
    gold=mesh.merge_meshes([arc(radius*.93,11,j*60,j*60+51,10) for j in range(6)])
    fx.add(gold,3,node,PEARL,(120,.97),(finish,1))
    # Inlaid orbit and tapered rays catch the light at the four cardinal points.
    lines=[arc(r,5,0,360,10,steps=72) for r in (radius*.45,radius*.77)]
    for i in range(12):
        a=i*tau/12
        lines.append(tube([(radius*r*cos(a),radius*r*sin(a),11,w)
                           for r,w in ((.34,.1),(.44,3.4),(.7,.2))],8,4))
    fx.add(mesh.merge_meshes(lines),8,node,GOLD,(90,.87),(finish,.98))
    chips=[]
    for i in range(32):
        a=tau*i/32
        r=radius*(.51+.32*sin(i*4)**2)
        h=26+56*(i%5)
        chips.append(tube([(r*cos(a),r*sin(a),h-21,.2),(r*cos(a),r*sin(a),h,5),
                          (r*cos(a),r*sin(a),h+12,.2)],8,4))
    flakes=fx.node("Scales",trn=[(0,0,0,-38),(fx.end,0,0,85)],rot=[(0,0,0,0),(fx.end,0,0,-59)])
    fx.add(mesh.merge_meshes(chips),8,flakes,GOLD,(125,.96),(finish,.9))


def flare(fx,r,start):
    node=fx.node("Impact",scl=[(start,.08),(start+85,.81),(start+205,1),(fx.end,1.06)])
    fx.add(panel(r,8),7,node,(.5,.5,.55),(start,0),(start+75,.94),(start+240,.83))
    fx.add(panel(r,12),6,node,GOLD,(start,0),(start+65,1),(start+210,.8))
    rays=[]
    for i in range(19):
        a=tau*i/19
        k=r*(.42+.53*cos(i*32)**2)
        rays.append(tube([(0,0,10,.1),(k*.32*cos(a),k*.32*sin(a),k*.18,5),
                          (k*cos(a),k*sin(a),k*(.27+.34*sin(i)**2),.1)],8,4))
    fx.add(mesh.merge_meshes([arc(r*.80,21,60*i,60*i+55,15,25) for i in range(6)]),
           3,node,PEARL,(start,0),(start+140,.98),(start+275,.85))
    fx.add(mesh.merge_meshes(rays),8,node,GOLD,(start,0),(start+100,.98),(start+220,.4))
    fx.add(mesh.make_crossed_planes(r*.93,r*.91,r*.35,3),5,node,PEARL,(start,0),(start+65,1),(start+170,.54))


def afterimage(folder):
    """Freeze the actual 220 ms grip, including the hair and costume, in local space."""
    import sys
    import numpy as np
    sys.path.insert(0, str(ROOT/"tools/vfx_studio"))
    from render_preview import eval_node_matrices, parse_mdx_file, skin_geoset
    hero = parse_mdx_file(folder/"Jinhsi.mdx", folder.parents[1])
    seq = next(s for s in hero["seqs"] if s["name"]=="Spell Throw")
    bounds = (seq["start"],seq["end"])
    mats = eval_node_matrices(hero,bounds[0]+220,bounds)
    fx = Effect("TidalEcho",360)
    fx.spec["textures"] = [t["path"] for t in hero["textures"]]
    fx.spec["materials"] = [dict(tex_id=i,filter_mode="Blend",unshaded=True,
                                  two_sided=False,no_depth_set=True)
                            for i in range(len(hero["textures"]))]
    drift = fx.node("Echo",trn=[(0,0,0,1),(360,-44,0,14)])
    for mat in range(len(hero["textures"])):
        pieces=[]
        for g in hero["geosets"]:
            if g["materialId"]!=mat:
                continue
            pts,_=skin_geoset(g,mats)
            tris=np.array(g["indices"]).reshape(-1,3)
            uv=np.array(g["uvs"]).reshape(-1,2)
            pieces.append((pts.tolist(),tris.tolist(),uv[tris].tolist()))
        fx.add(mesh.merge_meshes(pieces),mat,drift,(.16,1.,.96),(0,.61),(115,.45),(250,.13))
    return fx


def builds():
    fx=Effect("TidalCut",540)
    swing=fx.node("Sweep",rot=[(0,0,0,-78),(120,0,0,2),(340,0,0,70),(540,0,0,103)],
                  scl=[(0,.68),(112,1),(540,1.09)])
    cut=arc(134,27,-116,119,12,66)
    fx.add(cut,2,swing,INK,(20,.98),(260,.81))
    fx.add(cut,3,swing,GOLD,(25,1),(268,1))
    fx.add(arc(139,9,-94,121,17,63),3,swing,PEARL,(32,1),(230,1))
    fx.add(arc(119,13,-168,56,6,40),3,swing,AQUA,(70,.95),(285,.77))
    yield fx
    fx=Effect("TidalWake",490)
    flow=fx.node("Flow",scl=[(0,.84),(50,1),(490,1)])
    trails=[]
    for i in range(5):
        def stream(u):
            twist=sin(tau*u+i*.93)
            y=(i-2)*36*(.48+.51*sin(pi*u)) + 23*twist
            z=42+18*sin(7*u+i*.55)+i*3
            return (600*u,y,z,.1+sin(pi*u)**.75*(2+i%2*2))
        trails.append(tube([stream(j/27) for j in range(28)],2,5))
    fx.add(mesh.merge_meshes(trails),0,flow,(.25,.91,1),(25,.61),(142,.41))
    filaments=[]
    for s in [-1,1]:
        def edge(t,side):
            return (600*t,s*(95+24*sin(pi*t*1.25)+side*12*sin(pi*t)),16+12*t)
        for i in range(20):
            a,b=i/20,(i+1)/20
            filaments.append(mesh.make_quad_panel(edge(a,-1),edge(b,-1),edge(b,1),edge(a,1),(a,0,b,1)))
    fx.add(mesh.merge_meshes(filaments),3,flow,AQUA,(12,.93),(155,.82))
    motes=[]
    for i in range(21):
        a=i*2.40
        x,y,z=380+194*cos(a),136*sin(a),46+35*cos(4*a)
        motes.append(tube([(x-21,y-4,z,.1),(x,y,z+5,2.6),(x+6,y+1,z+6,.1)],8,4))
    fx.add(mesh.merge_meshes(motes),8,flow,GOLD,(25,.98),(188,.87))
    yield fx
    fx=Effect("JadeDial",960)
    seal(fx,455,650)
    yield fx
    fx=Effect("JadeAscent",855)

    # Centre of the helix is (-94,184) in mouth space.
    orbit=fx.node("Orbit",rot=[(i*140,0,0,i*42-68) for i in range(8)],
                  trn=[(0,0,0,-105),(285,0,0,0),(985,0,0,106)],
                  scl=[(0,.40),(225,.96),(585,1),(985,1.03)])
    coil=fx.node("Spiral",trn=[(0,94,-184,206),(985,94,-184,206)])
    fx.spec["bones"][coil]["parent"]=orbit
    jade_dragon(fx,coil,[(85,.77),(365,.88),(600,.50),(795,0)],True)
    yield fx
    fx=Effect("JadeHerald",715)
    head=fx.node("Jaws",rot=[(0,0,13,0),(365,0,13,0),(715,0,-14,0)],
                 scl=[(0,.8),(65,1),(375,1),(715,.7)])
    jade_dragon(fx,head,[(0,.69),(55,1),(360,1)])
    fx.add(mesh.make_crossed_planes(94,104,0,3),5,head,PEARL,(0,1),(288,.91))
    yield fx
    fx=Effect("SunThread",485)
    beam=fx.node("Breath",rot=[(0,0,0,0),(235,105,0,0),(485,201,0,0)])
    for size,mat,tint,power in [(37,2,INK,.96),(32,3,GOLD,.9),(12,3,PEARL,.95)]:
        fx.add(mesh.make_beam_cross_x(0,600,size,size*.85,3),mat,beam,tint,(0,power),(252,power))
    yield fx
    fx=Effect("SunBloom",615)
    flare(fx,210,0)
    yield fx
    fx=Effect("Yearfall",920)

    dive=fx.node("Plunge",trn=[(0,-250,0,540),(350,-180,0,425),(515,-105,0,296),
                               (650,0,0,8),(920,0,0,6)],
                 rot=[(0,0,18,-24),(350,0,45,0),(620,0,66,0),(920,0,73,0)],
                 scl=[(0,.51),(280,1.47),(625,1.72),(720,1.4),(920,.3)])
    jade_dragon(fx,dive,[(95,.50),(300,.98),(650,1),(735,.32),(770,0)])
    yield fx
    fx=Effect("Yearburst",680)
    flare(fx,455,0)
    yield fx


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--resource",type=Path,default=ROOT/"map/resource")
    folder=parser.parse_args().resource/"jinhsi/models"
    folder.mkdir(exist_ok=True,parents=True)
    afterimage(folder).write(folder)
    for effect in builds():
        effect.write(folder)
