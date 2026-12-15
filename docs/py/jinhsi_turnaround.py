"""H011 body-only rebuild. Coordinates follow the project's 01-model orthographic plate.
Work in plate pixels (depth, screen right, row). +X forward, +Z up at export.
The original attack contacts and bone order are kept. No ability or FX output.
"""
from pathlib import Path
import argparse, sys, math
from math import sin,cos,pi,tau,radians,sqrt
from copy import deepcopy
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/vfx_studio"))
import mdx800_codec as codec
from hero_mdx_finalize import inject_standard_parts,portrait_motion,portrait_camera,portrait_icons
from mdx_animated_bounds import animated_bounds
from build_jinhsi_hero import build_jinhsi_bones
from war3_art_lib import encode_blp1_jpeg
from render_preview import parse_mdx_file
import render_preview as studio

ART=ROOT/"docs/art/jinhsi_rework"
REF=ART/"01-model.png"
S=.141
def world(x,y,v):
    return (x*S,y*S,(927-v)*S)

# Longitudinally unwrapped fabric, skin, jewellery and hair ramps. Each chart has
# 3px bleed on either side. Keep the pearl fibres off the gold and skin charts.
DYES=[
    ("ffebe1","ffd4c7","cf8e92"), # 0 face and hands
    ("fffaff","d7daed","7b80a4"), # 1 hair
    ("f7f7ff","a7c2db","526e95"), # 2 hair ends
    ("fffaff","dde3f1","a6a8c2"), # 3 boots
    ("484755","252334","101422"), # 4 black lacquer
    ("fff1b5","c59657","66472e"), # 5 bronze
    ("a7d0d4","629ca5","245061"), # 6 turquoise
    ("e7f2ff","a6c6eb","657fae"), # 7 ribbon
    ("ffffff","e6ebfa","96a4c0"), # 8 white cape
    ("80cfed","428caf","1d3853"), # 9 jade
    ("f5ead7","9a8668","332b32"), # 10 aged gold
    ("484958","282833","161319"), # 11 hem ink
    ("b6ccea","8692b0","545978"), # 12 hair shadow
    ("e0ecf6","9db1ca","5a6a8e"), # 13 lining
    ("f6f2ff","ecbda7","ac6769"), # 14 ear
    ("dfeafa","b1b9d2","697092")] # 15 pearly
def ramp_atlas():
    a=np.empty((512,512,3),dtype=np.uint8)
    v,u=np.mgrid[0:512,0:32]
    u=np.clip((u-2)/27,0,1);v=v/511
    for i,p in enumerate(DYES):
        high,mid,low=[np.array(list(bytes.fromhex(k))) for k in p]
        t=np.cos(u*tau)*.82+.10
        if i in (1,2,12,15):
            t=t-.105+.075*np.cos(u*63+np.sin(v*5))+.065*np.sin(u*104+v*6)
            t-=.34*(np.sin(7*v+u*6)>.90)
            t+=.33*np.exp(-((v-.35+.037*np.cos(19*u))/.047)**2)
            t-=.20*(v>.75)
        elif i in (5,10,9):
            t=np.cos(2*tau*u-.4)+.23+.18*np.sin(24*v)
        elif i in (6,7,8,13):
            t=np.cos(2*tau*u)*.20+.12+.22*np.sin(pi*u)**2
            if i in (8,13): t-=.35*v+.14*np.cos(8*pi*u)
            if i in (6,7): t-=.7*((u<.05)|(u>.95))
        else:
            t=t-.18*((u>.24)&(u<.75))+.065*np.cos(9*v)
        rgb=mid+(high-mid)*np.clip(t,0,1)[:,:,None]+(low-mid)*np.clip(-t,0,1)[:,:,None]
        if i==2:
            rgb=rgb*(1-v[:,:,None]*.28)+np.array([69,146,183])*v[:,:,None]*.28
        a[:,32*i:32*i+32]=np.clip(rgb,0,255)
    return Image.fromarray(a)
def textures(dst):
    # Extract UV islands from the supplied turnaround into the two 256x512 charts.
    plate=Image.open(REF).convert('RGB')
    cloth=Image.new('RGB',(512,512))
    for i,x in enumerate((114,795)):
        cloth.paste(plate.crop((x,191,x+256,703)),(256*i,0))
    face=Image.open(ART/"FaceSource.png").convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
    names=[]
    for name,image in [('Brocade',cloth),('Porcelain',ramp_atlas()),('Visage',face)]:
        f=Path("jinhsi/textures")/("Jinhsi"+name+".blp")
        (dst/f).parent.mkdir(exist_ok=True,parents=True)
        (dst/f).write_bytes(encode_blp1_jpeg(image,quality=95))
        names.append(str(f).replace("/","\\"))
    return names

def uv(i,u=.05,v=.5):
    return (1,(32*i+2.5+27*u)/512,(3+v*505)/512)
def front(y,v):return (0,(127+y)/512,(v-191)/512)
def rear(y,v):return (0,(384-y)/512,(v-191)/512)
def weight(w):
    return tuple(w) if isinstance(w,(tuple,list)) else (w,)

class Mesh:
    def __init__(self):
        self.p=[];self.f=[];self.t=[];self.groups=[];self.gidx=[]
    def surface(self,rows):
        start=len(self.p)
        cols=len(rows[0]); tex=[]
        for j,row in enumerate(rows):
            for i,(p,b,t) in enumerate(row):
                k=len(self.p); self.p.append(world(*p));tex.append(t[1:])
                g=weight(b)
                if g not in self.groups:self.groups.append(g)
                self.gidx.append(self.groups.index(g))
                if i and j:
                    q=(k-cols-1,k-cols,k,k-1)
                    self.f.append(q)
                    self.t.append([tex[z-start] for z in q])
    def data(self,m):
        return dict(geo=(self.p,self.f,self.t),material_id=m,vert_groups=self.gidx,matrix_groups=self.groups)

parts={}
def surf(rows):
    tex=rows[0][0][2][0]
    if not detailed:
        n=len(rows[0])-1
        m=len(rows)-1
        nx=max(3,round(n*.70))
        mx=m if m<4 else max(3,round(m*.75))
        if section=='face':nx=14 if n==20 else 7;mx=10
        if section=='legs' and m>8:nx=8
        if section=='hair' and m>3:mx=max(3,round(m*.64))
        if section=='hair' and m==8 and n==6:mx=m
        if section=='locks' and m==5:mx=m
        if section=='hair' and n==24:nx=20;mx=8
        if section=='hair' and m==5 and n==5:mx=5
        if section=='locks' and m>=10:mx=m
        if m==3 and n>=5:mx=2
        if section=='blade' and m>2:mx=2;nx=min(nx,3)
        if section=='arms' and m==2:nx=min(3,n)
        if section=='torso' and m==5 and n==20:nx=10;mx=3
        nx=min(nx,n)
        ids=[round(i*n/nx) for i in range(nx+1)]
        rows=[[rows[round(j*m/mx)][i] for i in ids] for j in range(mx+1)]
    key=(section,tex)
    if key not in parts:parts[key]=Mesh()
    parts[key].surface(rows)
def bind(b,i):
    return b[i] if isinstance(b,list) else b
def loft(path,bone,mat,n=10,a0=0,a1=360):
    # Horizontal ellipses at anatomical landmarks. No radius is shared between axes.
    rows=[]
    for j,(v,x,y,rx,ry) in enumerate(path):
        row=[]
        for i in range(n+1):
            u=i/n;a=radians(a0+(a1-a0)*u)
            p=(x+rx*cos(a),y+ry*sin(a),v)
            t=mat(p,a,j,u) if callable(mat) else uv(mat,u,j/max(1,len(path)-1))
            row.append((p,bind(bone,j),t))
        rows.append(row)
    surf(rows)
def tube(path,bone,mat,n=6):
    # Parallel-transport a shaped section along the strand or the seam.
    a=np.asarray([r[:3] for r in path],float)
    rows=[]
    ref=np.array((1.,0.,0.))
    for j,row in enumerate(path):
        d=a[min(j+1,len(path)-1)]-a[max(0,j-1)]
        d/=max(1e-7,np.linalg.norm(d))
        if abs(d@ref)>.992:ref=np.eye(3)[np.argmin(abs(d))]
        ref=ref-d*(d@ref);ref/=np.linalg.norm(ref)
        alt=np.cross(d,ref)
        ring=[];t=j/(len(path)-1)
        for i in range(n+1):
            u=i/n;ang=u*tau
            p=a[j]+ref*cos(ang)*row[3]+alt*sin(ang)*row[-1]
            ring.append((p,bind(bone,j),uv(mat,u,t)))
        rows.append(ring)
    surf(rows)
def bead(x,y,v,rx,ry,rz,b,m,n=6):
    loft([(v-rz,x,y,.15,.15),(v-rz*.42,x,y,rx*.9,ry*.9),(v+rz*.38,x,y,rx,ry),(v+rz,x,y,.1,.1)],b,m,n)
def strip(path,bone,mat,n=3):
    rows=[]
    for i,(x,y,v,dx,dy,dv,bow) in enumerate(path):
        row=[]
        for k in range(n+1):
            t=k/n; h=2*t-1
            p=x+dx*h+bow*(1-h*h),y+dy*h,v+dv*h
            row.append((p,bind(bone,i),mat(p,i,t) if callable(mat) else uv(mat,t,i/(len(path)-1))))
        rows.append(row)
    surf(rows)
def loop(base,ax,ay,rad,b,m,n=10):
    path=[]
    for j in range(n+1):
        a=tau*j/n
        p=np.array(base)+np.array(ax)*cos(a)+np.array(ay)*sin(a)
        path.append((*p,rad))
    tube(path,b,m,4)
def mantle():
    global section
    section='torso'
    loft([(193,3,0,13,16),(218,3,0,15,17),(248,0,0,26,34)],(3,4),0,10)
    # Curved front / back panels, with distinct registration around the belt.
    body=[(229,-1,0,21,25),(237,-1,0,23,50),(252,2,0,28,45),
          (273,8,0,39,43),(286,8,0,40,44),(303,4,0,33,42),
          (326,1,0,28,39),(347,0,0,28,37),(364,0,0,31,42),
          (395,-1,0,38,53),(430,-1,0,38,57),(452,0,0,38,56),(481,0,0,39,57)]
    weights=[3,3,3,3,3,3,(2,3),2,(1,2),1,1,1,1]
    for side in [0,1]:
        def cloth(p,a,j,u):
            x,y,v=p
            if side:return rear(y*.92,min(v,361)) if v<361 else uv(4,.75+u*.25,(v-361)/140)
            return front(y*.97,v) if v<354 else uv(4,u*.55+.2,(v-354)/160)
        # Separate the skirt base from the painted bodice.
        loft(body[:8],weights[:8],cloth,12,-90+180*side,90+180*side)
    loft(body[7:],weights[7:],4,14)
    # Stiff brocade collar, scalloped black shoulder cape, asymmetrical arm pieces.
    collar=[(203,3,0,16,17),(208,3,0,17,18),(224,1,0,21,20),(231,0,0,28,32)]
    loft(collar,3,4,14)
    loft([(203,3,0,16.6,17.7),(205,3,0,17,18.2)],3,5,14)
    for side in (0,1):
        rows=[]
        for j,(v,rx,ry,c) in enumerate([(221,23,20,0),(226,30,34,2),(231,33,56,1),(240,36,54,1),(252,37,49,0),(258,38,47,0)]):
            row=[]
            for k in range(21):
                a=pi*(k/20-.5+side)
                y=ry*sin(a);x=rx*cos(a)
                vl=v+(j/5)**2*(-22*max(0,1-abs(sin(a))*1.8)-13*abs(sin(a))**8)
                if side:vl+=j*2.2
                t=(rear if side else front)(y*.86,min(244,max(227,vl-2)))
                row.append(((x,y,vl),3,t))
            rows.append(row)
        surf(rows)
        tube([(*z[0],.96) for z in rows[-1]],3,5,4)
    for sign in (-1,1):
        loop((29,sign*8,225),(0,5.8*sign,-2),(0,2,3.2*sign),1.2,3,5,8)
        tube([(25,sign*14,224,1.1),(31,sign*5,227,1.5),(28,0,222,.9)],3,5,4)
    bead(31,0,225,3,3,3.4,3,5,6)
    # Sash clasp and waist.
    loft([(327,1,0,29,40),(344,0,0,30,39),(353,0,0,30,40)],2,4,16)
    for side in (-1,1):
        strip([(23,side*15,326,0,19,-3*side,6),(25,side*13,340,0,17,-2*side,6),(30,side*10,354,0,13,-1*side,4)],2,lambda p,i,t:front(p[1],p[2]),4)
        loop((34,side*5,349),(0,4.6,0),(0,1,2.8),1.0,2,5,7)
    bead(35,0,349,2,2.4,2.4,2,5,5)

def head():
    global section
    section='face'
    # Quasi-orthographic face UV. A broad soft plane across both eyes, rounded
    # temples, a real bridge, a small lip and tapered chin in profile.
    profile=[(104,22,-16,31),(123,39,-34,42),(140,44,-40,42.8),
             (151,43,-42,41),(159,41.8,-41,40.5),(165,42,-39,40),
             (171,42,-37,39),(177,41,-32,36),(183,39,-24,32),
             (189,40,-17,26),(195,37,-6,19),(200,36,6,11.2),(204,33,23,1.0)]
    def skin(p,a,j,u):
        x,y,v=p
        vv=np.interp(v,[104,130,142,161,175,187,195,204],[.13,.20,.29,.493,.65,.785,.863,.965])
        lim=np.interp(v,[104,145,163,175,188,197,204],[.143,.298,.354,.326,.249,.143,.018])
        f=min(1,abs(y)/max(1,profile[j][3]))
        half=min(abs(y)*.0101,lim)
        if f>.765:
            half=min(lim,profile[j][3]*.765*.0101)+max(0,lim-profile[j][3]*.765*.0101)*(f-.765)/.235
        return 2,.5+math.copysign(half,y),float(vv)
    rows=[]
    for j,(v,xf,xb,ry) in enumerate(profile):
        row=[]
        for k in range(21):
            a=(k/20-.5)*pi
            y=ry*sin(a)
            x=(xf+xb)*.5+(xf-xb)*.5*(max(0,cos(a))**.72)
            x+=math.exp(-(y/5.4)**2)*[0,0,0,0,0.5,1.9,4.2,1.8,0,.4,0,0,0][j]
            row.append(((x,y,v),4,skin((x,y,v),a,j,k/20)))
        rows.append(row)
    surf(rows)
    loft([(v,(xf+xb)/2,0,(xf-xb)/2,ry) for v,xf,xb,ry in profile],4,0,10,90,270)
    # Scalp and scalloped fringe are separate solids. Keep lashes uncovered.
    section='hair'
    rows=[]
    for k in range(10):
        row=[]
        for i in range(25):
            a=tau*i/24
            end=1.51+1.05*(1-cos(a))*.5+.24*sin(a)**2
            h=.012+(end-.012)*k/9
            x=-3+55*sin(h)*cos(a)
            y=53*sin(h)*sin(a)
            v=147-56*cos(h)
            row.append(((x,y,v),4,uv(1,.075+.18*abs(sin(a*4)),k/9)))
        rows.append(row)
    surf(rows)
    # Brushed-back fine sections converge at the nape.
    for s in [-1,1]:
        for j in range(3 if detailed else 2):
            a=(.28+j*(.398 if detailed else .64))
            strand=[]
            for h,r in [(0.22,1),(.63,5),(.98,7),(1.36,9),(1.67,8),(1.99,6),(2.23,3),(2.48,.15)]:
                ang=a*(1.13-.34*max(0,h-1.13))
                strand.append((-4-54*sin(h)*cos(ang),s*48*sin(h)*sin(ang),147-56*cos(h),r*.44,r))
            tube(strand,4,1,5)
        # Side-swept temples and frame pieces
        tube([(15,s*13,97,2,4),(21,s*28,106,7,10),(23,s*39,122,7,11),
              (17,s*43,138,6,9),(10,s*44,154,4,6),(8,s*41,166,.5,.7)],4,1,6)
        tube([(27,s*22,110,5,4),(31,s*34,130,7,7),(26,s*39,145,6,6),
              (19,s*41,155,4,4),(15,s*40,172,.45,.45)],4,15,5)
        for k in range(3):
            tube([(41-k*4,s*(22+3*k),110+k*8,1),(31-k*6,s*37,127+k*9,2.8),
                  (9-k*7,s*45,139+k*8,3.4),(-15-k*3,s*42,135+k*7,3.6),
                  (-34,s*33,124+k*6,.8)],4,15,4)
        # Frontal pieces
        for a,b,w,end in [(3,4,9.2,158),(11,14,8,151),(18,25,7.5,154),(25,34,6.6,149)]:
            strand=[]
            for t,sc in [(0,.25),(.24,.83),(.52,1),(.76,.93),(.91,.62),(1,.06)]:
                v=96+(end-96)*t
                y=s*(a*(1-t)+b*t+2.3*sin(t*pi))
                depth=52*sqrt(max(.01,1-((v-148)/57)**2-(y/51)**2))
                x=depth+2.8*sin(pi*t)-1.2
                strand.append((x,y,v,sc*4.1,sc*w))
            tube(strand,4,1,6)
        # Hair ornament in three blackened-gold filigree loops.
        for d in [-1,1]:
            base=(-10,s*(47+4*d),129+d*6)
            loop(base,(3,5*d,2),(0,s*5,10 if d<0 else 5),1.8,4,10,9)
        loop((-12,47*s,120),(3,5*s,0),(-3,1,12),1.65,4,5,10)
        bead(-5,s*47,133,4,5,4,4,5,6)
        bead(6,s*40,169,7,5.5,10,4,14,6)
        tube([(11,s*39,176,1),(13,s*40,189,.9),(13,s*40,198,.6)],4,5,4)
        for a in [-1,1]:
            bead(14,s*40+3.1*a,191,1.8,2.7,2.6,4,9,4)
        bead(14,s*40,193,2.4,2.7,3,4,5,5)
        bead(14,s*40,201,2.2,2.45,4.6,4,9,5)
        # Short folded loop and a loose curled lock beneath it
        for j in range(2 if detailed else 1):
            tube([(-9-j*6,s*46,133,4,5),(-13-j*6,s*55,157,6,8),
                  (-9-j*4,s*(67+j*3),183,7,8),(-2-j*5,s*(65+j*4),205,6,7),
                  (9-j*6,s*64,214+j*1.4,5.4,5.7),(22-j*4,s*54,211,5,5.8),
                  (23-j*4,s*50,194,4.4,6.5),(17-j*4,s*49,163,5,6),(0,s*48,134,3,5)],4,1,6)
        strip([(-1,48*s,134,-2,3*s,1,1),(15,60*s,149,-4,10*s,3,2),
               (25,66*s,161,-5,10*s,-5,3),(31,65*s,171,-6,6*s,-4,1)],4,7,3)
        strip([(-9,s*48,134,-1,3*s,1,1),(-17,s*60,151,-3,12*s,4,2),
               (-23,s*67,167,-6,11*s,3,3),(-22,s*73,182,-3,7*s,-5,1)],4,7,3)
        # Breezy fine side strand
        tube([(-25,s*43,146,3.8,6),(-39,s*52,188,6,7),(-41,s*60,228,4.8,6),
              (-36,s*81,255,3,4.2),(-29,s*102,265,2,3),(-19,s*111,252,.12)],4,1,5)

def locks():
    global section
    section='locks'
    for s in [-1,1]:
        bone=18 if s>0 else 20
        path=[(-21,44,140,8),(-30,48,164,13),(-37,48,195,13),
              (-42,57,242,12),(-50,78,300,12),(-67,119,363,13),
              (-88,153,422,15),(-92,172,474,16),(-90,172,533,16),
              (-78,164,564,12),(-69,161,595,6)]
        for j in ((-1,0,1) if detailed else (-.63,.63)):
            line=[]
            for i,(x,y,v,r) in enumerate(path):
                line.append((x+j*5.5*sin(i*.67)+2*(j==0),s*(y+j*r*.64),v,r*(.65 if j else .82),r*((.55 if j else .72) if detailed else .87)))
            b=[4,(4,bone),bone,bone,bone,(bone,bone+1),bone+1,bone+1,bone+1,bone+1,bone+1]
            # Keep the contour round near the bends even at low game resolution.
            pts=np.array(line)
            for k in [9,8,7,6,5,4]:
                p0,p1,p2,p3=pts[k-1],pts[k],pts[k+1],pts[min(k+2,len(pts)-1)]
                line.insert(k+1,tuple((9*(p1+p2)-p0-p3)/16))
                b.insert(k+1,b[k])
            tube(line,b,2 if j<.1 else 15,6)
        tube([(-30,47*s,156,1.5),(-64,81*s,293,2.1),(-106,143*s,406,1.8),(-112,182*s,490,2.1),(-102,182*s,540,1.7),(-68,161*s,602,.3)],[4,bone,bone+1,bone+1,bone+1,bone+1],2,4)
        for v,r0,r1,h in [(587,8,9,6),(593,6.3,6.6,26),(618,7,11,12),(631,11.4,8,6),(637,8.4,8.2,6)]:
            loft([(v,-69,161*s,r0,r0),(v+h,-69,161*s,r1,r1)],bone+1,5 if v!=593 else 10,8)
        for j in ([-1,0,1] if detailed else [-.8,.8]):
            tube([(-69,s*161,641,6,7),(-71+j*5,s*(161+j*8),674,8,10),
                  (-68+j*9,s*(161+j*12),715,9,13),(-67+j*6,s*(163+j*9),756,6,10),
                  (-73,s*(174-j*3),789,3,5),(-86+j*13,s*(191-j*23),819-16*j,.15,.15)],bone+1,1 if j>=0 else 2,5)

def limbs():
    global section
    section='arms'
    for s in (-1,1):
        a=6 if s>0 else 8
        # Elbow and wrist follow the forearm, not the cape.
        joints=[(244,0,46,11,11),(257,0,55,14,14),(278,1,62,14,14),
                (315,-1,71,13,13),(340,0,79,12,12),(353,1,86,12,11),
                (375,4,98,12,11),(406,9,118,9,9),(429,12,128,7,8),
                (449,15,132,6,9),(463,15,137,5,9),(471,16,140,4,7)]
        loft([(v,x,s*y,rx,ry) for v,x,y,rx,ry in joints],
             [a,a,a,a,(a,a+1),a+1,a+1,a+1,a+1,a+1,a+1,a+1],0,8)
        for k in range(4):
            y=135+k*4.3
            tube([(15,s*y,462,2.25),(16,s*(y+4),481-k,2),(18,s*(y+9),496-abs(1-k)*4,.85)],a+1,0,4)
        tube([(17,s*125,450,3.6),(19,s*126,461,3.2),(21,s*126,472,.9)],a+1,0,5)
        if s==1:
            loft([(232,-3,47,8,8),(246,-3,53,17,15),(257,-4,56,17,16),(268,-5,59,16,15)],a,4,10)
            loft([(264,1,61,16,16),(314,0,71,15,15)],a,4,9)
            for j in range(3):
                yy=55+9*j
                strip([(17-j*1.8,yy,264+3*j,0,6,-3,1.8),
                       (20-j*1.8,yy+4,284+3*j,0,6,2,2),
                       (19-j*1.6,yy+9,305+3*j,0,6,2,.8)],a,
                       lambda p,i,t:uv(8,t,i/2),3)
                tube([(16-j,yy-5,265+j*3,.8),(19-j,yy+3,305+j*3,.85),(18-j,yy+14,308+j*3,.8)],a,5,4)
            loft([(307,0,70,16,16),(311,0,70,15.9,15.8)],a,5,9)
        else:
            strip([(7,-52,239,3,6,1,1),(12,-65,267,3,5,3,2),(10,-76,301,3,5,4,1)],a,8,3)
            loft([(300,0,-67,15.3,15),(315,-1,-71,15,14.6)],a,10,9)
            loft([(302,0,-67,16,15.5),(305,-1,-68,16,15.5)],a,5,9)
            loop((16,-71,310),(0,6,3),(1,-3,6),1.3,a,5,7)
    section='legs'
    for s in [-1,1]:
        a=10 if s>0 else 12
        def leg(path,bone,m,n=10):
            loft([(v,x,y*s,r,t) for v,x,y,r,t in path],bone,m,n)
        leg([(420,0,26,33,26),(460,1,28,33,27),(488,2,28,32,26),
             (513,3,29,30,25),(542,4,30,29,24)],a,0)
        leg([(505,3,29,31.7,25.8),(515,3,29,31,25.4)],a,4)
        leg([(522,4,30,30.5,25.6),(543,3,30,31,25.1),(576,3,30,28.5,24),
             (612,3,30,24,21.2),(642,6,30,21.5,19.3),(658,6,30,20.8,18.7),
             (673,4,30,19.8,18.1),(699,-1,31,22.9,20.2),(724,-4,32,24,21),
             (755,-4,32,21,19),(797,-3,31,16,14.6),(836,0,29,13.5,12.4),
             (865,1,28,14.5,13),(877,1,28,16,14)],
            [a,a,a,a,a,(a,a+1),a+1,a+1,a+1,a+1,a+1,a+1,a+1,a+1],3,10)
        leg([(520,4,30,31,26),(527,4,30,31,26)],a,6,10)
        # Raised clover-shaped boot cuffs, three studs and the long metal front seam.
        strip([(34,s*30,516,0,10,0,2),(27,s*30,530,0,19,0,9),
               (26,s*30,551,0,20,0,10),(30,s*30,566,0,12,0,5),
               (32,s*30,573,0,4,0,2)],a,8,5)
        for side in [-1,1]:
            tube([(33,s*30+side*3,518,.9),(29,s*30+side*17,530,1.25),
                  (30,s*30+side*19,551,1.1),(34,s*30+side*12,567,1.1),
                  (35,s*30,573,1.1)],a,10,4)
        for off,yy in [(-10,548),(10,548),(0,559)]:
            bead(37-abs(off)*.25,30*s+off,yy,2.4,3.7,4.3,a,10,5)
        tube([(35,s*30,569,2.1),(33,s*30,600,1.1),(29,s*30,648,.32)],a,10,4)
        tube([(21,s*31,704,.65),(16,s*32,769,.55),(14,s*29,847,.5)],a+1,10,4)
        leg([(855,1,28,15,13),(869,-1,28,20,14),(883,2,28,23,15),
             (895,15,28,26,15),(912,31,28,24,17),(923,37,28,23,17)],a+1,3,10)
        leg([(920,37,28,24,18),(925,37,28,23,18),(927,37,28,.1,.1)],a+1,10)
        leg([(873,-11,28,10,13),(889,-13,28,9,11),(899,-12,28,5,6),(926,-13,28,3,4)],a+1,5,7)
        strip([(58,28*s,911,0,1,0,.3),(61,28*s,920,0,4,0,1),(59,28*s,925,0,5,0,1)],a+1,5,2)

def coat():
    global section
    section='torso'
    # The in-game nape is open, with a dark, pointed tacet mark below the collar.
    strip([(-23,0,245,0,21,0,-5),(-26,0,263,0,28,0,-6),
           (-27,0,282,0,32,0,-7),(-27,0,309,0,25,0,-6),
           (-29,0,319,0,20,0,-4)],3,0,8)
    for s in [-1,1]:
        strip([(-36,0,237,0,5,0,-1),(-39,9*s,254,0,10,3*s,-1),
               (-40,15*s,270,0,10,-4*s,-1),(-39,25*s,278,0,.3,0,0)],3,4,3)
        strip([(-39,2*s,263,0,2,0,-1),(-39,6*s,272,0,5,0,-1),
               (-39,3*s,280,0,2,1,-1),(-38,1*s,306,0,.3,0,0)],3,4,2)
        tube([(-42,0,266,1.1),(-41,15*s,268,1),(-40,24*s,264,.8)],3,5,4)
    tube([(-40,0,258,2),(-40,0,277,2.3),(-38,0,303,.6)],3,11,4)
    # Black clasp with fine gold louvers over the rear waist.
    bead(-34,0,353,9,30,25,2,4,10)
    for s in (-1,1):
        tube([(-39,0,332,1.4),(-42,14*s,341,1.3),(-42,19*s,353,1.5),(-43,8*s,365,1.3),(-44,0,369,1.5)],2,5,4)
    bead(-46,0,351,2,4,7,2,9,6)
    section='skirt'
    # Four vented coat panels stand off the thighs. Two shallower embroidered lapels overlap the front.
    for sign in (-1,1):
        b=22 if sign==1 else 23
        rows=[]
        for j,(v,x,rx,ry) in enumerate([(346,0,33,40),(376,0,42,53),(418,-2,54,68),(476,-7,64,81),
                                       (536,-15,75,98),(589,-25,82,117),(646,-33,88,129)]):
            row=[]
            for i in range(14):
                u=i/13
                a=radians(22+u*154+min(1,j/3)*17*(1-u))
                fold=2.8*cos(u*pi*6+j*.4)*(j/6)
                vv=v+(j/6)**3*(21*cos(u*tau)-32*sin(u*pi))
                row.append(((x+(rx+fold)*cos(a),sign*(ry+fold)*sin(a),vv),
                            2 if j==0 else ((1,b) if j==1 else b),uv(8,u,j/6)))
            rows.append(row)
        surf(rows)
        for index in [0,-1]:tube([(*row[index][0],1.15) for row in rows],b,13,4)
        tube([(*p[0],1.5) for p in rows[-1]],b,10,4)
        # Dedicated dark interior piping defines the slit silhouette from the rear.
        # Rear half cape in silk, draped above the longer base skirt.
        rear_rows=[]
        for j,(v,x,w,r) in enumerate([(356,-37,41,4),(391,-54,54,10),(437,-66,60,11),(488,-81,62,14),(532,-99,62,19),(587,-121,57,21)]):
            row=[]
            for k in range(6):
                u=k/5
                y=sign*((1-u)*j*2.3+u*w)
                vv=v+(j/5)**3*(26-23*u)
                row.append(((x+r*u*u-3*sin(pi*u),y,vv),b,rear(y*.88,min(623,vv))))
            rear_rows.append(row)
        surf(rear_rows)
        tube([(*q[0][0],.95) for q in rear_rows],b,10,4)
        tube([(*q[0],1.0) for q in rear_rows[-1]],b,10,4)
        # Outer aquamarine streamers, short overlap then a much longer split end.
        strip([(10,46*sign,245,4,4*sign,1,1),(12,49*sign,312,4,5*sign,0,1),
               (4,58*sign,382,6,7*sign,4,2),(-19,80*sign,463,8,9*sign,0,2),
               (-39,110*sign,528,10,10*sign,-1,3),(-52,131*sign,599,7,9*sign,-15*sign,1)],
               [3,3,(3,b),b,b,b],6,4)
        strip([(-32,34*sign,309,1,6*sign,0,-1),(-44,41*sign,361,2,11*sign,4,-2),
               (-52,56*sign,430,-2,14*sign,2,-4),(-81,73*sign,515,-4,14*sign,0,-4),
               (-99,90*sign,556,-7,10*sign,-17*sign,-3)],[3,(3,b),b,b,b],6,4)
        strip([(-29,49*sign,350,3,3*sign,1,1),(-59,63*sign,443,8,7*sign,0,-2),
               (-83,87*sign,557,7,11*sign,6,-3),(-110,92*sign,644,5,10*sign,2,-3),
               (-98,87*sign,710,-3,10*sign,-9*sign,-3)],b,6,4)
        # Front lapels. UVs end before the white paper border of the pattern.
        rows=[]
        for j,(v,x,y1,y2) in enumerate([(347,34,0,36),(366,40,4,42),(397,46,11,50),
                                       (432,51,17,60),(476,57,23,72),(506,60,29,78),(533,61,34,84)]):
            row=[]
            for k in range(7):
                u=k/6; y=(y1+(y2-y1)*u)*sign
                vv=v+(j/6)**3*(u*33-18)
                sy=min(abs(y),np.interp(v,[347,366,397,432,476,506,533],[32,39,43,53,63,71,78]))*sign
                row.append(((x-(9+j*4)*u*u+3*sin(pi*u),y,vv),b,front(sy,min(534,vv))))
            rows.append(row)
        surf(rows)
        for idx in [0,-1]:
            tube([(*r[idx][0],1) for r in rows],b,10,4)
        tube([(*v[0],1) for v in rows[-1]],b,10,4)
        strip([(31,40*sign,396,1,2*sign,-6,1),(24,70*sign,428,1,3*sign,-7,1),
               (-6,78*sign,438,2,1*sign,-7,2),(-50,62*sign,460,0,2*sign,-6,2)],b,4,2)
    strip([(33,0,350,0,13,0,1),(42,0,393,0,19,0,3),(47,0,433,0,24,0,4),
           (53,0,474,0,27,0,3),(55,0,499,0,1,0,1)],1,
          lambda p,i,t:front(p[1]*.68,p[2]),6)
    # Braided metallic cord and tasseled hip pendant.
    strip([(40,-28,347,0,6,0,1),(53,-21,390,0,8,0,2),(59,-25,443,0,8,0,2),
           (63,-33,510,0,9,0,2),(67,-42,573,0,8,0,1)],23,10,4)
    for j in range(3):
        tube([(67,-42,566,2),(66+j*3,-43+j*3,597,4.3),
              (63,-50+j*6,628,4.7),(65,-62+j*13,660-j*7,.25)],23,10,5)
    bead(68,-42,569,5,8,6,23,5,6)

def blade():
    global section
    section='blade'
    # Slim jade-edged, curved floating blade. Keep the previous prop bone and sockets.
    base=(-111,-53,259)
    x,y,v=base
    def tip(t,d=0,z=0):
        return (x+z,y-95*t+46*t*t-50*t**4+d,v+t*538)
    tube([(*tip(-.23),3),(*tip(-.17),6),(*tip(-.065),6),(*tip(.02),7)],14,4,7)
    for t in (-.225,-.12,-.05):bead(*tip(t),6,8,6,14,5,5)
    ring=tip(.03)
    loop(ring,(0,18,1),(0,0,21),4,14,5,12)
    bead(*ring,5,10,13,14,9,6)
    for face in (-1,1):
        rows=[]
        for t,w in [(.055,11),(.11,13),(.2,16),(.42,15),(.65,14),(.83,10),(.93,6),(1,.1)]:
            row=[]
            for a in (-1,-.73,0,.75,1):
                p=tip(t,a*w,face*(1-abs(a))*w*.3)
                row.append((p,14,uv(9 if a<=0 else 8,.075+.25*a,t)))
            rows.append(row)
        surf(rows)
        tube([(*p[0][0],1.6) for p in rows],14,5,4)
    return world(*base)

def rig(sword):
    pts=dict(Root=(0,0,927), Hips=(0,0,423),Spine=(0,0,361),Chest=(0,0,303),Head=(2,0,199),HairFlow=(-25,0,155))
    for s,t in [(1,'L'),(-1,'R')]:
        pts.update({'UpperArm'+t:(0,s*49,245),'LowerArm'+t:(0,s*81,342),
                    'UpperLeg'+t:(0,s*28,436),'LowerLeg'+t:(6,s*30,658)})
    bones=build_jinhsi_bones({k:world(*v) for k,v in pts.items()},sword)
    for i,s in enumerate((1,-1)):
        # Split strand above and below the metal binding; use the existing
        # secondary-motion keys with a shorter arc on the full-length tails.
        b=deepcopy(bones[5]);b.update(name='Fall'+str(i),parent=4,pivot=world(-25,45*s,145))
        b["rot"]=[(t,a*.31,c*.36,z*.6) for t,a,c,z in b["rot"]]
        bones.append(b)
        b=deepcopy(b);b.update(name='FallTip'+str(i),parent=18+2*i,pivot=world(-62,104*s,359))
        b["rot"]=[(t,a*.67,c*.68,z*.6) for t,a,c,z in b["rot"]]
        bones.append(b)
    for i,s in enumerate((1,-1)):
        b=deepcopy(bones[16+i]);b.pop("scl")
        b.update(name="Pleat"+str(i),parent=1,pivot=world(0,32*s,346))
        b["rot"]=[(t,a*.21,c*.33,z*.15) for t,a,c,z in b["rot"]]
        bones.append(b)
    for bid in (7,9):
        bones[bid]['rot']=[(t,a,b+8,c*.55) for t,a,b,c in bones[bid]['rot']]
    # The floating prop rests behind the right shoulder instead of bisecting the back.
    bones[14]['rot']=[(t,0,0,0) if t<=2000 or t in (6666,8000,9500) else (t,x,y,z) for t,x,y,z in bones[14]['rot']]
    bones[14]["scl"]=[(0,.0001),(2000,.0001),(2333,.94),(4000,.94),(4333,.0001),(5333,.0001),
                      (5666,.94),(8000,.94),(8333,1.15),(9833,1.18),(11833,1.18),(12166,.0001)]
    return bones


def cast_motion(spec):
    """Keys in local XYZ degrees. Native ucpt = 220 ms. Only R uses Lua flight."""
    from mdx_parser import parse_mdx_bytes
    bones = spec["bones"]
    # Chest, left/right upper arm and forearm, thighs, knees, head.
    poses = {
        "Spell Throw": [(8,21,29), (29,-32,22), (8,-17,8), (-35,27,-16), (-8,-22,-9),
                        (8,-54,7), (0,67,0), (-5,32,-6), (0,7,0), (-7,-18,-23)],
        "Spell": [(0,-11,0), (47,-12,5), (9,-17,5), (-47,-12,-5), (-9,-17,-5),
                  (3,-21,0), (0,40,0), (-2,-3,0), (0,6,0), (0,-9,0)],
        "Spell Slam": [(0,6,22), (38,21,8), (12,-14,10), (6,-68,-10), (13,-18,-4),
                       (6,-24,1), (0,46,0), (-2,7,0), (0,6,0), (0,-8,-18)],
        "Spell Channel": [(0,-9,-9), (3,-35,-16), (-27,-79,-13), (-3,-35,16), (27,-79,13),
                          (3,-30,5), (0,51,0), (-4,-7,0), (0,10,0), (0,14,10)],
    }
    for name,start,end,*_ in SEQS:
        if name not in poses:
            continue
        slash = name == "Spell Throw"
        height = {"Spell Throw":-10, "Spell":39, "Spell Slam":22, "Spell Channel":0}[name]
        # A counterturn at 110 ms, a crisp contact, then cloth follows the wrists.
        keys = [(0,0), (110,-.34), (220,1), (370,.94), (570,.54), (800,0), (end-start,0)]
        def track(bid, field, values):
            bone = bones[bid]
            keep = [k for k in bone.get(field,[]) if not start <= k[0] <= end]
            bone[field] = sorted(keep+[(start+t,*v) for t,v in values])
        for i,angles in zip((3,6,7,8,9,10,11,12,13,4),poses[name]):
            track(i,"rot",[(t,tuple(a*(max(0,w) if i in (10,11,12,13) else w) for a in angles)) for t,w in keys])
        track(1,"rot",[(t,(0,0,(-11 if slash else 4)*w)) for t,w in keys])
        track(2,"rot",[(t,(0,3*w,6*w if slash else 0)) for t,w in keys])
        track(0,"trn",[(t,(0,0,(-3 if t==110 else height*max(w,0)))) for t,w in keys])
        for i in (5,16,17,18,19,20,21,22,23):
            side = 1 if i in (16,18,19,22) else -1
            track(i,"rot",[(t,(side*w*9,w*(29 if slash else 13),side*w*9))
                           for t,w in [(0,0),(125,-.1),(295,1),(485,.4),(680,-.12),(810,0),(end-start,0)]])
        track(14,"scl",[(0,(.0001,)),(95,(.94 if slash else .0001,)),(470,(.94 if slash else .0001,)),
                         (640,(.0001,)),(end-start,(.0001,))])
        if slash:
            track(14,"rot",[(0,(0,15,-40)),(110,(0,83,-10)),(220,(15,71,53)),
                            (370,(0,95,127)),(570,(0,80,145)),(end-start,(0,0,0))])
            # Bake the free blade onto the moving hand; other sequences keep the floating blade.
            mdx = parse_mdx_bytes(codec.compile_model(spec)[1])
            grip = np.array((*world(17,-136,464),1))
            pivot = np.array(bones[14]["pivot"])
            samples = []
            for t in sorted({*range(0,801,25),110,220,370,570,end-start}):
                mat = studio.eval_node_matrices(mdx,start+t,(start,end))
                local = np.linalg.solve(mat[0],mat[9] @ grip)
                samples.append((t,tuple(local[:3]-pivot)))
            track(14,"trn",samples)


SEQS=[("Stand",0,2000,False),("Stand Ready",2333,4000,False),("Walk",4333,5333,False,320.),
      ("Attack - 1",5666,6666,True),("Attack - 2",7000,8000,True),
      ("Spell",8333,9500,True),("Spell Channel",9833,11833,True),
      ("Death",12166,13666,True),("Dissipate",14000,15800,True),("Decay",14000,15800,True),
      ("Spell Throw",16100,17100,True),("Spell Slam",17400,18400,True)]
def build(dst):
    global detailed
    tex=textures(dst)
    for portrait in (False,True):
        detailed=portrait
        parts.clear()
        mantle();head();limbs();coat();locks()
        sword=blade()
        bones=rig(sword)
        name='Jinhsi'+('_Portrait' if portrait else '')
        gs=[mesh.data(m) for (kind,m),mesh in parts.items() if not portrait or kind in ('face','hair','torso','locks','arms')]
        nodes,seqs=portrait_motion(bones) if portrait else (bones,SEQS)
        spec=dict(name=name,bounds_radius=160,preview_ortho=85,sequences=seqs,textures=tex,
                  materials=[dict(tex_id=i,filter_mode="None",unshaded=True,two_sided=True,no_depth_set=False) for i in range(len(tex))],
                  bones=nodes,geosets=gs)
        if portrait:
            spec["cameras"]=[portrait_camera((53,-8,109.7),(0,0,105.3),.51)]
        else:
            spec['geoset_anims']=[dict(geoset_id=i,alpha=[(0,1.),(13200,1.),(15600,0.),(16100,1.),(18400,1.)]) for i in range(len(gs))]
            cast_motion(spec)
            inject_standard_parts(spec,sockets={"Weapon":(14,sword),"Hand Left":(7,world(17,133,456)),
                "Hand Right":(9,world(17,-133,456)),"Head":(4,world(0,0,144)),
                "Overhead":(4,world(0,0,46))},collision=((0,0,57),45))
        data=animated_bounds(codec.compile_model(spec)[1])
        out=dst/'jinhsi/models'/(name+'.mdx')
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_bytes(data)
        print(name,len(data),sum(sum(len(face)-2 for face in g['geo'][1]) for g in gs))
    for p,data in portrait_icons(dst,'jinhsi','Jinhsi').items():
        p=Path(str(p).replace("BTNJinhsi.blp","BTNJinhsiHero.blp"))
        (dst/p).parent.mkdir(exist_ok=True,parents=True)
        (dst/p).write_bytes(data)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--resource",type=Path,default=ROOT/"map/resource")
    args=parser.parse_args()
    build(args.resource)
