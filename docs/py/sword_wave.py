"""Distinct impact, passing slash and close cleave for the three combat actions."""
from math import cos, sin, pi
from pathlib import Path

GIANT = "SwordImmortalGiantSword"
WARLORD = "WarlordCleaveArc"
HEAVY = "VfxSlashHeavyCleave"


def strips(curves):
    """Sweep tapered strips over the white falloff of CommonRibbonTrail."""
    vertices, faces, uv = [], [], []
    for segments, fn in curves:
        base = len(vertices)
        for i in range(segments + 1):
            u = i / segments
            vertices.extend(fn(u, k) for k in (-1, 1))
            if i:
                j = base + 2 * i
                faces.append((j-2, j-1, j+1, j))
                uv.append([(.5, .015), (.5, .985), (.5, .985), (.5, .015)])
    return vertices, faces, uv


def build(name, blade=None):
    giant = name == GIANT
    # Radius, height, pigment, hot edge, small splinters
    radius, height, hue, hot, fleck = {
        GIANT: (355, 254, (.015, .76, .88), (.61, 1, 1), (1, .78, .31)),
        WARLORD: (218, 207, (1, .105, .012), (1, .74, .32), (1, .37, .06)),
        HEAVY: (210, 179, (.94, .026, .067), (1, .54, .23), (1, .22, .07))
    }[name]
    hit, duration = (240, 850) if giant else (30, 568)
    ink = (.014, .035, .09) if giant else (.10, .009, .037)
    textures = [r"common\textures\CommonRibbonTrail.blp", r"common\textures\CommonSpark.blp"]
    if giant:
        if blade is None:
            raise ValueError("Giant sword impact requires its blade mesh")
        textures.append(r"swordimmortal\textures\SwordImmortalBladeVfx.blp")
    def layer(tex, mode):
        return dict(tex_id=tex, filter_mode=mode, unshaded=True, two_sided=True, no_depth_set=True)
    materials = [layer(0, "Blend"), layer(0, "AddAlpha")]
    bones = [dict(name="Root", pivot=(0, 0, 0))]
    geos, anims = [], []

    def node(label, **kw):
        bones.append(dict(name=label, parent=0, pivot=(0, 0, 0), **kw))
        return len(bones)-1

    def add(geo, bone, color, keys, opacity=1, mat=1):
        alpha = [(0, 0)] + [(hit+t, a*opacity) for t, a in keys if 0 < hit+t < duration]
        alpha.extend([(duration, 0), (duration+10, 0), (duration+110, 0)])
        anims.append(dict(geoset_id=len(geos), color=color, alpha=alpha))
        geos.append(dict(geo=geo, bone_id=bone, material_id=mat))

    # Keep the origin of the effect at the gameplay target, including the
    # point of impact. Only the directional cleave crosses that point.
    flash = [(0,0),(24,1),(95,.97),(176,.69),(293,0)]
    embers = [(0,0),(15,.93),(128,.86),(241,.47),(405,0)]
    if giant:
        materials.append(layer(2, "AddAlpha"))
        sword = node("GiantBlade", trn=[(0,0,0,680),(110,0,0,585),(180,0,0,372),
                     (218,0,0,152),(240,0,0,0),(720,0,0,0),(850,0,0,-44)])
        add(blade, sword, (.82,.98,1), [(-220,.94),(-155,1),(355,1),(484,.66)], mat=2)
        trace = sword
        source = 0
        # The upright sword is the vertical accent. Six cupped, double-edged
        # petals lift around its foot and fold outward below the guard.
        lotus = node("LotusImpact",
                     scl=[(240,.16,.16,.2),(277,.49,.49,.9),(331,.81,.81,1.12),
                          (411,1,1,.78),(525,1.09,1.09,.24),(645,1.11,1.11,.05)],
                     rot=[(240,0,0,15),(395,0,0,31),(645,0,0,38)])
        def petal(i, side, width, spread=1):
            def curve(u,k):
                a = i*pi/3+.48-.32*u+.09*sin(i*4.1)
                b = sin(pi*u)**.83
                r = 14 + (222 + 20*cos(4*i))*u
                y = 27*u*u + (side*35*spread+k*width)*b
                z = 6 + (94+22*sin(i*2))*u**2.75 + b*(22+side*12+width*.32*k)
                return r*cos(a)-y*sin(a), r*sin(a)+y*cos(a), z
            return 24,curve
        def flower(width):
            return [petal(i,j,width) for i in range(6) for j in (-1,1)]
        bloom = [(0,0),(45,.97),(115,1),(216,.69),(368,0)]
        add(strips([petal(i,0,76) for i in range(6)]),lotus,ink,bloom,.94,0)
        add(strips([petal(i,.35,52) for i in range(6)]),lotus,(.025,.44,.54),bloom,.85)
        add(strips(flower(24)),lotus,(.018,.60,.73),bloom,.72)
        add(strips([petal(i,1,6) for i in range(6)]),lotus,hot,bloom)
        add(strips([petal(i,-.65,4.3) for i in range(6)]),lotus,fleck,bloom,.68)
        # The floor wake runs ahead and outlasts the petals. Broken leading
        # rims curl upward slightly and taper into open space between arcs.
        wake = node("ImpactWake", scl=[(240,.07,.07,1),(291,.49,.49,1),
                    (378,.78,.78,1),(490,.94,.94,1),(642,1,1,1)])
        def crest(i,w,lag=0):
            def curve(u,k):
                a = i*pi/3 + u*(.83+.14*cos(3*i)) + .08
                f = sin(pi*u)**.68
                r = radius*(.96+.015*cos(6*a))-lag*u + k*f*w
                return r*cos(a), r*sin(a), 7+f*(6+k*w*.22)
            return 28,curve
        surf = [(0,0),(45,.73),(128,.54),(260,.29),(434,0)]
        for w,col,gain,mat in ((31,ink,.8,0),(22,hue,.87,1),(6,hot,.94,1)):
            add(strips([crest(i,w) for i in range(6)]),wake,col,surf,gain,mat)
        add(strips([crest(i,4,47) for i in range(6)]),wake,hue,surf,.72)
        def shard(i):
            a = 2.4*i
            def curve(u,k):
                r = 52+((i*31)%113)+u*(12+(i*73)%53)
                t = 5.8*sin(pi*u)*k
                return r*cos(a)+t*sin(a), r*sin(a)-t*cos(a), 13+(i*53)%77+u*(12+(i*43)%36)
            return 5,curve
        add(strips([shard(i) for i in range(26)]),lotus,fleck,flash,.98)
        # Compact afterglow fixed at the sword tip.
        def glimmer(i):
            a = pi*i/3+.08
            def curve(u,k):
                r = (2*u-1)*(77 if i==0 else 43)
                w = k*18*sin(pi*u)**3
                return r*cos(a)-w*sin(a), r*sin(a)+w*cos(a), 8
            return 16,curve
        def pool(i,w):
            def curve(u,k):
                a = pi*(i+u)
                r = 30+w*sin(pi*u)**.42*k
                return r*cos(a), r*sin(a), 6
            return 28,curve
        glint = [(0,0),(24,1),(178,.7),(395,.44),(570,0)]
        add(strips([pool(i,32) for i in range(2)]),0,ink,glint,.95,0)
        add(strips([pool(i,24) for i in range(2)]),0,hue,glint,.68)
        add(strips([glimmer(i) for i in range(3)]),0,(.96,.81,.49),embers)
    else:
        # The long cut passes through the target along local +X. A short
        # transverse cleave stays over it and pivots from the shoulder.
        long_cut = name == WARLORD
        if long_cut:
            travel = [(0,-.74,.36),(43,-.43,.94),(91,0,1),(156,.49,.84),
                      (223,.79,.51),(317,.94,.09)]
            edge = node("PassingCut",trn=[(hit+t,x*radius,0,0) for t,x,h in travel],
                        scl=[(hit+t,.62+.38*h,1,h) for t,x,h in travel])
        else:
            edge = node("RakingCut",rot=[(30,0,0,-54),(96,0,0,-4),(159,0,0,37),(252,0,0,57)],
                        scl=[(30,.35,.35,.47),(83,.94,.94,1),(150,1,1,.86),(260,1.04,1.04,.14)])
            flash = [(0,0),(21,1),(80,.96),(135,.68),(218,0)]
        source = trace = edge

        def arc(w,offset=0,lo=0,hi=1):
            def curve(u,k):
                t = lo+(hi-lo)*u
                f = sin(pi*u)**.77
                if long_cut:
                    x = height*(.13*sin(pi*t)-.52*t*t)
                    y = height*.22*t
                    z = 7+height*t
                    return x+f*(offset+k*w), y+f*k*w*.33, z+f*k*w*(.73*t-.34)
                a = (t-.5)*2.64
                r = radius*.92 + f*(k*w+offset)
                return r*cos(a)-.61*radius, r*sin(a), 8+139*t**1.7+k*f*w*.37
            return 36,curve

        add(strips([arc(53,-11)]),edge,ink,flash,.98,0)
        add(strips([arc(47,-9)]),edge,hue,flash)
        add(strips([arc(13)]),edge,hot,flash)
        add(strips([arc(6,-34,0,.91),arc(3,-56,.23,.81),arc(3,9,.12,.67)]),edge,fleck,flash)
        if long_cut:
            def foam(side,w,offset=0):
                def curve(u,k):
                    x = -radius*(.15*u+.49*u*u)
                    y = side*(radius*(.55*u-.12*u**3)+sin(pi*u)**.75*(k*w+offset))
                    return x, y, 7+sin(pi*u)*(6+.29*w*k)
                return 30,curve
            for w,col,gain,mat in ((29,ink,.92,0),(23,hue,.73,1),(6,hot,.68,1)):
                add(strips([foam(j,w) for j in (-1,1)]),edge,col,flash,gain,mat)
            add(strips([foam(j,4,-22) for j in (-1,1)]),edge,fleck,flash,.79)
        # Bake the split in sections. Each section only appears once the cut
        # reaches it, never as a full line at cast start.
        def seam(i,w):
            def curve(u,k):
                p = (i+u)/3
                x = radius*(-.72+1.46*p)
                y = (sin(26*p)*4+sin(55*p)*2.3)*sin(pi*p)
                if not long_cut:
                    x,y = y-.1*radius,x
                f = sin(pi*p)**.74*w*k
                return (x,y+f,6) if long_cut else (x+f,y,6)
            return 14,curve
        for i in range(3):
            start = ((33,88,155)[i] if long_cut else i*19)
            fade = [(t+start,v) for t,v in embers]
            add(strips([seam(i,28)]),0,ink,fade,.96,0)
            add(strips([seam(i,10)]),0,hue,fade)
            add(strips([seam(i,3.3)]),0,hot,fade,.87)
        def chip(i):
            side = (-1)**i
            def curve(u,k):
                return (-u*(23+7*i), side*u*(9+i*17%50)+k*3.8*sin(pi*u),
                        6+u*(21+7*i)+8*sin(pi*u))
            return 6,curve
        add(strips([chip(i) for i in range(10)]),edge,fleck,flash)

    sparks = dict(name="FootSparks", parent=source, pivot=(0,0,9), tex_id=1,
                  head_or_tail="Tail", tail_length=.18, speed=192, lat=58,
                  grav=395, life=.19, rate=[(0,0),(hit,0),(hit+15,44),(hit+175,24),(hit+260,0)],
                  l=10, w=12, c1=hot, c2=fleck, c3=hue, alpha=(225,160,0), scale=(8,5,1))
    ribbon = dict(name="FootTrace", parent=trace, pivot=(0,0,9), height_above=6, height_below=5,
                  alpha=.64, life=.13, rate=32, material_id=1, color=hue,
                  visibility=([(0,0),(80,1),(235,1),(240,0)] if giant else [(0,0),(hit,1),(hit+175,1),(hit+185,0)]))
    return dict(name=name, bounds_radius=1180 if giant else 370, preview_ortho=radius*1.22,
                sequences=[("Birth",0,duration,True), ("Death",duration+10,duration+110,True)],
                textures=textures, materials=materials, bones=bones, geosets=geos,
                geoset_anims=anims, emitters=[sparks], ribbons=[ribbon])


def write(spec):
    import mdx800_codec as codec
    folder = {GIANT:"swordimmortal", WARLORD:"warlord", HEAVY:"common"}[spec["name"]]
    dest = Path(__file__).resolve().parents[2]/"map/resource"/folder/"models"/(spec["name"]+".mdx")
    blob = codec.compile_model(spec)[1]
    assert codec.parse_mdx_binary(blob)["format_version"] == 800
    dest.write_bytes(blob)
    print(dest.name, len(blob))


if __name__ == "__main__":
    from build_sword_immortal_vfx import make_3d_sword_mesh
    write(build(GIANT, make_3d_sword_mesh(460, .052)))
    write(build(WARLORD))
    write(build(HEAVY))
