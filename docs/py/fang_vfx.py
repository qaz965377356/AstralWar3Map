"""Build the H015 combat kit from the supplied Blender exports in assets/vfx/sesshomaru.

Keep the authored volumes and animation; layer new starfields, moving wavefronts,
ribbons and contact emitters in model space. Input files are never overwritten.
World units, local +X, integer milliseconds. No external model library is needed.
"""
from math import atan2, cos, degrees, pi, radians, sin, tau
from pathlib import Path
import sys

import numpy as np
from PIL import Image

import mdx800_codec as codec
from war3_art_lib import encode_blp1_paletted

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))
from mdx_parser import parse_mdx_file

SRC = ROOT / "assets"
DEST = ROOT / "map/resource/wave"
JADE, MINT, LIME = (.015, .87, .33), (.63, 1, .89), (.69, 1, .086)
SUN, FIRE, GOLD = (1, .959, .65), (1, .205, .018), (1, .57, .034)
ICE, CYAN, BLUE = (.76, 1., .99), (.025, .9, 1), (.04, .23, 1)
PINK, ROSE, VIOLET = (1., .12, .62), (1., .76, .96), (.51, .045, 1)
DARK, WHITE = (.022, .012, .074), (1., 1., 1.)


def paint_maps():
    """Static UVs. A fluted pressure wave, a streak atlas, a dark sky and a sparkle."""
    def save(name, alpha, rgb=None):
        data = np.full((*alpha.shape, 4), 255, np.uint8)
        if rgb is not None:
            data[..., :3] = np.uint8(np.clip(rgb, 0, 255))
        data[..., 3] = np.uint8(np.clip(255*alpha+.5, 0, 255))
        (DEST / "textures" / (name + ".blp")).write_bytes(encode_blp1_paletted(Image.fromarray(data)))

    rng = np.random.default_rng(15087)
    y, x = np.mgrid[-1:1:256j, -1:1:256j]
    r, a = np.hypot(x, y), np.arctan2(y, x)
    w = a + .51*r + .014*np.sin(12*a + 7*r)
    petals = (.5 + .5*np.cos(13*w+np.sin(5*w)))**6
    foam = (.5 + .5*np.cos(79*w + 3*np.sin(9*w) + np.cos(23*w)))**7
    wall = .73 + .084*petals + .017*np.sin(32*w) + .028*np.cos(18*w)
    ring = np.exp(-((r-wall)/.031)**2) + .34*np.exp(-((r-wall+.085)/.09)**2)
    wakes = (foam*.87+petals*.83)*np.exp(-((r-.70)/.21)**2)
    save("FangCorona", (.56*ring + wakes)*np.clip((.99-r)*12, 0, 1))

    v, u = np.mgrid[-1:1:128j, 0:1:256j]
    d = v + .11*np.sin(10*u+v*3) + .028*np.sin(28*u + 4*v)
    brush = .58*np.exp(-((d-.08)/.50)**2)
    for i in range(24):
        s = rng.uniform(-.81, .78)
        grain = d - s*(.7+.3*np.sin(5*u+s)) + .05*np.sin(10*u+2*s)
        brush += rng.uniform(.25, .75)*np.exp(-(grain/rng.uniform(.011,.037))**2)
    border = np.clip((1-abs(v))*8, 0, 1)
    save("FangSilk", brush * border)
    # Blend colour rather than additive opacity gives each crescent a deep indigo interior.
    field = .5+.5*np.sin(18*u+7*d+1.9*np.sin(15*d+7*u))
    dust = (rng.random(u.shape)>.994)*rng.uniform(0, 1, size=u.shape)
    stars = np.maximum.reduce([dust, np.roll(dust, 1, axis=0)*.64, np.roll(dust, 1, axis=1)*.52])
    sky = [6, 4, 25]+np.exp(-((d+.18)/.54)**2)[...,None]*field[...,None]*[31,14,56]
    sky += stars[...,None]*[235,245,255]
    save("FangNight", border*np.clip((1-abs(v))*2, 0, 1), sky)
    y,x = np.mgrid[-1:1:64j,-1:1:64j]
    r = np.hypot(x,y)
    rays = np.maximum(0, 1-abs(x)*9-abs(y)) + np.maximum(0, 1-abs(y)*13-abs(x))
    save("FangFlake", .43*np.exp(-r*r*5)+np.exp(-r*r*27)+rays)


def taper(t):
    return max(0, sin(pi*t))**.69


def strip(curves, width, offset, solid):
    vertices, faces, uv = [], [], []
    for count, curve in curves:
        base = len(vertices)
        for i in range(count+1):
            p = i/count
            x,y,z,dx,dy,dz = curve(p)
            for k in (offset-width, offset+width):
                vertices.append((x+k*dx,y+k*dy,z+k*dz))
            if not i:
                continue
            j = base+2*i
            faces.append((j-2,j-1,j+1,j))
            s,t = ((.5,.5) if solid else (.005+.99*(i-1)/count,.005+.99*p))
            a,b = (.29,.71) if solid else (.01,.99)
            uv.append([(s,a),(s,b),(t,b),(t,a)])
    return vertices, faces, uv


def tracks(node, key):
    for k in (node.get(key) or {}).get("keys", []):
        yield k["t"], k["v"]


class Stage:
    """Rebind a Blender-exported rigid mesh to a named motion track, preserving UV seams."""
    def __init__(self, name, duration, radius, source=None, *, prefix="H015_"):
        self.name, self.end, self.radius = name, duration, radius
        self.tex, self.materials, self.geos, self.anims, self.bones = [], [], [], [], []
        self.emitters, self.ribbons, self.ids = [], [], {}
        self.prefix = prefix
        if source is False:
            return
        path = SRC / "vfx/sesshomaru" / ("Sesshomaru"+(source or name)+".mdx")
        self.model = parse_mdx_file(path, SRC)
        self.tex_names = []
        for tex in self.model["textures"]:
            original = SRC / tex["path"].replace("\\", "/")
            target = DEST / "textures" / original.name
            if not target.exists() or target.read_bytes() != original.read_bytes():
                target.write_bytes(original.read_bytes())
            self.tex_names.append(original.stem)
        for b in self.model["bones"]:
            assert b["parentId"] == -1
            rot = []
            for t,(x,y,z,w) in tracks(b,"rot"):
                assert abs(x)+abs(y)<.0001
                rot.append((t,0,0,degrees(2*atan2(z,w))))
            self.node(b["name"],pivot=b["pivot"],rot=rot,
                      scl=[(t,*v) for t,v in tracks(b,"scl")],
                      trn=[(t,*v) for t,v in tracks(b,"trn")])

    def node(self, name, **motion):
        self.ids[name] = len(self.bones)
        self.bones.append(dict(name=name, **motion))

    def tune(self, node, **motion):
        self.bones[self.ids[node]].update(motion)

    def texture(self, name):
        path = "wave\\textures\\"+name+".blp"
        if path not in self.tex:
            self.tex.append(path)
        return self.tex.index(path)

    def material(self, tex, blend, order):
        mat = dict(tex_id=self.texture(tex), filter_mode="Blend" if blend else "AddAlpha",
                   priority_plane=order, unshaded=True, unfogged=True, two_sided=True, no_depth_set=True)
        if mat not in self.materials:
            self.materials.append(mat)
        return self.materials.index(mat)

    def add(self, geo, bone, color, keys, tex, opacity=1., blend=False, order=3):
        end = self.end
        values = {int(t):min(1., opacity*a) for t,a in keys if t<end}
        values.setdefault(0,0.)
        values.update({end:0.,end+10:0.,end+140:0.})
        self.anims.append(dict(geoset_id=len(self.geos),color=color,alpha=sorted(values.items())))
        self.geos.append(dict(geo=geo, bone_id=self.ids[bone], material_id=self.material(tex,blend,order)))

    def base(self, *, skip=(), adjust=None):
        for g in self.model["geosets"]:
            i = g["id"]
            if i in skip:
                continue
            assert len(g["matrixGroups"]) == 1 and len(g["matrixGroups"][0]) == 1
            name = self.model["bones"][g["matrixGroups"][0][0]]["name"]
            mat = self.model["materials"][g["materialId"]]["layers"][0]
            anim = self.model["geosetAnims"][i]
            assert anim["geosetId"] == i and not mat["kmta"] and not anim["kgac"]
            tex = self.tex_names[mat["textureId"]]
            dark = mat["filterMode"] == 2
            order = 0 if dark else (4 if tex in ("SessEdge","SessSpark") else 2)
            v = np.array(g["verts"],float).reshape(-1,3)
            triangles = np.array(g["indices"],int).reshape(-1,3)
            uv = np.array(g["uvs"],float).reshape(-1,2)[triangles]
            style = dict(tex=tex, color=anim["color"], keys=list(tracks(anim,"kgao")),
                         blend=dark, order=order, opacity=1.)
            if adjust:
                adjust(i,name,v,style)
            self.add((v.tolist(), triangles.tolist(), uv.tolist()), name, **style)

    def band(self, curves, bone, color, keys, width=1., offset=0., opacity=1., tex="FangSilk",
             blend=False, order=3, solid=False):
        self.add(strip(curves,width,offset,solid),bone,color,keys,tex,opacity,blend,order)

    def moon(self, curves, bone, color, rim, keys, shade=.88):
        # Soft aura, dark starfield, split bright rim. Readable even under a bright ground texture.
        self.band(curves,bone,color,keys,1.62,opacity=.46,order=1)
        self.band(curves,bone,WHITE,keys,1.,opacity=shade,tex="FangNight",blend=True,order=3)
        self.band(curves,bone,color,keys,.45,.69,.98,order=4)
        self.band(curves,bone,rim,keys,.083,.78,1.,tex="SessSoft",solid=True,order=5)
        self.band(curves,bone,rim,keys,.038,-.79,.84,tex="SessSoft",solid=True,order=5)

    def pulse(self, bone, radius, hue, keys, *, center=(0,0,8), tex="FangCorona", opacity=.86):
        x,y,z = center
        pts=[(x+radius*dx,y+radius*dy,z) for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.add((pts,[(0,1,2,3)],[[(0,0),(1,0),(1,1),(0,1)]]),bone,hue,keys,tex,opacity,order=2)

    def sparks(self, name, node, xyz, colors, start, stop, rate, *, size=16, life=.32,
               speed=238, spread=68, gravity=480, area=(12,12), tail=False):
        assert stop + round(life*1000) <= self.end
        self.emitters.append(dict(
            name=name,parent=self.ids[node],pivot=xyz,tex_id=self.texture("FangFlake"),
            w=area[0],l=area[1],speed=speed,variation=.49,lat=spread,grav=gravity,life=life,
            rate=[(0,0),(start,0),(start+16,rate),(stop-20,rate*.57),(stop,0),(self.end+10,0)],
            priority_plane=6,time=.31,head_or_tail="Tail" if tail else "Head",tail_length=.13,
            c1=colors[0],c2=colors[1],c3=colors[2],alpha=(245,223,0),scale=(size*.73,size,size*.08)))

    def ribbon(self, bone, xyz, color, height, begin, finish):
        self.ribbons.append(dict(name="Trail"+bone,parent=self.ids[bone],pivot=xyz,
                                 height_above=height,height_below=height*.65,
                                 alpha=.65,life=.14,rate=48,color=color,
                                 material_id=self.material("SessSoft",False,3),
                                 visibility=[(0,0),(begin,1),(finish,0),(self.end+10,0)]))

    def write(self):
        name = self.prefix+self.name
        spec = dict(name=name,bounds_radius=self.radius,preview_ortho=self.radius,
                    sequences=[("Birth",0,self.end,True),("Death",self.end+10,self.end+140,True)],
                    textures=self.tex,materials=self.materials,bones=self.bones,geosets=self.geos,
                    geoset_anims=self.anims,emitters=self.emitters,ribbons=self.ribbons)
        raw = codec.compile_model(spec)[1]
        assert codec.parse_mdx_binary(raw)["format_version"]==800
        (DEST/"vfx"/(name+".mdx")).write_bytes(raw)
        print(name,self.end,len(self.geos),"layers",len(self.emitters),"PRE2",len(raw),"bytes")



def claw(wide=False):
    fx = Stage("VenomFan" if wide else "VenomClaw", 810, 410)
    half, count = (85,5) if wide else (55,3)
    def adjust(i,b,v,s):
        if b.startswith("Talon"):
            # The source outer toe reaches 359; pull the sharp line onto the 280 hit boundary.
            v[:,0] *= .79 if not wide else .77
            v[:,1] *= .95 if not wide else .90
            v[:,2] = v[:,2]*1.28 + 14
        elif b == "Pool":
            v[:,2] += 9
            v[:,0] *= .91
            s["opacity"] = 1.03
        else:
            v[:,0] *= .85
            v[:,2] += 10
    fx.base(adjust=adjust)
    # The undercut is low violet and the tips cut diagonally across it.
    fx.node("Rake",scl=[(0,.43),(94,.94),(187,1),(385,1.035),(688,1.08)],
            rot=[(0,0,0,-16),(116,0,0,-2),(408,0,0,4),(688,0,0,9)])
    def lip(t):
        a=radians((2*t-1)*half)
        r=221+40*taper(t) - 47*(1-t)**4
        w=25*taper(t)
        return r*cos(a),r*sin(a),19+24*t,w*cos(a),w*sin(a),w*.3
    fx.moon([(54,lip)],"Rake",JADE,MINT,[(0,.1),(80,.98),(186,.91),(340,.61),(597,0)])
    # Three or five asymmetrical trails, starting at the actor's hand rather than floating away.
    def swipes():
        for j in range(count):
            def curve(t,j=j):
                a=radians((-half*.74+(1.53*half)*t-3*j))
                r=40+(212-33*j)*sin(t*pi*.75)**.8
                w=(17-1.3*j)*taper(t)
                return (r*cos(a),r*sin(a),47+18*j+54*t*t,w*cos(a),w*sin(a),w*.44)
            yield 37,curve
    fx.band(swipes(),"Rake",LIME,[(0,0),(66,.76),(199,.56),(455,0)],.90)
    fx.sparks("Acid","Talon0",(225,0,48),(MINT,LIME,JADE),38,331,92,size=22,
              area=(66,285),speed=206,life=.45)
    fx.sparks("CuttingSpray","Rake",(169,0,49),(MINT,JADE,CYAN),29,268,132,size=8,
              area=(115,241),speed=413,life=.36,tail=True,gravity=695)
    fx.ribbon("Talon0",(137,187,100),JADE,27,40,301)
    fx.write()


def bite():
    fx=Stage("VenomBite",570,237)
    def adjust(i,b,v,s):
        v[:,:2]*=.62
        v[:,2]=v[:,2]*.81+7
        if b=="Flash": s["opacity"]=.57
    fx.base(adjust=adjust)
    fx.pulse("Ring",92,LIME,[(0,0),(58,.87),(198,.62),(397,0)])
    fx.sparks("AcidMist","Root",(0,0,38),(MINT,LIME,JADE),12,198,66,
              speed=286,size=17,area=(70,65),life=.35)
    fx.write()


def whip():
    fx=Stage("LightWhip",930,820)
    def adjust(i,b,v,s):
        if b == "Whip":
            v[:,2] += 34
            if i <= 2: v[:,0]*=1.024
            if i==15: v[:,0]*=680/v[:,0].max()
        elif b.startswith("Wake"):
            v[:,2]+=28
            s["opacity"] = .86
        elif b=="GroundArc":
            v[:,2]+=36
        elif b=="Drift":
            s["opacity"]=.31
            v[:,2]+=26
        else:
            v[:,2]+=17
    # Remove the old scene's free-floating star cards and attach two world-space emitters.
    fx.base(skip={22},adjust=adjust)
    fx.tune("Whip",rot=[(0,0,0,-30),(79,0,0,-14),(145,0,0,7),(226,0,0,29),
                        (352,0,0,29),(619,0,0,18),(778,0,0,13)])
    fx.node("Tail",scl=[(0,.82),(132,1),(337,1),(697,.98)],
            rot=[(0,0,0,-13),(149,0,0,-1),(411,0,0,2),(732,0,0,4)])
    # A motion fan with a scalloped leading edge, like gilded feathers opening outward.
    def feathers():
        for j in range(5):
            angle = -27+9.8*j
            def barb(t,j=j,angle=angle):
                r=(50+18*j)*(1-t)+(594+33*cos(j*1.74))*t
                a=radians(angle*(.42+.58*t) + 6*sin(tau*t) + 3*t*t)
                w=(28+12*cos(j*2.2)**2)*taper(t)*(.38+.75*t)
                return r*cos(a),r*sin(a),63+31*sin(t*pi)+9*t,-w*sin(a),w*cos(a),w*.58
            yield 42,barb
    fx.band(feathers(),"Tail",GOLD,[(33,0),(113,.16),(214,.46),(345,.32),(634,0)],1.45)
    fx.band(feathers(),"Tail",SUN,[(69,0),(208,.61),(331,.36),(572,0)],.088,.16,.73,
            tex="SessSoft",solid=True,order=4)
    # Whip-shaped afterimage with independent angular lag, not a second strike.
    def sweep(t):
        w=31*(.14+.98*taper(t))*(1-t**16)
        return (27+608*t,58*sin(2*pi*t)-27*taper(t),82+33*sin(3*pi*t),0,w,.54*w)
    fx.node("Echo",rot=[(0,0,0,-30),(143,0,0,-13),(247,0,0,18),(346,0,0,29),(561,0,0,16)],
            scl=[(0,.73),(169,1),(350,.96),(657,.56)])
    fx.band([(54,sweep)],"Echo",GOLD,[(0,0),(75,.57),(196,.80),(301,.56),(490,0)],1.54)
    fx.sparks("Sunburst","Whip",(633,0,95),(SUN,GOLD,FIRE),0,315,165,size=22,
              speed=322,area=(45,41),life=.51)
    fx.sparks("Flecks","Whip",(462,0,63),(SUN,GOLD,FIRE),14,325,150,size=9,
              speed=290,area=(339,90),life=.40,tail=True)
    fx.ribbon("Whip",(624,0,99),GOLD,46,8,335)
    fx.write()



def wind(center=True):
    fx=Stage("WindScar" if center else "WindWing", 1020, 929, "WindScar")
    def adjust(i,b,v,s):
        if b=="Crest":
            z = v[:,2].copy()
            v[:,2]*=1.24 if center else 1.02
            if i<=2:
                # Curl the volume backwards at its apex; the side view keeps a tapered, rolling lip.
                v[:,0] = v[:,0]*1.34 - 148*(z/213)**2.9
                v[:,0] += 760-v[:,0].max()
                v[:,1]*=1.04
            if i in (1,4,7,8,9):
                s["color"]=CYAN if i%2 else (.06,.46,.99)
            s["opacity"]=.71 if center else .56
            if i in (7,8,9): s["opacity"]=.40
        else:
            v[:,0] *= 760/v[:,0].max()
            v[:,2]+=10
            s["opacity"]=.73
    # The moving mesh and its trail have the same collision clock; no glow at the far end early.
    fx.ids["Front"]=fx.ids["Crest"]
    fx.tune("Crest",name="Front",rot=[],trn=[(0,-760,0,0),(500,0,0,0),(1020,0,0,0)],
            scl=[(0,.01,.02,.04),(115,.43,.47,.54),(316,.93,.91,.96),
                 (500,1,1,1),(600,1.05,1.12,.87),(865,.73,1.2,.17)])
    # The source spark cards include vertices behind the launch point. Use drifting PRE2 instead.
    # Alias the original name while importing, then expose the canonical Front name in the MDX.
    fx.tune("Scour",scl=[(0,.0001,.03,.4),(500,1,1,1),(890,1,.62,.69)])
    fx.base(skip={3,4,5,15} if center else {3,4,5,6,8,9,15},adjust=adjust)
    def edge(t):
        w=(31+19*t)*taper(t)
        h=238 if center else 197
        return (760-52*taper(t)-222*t**1.89,25*sin(tau*t),11+h*sin(t*1.91),w*.7,w*.62,w*.56)
    hit=[(0,0),(65,.27),(223,.68),(440,.97),(521,.91),(619,.60),(828,0)]
    fx.band([(44,edge)],"Front",BLUE,hit,1.24,opacity=.75)
    fx.band([(44,edge)],"Front",ICE,hit,.18,.73,.94,tex="SessSoft",solid=True,order=5)
    if center:
        # One bent pressure front joins the five independent, slope-following blades.
        fx.node("Gale",scl=[(0,.001,.001,.06),(500,1,1,1),(575,1,1,1.13),(834,1,1,.23)])
        def arc(t):
            a=radians(48*t-24)
            r=520+152*taper(t)
            w=63*taper(t)
            return r*cos(a),r*sin(a),58+62*sin(pi*t),w*.84*cos(a),w*.84*sin(a),w*.93
        fx.moon([(68,arc)],"Gale",(.17,.69,1.),ICE,hit,.98)
        def gusts():
            for side in (-1,1):
                for j in range(1):
                    def roll(t,j=j,side=side):
                        a=radians((6+j*6+12*t)*side)
                        r=123+526*t
                        w=(15+7*j)*taper(t)
                        z=35+sin(t*pi)*72+22*sin(tau*t+.91*j)
                        return r*cos(a),r*sin(a),z,-w*sin(a),w*cos(a),w*.66
                    yield 36,roll
        fx.band(gusts(),"Gale",CYAN,hit,1.75,opacity=.63)
        fx.band(gusts(),"Gale",ICE,hit,.15,.34,opacity=.59,tex="SessSoft",solid=True,order=5)
        fx.sparks("Shear","Front",(695,0,118),(ICE,CYAN,BLUE),93,546,84,
                  size=11,life=.36,speed=440,area=(64,125),tail=True)
    if center:
        fx.ribbon("Front",(703,0,117),CYAN,22,61,529)
    fx.sparks("Frost","Front",(704,0,48),(ICE,CYAN,BLUE),28,566,55,
              speed=358,area=(58,62),life=.43,size=23,gravity=690)
    fx.write()


def wind_hit():
    fx=Stage("WindHit",548,236)
    def adjust(i,b,v,s):
        v[:,2]+=7
        if b=="Cut": v[:,2]*=1.11
        if b=="Flash": s["opacity"]=.28
        if b=="Cut": s["opacity"]=.54
    fx.base(adjust=adjust)
    fx.pulse("Ring",118,CYAN,[(0,0),(56,.93),(141,.63),(422,0)])
    fx.node("Split",scl=[(0,.11),(68,.99),(203,1.12),(415,1.22)],rot=[(0,0,0,-34),(399,0,0,80)])
    def jets():
        for j in range(7):
            a=tau*j/7
            def needle(t,a=a,j=j):
                r=(48+21*sin(7*j))*t
                h=(128+49*sin(j*4))*t
                w=10*taper(t)
                return r*cos(a),r*sin(a),15+h,-w*sin(a),w*cos(a),.51*w
            yield 14,needle
    fx.band(jets(),"Split",CYAN,[(0,.45),(67,.82),(217,.53),(343,0)],.84)
    fx.sparks("Shatter","Root",(0,0,55),(ICE,CYAN,BLUE),0,164,119,speed=333,size=24,life=.357,area=(82,87))
    fx.write()


def lightning(count,radius,base):
    for j in range(count):
        a=tau*j/count+.23
        length=radius*(.8+.2*cos(j*4)**2)
        def branch(t,j=j,a=a,length=length):
            v=a+.146*sin(9*t+3*j)+.076*cos(26*t)+.025*sin(71*t+j)
            r=length*t
            w=base*taper(t)*(1.36-t)
            return r*cos(v),r*sin(v),13+16*taper(t),-w*sin(v),w*cos(v),w*.24
        yield 43,branch


def cleave():
    fx=Stage("FangCut",784,513)
    def adjust(i,b,v,s):
        v[:,2]+=10
        if b=="Downstroke":
            v[:,2]*=1.09
            v[:,1]*=.78
            if i in (2,3): s["opacity"]=.74
        if b=="Impact": v[:,1]*=.72
        if b=="Sparks": s["opacity"]=.71
    fx.base(adjust=adjust)
    # A second dark crescent runs just below the falling blow. The core survives on light terrain.
    def low(t):
        w=35*taper(t)
        return 36+351*t,98-175*t,236*(1-t)**.66+17,w*.63,w*.72,w*.34
    fx.moon([(46,low)],"Downstroke",PINK,ROSE,[(0,.26),(67,.76),(206,.71),(391,.51),(585,0)])
    fx.sparks("ArcDust","Root",(235,0,95),(ROSE,PINK,VIOLET),34,294,129,
              speed=356,size=19,area=(270,157),life=.46)
    fx.sparks("ArcTrails","Root",(255,0,41),(ROSE,VIOLET,PINK),31,231,141,
              speed=431,size=10,area=(113,175),life=.426,tail=True)
    fx.write()


def fault():
    fx=Stage("FangPath",853,722)
    def adjust(i,b,v,s):
        v[:,0] = np.clip(v[:,0],0,600)
        v[:,1]*=1.13
        v[:,2]=v[:,2]*1.22+9
    fx.base(adjust=adjust)
    fx.node("Fins",scl=[(0,1,.45,.07),(97,1,1,.85),(191,1,1,1),(407,1,.96,.18),(605,1,.88,.05)])
    def jaws():
        for j in range(12):
            side = (-1)**j
            def tooth(t,j=j,side=side):
                w=(17+6*sin(j*6.4)**2)*(1-t)**.81
                h=(57+38*cos(j*8.7))*t
                return 63+42*j+42*t,side*(9+34*t),12+h,w,-side*w*.7,w*.24
            yield 8,tooth
    keys=[(0,.1),(97,.94),(212,.88),(366,.56),(548,0)]
    fx.band(jaws(),"Fins",DARK,keys,1.29,opacity=.82,tex="FangNight",blend=True,order=0)
    fx.band(jaws(),"Fins",VIOLET,keys,1.11)
    fx.band(jaws(),"Fins",ROSE,keys,.24,.58,.95,tex="SessSoft",solid=True,order=5)
    fx.sparks("BoneDust","Root",(318,0,32),(ROSE,PINK,VIOLET),28,392,138,life=.44,area=(524,146),
              speed=375,size=19,gravity=650)
    fx.write()



def rupture(final):
    fx=Stage("FangBreak" if final else "FangCrack",1340 if final else 628,536 if final else 266)
    def adjust(i,b,v,s):
        v[:,2]+=7
        if b in ("Erupt","Spire","Spikes"):
            v[:,2]*=1.19 if final else 1.05
        if b in ("Debris","Embers"):
            v[:,2]*=1.12
        if b=="Flash": s["opacity"]=.37
        if b=="Erupt":
            s["opacity"]=.56 if i in (8,9,10,11) else .76
            if i==9: s["color"]=(.81,.13,.71)
            if i==11: s.update(color=(.23,.012,.52), opacity=.83, blend=True, order=1)
        if b=="Spire": s["opacity"]=.70
        if not final:
            v[:,:2]*=.84
            if b in ("Ring","RingB"): s["opacity"]=.81
    fx.base(adjust=adjust)
    fx.node("Shock",scl=[(0,.14),(88,.66),(223,1),(491,1.11)],rot=[(0,0,0,-16),(432,0,0,26)])
    fx.pulse("Shock",213 if final else 166,PINK,[(0,0),(87,.98),(256,.73),(505,0)])
    fx.sparks("Cinders","Root",(0,0,22),(ROSE,PINK,VIOLET),11,310 if final else 154,
              99 if final else 49,life=.64 if final else .42,speed=420 if final else 295,
              size=26 if final else 19,area=(155,144),gravity=614)
    if final:
        # First a crystal column. After it splits, six tearing arcs break into a second low wave.
        fx.node("Fracture",scl=[(0,.15),(167,.79),(302,1),(610,1.13),(1030,1.16)])
        pulse=[(0,0),(91,.2),(199,.95),(342,.74),(387,1),(733,.54),(1130,0)]
        fx.band(lightning(9,184,12),"Fracture",VIOLET,pulse,1.6)
        fx.band(lightning(9,184,12),"Fracture",ROSE,pulse,.23,.22,1.,tex="SessSoft",solid=True,order=4)
        fx.node("Spirals",scl=[(0,.40,.40,.04),(133,.78,.78,.53),(236,1,1,1),
                               (466,1.11,1.11,.85),(832,1.24,1.24,.24)],
                rot=[(0,0,0,-30),(259,0,0,45),(610,0,0,136),(882,0,0,190)])
        def spiral():
            for j in range(5):
                def curl(t,j=j):
                    a=tau*j/5+2.08*t
                    r=151-115*t*t
                    w=22*taper(t)
                    return r*cos(a),r*sin(a),17+297*t,w*cos(a),w*sin(a),w*.63
                yield 32,curl
        rise=[(83,0),(168,.97),(299,.92),(570,.57),(810,0)]
        fx.band(spiral(),"Spirals",VIOLET,rise,1.8)
        fx.band(spiral(),"Spirals",PINK,rise,.98)
        fx.band(spiral(),"Spirals",ROSE,rise,.16,.31,.88,tex="SessSoft",solid=True,order=5)
        fx.node("Aftershock",scl=[(0,.01),(212,.07),(364,.68),(513,.91),(823,1.02),(1233,1.05)],
                rot=[(0,0,0,38),(673,0,0,-35),(1230,0,0,-60)])
        fx.pulse("Aftershock",223,CYAN,[(216,0),(334,.79),(539,.72),(900,.32),(1248,0)],opacity=.79)
        fx.sparks("BreakJets","Root",(0,0,95),(ICE,CYAN,VIOLET),100,344,92,
                  speed=443,size=10,life=.51,tail=True,gravity=759,area=(125,125))
        fx.sparks("Fireflies","Root",(0,0,125),(ROSE,PINK,VIOLET),438,712,66,
                  speed=192,size=19,life=.576,gravity=587,area=(167,177))
    fx.write()


def build():
    for folder in ("vfx","textures"):
        (DEST/folder).mkdir(exist_ok=True, parents=True)
    paint_maps()
    claw()
    claw(True)
    bite()
    whip()
    wind()
    wind(False)
    wind_hit()
    cleave()
    fault()
    rupture(False)
    rupture(True)


if __name__=="__main__":
    build()
