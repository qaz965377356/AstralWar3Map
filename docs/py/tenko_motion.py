"""Motion, layered trails and particle bursts for H017. Time is in ms."""
from math import cos, pi, sin, tau
from random import Random

import mdx800_codec as codec
from fang_vfx import DEST, Stage, taper

INK = (.022, .013, .042)
SMOKE = (.092, .081, .127)
RUBY = (1., .028, .104)
ROSE = (1., .32, .39)
GOLD = (1., .46, .095)
HONEY = (1., .82, .51)
BLUE = (.048, .32, .96)
ICE = (.28, .84, 1.)
FROST = (.75, .952, 1.)
WHITE = (1., .99, .963)


def unit(t):
    return min(1., max(0., t))


def ease(t):
    t = unit(t)
    return t*t*(3-2*t)


class FoxStage(Stage):
    def __init__(self, name, duration, radius):
        super().__init__(name, duration, radius, source=False, prefix="H017_")

    def batch_rigid(self):
        """Group lamps sharing material, tint and lifetime into one skinned geoset."""
        groups = {}
        for geo, anim in zip(self.geos, self.anims):
            key = (geo["material_id"], anim["color"], tuple(anim["alpha"]))
            groups.setdefault(key, []).append(geo)
        self.geos.clear()
        self.anims.clear()
        for (material, color, alpha), group in groups.items():
            vertices, faces, uv, ids, bones = [], [], [], [], []
            for geo in group:
                v, polys, texcoords = geo["geo"]
                base = len(vertices)
                ids.extend([len(bones)] * len(v))
                bones.append([geo["bone_id"]])
                vertices.extend(v)
                faces.extend(tuple(base+i for i in face) for face in polys)
                uv.extend(texcoords)
            self.anims.append(dict(geoset_id=len(self.geos),color=color,alpha=list(alpha)))
            self.geos.append(dict(geo=(vertices,faces,uv),bone_id=bones[0][0],material_id=material,
                                  vert_groups=ids,matrix_groups=bones))

    def write(self):
        name = self.prefix+self.name
        tracks = []
        scroll = {"TenkoWake": -2.34, "TenkoMist": -.81}
        for mat in self.materials:
            tex = self.tex[mat["tex_id"]].split("\\")[-1][:-4]
            if tex in scroll:
                mat["tex_anim_id"] = len(tracks)
                tracks.append([(0,0,0,0), (self.end,scroll[tex]*self.end*.001,0,0)])
        spec = dict(name=name, bounds_radius=self.radius, preview_ortho=self.radius,
                    sequences=[("Birth",0,self.end,True), ("Death",self.end+10,self.end+140,True)],
                    textures=self.tex, materials=self.materials, tex_anims=tracks, bones=self.bones,
                    geosets=self.geos, geoset_anims=self.anims, emitters=self.emitters)
        raw = codec.compile_model(spec)[1]
        assert codec.parse_mdx_binary(raw)["format_version"] == 800
        (DEST/"vfx"/(name+".mdx")).write_bytes(raw)
        print(name, len(self.bones), "bones", len(self.geos), "layers", len(self.emitters), "PRE2", len(raw), "bytes")

    def burst(self, name, tex, count, ms, duration, origin, area, size, colors,
              speed, gravity, *, cone=84, alpha=(255,230,0), blend=False, tilt=0, tail=0):
        assert ms+duration <= self.end
        cells = 4 if tex in ("Smoke", "Petal") else 1
        rate = ([(0,0)] if ms else []) + [(ms,count),(ms+1,0),(self.end+10,0)]
        self.emitters.append(dict(
            name=name, pivot=origin, tex_id=self.texture("Tenko"+tex),
            filter_mode="Blend" if blend else "Additive", priority_plane=1 if blend else 6,
            rows=cells, cols=cells, squirt=True, rate=rate, life=duration/1000,
            scale=size, speed=speed, variation=.52, lat=cone, grav=gravity,
            w=area[0], l=area[1], time=.36, alpha=alpha,
            c1=colors[0], c2=colors[1], c3=colors[2],
            rot=[(0,0,tilt,0)] if tilt else [],
            head_or_tail="Tail" if tail else "Head", tail_length=tail or .2))

    def disc(self, bone, texture, hue, keys, rx, center, opacity=1., dark=False, ry=None):
        x, y, z = center
        pts = [(x+rx*i, y+(ry or rx)*j, z) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        self.add((pts, [(0,1,2,3)], [[(0,0),(1,0),(1,1),(0,1)]]),
                 bone, hue, keys, "Tenko"+texture, opacity, blend=dark, order=0 if dark else 2)

    def trails(self, name, paths, times, keys, tint, light, steps=12, power=1., parent=None, fur=False):
        """Each cross section follows its own trajectory and width envelope.

        A path returns its moving centre and width, plus a fixed transverse axis.
        The three rows bend around that axis for a curved cross section. The
        smoky fringe, streaks and broken filament share bones, not UV speeds.
        """
        sections = []
        for i, path in enumerate(paths):
            for j in range(steps+1):
                t = j/steps
                samples = [path(t, ms) for ms in times]
                (x,y,z), _, axis = samples[len(times)//2]
                bone = f"{name}{i}_{j}"
                self.node(bone, pivot=(x,y,z), parent=self.ids[parent] if parent else None,
                          trn=[(ms, px-x, py-y, pz-z) for ms, ((px,py,pz),_,_) in zip(times,samples)],
                          scl=[(ms, w,w,w) for ms, (_,w,_) in zip(times,samples)])
                sections.append((self.ids[bone], (x,y,z), axis))

        def skin(tex, hue, width, shift, opacity, order, dark=False, curved=False):
            verts, faces, uv, groups = [], [], [], []
            rows = [-1,0,1] if curved else [-1,1]
            n = len(rows)
            for k, (_, p, axis) in enumerate(sections):
                i, j = divmod(k, steps+1)
                t = j/steps
                bias = shift + .11*sin(t*9+i*4)
                dx, dy, dz = axis
                for v in rows:
                    off = v*width + bias
                    bow = .28*width*(1-v*v)
                    verts.append((p[0]+dx*off, p[1]+dy*off-bow*.4, p[2]+dz*off+bow))
                    groups.append(k)
                if not j:
                    continue
                u = t if tex == "Plume" else t+i*.373
                prev = u-1/steps
                for row in range(n-1):
                    q = (k-1)*n+row
                    faces.append((q,q+1,q+n+1,q+n))
                    lo, hi = row/(n-1), (row+1)/(n-1)
                    uv.append([(prev,lo),(prev,hi),(u,hi),(u,lo)])
            self.add((verts,faces,uv), name+"0_0", hue, keys, "Tenko"+tex, opacity, dark, order)
            self.geos[-1].update(vert_groups=groups, matrix_groups=[[b] for b,_,_ in sections])

        if fur:
            skin("Plume", WHITE, 1.08, 0, .98, 1, dark=True, curved=True)
            skin("Mist", tint, 1.55, .05, power*.58, 2, curved=True)
            skin("Wake", light, .66, .25, power*.73, 3, curved=True)
            skin("Wake", HONEY, .23, -.79, power*.74, 4)
            skin("Wake", FROST, .15, .82, power*.82, 4)
        else:
            skin("Mist", INK, 1.58, -.22, .88, 1, dark=True)
            skin("Mist", tint, 1.44, -.12, power*.94, 2, curved=True)
            skin("Wake", light, .88, .06, power, 3, curved=True)
            skin("Wake", WHITE, .31, .22, power*.94, 4)


def splinters(f, node, keys, radius, n, seed, tint):
    """Uneven outward shards with slender satellite strokes, grouped into two draws."""
    rand = Random(seed)
    cuts = []
    for i in range(n):
        a = tau*(i+rand.uniform(-.47,.47))/n
        d = rand.uniform(.3,.97)*radius
        h = rand.uniform(.15,1.09)*radius
        w = rand.uniform(.024,.112)*radius
        for j in range(1+(i%3==0)):
            def at(t, a=a+j*.18, d=d, h=h, w=w, j=j):
                length = (.12+.88*t)*(1-j*.27)
                width = w*(1-t)**1.4*(1-.67*j)
                return (length*d*cos(a), length*d*sin(a), 8+h*length,
                        width*cos(a+1.3), width*sin(a+1.3), -.33*width)
            cuts.append((3,at))
    f.band(cuts, node, tint, keys, 1.55, tex="TenkoMist", order=2)
    f.band(cuts, node, WHITE, keys, .38, tex="SessSoft", solid=True, order=4)


def fracture(f, radius, tint, heavy=False):
    """A short white pressure front separates from the longer-lived dust and debris."""
    r = radius
    f.node("Bed")
    f.node("Blast", scl=[(0,.51,.51,.32),(55,.89,.89,.86),(122,1,1,1),(329,1.04,1.04,1.1)],
           rot=[(0,0,0,-12),(362,0,0,17)])
    f.node("Cloud", scl=[(0,.49,.49,1),(144,.87,.87,1),(549,1.11,1.11,1)],
           rot=[(0,0,0,0),(696,0,0,-24)])
    # The dark ground imprint outlasts the light. Keep the visual radius at the foam crest.
    center = (0,0,r*.13)
    f.disc("Bed", "Rift", INK, [(0,.81),(98,1),(449,.89),(829,0)], r, center, dark=True)
    f.disc("Cloud", "Soot", INK, [(0,.58),(75,.99),(293,.98),(643,0)], r*1.25, center, dark=True)
    f.disc("Blast", "Seal", FROST, [(0,.62),(72,1),(153,.73),(263,.22),(351,0)], r*1.19, center)
    f.disc("Blast", "Halo", tint, [(0,.69),(44,.67),(203,0)], r*.89, center)
    f.disc("Bed", "Glint", WHITE, [(0,1),(37,1),(142,0)], r, (0,0,52))
    # A fast, almost horizontal flash and a thin rising smoke wall travel independently.
    f.node("Shear", scl=[(0,.37,.37,.12),(52,.91,.91,.51),(140,1,1,1.15),(343,.89,.89,1.52)])
    rand = Random(radius)
    smoke = []
    for i in range(23 if heavy else 15):
        a = tau*(i+rand.uniform(-.38,.38))/(23 if heavy else 15)
        d, h, width = rand.uniform(.56,.81)*r, rand.uniform(.22,.81)*r, rand.uniform(.07,.18)*r
        def at(t, a=a, d=d, h=h, width=width):
            s = d*(1+.15*t)
            w = width*(1-t)**.72
            return s*cos(a), s*sin(a), 18+h*t, w, .32*w, w*.4
        smoke.append((5,at))
    f.band(smoke,"Shear",INK,[(0,.44),(94,.94),(216,.68),(412,0)],1.54,tex="TenkoMist",blend=True,order=1)
    f.band(smoke,"Shear",tint,[(0,.73),(46,.9),(142,0)],.64,tex="TenkoWake")
    f.burst("Soot", "Smoke", 9 if heavy else 7, 44, 594, (0,0,15), (r*1.32,r*1.32),
            (r*.24,r*.54,r*.81), (INK,SMOKE,(.29,.27,.33)), 105, 157, alpha=(62,121,0), blend=True)
    f.burst("Shale", "Petal", 16, 27, 519, (0,0,24), (r,r), (9,18,4),
            (INK,INK,SMOKE), 324, 1320, alpha=(255,245,0), blend=True)
    f.burst("Firefly", "Glint", 23, 12, 358, (0,0,32), (r*1.19,r*1.19),
            (18,31,4), (WHITE,FROST,tint), 442, 921)
    f.burst("Blossom", "Petal", 15, 128, 682, (0,0,47), (r*1.28,r*1.28),
            (18,22,5), (WHITE,HONEY,ROSE), 224, 587)
