"""H001. Local +X follows the cast. One-shot impact sequences, in milliseconds."""
from math import cos, sin, pi, tau
from pathlib import Path
from random import Random

from mdx800_codec import compile_model
from pojun_textures import bake

OUT = Path(__file__).resolve().parents[2] / "map/resource/warlord/forge"
INK, WINE = (.065, .013, .051), (.28, .015, .04)
RED, FIRE, GOLD, HOT = (1, .025, .035), (1, .21, .012), (1, .58, .08), (1, .91, .55)
FLOW = {"Flare": -1.33, "Corona": -.65, "Crest": -.84, "Surge": .39}


def polar(a, r, z):
    return r*cos(a), r*sin(a), z


def width(t):
    return max(0, sin(pi*t))**.63


def scale(*keys):
    return [(t, r, r, z) for t, r, z in keys]


def bands(paths, size=1):
    """Paired vertices share UVs along each curve. Narrow layers reuse its spine."""
    verts, faces, uv = [], [], []
    for n, fn in paths:
        base = len(verts)
        for i in range(n+1):
            verts.extend(fn(i/n, side*size) for side in (-1, 1))
            if i:
                j = base + 2*i
                faces.append((j-2, j-1, j+1, j))
                uv.append([((i-1)/n,.005), ((i-1)/n,.995), (i/n,.995), (i/n,.005)])
    return verts, faces, uv


class Effect:
    def __init__(self, name, end):
        self.name, self.end = name, end
        self.bones = [dict(name="Root", pivot=(0,0,0))]
        self.geos, self.anim, self.emitters = [], [], []
        self.textures, self.materials, self.flow = [], [], []

    def texture(self, name):
        if name not in self.textures:
            self.textures.append(name)
        return self.textures.index(name)

    def node(self, name, **tracks):
        self.bones.append(dict(name=name, parent=0, pivot=(0,0,0), **tracks))
        return len(self.bones)-1

    def layer(self, bone, paths, keys, color, size=1, tex="Silk", dark=False, power=1, *, mesh=None):
        mat = dict(tex_id=self.texture(tex), filter_mode="Blend" if dark else "AddAlpha",
                   two_sided=True, unshaded=True, no_depth_set=True)
        if tex in FLOW:
            if tex not in self.flow:
                self.flow.append(tex)
            mat["tex_anim_id"] = self.flow.index(tex)
        if mat not in self.materials:
            self.materials.append(mat)
        assert keys[-1][0] <= self.end and keys[-1][1] == 0
        self.anim.append(dict(geoset_id=len(self.geos), color=color,
                              alpha=[(t, a*power) for t,a in keys]+[(self.end+10,0),(self.end+110,0)]))
        self.geos.append(dict(geo=mesh if mesh else bands(paths, size),
                              material_id=self.materials.index(mat), bone_id=bone))

    def line(self, bone, paths, keys, color=FIRE, *, ink=INK, core=HOT, flow=False):
        self.layer(bone, paths, keys, ink, 1.45, "Silk", True)
        self.layer(bone, paths, keys, color, 1, "Flare" if flow else "Silk")
        self.layer(bone, paths, keys, core, .24, "Edge", power=.86)

    def burst(self, name, tex, count, start, life, size, speed, gravity, *,
              point=(0,0,28), area=(90,90), cone=72, alpha=(255,225,0),
              colors=(HOT,GOLD,RED), blend=False, tilt=None, flat=False, mid=.38):
        """One timed PRE2 pulse. Zero rate after the key prevents stand/death repeats."""
        sheet = 4 if tex in ("Smoke","Combust","Flecks","Slag") else 1
        assert start+life*1000 <= self.end and count <= 60
        rate = [(start, count), (start+1, 0), (self.end+10, 0)]
        if start:
            rate.insert(0,(0,0))
        self.emitters.append(dict(name=name, tex_id=self.texture(tex), pivot=point,
            filter_mode="Blend" if blend else "Additive", squirt=True, rate=rate,
            speed=speed, lat=cone, grav=gravity, variation=.42, life=life,
            w=area[0], l=area[1], scale=size, time=mid, alpha=alpha,
            c1=colors[0], c2=colors[1], c3=colors[2], xy_quad=flat,
            rows=sheet, cols=sheet, head_or_tail="Tail" if tex=="Streak" else "Head",
            tail_length=.17, rot=[(0,0,tilt[0],tilt[1])] if tilt else []))

    def impact(self, radius, duration, heat):
        # Large low-contrast billows move first, then smaller ballistic sparks over them.
        self.burst("Dust", "Smoke", 14, 32, duration-.05, (56,153,202), 193, 330,
                   area=(radius*1.25,radius), alpha=(25,149,0), blend=True,
                   colors=((.42,.14,.055),(.16,.105,.13),(.12,.10,.14)))
        self.burst("Heated dust", "Combust", 8, 45, .34, (65,143,189), 209, 330,
                   area=(radius*.95,radius*.73), alpha=(143,123,0), colors=(GOLD,FIRE,RED))
        self.burst("Flash", "Glow", 2, 0, .145, (401,228,51), 51, 80,
                   area=(53,42), alpha=(213,111,0), colors=(HOT,GOLD,FIRE), mid=.26, flat=True)
        self.burst("Ejecta", "Streak", 22, 8, .31, (11,7,1), heat*1.22, 1950,
                   area=(radius*.68,radius*.74), cone=86, alpha=(255,235,0))
        self.burst("Sparks", "Coal", 27, 59, duration-.095, (17,12,1), heat*.64, 940,
                   area=(radius*1.24,radius*1.12), cone=88)
        for i in range(5):
            self.burst(f"Ember spray {i}", "Flecks", 5, 45+i*14, duration-.115,
                       (67,118,56), heat*.59, 585, point=polar(tau*i/5, radius*.50, 58),
                       area=(147,168), cone=52, tilt=(63,i*72), colors=(HOT,GOLD,FIRE),
                       alpha=(221,196,0))
        self.burst("Vents", "Combust", 11, 131, duration-.16, (63,106,16), 176, 178,
                   area=(radius*1.27,radius*1.25), alpha=(147,102,0), colors=(GOLD,FIRE,RED))
        if self.name == "SunRend":
            self.burst("Peel", "Flecks", 12, 184, .42, (76,104,28), 193, 415,
                       area=(382,120), point=(0,-12,74), tilt=(62,90), alpha=(155,180,0))
        else:
            self.burst("Debris", "Slag", 12, 41, .61, (26,49,26), 735, 2650,
                       area=(radius*.73,radius*.73), cone=51, colors=(HOT,(1,.95,.90),WINE),
                       alpha=(255,252,0), blend=True, mid=.53)

    def save(self):
        spec = dict(name=self.name, sequences=[("Birth",0,self.end,True),
                    ("Death",self.end+10,self.end+110,True)], bones=self.bones,
                    textures=["warlord\\forge\\"+t+".blp" for t in self.textures],
                    tex_anims=[[(0,0,0,0),(self.end,FLOW[t],0,0)] for t in self.flow],
                    materials=self.materials, geosets=self.geos, geoset_anims=self.anim,
                    emitters=self.emitters)
        (OUT / (self.name+".mdx")).write_bytes(compile_model(spec)[1])


def fracture(fx, radius, rays, duration):
    """A dark uneven footprint, branching hot seams, and a slower cooling bed."""
    rng = Random(rays)
    b = fx.node("Scorch", scl=scale((0,.49,1),(38,.81,1),(119,1,1),(duration,1,1)))
    # Anchor the impact at the origin. A shallow upswept skirt clears the workshop
    # incline without raising the sword or switching off depth testing.
    verts = [(0,0,6)] + [polar(i*tau/48,radius,6+radius*.108) for i in range(48)]
    faces = [(0,i+1,(i+1)%48+1) for i in range(48)]
    uv = [[(.5+.5*verts[i][0]/radius,.5+.5*verts[i][1]/radius) for i in face] for face in faces]
    ash = verts,faces,uv
    fx.layer(b, None, [(0,.72),(100,.95),(duration//2,.82),(duration,0)],
             (.61,.47,.58), tex="Ash", dark=True, mesh=ash)
    fx.layer(b, None, [(0,.57),(80,.84),(duration//2,.47),(duration,0)],
             (1,.56,.31), tex="Lava", mesh=ash)
    lines = []
    for i in range(rays):
        a = i*tau/rays + rng.uniform(-.16,.16)
        reach = radius*rng.uniform(.54,.99)
        pts = [polar(a+.09*sin(j*.67+i)+rng.uniform(-.055,.055), reach*j/15, 14)
               for j in range(16)]
        thickness = rng.uniform(.024,.061)
        def fork(t,k,pts=pts,a=a,w=thickness):
            x,y,z = pts[round(t*15)]
            d = k*radius*w*(1.04-t)
            return x-d*sin(a),y+d*cos(a),z+.097*(x*x+y*y)**.5
        lines.append((15,fork))
        for side in (-1,1):
            x,y,z = pts[rng.randrange(5,10)]
            lines.append((6,lambda t,k,x=x,y=y,z=z,a=a+.61*side:
                          (x+radius*.23*t*cos(a)-(k*4+6*sin(t*11))*(1-t)*sin(a),
                           y+radius*.23*t*sin(a)+(k*4+6*sin(t*11))*(1-t)*cos(a),
                           z+.097*((x*x+y*y)**.5+radius*.23*t))))
    fx.layer(b, lines, [(0,.8),(120,.85),(duration//2,.66),(duration,0)], INK, 2.6, "Silk", True)
    fx.layer(b, lines, [(0,.81),(100,.84),(duration//2,.35),(duration,0)], FIRE, 1.29, "Flare")
    fx.layer(b, lines, [(0,.85),(65,1),(duration//3,0)], GOLD, .55, "Silk")


def rim(fx, radius, end, n, color, pull=False):
    """Lift the pressure front separately from the narrow contact glints."""
    def crest(t, k, start, length):
        a = tau*(start+length*t)
        eddy = sin(n*a+.6) + .52*sin((2*n+1)*a) + .31*sin(23*a)
        r = radius*(.815+.121*k*width(t)+.026*eddy-.066*t)
        return polar(a, r, 51+(1+k)*width(t)*(12+6*eddy))

    rng = Random(n)
    front = []
    for i in range(5):
        start = i/5+rng.uniform(-.017,.017)
        length = rng.uniform(.127,.215)
        front.append((38,lambda t,k,s=start,d=length: crest(t,k,s,d)))
    if pull:
        motion = scale((0,1,.81),(45,1,1.24),(end*2//3,.35,1.1),(end,.29,.53))
    else:
        motion = scale((0,.46,.69),(54,.81,1.16),(125,.99,.98),(end,1,.91))
    b = fx.node("Undertow" if pull else "Shock", scl=motion,
                rot=[(0,0,0,0),(end//2,0,0,34 if pull else -10),(end,0,0,78 if pull else -16)])
    keys = [(0,.23),(65,.77),(end//2,.56),(end,0)]
    fx.layer(b, front, keys, INK, 1.19, "Silk", True, .91)
    fx.layer(b, front, keys, (1,.65,.36), 1.11, "Crest")
    fx.layer(b, front, keys, color, .63, "Surge", power=.74)

    # The full hit radius is visible even before the rolling wave reaches it.
    marks = []
    for i in range(n+2):
        start = (i+rng.uniform(-.17,.15))/(n+2)
        arc = rng.uniform(.27,.81)/(n+2)
        marks.append((28,lambda t,k,s=start,d=arc:
                      polar(tau*(s+t*d),radius*(.971+.022*k*width(t)-.016*t),44+9*width(t))))
    b = fx.node("Contact", scl=scale((0,1,1),(92,.84 if pull else 1,1),(end,.34 if pull else 1,.63)))
    fx.layer(b, marks, [(0,.97),(54,.88),(end//2,.19),(end,0)], HOT, 1.32, "Flare")


def splinters(fx, radius, height, count, end):
    rng = Random(count)
    b = fx.node("Ejecta", scl=scale((0,.22,.15),(100,.73,.94),(end//3,.85,1),(end,1,.04)))
    paths = []
    for i in range(count):
        a = tau*i/count
        r = radius*rng.uniform(.36,.94)
        h = height*rng.uniform(.25,1)
        paths.append((3,lambda t,k,r=r,h=h,a=a: polar(a+.025*k*width(t),
                     r*(.68+.32*t), 10+h*(.55+.45*t))))
    fx.line(b, paths, [(0,.76),(80,1),(end//2,.82),(end,0)], GOLD)


def sundering():
    fx = Effect("SunRend", 630)
    fracture(fx, 322, 7, 620)
    rim(fx, 340, 335, 5, FIRE)
    # A tilted crescent cleaves through the centre, with a chiseled leading edge.
    def cut(t,k,offset=0):
        a = (t-.5)*pi*1.14
        p = width(t)
        d = offset + 50*k*p
        return 302*sin(a), 136*cos(a)-105+d*.68, 21+182*cos(a*.8)+d*.78
    b = fx.node("Cleaver", rot=[(0,-14,-8,-24),(65,0,0,0),(180,11,9,19),(310,15,12,25)],
                trn=[(0,-46,-34,32),(65,0,0,0),(211,49,64,-27),(370,64,82,-45)])
    blade = [(52, cut)]
    hot = [(0,.91),(38,1),(122,.92),(222,.26),(310,0)]
    fx.layer(b, blade, hot, INK, 1.98, "Silk", True)
    fx.layer(b, blade, hot, (1,.60,.38), 2.5, "Crest")
    fx.layer(b, blade, hot, FIRE, 1.18, "Flare")
    fx.layer(b, [(52,lambda t,k: cut(t,k*.15,31*width(t)))], hot, HOT, tex="Edge")
    # The delayed turbulent wake peels away from the blade and rolls over at the tip.
    wake = fx.node("Shear", rot=[(0,-12,0,-29),(93,-7,0,-11),(235,6,9,9),(427,21,20,27)],
                   trn=[(0,-44,-33,22),(185,0,-8,18),(430,65,17,42)])
    strands = [(48,lambda t,k,i=i: cut(t,k*(.56+i*.23),
                (-54-43*i+18*sin(t*12+i*4))*width(t))) for i in range(2)]
    fx.layer(wake, strands, [(0,.28),(60,.84),(185,.64),(427,0)],
             (1,.62,.38), 1.56, "Surge")
    fx.layer(wake, strands, [(0,.32),(77,.87),(250,.39),(430,0)], RED, 2.15, "Crest")
    splinters(fx, 315, 145, 23, 460)
    fx.impact(289, .594, 671)
    for i in range(5):
        pos = cut(.1+.2*i,0)
        fx.burst(f"Blade wake {i}", "Combust", 5, 12+i*22, .33, (54,89,64), 218, 220,
                 point=pos, area=(108,53), alpha=(94,111,0), colors=(GOLD,FIRE,RED))
        fx.burst(f"Shavings {i}", "Coal", 5, 16+i*22, .42, (13,9,0), 346, 617,
                 point=pos, area=(122,73), tilt=(62,90))
    fx.save()


def leap():
    fx = Effect("LeapTrace", 340)
    trails = [(32, lambda t,k,i=i: (600*t, i*46*(1-t)+k*11*width(t),
               24+(116-22*abs(i))*sin(pi*t)+k*7*width(t))) for i in (-1,0,1)]
    fx.layer(0, trails, [(0,.87),(65,.76),(180,.36),(326,0)], GOLD, 3.18, "Crest")
    fx.layer(0, trails, [(0,1),(65,.95),(210,0)], HOT, .82, "Flare")
    for i in range(5):
        fx.burst(f"Trail {i}", "Coal", 9, i*16, .265, (19,11,0), 178, 356,
                 point=(60+120*i,0,19+103*sin(pi*(i+.5)/5)), area=(115,73), tilt=(65,0))
    fx.save()

    fx = Effect("Earthfall", 745)
    fracture(fx, 300, 11, 730)
    # Faceted pieces rise from the impact rather than a second explosion at the take-off point.
    rng = Random(37)
    for j in range(2):
        b = fx.node("Basalt"+str(j), scl=scale((0,.75,.12),(85+j*50,1,1),(272,1,.72),(590,1,.015)))
        fields, facets = [], []
        for i in range(7):
            a = (2*i+j)*tau/14 + rng.uniform(-.13,.13)
            r,h = rng.uniform(69,161),rng.uniform(56,162)
            fields.append((5, lambda t,k,a=a,r=r,h=h: polar(a+.1*t+k*.18*(1-.71*t**2),
                          r+79*t, 8+h*t*(1+.11*k))))
            for side in (-1,1):
                facets.append((4, lambda t,k,a=a,r=r,h=h,s=side:
                              polar(a+.1*t+s*(1+k)*.09*(1-.71*t*t), r+79*t-(1-k)*23*(1-t),
                                    8+h*t*(1+.055*s*(1+k)))))
        keys = [(0,.82),(58,.98),(285,.92),(580,0)]
        fx.layer(b, fields+facets, keys, INK, 1.1, "Edge", True)
        fx.layer(b, facets[::2], keys, WINE, .88, "Edge")
        fx.layer(b, fields, keys, FIRE, 1.18, "Crest")
        fx.layer(b, fields, keys, GOLD, .64, "Surge")
    splinters(fx, 285, 206, 29, 540)
    fx.impact(260, .702, 739)
    for i in range(6):
        fx.burst(f"Crushing stone {i}", "Smoke", 4, 51, .59, (41,125,176), 283, 360,
                 point=polar(tau*i/6,129,49), tilt=(73,60*i), cone=24,
                 colors=((.68,.33,.2),(.21,.16,.16),INK), blend=True, alpha=(105,182,0))
        fx.burst(f"Spall {i}", "Coal", 5, 24, .52, (23,18,1), 360, 854,
                 point=polar(tau*i/6,121,72), tilt=(55,60*i), cone=30)
    fx.save()

    for name,pull in (("Grasp",True),("Rupture",False)):
        fx = Effect(name, 420)
        rim(fx, 300, 405, 6, GOLD, pull)
        if pull:
            for i in range(6):
                fx.burst(f"Infall {i}", "Streak", 7, 12, .32, (12,7,0), 574, 126,
                         point=polar(tau*i/6,269,41), area=(45,49), cone=12, tilt=(87,180+60*i))
            b = fx.node("Drag", scl=scale((0,1,1),(265,.35,1),(415,.32,.44)),
                        rot=[(0,0,0,0),(415,0,0,103)])
            hooks = [(32,lambda t,k,i=i: polar(i*tau/5+1.4*t, 283-172*t+36*k*width(t),
                      26+74*t*t+12*k*width(t))) for i in range(5)]
            fx.layer(b, hooks, [(0,.93),(70,1),(260,.78),(415,0)], GOLD, 1.33, "Surge")
        fx.save()

def blood():
    fx = Effect("BloodAegis", 1140)
    # A short armouring animation, not a persistent shield indicator.
    b = fx.node("Lamellae", scl=scale((0,1.33,.26),(126,1,1),(365,.88,.86),(960,.7,.72),(1140,.52,.16)),
                rot=[(0,0,0,0),(310,0,0,53),(785,0,0,110),(1140,0,0,170)])
    def plate(t,k,i):
        w = min(1, t*2.3, (1-t)*3.1)
        return polar(tau*i/6+k*.39*w, 105+21*sin(pi*t)-19*t, 18+158*t+13*abs(k)*w)
    tiles = [(12,lambda t,k,i=i: plate(t,k,i)) for i in range(6)]
    keys = [(0,.7),(100,.94),(430,.91),(865,.69),(1140,0)]
    fx.layer(b, tiles, keys, INK, 1.22, "Silk", True)
    fx.layer(b, tiles, keys, (1,.16,.14), 1.33, "Crest", power=.89)
    borders = [(12,lambda t,k,i=i,s=s: plate(t,.92*s+k*.07,i)) for i in range(6) for s in (-1,1)]
    fx.layer(b, borders, keys, GOLD, tex="Silk", power=.64)
    fx.layer(b, tiles, keys, GOLD, .68, "Surge")
    b = fx.node("Rising",rot=[(0,0,0,0),(390,0,0,-76),(920,0,0,-162)],
                trn=[(0,0,0,-18),(500,0,0,30),(920,0,0,73)])
    flames = [(52,lambda t,k,i=i: polar(i*pi+4.7*t, 148-83*t+16*k*width(t),
               12+t*189+47*k*width(t))) for i in range(2)]
    fx.layer(b, flames, [(0,.92),(125,1),(440,.76),(920,0)], (1,.18,.19), 1.14, "Crest")
    fx.layer(b, flames, [(0,.87),(115,1),(394,.61),(749,0)], GOLD, .51, "Surge")
    fx.layer(b, flames, [(0,.74),(140,.94),(404,.72),(701,0)], HOT, .12, "Flare")
    for i in range(6):
        pos = polar(tau*i/6,107,28)
        fx.burst(f"Blood mist {i}", "Combust", 5, 30+i*19, .59, (39,89,21), 171, 27,
                 point=pos, area=(55,61), cone=29, alpha=(124,114,0), colors=(FIRE,RED,WINE))
        fx.burst(f"Rising motes {i}", "Coal", 10, 85+i*39, .72, (13,9,1), 217, 123,
                 point=pos, area=(70,75), cone=31, colors=(RED,GOLD,HOT))
        fx.burst(f"Vitality {i}", "Glow", 2, 198+i*47, .57, (85,134,64), 98, 95,
                 point=pos, area=(42,46), cone=12, alpha=(71,93,0), colors=(RED,RED,WINE))
    fx.save()

    fx = Effect("BloodNova", 470)
    rim(fx,320,325,8,GOLD)
    b = fx.node("Rebound", scl=scale((0,.41,.44),(93,1,1),(440,1,.06)))
    spikes = [(29,lambda t,k,i=i: polar(i*tau/7+.87*t+k*.14*width(t), 101+198*t,
               26+(32+23*cos(i*3))*width(t))) for i in range(7)]
    fx.layer(b, spikes, [(0,.94),(80,1),(178,.51),(410,0)], RED, 1.5, "Crest")
    fx.burst("Pulse", "Combust", 14, 8, .33, (66,129,178), 182, 45,
             area=(354,354), alpha=(121,106,0), colors=(GOLD,RED,WINE), flat=True)
    fx.burst("Blood sparks", "Streak", 35, 5, .321, (11,8,1), 577, 831, cone=90)
    fx.save()

    fx = Effect("BloodReturn", 700)
    b = fx.node("Siphon", scl=scale((0,1,1),(375,.62,1),(675,.34,.8)),
                rot=[(0,0,0,0),(300,0,0,86),(680,0,0,164)],
                trn=[(0,0,0,0),(600,0,0,66)])
    paths = [(32,lambda t,k,i=i: polar(i*tau/4+t*1.9,142-91*t+10*k*width(t),
              16+116*t+9*k*width(t))) for i in range(4)]
    fx.layer(b, paths, [(0,.54),(90,1),(456,.82),(690,0)], (1,.13,.31), 3.6, "Crest")
    fx.layer(b, paths, [(0,.54),(90,1),(412,.76),(642,0)], GOLD, .74, "Surge")
    for i in range(4):
        fx.burst(f"Return {i}", "Coal", 10, 12+24*i, .50, (14,19,0), 312, 209,
                 point=polar(tau*i/4,125,30), area=(58,64), cone=12, tilt=(60,180+i*90),
                 colors=(RED,GOLD,HOT))
    fx.save()


def sky_ruin():
    fx = Effect("SkyRuin", 1360)
    fracture(fx, 380, 15, 1340)
    rim(fx, 380, 545, 7, GOLD)
    # The tip stays planted. Chamfered faces and a black fuller keep the blade
    # legible through the corona. The guard unfolds into two fans of trailing fire.
    b = fx.node("Judgement", scl=scale((0,.64,.91),(50,1,1),(135,.92,.94),(385,.93,.95),
                                      (675,.64,.82),(865,.03,.55)))
    solid = [(0,1),(90,1),(410,1),(685,.72),(865,0)]
    def facet(t,k,a):
        w = min(1, t*5+.02, 1.85-t) * (52+9*t)
        return 51*t+(cos(a)*(1-k)+cos(a+pi/2)*(1+k))*w*.39, \
               (sin(a)*(1-k)+sin(a+pi/2)*(1+k))*w*.5, 7+405*t
    faces = [(16,lambda t,k,i=i: facet(t,k,pi*i/2)) for i in range(4)]
    fx.layer(b, faces, solid, INK, tex="Edge", dark=True, power=.79)
    fx.layer(b, faces, solid, GOLD, .98, "Flare", power=.57)
    def ridge(t,k,i):
        w = min(1, t*5+.02, 1.85-t)*(52+9*t)
        return 51*t+.78*w*cos(i*pi/2)+k*6, w*sin(i*pi/2)+k*7, 7+405*t
    seams = [(18,lambda t,k,i=i: ridge(t,k,i)) for i in range(4)]
    fx.layer(b, seams, solid, GOLD, .68, "Edge")
    guard = [(32,lambda t,k,s=s: (51+7*k, s*182*t,389+93*t**2+44*k*width(t)))
             for s in (-1,1)]
    guard += [(6,lambda t,k,a=a: (51+18*k*cos(a),18*k*sin(a), 388+t*149))
              for a in (0,pi/2)]
    fx.layer(b, guard, solid, INK, 1.16, "Edge", True)
    fx.layer(b, guard, solid, FIRE, .96, "Flare")
    fx.layer(b, guard, solid, HOT, .20, "Edge")
    jewel = [(8,lambda t,k,a=a: (51+53*k*width(t)*cos(a),53*k*width(t)*sin(a),334+t*114))
             for a in (0,pi/2)]
    fx.layer(b, jewel, solid, WINE, tex="Edge", dark=True)
    fx.layer(b, jewel, solid, GOLD, .73, "Edge")
    fx.layer(b, jewel, solid, HOT, .38, "Edge")

    # An upward stroke followed by an outward roll. Each pair has its own
    # lift, opening time and decay instead of all twelve moving as one rigid fan.
    def plume(t,k,i,s):
        w = sin(pi*t)**.93
        reach = (320,347,317,295,262,219)[i]
        turn = 1.8*pi*t + .53*i
        return (-35+26*t+(28*sin(turn)-7*i-15*k)*w,
                s*(29+reach*t+(-12*k-17*cos(turn)+8*sin(14*t+i))*w),
                73+(303-71*i)*t+64*t**6+(78+31*sin(turn)+48*k)*w)

    for j in range(3):
        rise = 134+j*55
        end = 957-88*j
        b = fx.node(f"Mantle{j}", scl=scale((0,.18,.42),(60+j*30,.53,.67),(rise,.93,1),
                    (rise+138,1,.91),(end-151,.96,.67),(end,.91,.4)),
                    trn=[(0,0,0,0),(rise,0,0,0),(end-127,-20,0,56),(end,-36,0,117)],
                    rot=[(0,0,0,-12),(rise,0,0,3*j),(end,0,0,13-8*j)])
        feathers = [(40,lambda t,k,i=i,s=s: plume(t,k,i,s))
                    for i in (2*j,2*j+1) for s in (-1,1)]
        keys = [(0,.1),(rise-42,.88),(rise+60,1),(end-289,.52),(end,0)]
        fx.layer(b, feathers, keys, INK, 1.42, "Silk", True, .86)
        fx.layer(b, feathers, keys, (1,.43,.34), 1.84, "Crest", power=.92)
        fx.layer(b, feathers, keys, (1,.56,.32), 1.06, "Surge", power=.72)
        fx.layer(b, feathers, keys, GOLD, .39, "Flare", power=.77)

    b = fx.node("Sunstroke", scl=scale((0,.56,1),(52,1,1),(156,.78,.81),(412,.01,.18)))
    jets = [(6,lambda t,k,i=i: polar(i*tau/13+k*.19, (42+134*t+26*k)*width(t),
             21+t*(380+106*cos(7*i)))) for i in range(13)]
    fx.layer(b, jets, [(0,.72),(35,.91),(114,.38),(270,0)], FIRE, tex="Flare")
    fx.layer(b, jets, [(0,.69),(46,.85),(125,0)], HOT, .19)
    splinters(fx, 371, 280, 31, 586)
    fx.impact(357, .87, 831)
    for s in (-1,1):
        for i in range(3):
            pos = plume(.46+i*.205,0,i,s)
            fx.burst(f"Pinions {s} {i}", "Combust", 4, 124+81*i, .62, (89,149,57), 156, 102,
                     point=pos, area=(90,130), alpha=(99,155,0), colors=(GOLD,FIRE,RED))
            fx.burst(f"Fireflies {s} {i}", "Flecks", 5, 325+111*i, .77, (58,95,41), 164, 569,
                     point=pos, area=(128,127), cone=87, tilt=(67,90*s), colors=(GOLD,HOT,RED))
    fx.save()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    bake(OUT)
    sundering()
    leap()
    blood()
    sky_ruin()
