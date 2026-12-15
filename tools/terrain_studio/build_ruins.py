"""Small, original MDX800 masonry and plant parts. All dimensions are world units."""
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw

from build_districts import Mesh, art

OUT = Path(__file__).resolve().parent / "assets/Ruins"
# Shared 4 x 4 atlas. Opaque, two-sided polygons, including the leaves.
STONE, SHADE, CAP, BARK, MOSS, IVY, LEAF, TIP, TRIM, BRASS, TILE, SEAL, CLAY, DARK, JADE, CHIP = range(16)


def atlas():
    rng = np.random.default_rng(8712)
    colors = [(175,164,133), (106,106,91), (211,195,149), (96,68,45),
              (66,91,40), (42,91,53), (99,141,59), (161,181,63),
              (45,100,96), (205,147,66), (141,136,105), (47,84,81),
              (154,83,45), (59,61,52), (86,203,169), (133,121,98)]
    img = Image.new("RGB", (512,512))
    y,x = np.mgrid[:128,:128]
    for k,color in enumerate(colors):
        grain = rng.normal(0,.048,x.shape)
        for n, strength in [(6,.22),(19,.12),(48,.09)]:
            cloud = Image.fromarray(rng.uniform(-1,1,(n,n)).astype("f"))
            grain += np.asarray(cloud.resize((128,128),Image.Resampling.BICUBIC))*strength
        shade = 1.13 - y*.002 + grain
        if k in (IVY, LEAF, TIP, BARK):
            shade += np.sin(x*.47 + np.sin(y/12))*.09
        if k in (STONE, SHADE, CAP, TILE, CHIP):
            shade -= .24*(np.minimum.reduce([x,y,127-x,127-y]) < 9)
            shade += .12*((y>8) & (y<13))
        tile = Image.fromarray(np.uint8(np.clip(shade[:,:,None]*color,0,255)))
        brush = ImageDraw.Draw(tile)
        if k in (STONE, CAP, TILE, CHIP):
            for i in range(3):
                a = int(rng.integers(16,104))
                brush.line([(a,0),(a-6,16),(a+5,24),(a-2,37),(a+1,51)],fill=(89,83,66),width=1)
            for i in range(65):
                u,v = int(rng.integers(0,128)),int(rng.integers(0,26))
                r = int(rng.integers(1,5))
                brush.ellipse((u-r,v-r,u+r,v+r), fill=(112+v,117+v,65+v))
        if k == TRIM:
            for v in (13,21,105,113):
                brush.line((0,v,128,v),fill=(236,187,86),width=4)
            for u in range(-36,158,48):
                brush.line([(u,32),(u+24,64),(u,96),(u-24,64),(u,32)],fill=(220,168,83),width=5)
                brush.ellipse((u-6,58,u+6,70),fill=(144,224,196))
        if k == SEAL:
            for r in (52,46,21,17):
                brush.ellipse((64-r,64-r,64+r,64+r),outline=(238,188,91),width=3)
            for i in range(12):
                a = math.tau*i/12
                brush.polygon([(64+r*math.cos(a+t),64+r*math.sin(a+t))
                               for r,t in [(20,-.14),(42,0),(20,.14)]], fill=(238,192,104))
            brush.ellipse((54,54,74,74),fill=(113,240,210))
        img.paste(tile, ((k%4)*128, (k//4)*128))
    return img


def chipped(m, w, d, bottom, top, cut, material, seed, worn=False):
    """Chamfered block with an uneven crown. Flat contact plane for stackable pieces."""
    rng = random.Random(seed)
    x, y = w/2, d/2
    rim = [(-x+cut,-y),(x-cut*.6,-y),(x,-y+cut),(x,y-cut*.8),
           (x-cut,y),(-x+cut*1.3,y),(-x,y-cut),(-x,-y+cut*.5)]
    foot = [(u,v,bottom) for u,v in rim]
    face = [(u*.985,v*.985,top-6-(rng.uniform(0,top*.42) if worn else 0)) for u,v in rim]
    cap = [(u*.95,v*.95,z+6) for u,v,z in face]
    for i in range(8):
        j = (i+1)%8
        m.face([foot[i],foot[j],face[j],face[i]], material if i%2==0 else CHIP)
        m.face([face[i],face[j],cap[j],cap[i]], CAP if i%3 else STONE)
    m.face(cap, material if worn else TILE, [(.5+u/w,.5-v/d) for u,v,_ in cap])
    m.face(foot[::-1], SHADE, [(.5+u/w,.5-v/d) for u,v,_ in reversed(foot)])


def plinth(m):
    chipped(m,210,210,-28,32,23,SHADE,9)
    m.shape(0,0,30,198,198,16,TRIM)
    m.shape(0,0,45,185,185,26,STONE,.86)
    m.shape(0,0,70,161,161,10,CAP,sides=8)


def drum(m):
    m.shape(0,0,-4,137,137,18,SHADE,.95,sides=12)
    m.shape(0,0,12,134,134,10,BRASS,sides=12)
    m.shape(0,0,21,122,122,172,STONE,.96,sides=12,cap=False)
    for i in range(8):
        a = math.tau*i/8
        x,y = 59*math.cos(a),59*math.sin(a)
        m.beam((x,y,31),(x*.97,y*.97,181),4.5,SHADE)
    m.shape(0,0,188,127,127,21,TRIM,sides=12)
    m.shape(0,0,208,134,134,12,CAP,sides=12)


def capital(m):
    m.shape(0,0,-5,136,136,21,CAP,1.13,sides=8)
    m.shape(0,0,16,165,165,27,TRIM,1.08)
    m.shape(0,0,42,183,183,16,BRASS)
    chipped(m,202,202,57,80,16,STONE,18)


def stump(m):
    m.shape(0,0,-15,146,146,34,SHADE,sides=8)
    m.shape(0,0,17,137,137,17,TRIM,sides=8)
    chipped(m,113,118,31,178,32,STONE,47,True)
    m.shape(21,23,117,57,44,80,CHIP,.2,(-24,8),5)


def arch(m):
    # 13 separate voussoirs. Spring on two column centres at X = +/-352.
    for i in range(13):
        a,b = math.pi*i/13,math.pi*(i+1)/13
        key = i==6
        def section(y, inner, outer):
            return [(math.cos(t)*r, y, math.sin(t)*r)
                    for t,r in [(a,inner),(b,inner),(b,outer),(a,outer)]]
        inner,outer = (258,461) if key else (290,415-6*(i%2))
        front,back = section(-82 if key else -68,inner,outer),section(68,inner,outer)
        m.face(front[::-1], TRIM if key else (STONE if i%3 else CAP))
        m.face(back, STONE)
        for j in range(4):
            m.face([front[j-1],front[j],back[j],back[j-1]], [CHIP,SHADE,CHIP,TILE][j])
        for r,mat in [(inner+7,BRASS),(outer-26,TRIM)]:
            m.face(section(-84 if key else -70,r,r+12)[::-1],mat)
        if key:
            m.front(0,-86,303,101,100,SEAL)


def fallen(m):
    # A horizontal broken shaft, with a fractured end and one surviving collar.
    for x,h,r,mat in [(-99,47,79,TRIM),(-57,65,66,STONE),(4,185,61,STONE),(178,28,64,CHIP)]:
        m.shape(0,0,x,r*2,r*2,h,mat,.95,sides=10)
    m.v = [(z-52,y,56-x) for x,y,z in m.v]


def lintel(m):
    chipped(m,448,155,-8,103,23,SHADE,3)
    m.front(0,-79,19,422,61,TRIM)
    m.shape(0,0,98,453,166,19,CAP,.98)
    m.shape(0,0,7,454,162,10,BRASS)


def tablet(m):
    chipped(m,208,122,-24,68,18,SHADE,7)
    m.shape(0,0,65,166,111,295,STONE,.87)
    m.front(0,-58,106,122,188,TRIM)
    m.front(0,-60,164,109,109,SEAL)
    m.shape(0,0,358,168,110,19,BRASS)
    m.shape(0,0,376,178,122,52,TRIM,.84)
    m.shape(0,0,428,141,90,89,CAP,.08,(7,0))


def sun(m):
    # Open centre and true depth. Pivot is on the hub, allowing a suspended medallion.
    for i in range(16):
        a,b = (i-.5)*math.pi/8,(i+.5)*math.pi/8
        def pt(t, r, y=0):
            return (r*math.cos(t),y,r*math.sin(t))
        for r,rr,y in [(119,142,-14),(141,156,-9)]:
            m.face([pt(a,r,y),pt(a,rr,y),pt(b,rr,y),pt(b,r,y)],TRIM if r==119 else BRASS)
        m.face([pt(a,156,-9),pt(a,156,12),pt(b,156,12),pt(b,156,-9)],BRASS)
        m.face([pt(a,119,12),pt(a,119,-14),pt(b,119,-14),pt(b,119,12)],SHADE)
        if i%2==0:
            m.beam(pt(a+.196,39),pt(a+.196,122),6,BRASS)
        m.face([pt(a,154),pt((a+b)/2,198 if not i%2 else 174,-13),pt(b,154)],CAP)
    m.shape(0,0,-12,110,44,24,BRASS)
    m.beam((0,0,-49),(0,0,49),43,TRIM)
    m.front(0,-45,-42,84,84,SEAL)
    # A pair of hangers recess into the lintel behind the upper rim.
    for sign in (-1, 1):
        m.beam((sign*46,0,133),(sign*33,78,216),7,BRASS)


def jar(m):
    for z,w,h,f,mat in [(-8,58,16,1.1,SHADE),(8,64,46,1.55,CLAY),(54,99,17,1,TRIM),
                        (71,99,29,.53,CLAY),(100,59,11,1.1,BRASS)]:
        m.shape(0,0,z,w,w,h,mat,f,sides=10)
    m.shape(0,0,111,51,51,1,DARK,sides=10)


def leaf(m, centre, tip, side, mat):
    c,t,s = map(np.array,(centre,tip,side))
    p = .6*c+.4*t
    vein = p + [0,-1.5,3]
    m.face([c,p+s,t,vein],mat)
    m.face([c,vein,t,p-s],LEAF if mat==TIP else IVY)


def vine(m):
    rng = random.Random(421)
    for k,length in enumerate([5,8,4,7,3]):
        x = (k-2)*38
        prev = (x,31,0)
        for j in range(length):
            q = (x+12*math.sin(k+j*1.4),-10-rng.uniform(0,12),9-28*j)
            m.beam(prev,q,2.6,MOSS)
            for side in (-1,1):
                leaf(m,q,(q[0]+side*rng.uniform(12,38),q[1]-14,q[2]-31),
                     (14,2,9*side),rng.choice((LEAF,IVY,TIP)))
            prev=q


def fern(m):
    for k in range(15):
        a = k*2.4
        u,v = math.cos(a),math.sin(a)
        r = 106-17*(k%4)
        h = 28+17*(k%5)
        p = (u*r*.58,v*r*.58,h+16)
        tip = (u*r,v*r,h*.68)
        s = (v*14,-u*14,0)
        leaf(m,(u*7,v*7,-7),p,s,IVY if k%3 else LEAF)
        leaf(m,p,tip,s,TIP if k%3 else LEAF)


def tree(m):
    # Asymmetric stone-rooted tree. Preserve open sky between the two upper boughs.
    rng = random.Random(337)
    for i in range(6):
        a = i*math.tau/6
        r = rng.uniform(78,137)
        x,y = r*math.cos(a), r*math.sin(a)
        m.shape(x,y,-18,20,21,104,BARK,2.3,(-x,-y))
    m.shape(0,0,-29,103,97,266,BARK,.54,(46,9),7)
    m.shape(45,9,225,61,65,166,BARK,.48,(-65,61),6)
    for i,(x,y,h,r) in enumerate([(-122,-67,295,126),(182,-40,361,116),(69,146,381,138),
                                    (-58,62,489,131),(-183,143,428,96)]):
        m.beam((30,8,141+i*24),(x,y,h),17-i,BARK)
        for n in range(2):
            dx,dy = rng.uniform(-52,52),rng.uniform(-47,47)
            w = r*(1.6-.24*n)
            m.shape(x+dx,y+dy,h-30+n*29,w,w*.92,55,IVY,1.16,sides=7,cap=False)
            m.shape(x+dx,y+dy,h+23+n*29,w*1.16,w*1.07,73,LEAF if (i+n)%3 else MOSS,
                    .33,(13,-4),7)
        for j in range(7):
            a = j*math.tau/7 + i
            u,v = math.cos(a),math.sin(a)
            m.face([(x+u*r*.43-v*35,y+v*r*.43+u*35,h+62),
                    (x+u*r*.43+v*35,y+v*r*.43-u*35,h+59),
                    (x+u*r*1.25,y+v*r*1.25,h-rng.uniform(2,54))],IVY if j%2 else LEAF)


PARTS = {
    "Jbas": ("Plinth",plinth,100,100), "Jcol": ("Drum",drum,64,64),
    "Jcap": ("Capital",capital,95,95), "Jbrk": ("Fracture",stump,65,65),
    "Jarc": ("Arch",arch,0,0), "Jfal": ("Fallen",fallen,174,65),
    "Jlin": ("Lintel",lintel,222,76), "Jtab": ("Tablet",tablet,99,56),
    "Jsun": ("SunWheel",sun,0,0), "Jurn": ("Vessel",jar,42,42),
    "Jivy": ("Creeper",vine,0,0), "Jfrn": ("Fern",fern,0,0),
    "Jtre": ("FigTree",tree,64,62),
    "Jblk": ("Ashlar",lambda m: chipped(m,250,152,-6,88,20,STONE,81),121,72),
    "Jrbl": ("Rubble",lambda m: chipped(m,169,125,-21,97,36,CHIP,17,True),73,55),
    "Jpav": ("Paver",lambda m: chipped(m,278,269,-41,12,26,STONE,62),0,0),
}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    texture = atlas()
    path = OUT/"Patina.blp"
    path.write_bytes(art.encode_blp1_jpeg(texture,quality=95))
    art.decode_and_verify_blp1(path,texture)
    catalog = {}
    for raw,(name,build,hx,hy) in PARTS.items():
        mesh = Mesh()
        build(mesh)
        tris = mesh.asset(name,OUT,r"Ruins\Patina.blp")
        lo,hi = np.floor(np.min(mesh.v,axis=0)),np.ceil(np.max(mesh.v,axis=0))
        catalog[raw]=dict(name=name,half=[hx,hy],triangles=tris,
                          bounds=[lo.astype(int).tolist(),hi.astype(int).tolist()])
        print(raw,name,tris)
    (OUT/"catalog.json").write_text(json.dumps(catalog,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
