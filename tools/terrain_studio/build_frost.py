"""Original static Frozen Crown scenery. MDX800 geometry and authored BLP1 atlases.

The design painting is never sampled or projected onto these meshes.
"""
import json
import math
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw

from build_districts import Mesh, art, mdx

OUT = Path(__file__).resolve().parent / "assets/Frost"
SLATE, ROCK, SNOW, GOLD, BLUE, TEAL, GLASS, EDGE, BARK, PINE, CANVAS, BAND, ICE, LIGHT, EMBER, HALO = range(16)


def atlas():
    """4x4 cells. Last cell is black at the edges for AddAlpha spill."""
    img = Image.new("RGB",(512,512))
    y,x = np.mgrid[:128,:128]
    rng = np.random.default_rng(3098)
    pigments = [(75,89,116),(76,83,106),(221,239,255),(211,152,76),
                (38,95,162),(54,176,218),(138,215,252),(214,249,255),
                (104,67,43),(27,60,75),(205,163,116),(54,74,110),
                (65,132,196),(248,165,62),(242,84,16),(255,133,40)]
    for k,color in enumerate(pigments):
        noise = rng.normal(0,.044,x.shape)
        for cells,amp in [(7,.14),(21,.095)]:
            tile = Image.fromarray(rng.uniform(-amp,amp,(cells,cells)).astype("f"))
            noise += np.asarray(tile.resize((128,128),Image.Resampling.BICUBIC))
        lighting = 1.07-.00152*y+noise
        if k == SLATE:
            v,u = y%40,(x+(y//40%2)*32)%64
            lighting += ((v==2)|(u==2))*.22 - ((v<2)|(u<2))*.44
            lighting += .085*np.cos(33*(y//40)+18*((x+(y//40%2)*32)//64))
        elif k == ROCK:
            lighting += .12*np.sin(x*.12+y*.04)+.06*np.sin(x*.25+y*.18)
            lighting -= .11*((y+x*.17)%62<2)
        elif k in (SNOW, EDGE):
            lighting = 1.09-y*.0013+noise*.38
        elif k in (BLUE, TEAL, GLASS, ICE):
            lighting = 1.36-y*.0043+noise*.4+.15*np.sin(.08*x-.033*y)
        elif k == GOLD:
            lighting += .18*np.cos(y*.097)+.13*np.sin(x*.063)
        elif k in (BARK, PINE, CANVAS):
            lighting += .10*np.sin(x*.26+np.cos(.12*y))+.055*np.sin(x*1.27-y*.17)
            if k==CANVAS:
                lighting += .33*np.exp(-((x-56)**2+(y-96)**2)/1950)
        elif k in (LIGHT,EMBER):
            lighting += .40*np.sin(np.pi*x/128)+.15*np.sin(.16*y)
        elif k == HALO:
            r2 = ((x-64)**2+(y-64)**2)/55**2
            lighting = np.maximum(1-r2,0)**3*.61
        cell = Image.fromarray(np.clip(lighting[:,:,None]*color,0,255).astype("uint8"))
        pen = ImageDraw.Draw(cell)
        if k in (GLASS, ICE, BLUE, TEAL):
            for i in range(7):
                a = int(rng.integers(4,123))
                pen.line([(a,134),(a+14,97),(a-6,72),(a+4,49)],
                         fill=tuple(min(255,int(c*1.27+10)) for c in color),width=1)
        if k==BAND:
            for v in (9,17,110,119):
                pen.line((0,v,128,v),fill=(224,172,93),width=4)
            for u in range(-5,152,43):
                pen.line(((u-20,67),(u,33),(u+20,67),(u,98),(u-20,67)),fill=(227,186,124),width=4)
                pen.ellipse((u-5,59,u+5,72),fill=(174,244,255))
        img.paste(cell,((k%4)*128,(k//4)*128))
    return img


def compass():
    """Six diamond-cut inlays in concentric, stagger-jointed slate paving."""
    n=512
    y,x=np.mgrid[:n,:n]-256
    radius=np.hypot(x,y)
    angle=np.arctan2(y,x)
    ring=np.floor((radius+7)/27)
    count=6+6*ring
    joint=((angle/math.tau+.5)*count+.5*(ring%2))%1
    u,v=(radius+7)%27, joint*math.tau*radius/count
    rng=np.random.default_rng(223)
    light=1.05 + rng.normal(0,.041,radius.shape)+.06*np.sin(ring*23+np.floor(angle/math.tau*count+.5*(ring%2))*7)
    light-=.33*((u<1.3)|(v<1.3))
    light+=.15*((u>1.3)&(u<2.4))
    img=Image.fromarray(np.clip(light[:,:,None]*(67,81,106),0,255).astype("uint8"))
    p=ImageDraw.Draw(img)
    for r,c,w in [(249,"#222f45",7),(241,"#7888a6",3),(223,"#efbd6e",3),(216,"#bd9551",2),
                  (158,"#997d56",1),(50,"#9dcbea",2)]:
        p.ellipse((256-r,256-r,256+r,256+r),outline=c,width=w)
    for i in range(6):
        a=math.tau*i/6-math.pi/2
        def polar(u,v):
            return 256+u*math.cos(a)-v*math.sin(a),256+u*math.sin(a)+v*math.cos(a)
        def gem(points,edge="#ecf8ff"):
            q=[polar(*pt) for pt in points]
            mid=tuple(sum(pt[j] for pt in q)/len(q) for j in range(2))
            for j,col in enumerate(("#397ca9","#96d6ef","#4a91c1","#b9ebff")):
                p.polygon([q[j-1],q[j],mid],fill=col)
            p.line(q+[q[0]],fill=edge,width=2)
            p.line([q[0],mid,q[2]],fill="#edf6ff",width=1)
        gem([(5,0),(97,-18),(148,0),(97,18)])
        gem([(105,0),(151,-26),(205,0),(151,26)])
        for sign in (-1,1):
            gem([(39,sign*5),(75,sign*42),(111,sign*51),(85,sign*22)])
            gem([(111,sign*26),(131,sign*42),(159,sign*47),(139,sign*31)])
        q=[polar(x,y) for x,y in ((201,0),(220,-14),(238,0),(220,14))]
        p.polygon(q,fill="#344560")
        p.line(q+[q[0]],fill="#e8b767",width=3)
        a+=math.pi/6
        gem([(56,0),(91,-10),(118,0),(91,10)])
    p.ellipse((242,242,270,270),fill="#b5e8fa",outline="#f7fbff",width=3)
    # Only one half-petal is needed. Retain a border for filtering and mips.
    # Clear unused texels beyond it instead of encoding the other petals' noise.
    wedge = np.array(img.crop((256,0,384,256)))
    for row in range(256):
        edge = min(127, int((256-row)/math.sqrt(3))+8)
        wedge[row,edge:] = wedge[row,edge]
    return Image.fromarray(wedge)


def inlay(m):
    # Mirror 12 sectors across shared radial seams. Keeping all 256 pixels
    # along the radius preserves thin gold lines at a fraction of the cost.
    steps = 4
    ring = [(-math.sin(i*math.tau/48),math.cos(i*math.tau/48)) for i in range(48)]
    uv = [((.5+254*math.sin(i*math.pi/24))/128, (255.5-255*math.cos(i*math.pi/24))/256)
          for i in range(steps+1)]
    for sector in range(12):
        arc = [ring[(sector*steps+k)%len(ring)] for k in range(steps+1)]
        m.face([(0,0,9)]+[(816*x,816*y,9) for x,y in arc],0,[(0,0)]*(steps+2))
        m.uv[-1] = [(.5/128,255.5/256)] + (uv if sector%2==0 else uv[::-1])
    for i,(x,y) in enumerate(ring):
        u,v = ring[i-1]
        m.face([(816*u,816*v,-35),(816*x,816*y,-35),(816*x,816*y,9),(816*u,816*v,9)],0)
        m.uv[-1]=[(.01,.012),(.1,.01),(.1,.02),(.01,.02)]


def glint(m, a, b, width, material):
    """A two-sided edge highlight. The actual crystal or column is still solid."""
    a,b = np.asarray(a),np.asarray(b)
    across = np.cross(b-a, [0.,-.76,.65])
    length = np.linalg.norm(across)
    if length < 1e-6:
        return
    v = across*(width/length)
    m.face([a-v,a+v,b+v,b-v],material)


def crystal(m, x=0, y=0, z=0, r=230, h=960, lean=0):
    # A twisted waist gives the crown points a different rhythm on each facet.
    def belt(f,k,spin,delta):
        return [(x+r*k*math.cos(i*math.pi/4+spin)+lean*f,
                 y+r*k*.79*math.sin(i*math.pi/4+spin),
                 z+h*(f+delta*math.sin(i*2.6))) for i in range(8)]
    base=belt(-.018,.49,.18,0)
    belly=belt(.31,1,.19,.067)
    neck=belt(.58,.76,.31,.10)
    apex=(x+lean,y+h*.017,z+h)
    for i in range(8):
        m.face([base[i-1],base[i],belly[i]],(BLUE,TEAL,ICE)[i%3])
        m.face([base[i-1],belly[i],belly[i-1]],(TEAL,BLUE,GLASS,ICE)[i%4])
        m.face([belly[i-1],belly[i],neck[i-1]],(ICE,GLASS,TEAL)[i%3])
        m.face([belly[i],neck[i],neck[i-1]],(BLUE,TEAL,BLUE,ICE)[i%4])
        m.face([neck[i-1],neck[i],apex],(ICE,GLASS,TEAL,GLASS)[i%4])
        if r < 140:
            if not i%2:
                glint(m,neck[i],apex,2.1,EDGE)
            continue
        for u,v in [(neck[i],apex),(belly[i],neck[i]),(belly[i-1],neck[i])]:
            glint(m,u,v,r*.015,EDGE)
        if i%2:
            glint(m,base[i],belly[i],r*.016,GLASS)


def dais(m):
    for z,w,d,h,c,ratio in [(-52,610,548,98,SLATE,.94),(46,577,506,79,SLATE,1),
                             (125,598,519,27,GOLD,1.03),(152,561,498,31,ROCK,.91),
                             (182,524,458,27,GOLD,.92),(209,491,431,13,SLATE,1)]:
        m.shape(0,0,z,w,d,h,c,ratio)
    for s in (-1,1):
        m.beam((s*234,-181,201),(s*163,-100,356),19,GOLD)
        m.beam((s*242,160,201),(s*163,92,356),19,GOLD)
        m.shape(s*208,-142,213,103,137,14,SNOW,.77,(-5,-6),7)
    m.front(0,-256,49,405,72,BAND)


def parapet(m):
    m.shape(0,0,-55,452,154,202,SLATE,.91,cap=False)
    m.shape(0,0,146,458,177,26,ROCK)
    m.shape(0,0,171,451,169,21,SNOW,.96)
    for x,l in [(-161,66),(-132,102),(-100,37),(6,55),(19,38),(87,101),(136,65)]:
        m.face([(x,-84,177-l),(x+17,-85,177),(x-17,-85,177)],GLASS)
        m.face([(x,-84,177-l),(x,-68,177),(x,-98,177)],ICE)


def pier(m):
    for z,w,h,k in [(-58,188,97,SLATE),(39,149,178,SLATE),(217,171,13,GOLD),
                    (230,194,34,ROCK),(264,188,22,SNOW)]:
        m.shape(0,0,z,w,w,h,k,.96)
    m.front(0,-77,87,80,101,BAND)


def rail(m):
    m.shape(0,0,-28,420,87,76,SLATE)
    m.shape(0,0,169,422,116,34,ROCK)
    m.shape(0,0,201,418,103,16,SNOW,.93)
    for x in (-182,-93,0,93,182):
        m.shape(x,0,47,52,52,122,SLATE,.77,cap=False)
        m.shape(x,0,155,55,55,16,GOLD,cap=False)


def staircase(m):
    # Anchor half way up a 336 high, 1176 long ramp. Each tread overlaps its riser.
    for i in range(14):
        y=-588+i*84
        w=(1190-i*21)/2
        z=-136+i*24
        m.front(0,y,z-96,2*w,96,SLATE)
        m.face([(-w,y,z),(w,y,z),(w,y+84,z),(-w,y+84,z)],ROCK)
        m.face([(-w,y,z+1),(w,y,z+1),(w,y+4,z+1),(-w,y+4,z+1)],SNOW)
        # Sides touch along the entire stair. Keep open ends, the exposed riser,
        # both outside faces and a thin cap, without buried backs at every step.
        for x in (-w,w):
            lower, upper = z-66, z+79
            for u in (x-46,x+46):
                m.face([(u,y,lower),(u,y+84,lower),(u,y+84,upper),(u,y,upper)],SLATE)
            m.front(x,y,lower,92,145,SLATE)
            if i==13:
                m.front(x,y+84,lower,92,145,SLATE)
            mat = SNOW if i%4 else GOLD
            m.front(x,y-1,upper,94,12,mat)
            m.face([(x-47,y-1,upper+12),(x+47,y-1,upper+12),
                    (x+47,y+85,upper+12),(x-47,y+85,upper+12)],mat)


def causeway(m):
    # One continuous deck supports the exposed tops of the paving stones.
    m.shape(0,0,-64,685,481,68,SLATE)
    for i in range(6):
        y=-200+i*80
        for k in range(4):
            x=(k-1.5)*164
            m.face([(x-81,y-39,6),(x+81,y-39,6),(x+81,y+39,6),(x-81,y+39,6)],
                   ROCK if (i+k)%3 else SLATE)
    for sign in (-1,1):
        m.shape(323*sign,0,3,24,472,13,GOLD)


def pine(m):
    """Separate, drooping boughs with a dark underside and a broken snow line."""
    rng=random.Random(447)
    m.shape(0,0,-41,66,64,590,BARK,.22,(15,0),5,False)
    for level,(z,r,n) in enumerate([(177,228,10),(283,194,9),(378,162,8),(478,132,7),(573,94,6)]):
        for i in range(n):
            a=(i+.36*level)*math.tau/n
            length=r*rng.uniform(.81,1.11)
            drop=rng.uniform(37,77)
            def pt(f,side,h):
                b=a+side*math.pi/n
                return (length*f*math.cos(b),length*f*math.sin(b),z+h)
            p=pt(.04,0,129)
            flank=pt(.78,-1.05,-drop*.57)
            tip=pt(1,0,-drop)
            other=pt(.79,1.05,-drop*.52)
            m.face([p,flank,tip,other],PINE)
            if i%3!=level%3 or level>1:
                m.face([pt(.045,0,152),pt(.67,-.8,3-drop*.34),pt(.94,0,14-drop),
                        pt(.66,.83,9-drop*.41)],SNOW)
    m.shape(0,0,583,145,150,212,PINE,0,(16,0),7)
    m.shape(6,0,642,119,124,172,SNOW,0,(12,7),6)


def escarpment(m, seed, stacks):
    """Fractured planes taper to a tilted snow lip. Each slab has a different skyline."""
    rng = random.Random(seed)
    for j,(x,y,w,d,h) in enumerate(stacks):
        tilt = rng.uniform(-.52,.52)
        n = 7 + j%3
        root, lip, top = [], [], []
        for k in range(n):
            a = math.tau*(k+rng.uniform(-.18,.18))/n
            u = math.cos(a)*w*rng.uniform(.39,.62)
            v = math.sin(a)*d*rng.uniform(.4,.61)
            z = h+u*tilt+v*.26+rng.uniform(-28,19)
            root.append((x+u*1.14-39, y+v*1.25, -222))
            rng.random()  # keep the original silhouette after removing the buried mid-ring
            lip.append((x+u, y+v, z))
            top.append((x+u*.94+9, y+v*.88+5, z+rng.uniform(14,39)))
        for k in range(n):
            for lower, upper in ((root,lip),(lip,top)):
                mat = ROCK if upper is not top else SNOW
                m.face([lower[k-1],lower[k],upper[k],upper[k-1]],mat)
            m.face([top[k-1],top[k],(x+16,y+23,h+59)],SNOW)
        if j%2 == 0:
            u,v,z = min(lip,key=lambda p:p[1])
            for i in (-1,0,1):
                length = rng.uniform(49,120)
                x0 = u+15*i
                m.face([(x0,v+7,z-length),(x0+9,v+8,z+7),(x0-9,v+8,z+7)],GLASS)


def ledge(m):
    escarpment(m,98,[(-178,34,263,248,250),(18,28,286,315,326),
                      (210,61,210,236,186),(-13,-102,185,171,128)])


def bluff(m):
    escarpment(m,43,[(-87,2,451,385,334),(149,35,332,252,237),
                      (-245,-75,137,167,218),(142,-99,125,196,146)])


def drift(m):
    for x,y,w,d,h in [(0,0,397,238,53),(-120,25,231,167,41),(79,-67,164,145,26)]:
        m.shape(x,y,-58,w,d,h+58,SNOW,.39,(-29,0),5)


def ice_cluster(m):
    crystal(m,0,0,-26,111,502,73)
    crystal(m,-83,-60,-29,57,279,-66)
    crystal(m,115,30,-42,64,339,124)


def pillar(m):
    for z,w,h,c,sides,tip in [(-37,199,65,SLATE,4,1),(28,184,24,GOLD,8,.96),
            (52,158,19,SNOW,10,.92),(71,146,338,GLASS,10,.88),
            (409,148,23,GOLD,10,1),(432,173,47,SLATE,4,1.07),(479,186,23,SNOW,4,.92)]:
        m.shape(0,0,z,w,w,h,c,tip,sides=sides)
    for i in range(10):
        a=i*math.tau/10
        glint(m,(67*math.cos(a),67*math.sin(a),74),(59*math.cos(a),59*math.sin(a),409),5,EDGE)


def shaft(m):
    for z,w,h,mat in [(-212,144,30,GOLD),(-182,136,315,GLASS),(132,149,19,GOLD),(151,179,53,SLATE)]:
        m.shape(0,0,z,w,w,h,mat,sides=8)
    m.v=[(z,y,48-x) for x,y,z in m.v]
    m.shape(0,0,102,309,83,22,SNOW,.73,(0,5),8)


def cornice(m):
    m.shape(0,0,-8,488,139,92,SLATE)
    m.front(0,-71,7,473,55,BAND)
    m.shape(0,0,79,498,151,16,GOLD)
    m.shape(0,0,95,507,161,29,SNOW,.94)


def tent(m):
    # X axis is the ridge. The door and the illuminated lining face south.
    m.shape(0,0,-24,582,410,214,CANVAS,.89)
    m.shape(0,0,189,606,462,225,CANVAS,.13,(0,0),6)
    m.shape(0,0,405,105,85,21,SNOW,.6)
    m.front(0,-210,0,216,190,BARK)
    m.front(0,-213,0,165,174,LIGHT)
    for sign in (-1,1):
        m.face([(0,-257,257),(sign*128,-273,0),(sign*236,-216,0),
                (sign*187,-210,192)],CANVAS)
        m.beam((0,-222,310),(sign*158,-275,-17),10,BARK)
        m.beam((sign*253,-176,196),(sign*351,-307,-8),5,BARK)
        m.beam((sign*275,186,-20),(0,0,443),8,BARK)
        m.beam((sign*354,-304,-24),(sign*354,-304,36),8,BARK)
        m.beam((sign*280,-216,201),(0,0,432),12,BARK)
        m.beam((sign*270,0,196),(sign*260,-182,218),12,SNOW)
    m.beam((0,0,395),(0,0,504),8,BARK)
    m.shape(0,0,487,30,30,32,GOLD,.17)
    m.front(0,-218,216,74,81,BAND)


def banner(m):
    m.shape(0,0,-30,72,72,68,ROCK)
    m.shape(0,0,35,20,20,389,BARK)
    m.shape(0,0,415,39,39,79,GOLD,.08)
    m.beam((-99,0,397),(99,0,397),7,GOLD)
    m.front(0,-11,179,141,211,BAND)
    m.face([(-70,-11,180),(0,-17,120),(70,-11,180)],BLUE)
    for s in (-1,1):
        m.beam((s*69,-15,391),(s*69,-15,184),4,GOLD)


def brazier(m):
    for z,w,h,mat,t in [(-32,202,63,SLATE,.9),(31,174,24,GOLD,.78),(55,126,122,SLATE,.84),
                       (174,136,17,GOLD,1),(190,124,81,ROCK,1.95),(269,253,19,GOLD,1)]:
        m.shape(0,0,z,w,w,h,mat,t,sides=8)
    m.shape(0,0,287,216,216,14,EMBER,.8,sides=10)
    for i in range(9):
        a=i*math.tau/9
        x,y=65*math.cos(a),65*math.sin(a)
        m.shape(x,y,291,57,52,88+27*(i%4),EMBER if i%2 else LIGHT,0,(24-x*.4,-y*.37),5)
    m.shape(0,0,300,113,112,196,LIGHT,0,(28,-23),6)


def ice_floe(m):
    m.shape(0,0,-47,308,212,57,ICE,.88,(-12,22),7)
    m.shape(-12,22,9,278,188,23,SNOW,.82,(20,0),7)


def bent_spire(m):
    """Point toward local +X. Rotate opposing sockets to turn the tips inward."""
    crystal(m, lean=126)


def sedge(m):
    """Wind-combed dry grasses, with their roots buried below the snow line."""
    rng = random.Random(52)
    for i in range(10):
        x, y = rng.uniform(-75,75), rng.uniform(-48,48)
        dx, dy = .4*x + rng.uniform(6,49), .6*y + rng.uniform(-8,8)
        h = rng.uniform(54,132) - abs(x)*.3
        # Alternate a blade's facing so a tuft reads from every camera angle.
        ux,uy = 6*math.cos(i*2.4),6*math.sin(i*2.4)
        bx,by = x+dx*.41,y+dy*.41
        left,right = (bx-ux,by-uy,h*.65),(bx+ux,by+uy,h*.65)
        m.face([(x-ux,y-uy,-24),(x+ux,y+uy,-24),right,left],BARK if i%3 else GOLD)
        m.face([left,right,(x+dx,y+dy,h)],CANVAS if i%2 else GOLD)


def lamp_glow(name,mesh):
    # Real additive-light layer, isolated from the opaque stonework.
    g=Mesh()
    z=341 if name=="Brazier" else 109
    r=283 if name=="Brazier" else 242
    y=0 if name=="Brazier" else -238
    g.front(0,y,z-r,2*r,2*r,HALO)
    g.face([(-r,y-r,z),(r,y-r,z),(r,y+r,z),(-r,y+r,z)],HALO)
    spec=dict(name=name,sequences=[("Stand",0,1000,False)],textures=[r"Frost\Rime.blp"],
              materials=[dict(tex_id=0,filter_mode=mode,two_sided=True,unshaded=i==1,no_depth_set=i==1)
                         for i,mode in enumerate(("None","AddAlpha"))],
              bones=[dict(name="Root",pivot=(0,0,0))],bounds_radius=700,
              geosets=[dict(geo=(o.v,o.faces,o.uv),material_id=i,bone_id=0,unselectable=True,min_radius=700)
                       for i,o in enumerate([mesh,g])])
    (OUT/(name+".mdx")).write_bytes(mdx.compile_model(spec)[1])
    return sum(len(f)-2 for o in (mesh,g) for f in o.faces)


PARTS = {
    "Fgem": ("Spire",crystal,166,147), "Fped": ("Socket",dais,294,264),
    "Fhex": ("SnowDial",inlay,0,0), "Fwal": ("Parapet",parapet,225,71),
    "Fpos": ("Pier",pier,90,90), "Fbal": ("Rail",rail,209,46),
    "Fstr": ("GrandStair",staircase,0,0), "Fway": ("Pavement",causeway,0,0),
    "Ffir": ("Fir",pine,62,62), "Frok": ("CorniceRock",ledge,273,137),
    "Fsno": ("Snowdrift",drift,0,0), "Fshd": ("Splinters",ice_cluster,118,83),
    "Fcol": ("CrystalColumn",pillar,89,89), "Ffal": ("FallenIce",shaft,211,74),
    "Flin": ("IcyLintel",cornice,241,70), "Ften": ("Pavilion",tent,272,200),
    "Fban": ("Pennant",banner,32,32), "Fbra": ("Brazier",brazier,91,91),
    "Fflo": ("Floe",ice_floe,0,0), "Ffin": ("CrownFin",bent_spire,166,147),
    "Fgrs": ("Sedge",sedge,0,0),
    "Fcrg": ("Scarp",bluff,272,143),
}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Encode once from the procedural masters. Don't recompress a previously
    # saved JPEG. The dial reuses the original radial detail through its UVs.
    rime=atlas().resize((128,128),Image.Resampling.LANCZOS)
    for filename,texture,quality in (("Rime",rime,68),("Dial",compass(),76)):
        path=OUT/(filename+".blp")
        path.write_bytes(art.encode_blp1_jpeg(texture,quality=quality))
        art.decode_and_verify_blp1(path,texture)
    catalog={}
    for raw,(name,fn,hx,hy) in PARTS.items():
        m=Mesh()
        fn(m)
        texture="Dial" if raw=="Fhex" else "Rime"
        if raw in ("Fbra","Ften"):
            count=lamp_glow(name,m)
        else:
            count=m.asset(name,OUT,"Frost\\"+texture+".blp")
        lo=np.floor(np.min(m.v,axis=0)).astype(int).tolist()
        hi=np.ceil(np.max(m.v,axis=0)).astype(int).tolist()
        catalog[raw]=dict(name=name,half=[hx,hy],triangles=count,bounds=[lo,hi],texture=texture)
        print(raw,name,count)
    (OUT/"catalog.json").write_text(json.dumps(catalog,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
