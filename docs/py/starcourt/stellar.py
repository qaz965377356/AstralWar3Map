"""Solid crystal sections for the Astral Crown. Milliseconds, local +X beam.
The main light shaft and its 200 ms contact flashes stay on their original
clock. The baffles around it carry depth even when additive blending is off.
"""
from math import cos, sin, pi, tau

INK, GOLD, VIOLET, IRIS, SEA, MOON, SNOW = 0, 1, 6, 7, 8, 9, 10
PALETTE = r"common\textures\CourtSilk.blp"


def tint(m):
    m.data["textures"] = list(m.data["textures"])
    if PALETTE not in m.data["textures"]:
        m.data["textures"].append(PALETTE)
    return m.data["textures"].index(PALETTE)


def carving(m, count, path, bone, alpha, *, phase=0, steps=8, styles=(MOON, INK, SEA, VIOLET, GOLD)):
    """Closed pentagonal vanes, each with its own enamel, bevel and dark back."""
    pts, faces, uv = [], [], []
    for arm in range(count):
        theta = phase + tau*arm/count
        for j in range(steps+1):
            u = j / steps
            a,r,z,hw,depth,twist = path(theta, u, arm)
            for v in range(5):
                b = tau*v/5 + twist
                x = r + max(.08,depth)*cos(b)
                y = max(.08,hw)*sin(b)
                pts.append((x*cos(a)-y*sin(a), x*sin(a)+y*cos(a), z))
            if not j:
                continue
            prev = len(pts)-10
            for v, style in enumerate(styles):
                a0, a1 = prev+v, prev+(v+1)%5
                faces.append((a0,a1,a1+5,a0+5))
                bright = (.88,.45,.74,.68,.92)[v] + .07*cos(u*10+arm)
                uv.append([(x,(style+.5)/16) for x in (bright,bright*.48,bright*.54,bright*.97)])
    # Keep each side continuous in the painter's pass for fading one-shots.
    # Long-lived crown and impact meshes additionally alpha-test and write Z.
    order = [a*steps*5 + j*5 + v for a in range(count) for v in range(5) for j in range(steps)]
    m.layer((pts,[faces[i] for i in order],[uv[i] for i in order]),
            (1,1,1), alpha, bone, dark=True, texture=tint(m), solid=True)


def orbit(m, name, sign=1, rise=0):
    return m.bone(name, rot=[(0,0,0,0),(190,0,0,0)] +
                  [(200+i*200, 0,0,sign*45*i) for i in range(9)],
                  trn=[(0,0,0,0),(190,0,0,0)] +
                  [(200+i*100,0,0,rise*sin(i*pi/4)) for i in range(17)])


def contact(m):
    shell = orbit(m, "Parallax", 1, 5)
    carving(m, 5, lambda a,t,i: (a+.71*t,34+46*sin(t*pi*.74),9+76*t,
                                 14*sin(t*pi)**.72,9*sin(t*pi),.27+1.22*t),
            shell,.9,steps=6)
    inner = orbit(m, "Cautery", -1, 7)
    carving(m, 4, lambda a,t,i: (a-.42*t,14+19*t,8+95*t,7*sin(pi*t),8*sin(pi*t),t*.6),
            inner,.93,steps=5,styles=(IRIS,INK,SEA,MOON,SNOW))


def trail(m):
    chip = m.bone("Spall", trn=[(0,0,0,0),(173,0,0,53),(401,0,0,36)],
                  rot=[(0,0,0,0),(280,0,0,-51),(405,0,0,-63)])
    carving(m,3,lambda a,t,i:(a+.3*t,22+42*t,3+(33+9*i)*t,9*sin(t*pi),6*sin(t*pi),t*.4),
            chip,[(0,.32),(59,.85),(210,.68),(378,0)],steps=3)


def diadem(m):
    spokes=orbit(m,"Celestial",1,7)
    carving(m,8,lambda a,t,i:(a+.18*t,133+40*sin(t*pi)-25*t,10+(123 if i%2==0 else 66)*t,
                               16*sin(t*pi)**.76,8*sin(t*pi),t*.79),
            spokes,[(0,.93),(140,.96),(190,.96)],steps=8)
    drops=orbit(m,"Earrings",-1,6)
    carving(m,4,lambda a,t,i:(a-.17*t,109+14*t,32+59*t,11*sin(t*pi),9*sin(t*pi),t*.33),
            drops,.91,steps=4,phase=pi/4,styles=(GOLD,INK,VIOLET,MOON,SNOW))


def nova(m):
    # Four lower and four upper petals. Offset their bows and release, opening
    # a clear centre at the end of the beam. The damaging rim is still 460.
    for side in (-1,1):
        q=63 if side<0 else 0
        petal=m.bone("LowerCrown" if q else "UpperCrown",
                     rot=[(0,0,0,0),(212+q,5*side,0,39*side),(555+q,-4*side,3*side,69*side),(930,0,0,80*side)],
                     scl=[(0,.18),(79+q,.72),(238+q,1.03),(459+q,.94),(871,.99)])
        def crown(a,t,i):
            return a+side*(t*.81-.13*sin(pi*t)), 59+258*t, 18+(104 if q else 203)*t+66*sin(pi*t), \
                   34*sin(pi*t)**.61,23*sin(pi*t),.76*t
        carving(m,4,crown,petal,[(0,.46),(119+q,.89),(372+q,.8),(654+q,.18),(793,0)],
                steps=12,phase=pi/4 if q else 0,
                styles=(GOLD,INK,VIOLET,SEA,MOON) if q else (SNOW,INK,SEA,VIOLET,GOLD))
    # A compact dark stellar heart and a bright rotating band, visually distinct
    # from the large transparent surface that conveys the spell radius.
    centre=m.bone("Umbra",trn=[(0,0,0,72),(155,0,0,112),(405,0,0,134),(680,0,0,83)],
                  rot=[(0,0,0,0),(321,30,0,132),(671,23,5,253)],
                  scl=[(0,.2),(153,.88),(298,1),(569,.18),(642,.01)])
    carving(m,6,lambda a,t,i:(a+t*.44,48*sin(pi*t),124*t-62,
                                32*sin(pi*t),26*sin(pi*t),.17*t),
            centre,[(0,.88),(381,.96),(607,0)],steps=8,styles=(INK,VIOLET,INK,SEA,GOLD))
