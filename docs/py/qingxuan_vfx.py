"""Qingxuan's two solid companion swords and QWER, in Warcraft units.
Only the two +X sword models loop. All other times are relative to a Lua hit.
"""
from math import sin, cos, pi, tau
from pathlib import Path

import numpy as np
from PIL import Image

import mdx800_codec as mdx
from build_founder_vfx import polar, scale, taper
from sword_wave import strips
from war3_art_lib import encode_blp1_paletted

ROOT = Path(__file__).resolve().parents[2] / "map/resource/swordimmortal"
JADE, MINT = (.015, .73, .62), (.57, 1, .93)
GOLD, HONEY = (.99, .56, .105), (1, .9, .56)
BLUE, FIRE = (.11, .53, 1), (.98, .24, .035)
INK = (.014, .036, .095)
WHITE = (1, 1, 1)


def metal():
    """Eight distinct facets per row. Colour stays readable without bloom."""
    palette = ("10223f", "24556b", "139e9f", "61ead5", "fffce0", "e0fffa", "88b8ce", "2b4771",
               "7f4021", "c47b34", "f4b94d", "ffea9c", "ce502e", "fff2ce", "33203b", "df7d30")
    pixels = np.zeros((128, 256, 3))
    y, x = np.mgrid[0:1:64j, 0:1:32j]
    for n, hexcode in enumerate(palette):
        u, v = n % 8 * 32, n // 8 * 64
        rgb = np.array(list(bytes.fromhex(hexcode)))
        ridge = .86 + .16*np.cos(3.4*x) + .12*np.sin(7*y)
        light = .40*np.exp(-((y-.31-.17*x)/.09)**2)
        pixels[v:v+64, u:u+32] = rgb*ridge[...,None] + 119*light[...,None]
    out = Image.fromarray(pixels.clip(0,255).astype("uint8")).convert("RGBA")
    (ROOT/"textures/JianMetal.blp").write_bytes(encode_blp1_paletted(out))


class Mdx:
    def __init__(self, name, end, bound, loop=False):
        self.end, self.loop = end, loop
        self.spec = dict(name=name, bounds_radius=bound, preview_ortho=bound,
            textures=[r"founders\vfx\Feather.blp", r"swordimmortal\textures\JianMetal.blp",
                      r"common\textures\CommonSpark.blp"],
            materials=[dict(tex_id=tex, filter_mode=mode, unshaded=True, two_sided=True,
                no_depth_set=tex!=1, priority_plane=layer)
                for tex,mode,layer in [(0,"Blend",0),(0,"AddAlpha",2),(1,"Blend",1)]],
            sequences=[("Stand" if loop else "Birth",0,end,not loop),("Death",end+10,end+110,True)],
            bones=[dict(name="Root",pivot=(0,0,0))], geosets=[],geoset_anims=[],emitters=[])

    def node(self, name, **tracks):
        self.spec["bones"].append(dict(name=name,parent=0,pivot=(0,0,0),**tracks))
        return len(self.spec["bones"])-1

    def add(self, geo, bone, mat, color, keys, gain=1):
        idx = len(self.spec["geosets"])
        self.spec["geosets"].append(dict(geo=geo,bone_id=bone,material_id=mat))
        alpha = {0:0,self.end:0,self.end+10:0,self.end+110:0}
        alpha.update((t,a*gain) for t,a in keys)
        self.spec["geoset_anims"].append(dict(geoset_id=idx,color=color,alpha=sorted(alpha.items())))

    def line(self, bone, paths, color, keys, gain=1, edge=MINT, under=True):
        for width,c,material,alpha in ((1.33,INK,0,.93),(1,color,1,gain),(.32,edge,1,.85*gain)):
            if not material and not under or edge is None and width < .4:
                continue
            mesh = strips((n,lambda t,k,f=f:f(t,k*width)) for n,f in paths)
            self.add(mesh,bone,material,c,keys,alpha)

    def sparks(self, color, radius, h, speed, count=72):
        self.spec["emitters"].append(dict(name="GiltDust",parent=0,pivot=(0,0,h),tex_id=2,
            head_or_tail="Tail",tail_length=.105, speed=speed,lat=76,grav=410,life=.235,variation=.42,
            rate=[(0,0),(13,count),(93,count*.6),(140,0),(self.end,0)],l=radius,w=radius,
            c1=HONEY,c2=color,c3=JADE,alpha=(255,183,0),scale=(9,4,1)))

    def save(self):
        raw = mdx.compile_model(self.spec)[1]
        assert mdx.parse_mdx_binary(raw)["format_version"] == 800
        (ROOT/"models"/(self.spec["name"]+".mdx")).write_bytes(raw)
        print(self.spec["name"],len(raw))


def jian(warm, project, detailed=True):
    """Tapered diamond steel with inset fuller, hooked guards, lacquer grip and pommel.
    X runs from the pommel at -47 to the tip at +47. Guard spans Z. No billboards.
    """
    verts,tri,uv = [],[],[]
    def rail(rows, colors, n=6):
        base = len(verts)
        for i,(x,z,depth,width) in enumerate(rows):
            for j in range(n):
                a = j*tau/n
                verts.append(project(x,depth*sin(a),z+width*cos(a)))
                if not i:
                    continue
                v = base+i*n+j
                end = base+i*n+(j+1)%n
                tri.append((v-n,end-n,end,v))
                c = colors[j%len(colors)]
                def tex(u,v):
                    return ((c%8+.1+.8*u)/8,(c//8+.06+.88*v/(len(rows)-1))/2)
                uv.append([tex(0,i-1),tex(1,i-1),tex(1,i),tex(0,i)])
    # Faceted bright edge, a cool reverse and a separate gemstone on both faces.
    rail([(-25,0,1.6,3.5),(-19,0,1.95,4.7),(-10,0,1.66,3.9),(25,0,1.22,3.08),
          (37,0,.94,2.4),(47,0,.025,.025)],(5,6,7,4),4)
    rail([(-25,0,1.95,1),(-15,0,2.03,2.1),(20,0,1.52,1),(41,0,.55,.06)],(10,15,11,9) if warm else (2,1,3,2),4)
    rail([(-45,0,.3,.3),(-42,0,1.9,1.9),(-24,0,1.9,1.9)],(0,1,0,7))
    rail([(-47,0,.1,.1),(-44,0,2.9,3.4),(-41,0,2,2)],(8,10,11,9))
    rail([(-31,0,1.4,1.5),(-26,0,3.6,5),(-23,0,3.1,4),(-16,0,.2,.2)],(9,11,10,8))
    rail([(-29,0,.1,.1),(-25,0,4.1,2.8),(-20,0,.15,.15)],(15,13,12,10) if warm else (1,3,2,3),4)
    for side in (-1,1):
        rail([(-29,side*2,2.2,2.2),(-25,side*6,2.5,3.5),(-21,side*10,1.45,2),
              (-14,side*14,.12,.15)],(8,10,11,9),4)
        if detailed:
            rail([(-28,side*4,1.4,2),(-30,side*8,1.7,2),(-36,side*11,.08,.06)],
                 (10,15,13,9) if warm else (2,3,5,1),4)
    if detailed:
        for x in (-41,-36,-31):
            rail([(x-1,0,2.15,2.15),(x+.3,0,2.15,2.15)],(8,10,11))
    return verts,tri,uv


def companion(warm):
    g = Mdx("DawnJian" if warm else "AzureJian",1800,80,True)
    color = GOLD if warm else JADE
    full = [(0,1),(1800,1)]
    g.add(jian(warm, lambda x,y,z:(x,y*1.22,z*1.14)),0,2,WHITE,full)
    pulse = [(0,.65),(900,.98),(1800,.65)]
    for axis in range(2):
        def glow(t,k):
            width = k*(9-3*t)*taper(t)
            return (88*t-42, width*axis, width*(1-axis))
        g.line(0,[(20,glow)],color,pulse,.36,edge=None,under=False)
    # A narrow, actual motion trail, essentially stationary at the shoulder.
    g.spec["ribbons"] = [dict(name="SilkWake",parent=0,pivot=(-42,0,0),height_above=5,
        height_below=5,alpha=.64,life=.105,rate=42,material_id=1,color=color,
        visibility=[(0,1),(1800,1),(1810,0),(1910,0)])]
    g.save()


def rosette(g, radius, count, color, height, end, angle=0):
    # Twisted lotus sepals. Two outlines, one curved lamina per petal.
    bloom = g.node("Open",scl=scale((0,.31,.08),(83,.81,.69),(183,1,1),(end,1,.25)),
                   rot=[(0,0,0,angle),(end,0,0,angle+22)])
    fade = [(0,.73),(51,1),(181,.74),(end,0)]
    def petal(t,k,i,sign):
        w = taper(t)
        lateral = radius*(.187*sign+.06*k)*w
        # The raised central fold catches the light while the tips curl outward.
        return polar(tau*i/count+.29*t,radius*(.075+.89*t),lateral,
                     10+height*(.55*t**3+.40*w)+k*w*7)
    g.line(bloom,[(19,lambda t,k,i=i:petal(t,k,i,-1)) for i in range(count)],
           color,fade,.92,edge=HONEY if color==GOLD else MINT)
    panels = [(18,lambda t,k,i=i:petal(t,k*3.17,i,0)) for i in range(count)]
    g.add(strips(panels),bloom,0,INK,fade,.95)
    g.add(strips(panels),bloom,1,color,fade,.67)
    # Secondary veins end before the tips. These follow the petal surface instead
    # of tracing the outside twice, to keep individual contours from looking wired.
    veins = [(14,lambda t,k,i=i:petal(.14+.70*t,.29*k*taper(t),i,.55)) for i in range(count)]
    g.add(strips(veins),bloom,1,HONEY,fade,.78)
    # A broken, low edge shows the actual reach even on bright grass.
    def edge(t,k,i):
        return polar((i+.83*t)*tau/count,radius*(1-.064*taper(t)+.047*k*taper(t)),0,9+9*taper(t))
    g.line(0,[(16,lambda t,k,i=i:edge(t,k,i)) for i in range(count)],color,fade,.8,edge=None)


def slash():
    g = Mdx("QingLotusSeal",650,380)
    rosette(g,320,6,JADE,105,612)
    edge = g.node("Crescent",rot=[(0,0,0,-67),(71,0,0,4),(230,0,0,71),(390,0,0,86)],
                  scl=scale((0,.84,.66),(92,1,1),(390,.94,.48)))
    def path(t,k,i):
        a = -1.89+3.88*t
        f = taper(t)
        r = 235 + (44*k-34*i)*f
        return r*cos(a)-131, r*sin(a), 20+(138+16*k)*t*t+9*f
    g.line(edge,[(38,lambda t,k:path(t,k,0))], JADE,[(0,.91),(63,1),(145,.83),(353,0)])
    g.line(edge,[(36,lambda t,k:path(t,.24*k,1))],GOLD,[(0,1),(138,.88),(285,0)],.94,edge=None)
    g.sparks(JADE,70,25,273)
    g.save()


def vortex(mode):
    g = Mdx("Lotus"+mode,680,338)
    for i in range(2):
        a = pi*i
        c = (BLUE if i==0 else FIRE) if mode=="Twin" else FIRE if mode=="Ember" else BLUE
        swirl = g.node("Yin" if i else "Yang",rot=[(0,0,0,0),(157,0,0,102),(365,0,0,187),(635,0,0,243)],
                       scl=scale((0,1,.78),(122,.91,1),(335,.53,.94),(558,.22,.36)))
        def curl(t,k):
            w = taper(t)
            return polar(a+t*4.25, 300-265*t+32*k*w,0, 11 + (37+26*k)*w + 62*t**3)
        g.line(swirl,[(43,curl)],c,[(0,1),(106,1),(324,.81),(521,0)],1,HONEY if c==FIRE else MINT)
        def silk(t,k):
            return polar(a+t*4.83,288-229*t+k*8*taper(t),0,20+130*t+12*k*taper(t))
        g.line(swirl,[(38,silk)],GOLD,[(0,.92),(215,.9),(459,0)],.84,None)
        def needle(t,k,j):
            return polar(a+j*.54+t*1.1,282-j*12-155*t,k*9*taper(t),12+40*t+6*k*taper(t))
        g.line(swirl,[(13,lambda t,k,j=j:needle(t,k,j)) for j in range(4)],c,
               [(0,1),(260,.64),(486,0)],.92,None)
    g.sparks(GOLD,150,36,315)
    g.save()


def guard():
    g = Mdx("LotusGuard",1200,198,True)
    b = g.node("Shell",rot=[(t,0,0,t*.30) for t in (0,300,600,900,1200)])
    def shell(t,k,i,high):
        return polar(i*tau/3 + 1.92*t,78+7*k*taper(t)-12*t*t,0,
                     8+112*t**1.4 + (high+12*k)*taper(t))
    for high,col in ((0,JADE),(23,GOLD)):
        g.line(b,[(22,lambda t,k,i=i:shell(t,k if not high else k*.38,i,high)) for i in range(3)],
               col,[(0,.73),(600,.95),(1200,.73)],.86,None)
    g.save()


def impact():
    g = Mdx("LotusContact",390,125)
    b = g.node("Cut",scl=scale((0,.44,.43),(64,1,1),(320,.85,.77)))
    def tip(t,k,i):
        return polar(i*tau/5,9+(53+12*i)*t,k*11*taper(t),42+(i-1)*18*t+9*k*taper(t))
    g.line(b,[(9,lambda t,k,i=i:tip(t,k,i)) for i in range(5)],GOLD,
           [(0,1),(52,1),(204,.31),(322,0)],.99,HONEY)
    g.sparks(GOLD,12,54,227,42)
    g.save()


def array():
    g = Mdx("LotusCourt",590,522)
    rosette(g,430,8,JADE,83,557)
    for j in range(8):
        a = tau*j/8
        node = g.node("Pillar%d"%j,trn=[(0,0,0,0),(55,0,0,-7),(210,0,0,0),(516,0,0,52)],
                      scl=scale((0,1,1),(165,1,1),(510,.94,.84)))
        def project(x,y,z):
            return polar(a,316+y*1.81+(47-x)*.47,z*2.25,8+(47-x)*2.42)
        g.add(jian(False,project,False),node,2,WHITE,[(0,1),(219,1),(452,0)])
        def plumb(t,k):
            return polar(a,316+49*t,25*k*taper(t),8+365*t)
        g.line(node,[(15,plumb)],JADE,[(0,1),(151,.82),(421,0)],.7,None,False)
    g.sparks(JADE,320,18,291)
    g.save()


def breaker():
    # A single oblique blade cuts across the lotus. The unenhanced slash stays
    # low and crescent-shaped. The R finisher is upright, with a taller gold crown.
    g = Mdx("LotusBreaker",705,443)
    rosette(g,320,5,JADE,122,605,-28)
    b = g.node("PartingCloud",rot=[(0,0,0,-32),(120,0,0,12),(401,0,0,17)],
               scl=scale((0,.8,1),(86,1,1),(463,.98,.96),(635,.91,.74)))
    def project(x,y,z):
        return ((47-x)*2.06 + z*3.53,y*3.5,(47-x)*3.24 - z*2.19 + 5)
    g.add(jian(True,project),b,2,WHITE,[(0,1),(279,1),(504,.8),(635,0)])
    cut = g.node("Foam",rot=[(0,0,0,-113),(134,0,0,-17),(380,0,0,37),(521,0,0,41)])
    def arc(t,k,i):
        return polar(i*pi+2.78*t,64+229*t + 46*k*taper(t),0,17+128*t*t+17*k*taper(t))
    g.line(cut,[(35,lambda t,k,i=i:arc(t,k,i)) for i in range(2)],JADE,[(0,1),(102,1),(192,.79),(457,0)])
    g.sparks(GOLD,60,49,375,105)
    g.save()


def converge():
    # 450ms hit: eight inward sweeps give way to the final descending blade.
    # Its point reaches the exact centre 600ms later (1050ms in the R timeline).
    g = Mdx("LotusDescent",635,930)
    inward = g.node("Gather",scl=scale((0,1,.9),(175,.79,1),(474,.42,1.15),(593,.06,.35)),
                    rot=[(0,0,0,0),(212,0,0,64),(579,0,0,145)])
    def arm(t,k,i):
        return polar(i*pi/4+1.27*t,430-319*t+26*k*taper(t),8*k*taper(t),16+149*t**2+14*k*taper(t))
    g.line(inward,[(22,lambda t,k,i=i:arm(t,k,i)) for i in range(8)],JADE,
            [(0,1),(165,.93),(431,.82),(562,.46),(600,0)])
    b = g.node("Drop",trn=[(0,0,0,314),(240,0,0,362),(396,0,0,338),(530,0,0,191),(600,0,0,0)],
               scl=scale((0,.05,.11),(251,.83,.83),(411,1,1),(600,1,1)))
    def project(x,y,z):
        return polar(-.39,z*5.74,y*5.14,(47-x)*5.73+3)
    g.add(jian(False,project),b,2,WHITE,[(0,0),(176,.7),(395,1),(599,1),(600,0)])
    g.line(b,[(14,lambda t,k,i=i:polar(i*2.1,21+22*k*taper(t),0,634*t+6)) for i in range(3)],
           GOLD,[(0,0),(366,.27),(508,.86),(584,1),(600,0)],.93,None,False)
    g.save()


def verdict():
    g = Mdx("LotusVerdict",845,637)
    rosette(g,430,7,GOLD,147,771)
    # The point stays planted: the hit is synchronous, so only the corona rises.
    b = g.node("Heaven",scl=scale((0,1,1),(50,1.07,.97),(168,1,1),(612,.95,1),(793,.12,.86)))
    def project(x,y,z):
        return polar(-.39,z*5.74,y*5.14,(47-x)*5.73+3)
    g.add(jian(False,project),b,2,WHITE,[(0,1),(384,1),(675,.85),(793,0)])
    for i in range(2):
        def wake(t,k):
            return polar(pi*i+6*t,118*(1-t)+24*k*taper(t),0,11+460*t)
        g.line(b,[(34,wake)], JADE,[(0,.53),(130,1),(312,.85),(674,0)],.96)
    b = g.node("Burst",scl=scale((0,.36,.12),(98,.89,.88),(178,1,1),(530,1,.46)))
    def ray(t,k,i):
        return polar(tau*i/15,24+(371-(i%3)*49)*t,k*18*taper(t),13+(1+i%4)*45*t*t)
    g.line(b,[(9,lambda t,k,i=i:ray(t,k,i)) for i in range(15)],JADE,
           [(0,1),(91,1),(208,.89),(489,0)],.84)
    g.sparks(GOLD,179,17,492,153)
    g.save()


if __name__ == "__main__":
    metal()
    companion(False)
    companion(True)
    slash()
    for mode in ("Storm","Ember","Twin"):
        vortex(mode)
    guard()
    impact()
    array()
    breaker()
    converge()
    verdict()
