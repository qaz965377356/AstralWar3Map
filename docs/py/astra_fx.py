"""Silver dragon miracles. A single animated MDX per impact, no per-frame emit calls."""
from math import pi, tau, sin, cos
import numpy as np
from PIL import Image
from build_shunguang import Mesh, material
from build_astral_maiden import make_spin_keys_z



def textures(save_blp):
    y,x = np.mgrid[-1:1:256j,-1:1:256j]
    r,a = np.hypot(x,y),np.arctan2(y,x)
    bell = lambda t: np.exp(-t*t)
    # Astrolabe with two scalloped orbits, radial graduation and six star points.
    sigil = bell(79*(r-.83)) + .72*bell(124*(r-.9))
    sigil += bell(35*(r-.75))*(np.cos(48*a)**12)
    for sign in [-1,1]:
        sigil += .88*bell(61*(r-.55+sign*.19*np.cos(3*a)))
    sigil += bell(21*(r-.82))*np.cos(3*a)**80
    sigil += .27*bell(9*(r-.81))+.45*bell(12*(r-.47))
    star = bell(3*r)+bell(x*30)*bell(2.6*y)+bell(2.6*x)*bell(y*30)
    edge = .53*bell(2.1*y)+.75*bell(11*y)+.38*bell(35*(y-.35))
    scale = (y*4-.35*np.cos(5*pi*x))%1
    shell = (.12+.60*bell(12*(scale-.5))+.25*bell(6*(y+.82)))*(1-y*y)
    paths = []
    for key,alpha in [("Umbra",np.maximum(0,1-r*r)**1.3),("Dial",sigil),("Nova",star),
                      ("Silk",edge),("Scales",shell)]:
        rgba = np.dstack([np.ones_like(x)]*3+[np.clip(alpha,0,1)])
        path = "astra/textures/"+key+".blp"
        save_blp(Image.fromarray((255*rgba).astype("uint8")),path,opaque=False)
        paths.append(path.replace("/","\\"))
    return paths


def point(a,r,z):
    return r*cos(a),r*sin(a),z


def spiral(mesh,fn,n=48):
    mesh.strip([[fn(i/n,side) for side in (-1,1)] for i in range(n+1)])


def flare(mesh,c,r,h):
    x,y,z = c
    for a in (0,pi/2):
        mesh.face([(x+i*r*cos(a),y+i*r*sin(a),z+j*h)
                   for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])
    mesh.face([(x+i*r,y+j*r,z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]])


def build(save,save_blp):
    paths = textures(save_blp)
    lavender, honey, ice = (.71,.37,1), (1,.74,.29), (.3,.95,1)
    for name,col,r in [("Invocation",lavender,154),("GuidingStar",honey,42),
                       ("StarDew",(.18,1,.69),152),("ScaleWard",(.34,.63,1),146),
                       ("Starfall",honey,212)]:
        star,ward,sky = name=="GuidingStar",name=="ScaleWard",name=="Starfall"
        duration = 510 if star else (1480 if name=="Invocation" else 1900)
        end = duration
        tex = paths[:3] if star else paths[:5 if ward else 4]
        spec = dict(name=name,bounds_radius=540 if sky else 330,
                    sequences=[("Birth",0,end,True),("Death",end+10,end+140,True)],
                    textures=tex,materials=[material(0,"Blend")]+[material(i,"AddAlpha") for i in range(1,len(tex))],
                    bones=[dict(name="Root",pivot=(0,0,0))],geosets=[],geoset_anims=[],emitters=[])

        def node(label,**keys):
            spec["bones"].append(dict(name=label,parent=0,pivot=(0,0,0),**keys))
            return len(spec["bones"])-1

        def group(mat,bone,tint,keys):
            m = Mesh()
            fade = [(0,0),*keys,(end,0),(end+10,0),(end+140,0)]
            spec["geoset_anims"].append(dict(geoset_id=len(spec["geosets"]),color=tint,alpha=fade))
            spec["geosets"].append(dict(geo=m.geo,material_id=mat,bone_id=bone,unselectable=True))
            return m

        if star:
            b = node("Heart",rot=make_spin_keys_z(0,500,1),scl=[(0,.2),(145,1.2),(450,1),(510,.3)])
            flare(group(0,b,(.11,.03,.27),[(45,.73),(460,.6)]),(0,0,0),48,48)
            flare(group(2,b,(1,.71,.34),[(52,1),(470,1)]),(0,0,0),56,79)
            spec["emitters"].append(dict(name="Stardust",parent=0,pivot=(0,0,0),tex_id=2,
                speed=32,lat=120,grav=80,life=.33,rate=[(0,95),(480,90),(500,0)],l=26,w=26,
                c1=(1,1,1),c2=honey,c3=lavender,alpha=(240,190,0),scale=(32,19,2)))
            save(spec)
            continue

        dial = node("Orbits",rot=make_spin_keys_z(0,end,.38),
                    scl=[(0,.26),(175,1.04),(430,.93),(end,1.1)])
        for i,c,h in [(0,(.075,.025,.19),7),(1,col,10)]:
            group(i,dial,c,[(120,.95),(570,.91),(end-240,.32)]).face(
                [(x*r,y*r,h) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        # Layered rising ribbons. Ward closes into a crown, dew blooms outward in petals.
        bloom = node("Benediction",rot=make_spin_keys_z(0,end,-.63),
                     scl=[(0,.55,.55,.16),(300,1,1,1),(end-460,.95,.95,1.06),(end,1.19,1.19,1.4)])
        ribbons = group(3,bloom,ice if sky else col,[(160,.92),(720,.87),(end-260,.28)])
        pearls = group(2,bloom,honey if ward else lavender,[(270,.94),(end-600,.8)])
        for i in range(6):
            a = i*tau/6
            if ward:
                spiral(ribbons,lambda t,s:point(a+1.1*t,104-28*sin(pi*t),42+107*sin(pi*t)+s*8*sin(pi*t)))
                flare(pearls,point(a+.55,76,150),29,51)
            elif name=="StarDew":
                spiral(ribbons,lambda t,s:point(a+.42*sin(t*tau),42+62*sin(t*pi),
                                                  10+128*sin(pi*t)**2+s*15*sin(pi*t)))
                flare(pearls,point(a,104,138),29,47)
            else:
                spiral(ribbons,lambda t,s:point(a+1.8*t,r*(.7-.45*t)+s*13*sin(pi*t),12+198*t))
                flare(pearls,point(a+1.8,r*.25,210),29,48)
        if ward:
            shell = group(4,bloom,lavender,[(160,.75),(1230,.68),(1700,.1)])
            for j in range(36):
                def p(u,v):
                    return point(tau*u,111*cos(v*1.53),9+179*sin(v*1.53))
                for k in range(9):
                    uv = [(j/36,k/9),((j+1)/36,k/9),((j+1)/36,(k+1)/9),(j/36,(k+1)/9)]
                    shell.face([p(*q) for q in uv],uv)
        if sky:
            for j in range(3):
                t0 = 65+160*j
                rain = node("Rain"+str(j),trn=[(t0,0,0,335),(t0+420,0,0,40),(t0+540,0,0,12)])
                rays = group(3,rain,lavender,[(t0,0),(t0+150,.8),(t0+422,1),(t0+590,0)])
                tips = group(2,rain,honey,[(t0,0),(t0+340,1),(t0+501,.9),(t0+650,0)])
                for i in range(4):
                    a = i*pi/2+j*.55
                    flare(tips,point(a,97,0),43,65)
                    spiral(rays,lambda t,s:point(a,97+t*37+s*9*(1-t),t*169))
        spec["emitters"].append(dict(name="Ascend",parent=0,pivot=(0,0,12),tex_id=2,
            speed=180 if sky else 112,lat=42,grav=-38,life=.72,rate=[(0,0),(140,80),(410,24),(end-760,0)],
            l=r,w=r,c1=(1,1,1),c2=col,c3=lavender,alpha=(254,193,0),scale=(24,17,4)))
        save(spec)
