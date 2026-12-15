"""Original static architecture for the three Stormwind Valley districts."""
import json
import math
from pathlib import Path

import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/"docs/py"))
import mdx800_codec as mdx
import war3_art_lib as art

OUT = HERE / "assets/Districts"
STONE, BLUE, GOLD, FLAG, WOOD, HIDE, STEEL, IVORY, BASALT, PURPLE, JADE, LAMP, SUN, SEAL, EMBER, BRONZE = range(16)
PIGMENTS = [
    (184,179,161), (35,95,176), (220,151,54), (19,57,132),
    (117,68,40), (168,43,24), (68,70,80), (231,204,148),
    (71,67,87), (94,48,133), (52,222,147), (252,176,55),
    (30,57,114), (35,30,54), (133,32,19), (158,90,48),
]


def atlas():
    rng = np.random.default_rng(297)
    img = Image.new("RGB", (512,512))
    y,x = np.mgrid[:128,:128]
    for idx,color in enumerate(PIGMENTS):
        light = 1.12-y*.0019 + rng.normal(0,.04,x.shape)
        if idx in (STONE,BASALT,BLUE,PURPLE):
            roof = idx in (BLUE,PURPLE)
            h,w = (16,25) if roof else (29,52)
            off = (y//h%2)*(w//2)
            u,v = (x+off)%w, y%h
            light += .055*np.sin(8.4*((x+off)//w)+25*(y//h))
            light -= (v==0)*.43 + (u==0)*.26
            light += (v==2)*.18 + (u==2)*.11
            if roof:
                light += .33*(v/h-.5) + .08*np.cos(6.28*u/w)
        elif idx==WOOD:
            light += .12*np.sin(.47*x+.8*np.sin(y*.06)) + .09*np.sin(x*1.13+y*.018)
            light -= .39*(x%31==0)
        elif idx in (GOLD,STEEL,BRONZE,IVORY,JADE):
            light += .18*np.cos(y*.12+.3) + .08*np.cos(x*.1)
            light += .18*np.exp(-((x-36)/18)**2)
        elif idx in (FLAG,HIDE,EMBER):
            light += .14*np.cos(x*.155 + y*.022)
        tile = Image.fromarray((light[...,None]*np.array(color)).clip(0,255).astype(np.uint8))
        d = ImageDraw.Draw(tile)
        gold, dark, white = (246,190,78),(40,30,33),(255,235,173)
        if idx in (FLAG,EMBER):
            d.rectangle((7,7,120,120), outline=gold, width=4)
            d.rectangle((14,14,113,113), outline=white, width=1)
            if idx == FLAG:
                for s in (-1,1):
                    for k in range(3):
                        d.polygon([(64+s*u,v+12*k) for u,v in [(8,54),(42-4*k,27),(35-4*k,44),(6,64)]],gold)
                d.polygon([(64,18),(75,56),(64,108),(53,56)],white)
                d.polygon([(64,39),(70,57),(64,77),(58,57)],(48,92,169))
            else:
                for s in (-1,1):
                    d.polygon([(64+s*u,v) for u,v in [(3,58),(23,52),(43,22),(31,65),(8,81)]],white)
                d.polygon([(64,25),(78,56),(64,101),(50,56)],dark)
                d.polygon([(64,41),(71,57),(64,78),(57,57)],(238,98,31))
        elif idx in (SUN,SEAL):
            accent = gold if idx==SUN else (80,245,157)
            for r in (56,51,39,15):
                d.ellipse((64-r,64-r,64+r,64+r),outline=accent,width=2)
            for k in range(16):
                ang = k*math.pi/8
                def polar(a,r):
                    return (64+r*math.cos(a),64+r*math.sin(a))
                tip = 49 if k%2==0 else 31
                d.polygon([polar(ang-.22,14),polar(ang,tip),polar(ang+.22,14)],accent)
                d.line([polar(ang,17),polar(ang,tip)],dark,width=1)
            d.ellipse((55,55,73,73),fill=accent)
        elif idx==LAMP:
            d.ellipse((24,10,104,104),fill=white)
            for a in [7,33,64,95,118]:d.line((a,0,a,128),dark,6)
            for a in [10,43,89,117]:d.line((0,a,128,a),dark,6)
        elif idx==HIDE:
            for u in (14,112):
                d.line((u,0,u,127), dark,3)
                for v in range(0,128,9):d.line((u-4,v,u+4,v+4),gold,2)
            d.line((0,111,127,111),gold,5)
        img.paste(tile, ((idx%4)*128, (idx//4)*128))
    return img


class Mesh:
    def __init__(self, lite=False):
        self.lite = lite
        self.v, self.faces, self.uv = [], [], []

    def face(self, points, mat, uv=None):
        start=len(self.v)
        self.v.extend(points)
        self.faces.append(tuple(range(start,len(self.v))))
        if uv is None:
            uv = [(0,1),(1,1),(.5,0)] if len(points)==3 else [(0,1),(1,1),(1,0),(0,0)]
        self.uv.append([((mat%4+.045+.91*u)/4,(mat//4+.045+.91*v)/4) for u,v in uv])

    def shape(self, x,y,z,w,d,h,mat, top=1, offset=(0,0), sides=4, cap=True):
        # Horizontal rectangles or regular polygon rings, ordered counter-clockwise.
        if self.lite and sides==8:
            sides=6
        if sides==4:
            ring=[(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]
        else:
            ring=[(.5*math.cos((2*i+1)*math.pi/sides),.5*math.sin((2*i+1)*math.pi/sides)) for i in range(sides)]
        base=[(x+w*a,y+d*b,z) for a,b in ring]
        tip=[(x+offset[0]+w*a*top,y+offset[1]+d*b*top,z+h) for a,b in ring]
        for i in range(sides):
            j=(i+1)%sides
            self.face([base[i],base[j],tip[j]]+([tip[i]] if top else []),mat)
        if cap and top:
            self.face(tip,mat,[(.5+a,.5-b) for a,b in ring])

    def beam(self,a,b,r,mat):
        u = np.subtract(b,a).astype(float)
        u /= np.linalg.norm(u)
        v = np.cross(u,[0,0,1] if abs(u[2])<.96 else [1,0,0])
        v /= np.linalg.norm(v)
        w = np.cross(u,v)
        offset=[r*(i*v+j*w) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        for k in range(4):
            p,q=offset[k-1],offset[k]
            self.face([a+p,a+q,b+q,b+p],mat)

    def front(self,x,y,z,w,h,mat):
        self.face([(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h)],mat)

    def ring(self,x,y,z,r,inner,mat,n=16):
        for k in range(n):
            points=[]
            for a,s in ((k,inner),(k,r),(k+1,r),(k+1,inner)):
                angle=math.tau*a/n
                points.append((x+s*math.cos(angle),y+s*math.sin(angle),z))
            self.face(points,mat)

    def asset(self,name,folder,texture=r"Districts\StoneAndSilk.blp"):
        data=(self.v,self.faces,self.uv)
        verts,normals,uvs,indices=mdx.prepare_geoset_mesh(*data)
        if len(verts)>1450 or len(indices)//3>620:
            raise ValueError(f"{name}: {len(verts)} vertices / {len(indices)//3} triangles")
        radius=math.ceil(max(math.dist((0,0,0),p) for p in verts))+8
        spec=dict(name=name,sequences=[("Stand",0,1000,False)], textures=[texture],
                  materials=[dict(tex_id=0,filter_mode="None",two_sided=True,unshaded=False,no_depth_set=False)],
                  bones=[dict(name="Root",pivot=(0,0,0))],bounds_radius=radius,
                  geosets=[dict(geo=data,material_id=0,bone_id=0,unselectable=True,min_radius=radius)])
        (folder/(name+".mdx")).write_bytes(mdx.compile_model(spec)[1])
        return len(indices)//3


def rampart(m):
    # Neighbour centres are 448 apart. Buried plinths overlap by 14.
    m.shape(0,0,-36,462,168,86,STEEL,.94)
    m.shape(0,0,44,452,142,147,STONE)
    m.shape(0,0,185,452,162,29,STEEL)
    m.shape(0,0,213,452,164,9,GOLD)
    m.shape(0,0,222,452,160,14,STONE)
    for x in (-186,-112,-38,38,112,186):
        m.shape(x,0,235,46,141,61,STONE,.93)
        if not m.lite:
            m.shape(x,0,295,49,149,10,STEEL)
    for x in (() if m.lite else (-145,145)):
        m.shape(x,0,10,48,196,178,STONE,.85)
        m.shape(x,0,171,52,179,15,GOLD)
    for sign in (-1,1):
        m.front(0,sign*72,64,74,119,FLAG)


def bastion(m):
    for z,r,h,tex,ratio in [(-45,364,109,STEEL,.91),(64,326,268,STONE,.93),
                            (328,310,48,STEEL,1.19),(375,371,16,GOLD,1),
                            (391,336,87,STONE,1),(478,419,32,STEEL,.95),
                            (510,411,187,BLUE,.29),(696,132,14,GOLD,1),(710,134,108,BLUE,0)]:
        m.shape(0,0,z,r,r,h,tex,ratio,sides=8)
    for i in range(0,8,2 if m.lite else 1):
        a=math.tau*i/8
        x,y=math.cos(a),math.sin(a)
        if not m.lite:
            m.beam((202*x,202*y,511),(54*x,54*y,700),4,GOLD)
        m.shape(141*x,141*y,398,36,36,65,LAMP)
        m.shape(152*x,152*y,82,23,23,244,STEEL)
    m.shape(0,0,803,15,15,112,GOLD)
    m.front(70,0,834,138,77,FLAG)
    m.front(0,-154,114,79,176,FLAG)


def arch(m):
    # Two arch faces, moulded voussoirs and an unobstructed 472-unit passage.
    for s in (-1,1):
        m.shape(s*292,0,-27,106,198,364,STONE)
        for z in (15,225,315):
            m.shape(s*292,0,z,126,226,24,STEEL)
        m.front(s*292,-101,85,78,131,FLAG)
    for k in range(12):
        a,b = k*math.pi/12, (k+1)*math.pi/12
        def point(angle, outer, y):
            return ((240+70*outer)*math.cos(angle),y,246+(124+65*outer)*math.sin(angle))
        for y in (-96,96):
            m.face([point(a,0,y),point(a,1,y),point(b,1,y),point(b,0,y)],STONE if k%2 else STEEL)
            m.face([point(a,1,y),point(b,1,y),(310*math.cos(b),y,448),(310*math.cos(a),y,448)],STONE)
        m.face([point(a,0,-96),point(b,0,-96),point(b,0,96),point(a,0,96)],STEEL)
    m.shape(0,0,441,687,231,23,GOLD)
    m.shape(0,0,464,676,217,129,BLUE,.26)
    m.shape(0,0,593,196,74,16,GOLD)
    m.front(0,-115,368,102,115,FLAG)
    for x in (-232,-132,132,232):
        m.shape(x,0,458,39,48,87,GOLD,.08)


def residences(m):
    for x,h,w in [(-107,226,212),(103,291,204)]:
        m.shape(x,0,-18,w,262,h+18,STONE)
        for z in (12,h*.47,h-16):
            m.shape(x,0,z,w+5,269,16,WOOD)
        for s in (-1,1):
            m.shape(x+s*(w/2-4),0,0,14,272,h,WOOD)
            for t in (-1,1):
                m.front(x+s*40,t*132,h*.59,36,55,LAMP)
                if not m.lite:
                    m.beam((x+s*90,t*138,h*.48),(x+s*12,t*138,h-15),5,WOOD)
        m.front(x,-132,0,57,100,WOOD)
        for y in (-139,139):
            m.face([(x-111,y,h),(x+111,y,h),(x,y,h+128)],STONE)
            m.front(x,y*1.01,h+19,42,52,LAMP)
        for s in (-1,1):
            roof = [(x+s*127,-154,h-12),(x+s*127,154,h-12),(x,154,h+144),(x,-154,h+144)]
            m.face(roof if s==1 else roof[::-1],BLUE)
            m.beam((x+s*126,-154,h-13),(x,-154,h+144),5,GOLD)
        m.shape(x,0,h+140,14,315,12,GOLD)
        m.shape(x+55,45,h+37,33,45,99,STONE)
        m.shape(x+55,45,h+130,42,56,16,STEEL)


def stall(m):
    for x in (-113,113):
        for y in (-61,61):m.shape(x,y,-8,13,13,161,WOOD)
    m.shape(0,0,-6,248,139,64,WOOD)
    m.shape(0,0,57,257,151,9,BRONZE)
    for i in range(7):
        x=-120+40*i
        mat=BLUE if i%2==0 else IVORY
        m.face([(x-20,-96,139),(x+20,-96,139),(x+20,30,208),(x-20,30,208)],mat)
        m.face([(x-20,30,208),(x+20,30,208),(x+20,102,158),(x-20,102,158)],mat)
        m.front(x,-96,109,40,38,mat)
        m.face([(x-20,-97,110),(x+20,-97,110),(x,-97,89)],mat)
        if not m.lite:
            m.shape(x*.83,-26,66,33,46,16,(HIDE,GOLD,JADE)[i%3],.81)
    m.shape(0,30,203,290,10,10,GOLD)


def royal_steps(m):
    for i in range(8):
        y=-175+i*50
        m.shape(0,y,-53,792,50,13*(i+1)+53,STONE)
        m.shape(0,y,13*(i+1),217,50,2,BLUE)
    for s in (-1,1):
        m.beam((s*402,-201,17),(s*402,201,121),18,STEEL)
        m.beam((s*400,-201,35),(s*400,201,139),5,GOLD)
        for y,z in ((-180,8),(178,100)):
            m.shape(s*400,y,z-45,57,57,109,STONE)
            m.shape(s*400,y,z+63,69,69,17,GOLD)


def palisade(m):
    for i in range(8):
        x=-175+50*i
        h=(179,137,162,198,154)[i%5]
        m.shape(x,0,-34,54,54,h+34,WOOD,cap=False)
        m.shape(x,0,h,54,54,67,IVORY,0,offset=(5,-6))
        if i in (1,5) and not m.lite:
            m.shape(x,-44,-26,38,36,199,WOOD,1,offset=(0,-62))
            m.shape(x,-106,172,38,35,57,STEEL,.05,offset=(0,-24))
    for z in (36,111):
        m.shape(0,0,z,411,75,17,BRONZE)
    m.front(0,-43,27,83,104,EMBER)


def tusk(m,x,y,s,scale):
    pos=(x,y)
    for a,b,z,h,r,end in [(-8,-4,-30,128,58,45),(0,-6,98,111,46,31),
                          (37,3,209,91,31,19),(68,9,300,67,19,1)]:
        dx=a*s*scale
        m.shape(*pos,z*scale,r*2*scale,r*2*scale,h*scale,IVORY,end/r,offset=(dx,b*scale),sides=4 if m.lite else 6,cap=False)
        pos=(pos[0]+dx,pos[1]+b*scale)


def war_gate(m):
    for s in (-1,1):
        x=296*s
        m.shape(x,0,-37,108,129,437,WOOD,.89)
        m.shape(x,0,378,131,141,46,STEEL,.8)
        for z in (24,262):m.shape(x,0,z,124,148,26,BRONZE)
        tusk(m,x,-99,-s,1.2)
        m.shape(s*303,0,420,84,80,121,HIDE,.08,offset=(s*35,0))
        m.front(x,-88,120,82,141,EMBER)
    m.shape(0,0,339,748,103,56,WOOD)
    for x in (-150,-86,0,86,150):
        m.shape(x,0,390,37,47,113-abs(x)*.31,STEEL,.08,offset=(x*.45,0))
    m.shape(0,0,294,141,121,157,BRONZE)
    m.front(0,-63,304,123,138,EMBER)


def lodge(m):
    m.shape(0,0,-24,357,302,147,WOOD,.90,sides=8)
    m.shape(0,0,120,371,313,24,BRONZE,sides=8)
    m.shape(0,0,142,420,369,144,HIDE,.38,sides=8)
    m.shape(0,0,284,174,150,24,STEEL,.88,sides=8)
    for k in range(0,8,2 if m.lite else 1):
        a=math.tau*(k+.5)/8
        x,y=math.cos(a),math.sin(a)
        m.beam((211*x,185*y,134),(62*x,55*y,313),7,WOOD)
    for s in (-1,1):
        if not m.lite:
            tusk(m, s*123, -105, s, .67)
    m.shape(0,-145,0,113,47,145,STEEL)
    m.front(0,-171,11,90,122,EMBER)
    for s in (-1,1):
        m.beam((s*67,-192,2),(s*52,-181,157),9,WOOD)
    m.shape(0,-160,142,165,113,40,HIDE,.78)


def supplies(m):
    for x,y,z in [(-74,0,0),(12,0,0),(-38,0,79)]:
        m.shape(x,y,z-5,80,88,80,WOOD)
        m.beam((x-35,y-46,z+2),(x+35,y-46,z+69),6,BRONZE)
        for off in (0,63):m.shape(x,y,z+off,85,92,9,BRONZE)
    if m.lite:
        return
    for x,y in [(91,-36),(79,49),(4,-79)]:
        m.shape(x,y,-7,74,74,92,WOOD,sides=6)
        for z in (12,58):m.shape(x,y,z,81,81,12,STEEL,sides=6,cap=False)


def bone_wall(m):
    m.shape(0,0,-25,394,110,72,BASALT)
    m.shape(0,0,42,394,118,13,PURPLE)
    m.shape(0,0,117,394,26,17,STEEL)
    for i in range(0,7,2 if m.lite else 1):
        x=-132+44*i
        h=125+52*(i%2)
        m.shape(x,0,50,20,25,h,STEEL,.74,sides=3,cap=False)
        m.shape(x,0,50+h,32,32,44,IVORY,0,sides=3)
    for s in (-1,1):
        m.shape(s*174,0,42,55,69,127,BASALT,.8)
        m.shape(s*174,0,167,63,78,72,PURPLE,0)


def obelisk(m):
    m.shape(0,0,-31,195,195,86,BASALT,.84,sides=8,cap=False)
    m.shape(0,0,54,166,166,18,PURPLE,sides=8)
    m.shape(0,0,72,143,143,169,BASALT,.69,sides=8,cap=False)
    m.shape(0,0,241,123,123,22,JADE,sides=8,cap=False)
    m.shape(0,0,262,151,151,31,STEEL,.83,sides=8)
    m.shape(0,0,292,94,94,63,JADE,1.38,sides=6)
    m.shape(0,0,355,130,130,119,JADE,0,sides=6)
    for s in (-1,1):
        m.shape(77*s,0,123,44,68,220,PURPLE,.33,offset=(37*s,0))
        m.shape(114*s,0,342,23,34,80,IVORY,.05,offset=(-22*s,0))
        m.front(0,s*67,106,77,105,SEAL)


def vault(m):
    m.shape(0,0,-24,377,322,67,STEEL,.95)
    m.shape(0,0,42,331,281,140,BASALT)
    m.shape(0,0,182,373,307,20,PURPLE)
    m.shape(0,0,201,359,302,96,BASALT,.48)
    m.shape(0,0,297,199,162,14,STEEL)
    m.shape(0,0,311,166,142,57,PURPLE,.45)
    for x in (-151,151):
        for y in (-127,127):
            m.shape(x,y,16,61,68,235,STEEL,.79)
            m.shape(x,y,251,74,74,117,IVORY,.04)
    m.shape(0,-151,37,128,54,121,PURPLE,.8)
    m.front(0,-180,50,97,102,SEAL)
    m.shape(0,-188,0,145,65,29,STEEL)
    m.shape(0,-173,29,133,48,14,BASALT)
    m.shape(0,0,365,39,39,88,JADE,.01)


def plaza(m, necro=False):
    mat = BASALT if necro else STONE
    edge = JADE if necro else GOLD
    m.shape(0,0,-6,590,590,10,mat,sides=16)
    m.ring(0,0,5,285,264,edge,16)
    m.ring(0,0,6,251,241,STEEL,16)
    m.ring(0,0,7,228,204,edge,16)
    m.shape(0,0,5,413,413,6,SEAL if necro else SUN,sides=16)
    for i in range(8):
        a=math.tau*i/8
        x,y=math.cos(a),math.sin(a)
        m.shape(262*x,262*y,4,37,37,20,edge,.7)
        if necro:
            m.shape(257*x,257*y,16,59,59,88,BASALT,.59,offset=(30*x,30*y))
            m.shape(287*x,287*y,104,33,33,60,JADE,0,offset=(22*x,22*y))


def great_hall(m):
    # An elevated colonnaded wing behind the native keep, with a stepped spire.
    m.shape(0,0,-30,852,223,373,STONE)
    m.shape(0,0,332,899,249,35,STEEL)
    for side in (-1,1):
        m.face([(-459,side*151,368),(459,side*151,368),(416,0,563),(-416,0,563)],BLUE)
    m.shape(0,0,556,861,29,21,GOLD)
    for x in (-383,-259,-130,130,259,383):
        m.shape(x,0,0,29,244,338,STEEL)
        m.front(x+40 if x<0 else x-40,-114,150,44,149,LAMP)
    m.shape(0,0,313,280,280,274,STONE,.87,sides=8)
    m.shape(0,0,586,278,278,36,GOLD,sides=8)
    m.shape(0,0,620,315,315,288,BLUE,.08,sides=8)
    m.shape(0,0,894,20,20,157,GOLD)
    m.front(99,0,932,197,111,FLAG)
    m.front(0,-148,406,94,166,FLAG)
    for x in (-403,403):
        m.shape(x,0,248,142,217,324,STONE)
        m.shape(x,0,569,166,245,28,GOLD)
        m.shape(x,0,597,185,266,225,BLUE,.06)
        m.front(x,-111,344,77,186,FLAG)


def war_drum(m):
    m.shape(0,0,-21,218,218,68,WOOD,.90,sides=8)
    m.shape(0,0,46,183,183,120,HIDE,1.12,sides=8)
    for z in (59,141):
        m.shape(0,0,z,211,211,18,STEEL,sides=8)
    m.shape(0,0,165,209,209,16,IVORY,sides=8)
    for k in (-1,1):
        m.beam((k*85,-99,180),(-k*49,36,192),6,WOOD)
        m.shape(-k*49,36,191,28,28,24,BRONZE,sides=6)
        m.shape(k*118,12,0,32,46,368,WOOD,.84)
        m.shape(k*118,12,343,64,71,80,IVORY,.0,offset=(k*26,0))
    m.front(0,-36,178,187,173,EMBER)
    m.shape(0,0,335,291,51,24,BRONZE)


def hearth(m):
    m.shape(0,0,-17,708,708,28,BASALT,.96,sides=16)
    m.ring(0,0,13,292,223,HIDE,16)
    m.ring(0,0,14,216,196,BRONZE,16)
    for a in range(0,12,2 if m.lite else 1):
        dx,dy=math.cos(math.tau*a/12),math.sin(math.tau*a/12)
        m.shape(147*dx,147*dy,5,64,64,42,STEEL,.84)
        if a%3:
            m.shape(310*dx,310*dy,5,41,41,23,BRONZE)
    for s in (-1,1):
        if not m.lite:
            tusk(m, s*248,101,s,.72)
        m.shape(s*260,-111,10,73,77,58,WOOD,sides=6)


def grave_arch(m):
    for s in (-1,1):
        x=s*154
        m.shape(x,0,-18,112,108,123,BASALT,.8)
        m.shape(x,0,103,93,91,190,PURPLE,.54,offset=(s*40,0))
        m.shape(x+s*40,0,290,57,59,190,IVORY,.02,offset=(s*27,0))
        m.beam((x,0,124),(0,0,245),22,STEEL)
        m.beam((x,-22,141),(0,-22,262),6,JADE)
    m.shape(0,0,205,89,92,129,PURPLE,1.18)
    m.front(0,-56,222,92,109,SEAL)
    m.shape(0,0,332,104,113,174,JADE,0,sides=6)
    m.shape(0,0,-12,218,128,117,BASALT,.8)
    m.front(0,-67,16,81,79,SEAL)
    m.shape(0,0,102,165,105,43,STEEL,.69)

def standard(m):
    m.shape(0,0,-5,306,390,10,HIDE)
    m.shape(0,0,5,284,364,3,EMBER)
    for sign in (-1,1):
        m.shape(sign*155,0,0,12,393,7,IVORY)
    for x in range(-140,141,40):
        m.face([(x-17,-191,4),(x+17,-191,4),(x,-237,4)],IVORY)


BUILDERS = {
    "Krug": ("WolfStandard", standard, 0, 0),
    "Kcit": ("SpireHall", great_hall, 422, 113),
    "Kdrm": ("WarDrum", war_drum, 120, 94),
    "Kpit": ("EmberPit", hearth, 0, 0),
    "Kgrv": ("GraveArch", grave_arch, 195, 60),
    "Kwal": ("CurtainWall", rampart, 224, 82),
    "Ktwr": ("CrownTower", bastion, 152, 152),
    "Karc": ("SunGate", arch, 0, 0),
    "Krow": ("RoyalQuarter", residences, 213, 131),
    "Kshp": ("SilkMarket", stall, 120, 75),
    "Kstp": ("KingsStair", royal_steps, 0, 0),
    "Ksun": ("SunCourt", plaza, 0, 0),
    "Kpal": ("Palisade", palisade, 202, 55),
    "Ktus": ("TuskGate", war_gate, 0, 0),
    "Klod": ("RedLodge", lodge, 168, 151),
    "Kbar": ("Stores", supplies, 111, 94),
    "Kfns": ("BoneFence", bone_wall, 195, 55),
    "Kobl": ("SoulBeacon", obelisk, 78, 78),
    "Ktom": ("Sepulchre", vault, 188, 165),
    "Ksig": ("SoulRing", lambda m: plaza(m, True), 0, 0),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    texture=atlas()
    path=OUT/"StoneAndSilk.blp"
    path.write_bytes(art.encode_blp1_jpeg(texture, quality=95))
    art.decode_and_verify_blp1(path,texture)
    catalog={}
    thin = OUT.parent / "DistrictsLite"
    thin.mkdir(exist_ok=True)
    for code,(name,fn,hx,hy) in BUILDERS.items():
        entry=dict(name=name,half=[hx,hy])
        for lite in (False,True):
            m=Mesh(lite)
            fn(m)
            if code == "Kstp":
                # The terrain already contributes the middle step's ground height.
                m.v = [(x,y,z-42) for x,y,z in m.v]
            count=sum(len(face)-2 for face in m.faces)
            if lite and count >= entry["triangles"]:
                continue
            entry["lite" if lite else "triangles"]=m.asset(name,thin if lite else OUT)
        print(code,name,entry["triangles"],entry.get("lite",""))
        catalog[code]=entry
    (OUT/"catalog.json").write_text(json.dumps(catalog,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
