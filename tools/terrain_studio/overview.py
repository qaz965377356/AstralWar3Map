"""North-up composition study. Symbols and cast shadows never feed WPM or SHD."""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import spire_terrain_baker as base
from . import grove, landmarks
from .terrain import TILE


# Keep the contrast between light stone, earth and vegetation at thumbnail scale.
PALETTE = {
    "Lgrs": (113, 145, 72), "Lgrd": (52, 99, 60), "Ldrg": (119, 121, 61),
    "Ldrt": (170, 134, 82), "Ldro": (108, 85, 59), "Vrck": (97, 99, 83),
    "Lrok": (136, 133, 111), "Wrok": (89, 89, 78), "Vcbp": (174, 155, 122),
    "Ysqd": (210, 192, 155), "Ywmb": (234, 227, 201), "Yrtl": (192, 133, 75),
}
WINTER = {"Wsnw":(226,235,253), "Nsnr":(159,181,211), "Wrok":(74,83,108),
          "Wsng":(125,143,157), "Vrck":(97,107,129), "Vcbp":(164,166,173)}


def terrain_palette(t, colors):
    palette = WINTER if t["ground_tiles"][0]=="Wsnw" else PALETTE
    return [palette.get(k, PALETTE.get(k,colors.get(k,(130,126,110)))) for k in t["ground_tiles"]]


def ground(t, size, surface, colors):
    """Shade the quantized height field; do not perturb the actual shoreline."""
    n = len(surface)

    def field(a):
        # The first and last samples are vertices, not tile centres.
        img = Image.fromarray(a[::-1].astype("f"))
        return np.asarray(img.resize((size, size), Image.Resampling.BILINEAR,
                                     box=(.5, .5, n-.5, n-.5)))

    palette = np.array(terrain_palette(t,colors))
    rgb = palette[t["gt"]]
    rgb[t["blight"]] = (66, 56, 67)
    dy, dx = np.gradient(surface, TILE)
    light = (.78 + .6*dx - .66*dy) / np.sqrt(1 + dx*dx + dy*dy)
    shade = field(np.maximum(.36, .42 + .72*light) + .026*(t["var"].astype(float)-1.5))
    # Grain only changes brightness. It can't create a second path or a new bank.
    rng = np.random.default_rng(t["blueprint"]["seed"])
    shade = shade + rng.uniform(-.058, .058, shade.shape).astype("f")
    wet = field(t["water"])
    depth = np.sqrt(np.clip(field(surface-t["elevation"])/192, 0, 1))
    shore = np.clip((wet-.32)*3, 0, 1)
    result = np.empty((size, size, 3), np.uint8)
    for i, (shallow, deep) in enumerate(zip((111, 194, 159), (15, 55, 91))):
        soil = field(rgb[:, :, i]) * shade
        water = shallow + (deep-shallow)*depth
        result[:, :, i] = np.clip(soil + (water-soil)*shore, 0, 255)
    return Image.fromarray(result)


def tint(color, factor):
    return tuple(max(0, min(255, round(c*factor))) for c in color)


def canopy(brush, obj, x, y, r):
    """Stable crown silhouettes even when objects in another district change."""
    rng = random.Random((round(obj["x"]) << 20) + round(obj["y"]))
    color = {"WTst": (195, 219, 217), "YTst": (195, 219, 217), "Ffir":(128,162,182),
             "NTtw": (47, 98, 80), "WTtw": (61, 93, 84), "YTft": (164, 113, 43)}
    base_color = tint(color.get(obj["id"], (54, 112, 55)), rng.uniform(.82, 1.14))
    for i in range(6):
        a = obj["angle"] + i*math.tau/5
        u = x + (math.cos(a)*.49 if i < 5 else -.10)*r
        v = y + (math.sin(a)*.49 if i < 5 else -.10)*r
        b = rng.uniform(.42, .62)*r
        lit = tint(base_color, .94 - .28*(u-x+v-y)/r)
        brush.ellipse((u-b,v-b,u+b,v+b), tint(lit,.62))
        brush.ellipse((u-b,v-b,u+.74*b,v+.62*b), lit)
        brush.ellipse((u-.74*b,v-.81*b,u+.22*b,v-.26*b), tint(lit,1.36))


def structure(brush, obj, x, y, scale):
    """Draw walls, open gate piers and ridged roofs in their local axes."""
    kind = obj["id"]
    a = obj["angle"]
    cs, sn = math.cos(a)*scale, math.sin(a)*scale

    def point(u, v):
        return x+u*cs-v*sn, y-u*sn-v*cs

    def rect(u, v, w, h, color):
        brush.polygon([point(u+i*w, v+j*h) for i, j in ((-1,-1),(1,-1),(1,1),(-1,1))], color)

    def tower(u, radius, roof):
        cx, cy = point(u, 0)
        for k, color in ((1.08, (60,47,37)), (.97, (224,202,158)), (.76, roof), (.24, (253,202,106))):
            r = k * radius * scale
            brush.ellipse((cx-r, cy-r, cx+r, cy+r), color)

    if kind in grove.FROST:
        lo,hi = grove.FROST[kind]["bounds"]
        w,h = (hi[0]-lo[0])/2, (hi[1]-lo[1])/2
        if kind == "Fhex":
            r = 816*scale
            brush.ellipse((x-r,y-r,x+r,y+r),(64,81,108),outline=(201,161,91),width=max(1,round(.03*r)))
            for i in range(6):
                a = i*math.tau/6
                ray = [(0,0),(9,50),(20,58),(0,88),(-20,58),(-9,50)]
                brush.polygon([point(8*(u*math.cos(a)-v*math.sin(a)),8*(v*math.cos(a)+u*math.sin(a)))
                               for u,v in ray], (130,199,242),outline=(219,239,255))
        elif kind in ("Fgem","Ffin","Fshd"):
            diamond = [point(-w,0),point(0,h),point(w,0),point(0,-h)]
            brush.polygon(diamond,(38,140,192),outline=(204,237,255))
            brush.polygon([diamond[0],diamond[1],diamond[3]],(134,220,255))
        elif kind in ("Fbra","Fcol"):
            tower(0,90,(248,104,24) if kind=="Fbra" else (103,173,198))
        else:
            rect(0,0,w,h,(62,75,93))
            rect(0,0,.9*w,.87*h,{"Ften":(204,152,96),"Fped":(213,160,81),
                 "Fway":(111,123,144),"Fstr":(99,112,134)}.get(kind,(211,224,242)))
            if kind=="Fstr":
                for y0 in range(-530,560,84):
                    rect(0,y0,w*.84,7,(167,176,187))
        return
    if kind in grove.GATES:
        offset, w, _ = grove.GATES[kind]
        for sign in (-1, 1):
            tower(sign*offset, w*1.5, (52,88,123) if kind=="Karc" else (141,53,36))
        return
    if kind in ("Ksun", "Ksig", "Kpit", "YOfn", "YOsw"):
        tower(0, 285 if kind.startswith("K") else 134,
              {"Ksun": (180,124,55), "Kpit": (211,87,34)}.get(kind, (56,139,144)))
        if kind in ("Ksun", "Ksig"):
            for i in range(8):
                angle = math.tau*i/8
                u, v = math.cos(angle), math.sin(angle)
                brush.line((point(65*u,65*v), point(174*u,174*v)), (247,212,135), max(1,round(19*scale)))
        return
    if kind in ("Ktwr", "Kobl", "owtw", "uzig", "ndgt"):
        tower(0, grove.radius(kind, base.DOODAD_BLOCK_RADIUS), (50,82,120))
        return
    radius = grove.radius(kind, base.DOODAD_BLOCK_RADIUS)
    w, h = grove.DISTRICT_BOXES.get(kind, landmarks.BOXES.get(kind, (radius, radius*.74)))
    if kind in grove.RUINS:
        if kind in ("Jbas","Jcol","Jcap","Jbrk","Jurn"):
            tower(0, radius, (167,149,108) if kind!="Jurn" else (171,88,45))
        else:
            lo,hi = grove.RUINS[kind]["bounds"]
            w,h = (hi[0]-lo[0])/2, (hi[1]-lo[1])/2
            rect(0,0,w,h,(96,88,71))
            rect(0,0,.94*w,.84*h,(158,151,124) if kind=="Jpav" else (198,181,136))
            if kind in ("Jarc","Jsun","Jlin","Jtab"):
                rect(0,0,.8*w,.35*h,(52,113,106))
        return
    if kind in ("Kwal", "Kfns", "Kpal", "YSw0", "YSw2", "VOfl", "VOfs", "NOfl"):
        stone = kind in ("Kwal", "YSw0", "YSw2")
        rect(0, 0, w, h, (69,57,45))
        rect(0, 0, w, .74*h, (209,193,157) if stone else (141,96,62))
        rect(0, 0, w, .38*h, (144,128,103) if stone else (90,64,41))
        return
    if kind in grove.HOUSES or kind in landmarks.BUILDINGS or kind in grove.DISTRICT_BOXES:
        roof = (146,65,38)
        if kind in ("Kcit", "Krow", "Kshp", "hhou", "hbar", "hcas"):
            roof = (53,99,142)
        elif kind in ("Ktom", "Kgrv", "unpl", "unp2", "utod", "ugrv", "usep"):
            roof = (98,64,126)
        rect(0, 0, w*1.06, h*1.13, (64,47,35))
        rect(0, 0, w, h, (229,196,140))
        rect(0, 0, .91*w, .84*h, tint(roof,.72))
        rect(0, .39*h, .91*w, .39*h, tint(roof,1.28))
        rect(0, 0, .96*w, .08*h, (227,183,107))
        if kind == "Kcit":
            for u in (-403, 403):
                tower(u, 98, roof)
            tower(0, 159, roof)
        elif kind == "Krow":
            for u in (-107, 103):
                rect(u, 0, 97, 139, roof)
                rect(u-42, 0, 45, 139, tint(roof, 1.35))
                rect(u, 0, 7, 150, (227,183,107))
        elif kind == "LSwm":
            for i in range(4):
                angle = math.pi/2*i + .4
                brush.line((point(0,0), point(168*math.cos(angle),168*math.sin(angle))),
                           (251,225,175), max(1,round(34*scale)))
    elif kind == "Kstp":
        for v in range(-175, 176, 50):
            rect(0, v, 396, 18, (222,205,168))
            rect(0, v, 108, 18, (89,125,148))
    else:
        radius = max(28, radius*.86)
        rect(0, 0, radius, radius, (83,68,54))
        rect(-.12*radius, .12*radius, radius*.82, radius*.82,
             (255,212,99) if kind in ("YOlp","LPwh") else (188,168,127))


def draw(t, size, surface, colors):
    img = ground(t, size, surface, colors)
    # Supersample only the symbols. Their screen coordinates use the same
    # world transform as the editor's control points.
    side = size*2
    scale = side/(-2*t["ox"])
    objects = []
    shadows = Image.new("L", (side, side))
    mask = ImageDraw.Draw(shadows)
    for obj in sorted(grove.objects(t), key=lambda d: -d["y"]):
        kind = obj["id"]
        x, y = (obj["x"]-t["ox"])*scale, (-obj["y"]-t["oy"])*scale
        unit = obj["scale"]*scale
        r = (141 if kind in grove.TREES else grove.radius(kind, base.DOODAD_BLOCK_RADIUS))*unit
        objects.append((obj, x, y, unit, r))
        if r and kind not in ("Kwal", "Kfns", "Kpal", "Kcit"):
            mask.ellipse((x-.78*r,y-.70*r,x+1.37*r,y+1.53*r), fill=127)
    img = img.resize((side, side), Image.Resampling.BILINEAR)
    img.paste((15,29,30), (0,0,side,side), shadows.filter(ImageFilter.GaussianBlur(max(1, 34*scale))))
    brush = ImageDraw.Draw(img)
    for obj, x, y, unit, r in objects:
        kind = obj["id"]
        if kind in grove.TREES:
            canopy(brush, obj, x, y, r)
        elif kind in grove.ROCKS or kind in grove.COVER:
            r = r or 46*unit
            color = {"Fgrs":(178,137,78), "Fcrg":(154,173,206), "Frok":(161,180,210), "Fsno":(227,235,248), "Fflo":(185,231,255),
                     "Qflw": (217,184,211), "LPwh": (223,181,79), "Qsrk": (230,237,242),
                     "Qbsh": (206,218,229)}.get(kind, (144,139,118) if kind in grove.ROCKS else (92,124,56))
            brush.ellipse((x-r,y-r,x+r,y+r), tint(color,.61))
            brush.ellipse((x-r,y-r,x+.55*r,y+.48*r), color)
        else:
            structure(brush, obj, x, y, unit)
    return img.resize((size, size), Image.Resampling.LANCZOS)
