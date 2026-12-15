"""Offline cartography from the same quantized vertices and masks used for export."""
from pathlib import Path
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import spire_terrain_baker as base
from . import grove, landmarks, overview
from .terrain import TILE, WATER_OFFSET, corners, sample, walkable

COLORS = dict(base.TILE_COLORS, Lgrs=(139, 164, 96), Lgrd=(62, 116, 84),
              Ldrt=(195, 162, 107), Ldro=(119, 106, 80), Vcbp=(219, 201, 155),
              Vrck=(103, 103, 117), Lrok=(123, 136, 142), Ywmb=(192, 185, 178),
              Ysqd=(221, 216, 193), Yrtl=(213, 153, 91), Yblm=(69, 89, 131))
# Mean RGB of opaque (>230 alpha) atlas pixels in local 1.27a. No game textures
# are redistributed. This diagnostic intentionally excludes illustrative lighting.
TILE_SAMPLES = {
    "Ddkr": (62,21,18),
    "Ldrt": (143,101,54), "Ldro": (137,96,50), "Ldrg": (112,102,39),
    "Lrok": (130,108,88), "Lgrs": (37,111,24), "Lgrd": (16,85,13),
    "Wsng": (70,80,65), "Wrok": (89,78,65), "Wsnw": (182,200,220),
    "Nsnr": (125,156,175), "Ysqd": (131,112,82), "Yrtl": (95,87,76),
    "Ywmb": (174,166,158), "Vcbp": (61,52,32), "Vrck": (93,100,65),
}
INK = (15, 29, 39)
GOLD = (255, 214, 135)
WALLS = {"Kwal": (199,190,167), "Kfns": (101,60,137), "Kpal": (120,73,48)}
DISTRICT_COLORS = {
    **WALLS, "Kcit": (34,86,164), "Ktwr": (35,99,174), "Karc": (41,91,160),
    "Kshp": (125,178,226), "Krow": (67,128,190), "Kstp": (197,189,169), "Ksun": GOLD,
    "Ktus": (160,86,42), "Klod": (183,62,36), "Kbar": (117,75,46), "Kpit": (237,135,49),
    "Krug": (135,40,30), "Kdrm": (189,68,42), "Ktom": (118,78,142), "Ksig": (56,208,157),
    "Kgrv": (132,110,159), "Kobl": (80,233,178),
}


def rgb(array):
    return Image.fromarray(np.clip(array, 0, 255).astype(np.uint8))


def surface(t):
    wh = (np.asarray(t["wh"], float)-8192)/4 + WATER_OFFSET
    return np.where(t["water"], wh, t["elevation"])


def shaded(t):
    palette = np.array([COLORS.get(code, (148, 143, 128)) for code in t["ground_tiles"]], float)
    if t["ground_tiles"][0] == "Wsnw":
        palette = np.array(overview.terrain_palette(t, COLORS), float)
    color = palette[np.asarray(t["gt"], int)]
    color[np.asarray(t["blight"])] = (65, 63, 67)
    z = surface(t)
    dy, dx = np.gradient(z, TILE)
    light = (.73 + .65*dx - .64*dy) / np.sqrt(1 + dx*dx + dy*dy)
    shade = .56 + .61*light
    color *= shade[:, :, None]
    color += (np.asarray(t["var"], float) % 4 - 1.5)[:, :, None] * 3
    depth = np.clip((z-t["elevation"])/186, 0, 1)[:, :, None]
    water = np.array([101, 199, 191]) - np.array([70, 98, 60]) * depth
    return np.where(np.asarray(t["water"])[:, :, None], water, color).clip(0, 255)


def shadows(t):
    """Classic SHD is a binary mask on the WPM grid. Never re-darken terrain normals."""
    n = t["wpm_w"]
    if t["blueprint"].get("shadows") == "off":
        return bytes(n*n)
    img = Image.new("L", (n, n))
    draw = ImageDraw.Draw(img)
    for d in grove.objects(t):
        kind = d["id"]
        if kind in grove.TREES or kind in grove.COVER or kind in WALLS or d.get("dz", 0) > 32:
            # Destructible trees already have a native shadow. Tiny plants need none.
            continue
        r = grove.radius(kind, base.DOODAD_BLOCK_RADIUS) * d["scale"]/32
        if r < 1.4:
            continue
        u, v = (d["x"]-t["ox"])/32, (d["y"]-t["oy"])/32
        r *= .85 if kind in grove.HOUSES else .67
        draw.ellipse((u-.76*r, v-1.03*r, u+1.23*r, v+.57*r), fill=255)
    mask = np.array(img)
    wet = np.logical_or.reduce(corners(t["water"]))
    mask[np.repeat(np.repeat(wet, 4, 0), 4, 1)] = 0
    return mask.tobytes()


def map_image(t, mode="terrain", size=1280):
    n = t["wpm_w"]
    z = t["elevation"]
    if mode == "overview":
        return overview.draw(t, size, surface(t), COLORS)
    if mode == "tiles":
        # Unknown IDs are explicit, never silently presented as plausible ground.
        palette = np.array([TILE_SAMPLES.get(k, (255,0,180)) for k in t["ground_tiles"]], np.uint8)
        colors = palette[np.asarray(t["gt"], dtype=int)]
        return rgb(colors[-2::-1, :-1]).resize((size, size), Image.Resampling.NEAREST)
    if mode == "shadow":
        mask = np.frombuffer(shadows(t), np.uint8).reshape(n, n)
        gray = np.where(mask[::-1] > 0, 0, 190).astype(np.uint8)
        return Image.fromarray(gray).convert("RGB").resize((size, size), Image.Resampling.NEAREST)
    if mode == "pathing":
        mask = walkable(np.frombuffer(t["wpm"], np.uint8).reshape(n, n))
        color = np.where(mask[:, :, None], (96, 187, 153), (41, 49, 64))
        return rgb(color[::-1]).resize((size, size), Image.Resampling.NEAREST)
    if mode == "slope":
        cut = t["blueprint"]["grid"].get("max_slope", .65)
        ratio = t["slope"] / cut
        color = np.where((ratio > 1)[:, :, None], (215, 102, 75),
                         np.where((ratio > .7)[:, :, None], (233, 188, 99), (55, 119, 109)))
        return rgb(color[::-1]).resize((size, size), Image.Resampling.NEAREST)
    if mode == "height":
        levels = np.array([[21, 52, 88], [48, 122, 133], [116, 169, 125],
                           [211, 190, 121], [178, 114, 80], [242, 238, 228]])
        a = np.asarray(Image.fromarray(z[::-1].astype("f")).resize((size, size), Image.Resampling.BILINEAR))
        v = (a - z.min()) * (len(levels)-1)/max(1, np.ptp(z))
        color = np.stack([np.interp(v, np.arange(len(levels)), c) for c in levels.T], -1)
        bands = np.floor(a/128)
        edge = (np.diff(bands, axis=0, prepend=bands[:1]) != 0) | (np.diff(bands, axis=1, prepend=bands[:, :1]) != 0)
        color[edge] *= .64
        return rgb(color)
    img = rgb(shaded(t)[::-1])
    if mode == "minimap":
        # Suppress sub-pixel rock / snow noise before JPEG, not after drawing
        # the landmarks. Keep narrow water and walkable road surfaces distinct.
        keep = np.asarray(t["water"]) | np.asarray(t["roads"])
        soft = img.filter(ImageFilter.GaussianBlur(t["mx"]/100))
        soft.paste(img, mask=Image.fromarray(keep[::-1]))
        img = soft
    img = img.resize((size, size), Image.Resampling.BILINEAR)
    draw = ImageDraw.Draw(img, "RGBA")
    scale = size / (-2*t["ox"])
    for d in sorted(grove.objects(t), key=lambda p: -p["y"]):
        u, v = (d["x"]-t["ox"])*scale, (-d["y"]-t["oy"])*scale
        kind = d["id"]
        if mode == "minimap" and (kind in grove.COVER or kind in grove.ROCKS):
            continue
        r = max(1, grove.radius(kind, base.DOODAD_BLOCK_RADIUS)*d["scale"]*scale)
        if (kind in grove.RUINS and kind not in ("Jtre","Jfrn","Jivy","Jrbl")) or (
                kind in grove.FROST and kind not in grove.COVER | grove.TREES | grove.ROCKS):
            overview.structure(draw, d, u, v, d["scale"]*scale)
            continue
        if kind in grove.DISTRICTS:
            w, h = grove.DISTRICTS[kind]["half"]
            w, h = (w or 255)*d["scale"]*scale, (h or 125)*d["scale"]*scale
            cs,sn = math.cos(d["angle"]),math.sin(d["angle"])
            if kind in ("Ksun","Ksig","Kpit","Ktwr","Kobl","Klod"):
                draw.ellipse((u-w,v-w,u+w,v+w),fill=DISTRICT_COLORS[kind],outline=INK)
            else:
                pts = [(u+cs*a-sn*b,v-sn*a-cs*b) for a,b in ((-w,-h),(w,-h),(w,h),(-w,h))]
                draw.polygon(pts,fill=DISTRICT_COLORS[kind],outline=INK)
            continue
        if kind in grove.COVER:
            r = max(1, 40*d["scale"]*scale)
            tint = {"Qflw": (209, 168, 248), "Qbsh": (229, 239, 247), "LPwh": GOLD,
                    "Fgrs":(173,139,81), "Fflo": (179,225,243), "Fsno":(231,240,248)}.get(kind, (108, 137, 69))
            draw.ellipse((u-r, v-r, u+r, v+r), fill=tint, outline=(70, 99, 81))
            continue
        tree = kind in grove.TREES
        draw.ellipse((u-r*.6, v-r*.5, u+r*1.4, v+r*1.5), fill=(10, 27, 35, 95))
        if kind in landmarks.BOXES and kind not in landmarks.BUILDINGS:
            w, h = landmarks.BOXES[kind]
            if round(math.degrees(d["angle"])/90)%2:
                w, h = h, w
            draw.rectangle((u-w*scale*d["scale"], v-h*scale*d["scale"],
                            u+w*scale*d["scale"], v+h*scale*d["scale"]), fill=(171,159,138))
            continue
        if kind in landmarks.BUILDINGS:
            faction = landmarks.BUILDINGS[kind].color
            roof = {0:(188,63,35), 1:(48,102,188), 3:(107,61,142)}[faction]
            draw.rectangle((u-r,v-r,u+r,v+r), fill=roof, outline=INK, width=max(1,int(r*.12)))
            draw.line((u-r*.85,v,u,v-r*.68,u+r*.85,v), fill=GOLD, width=max(1,int(r*.16)))
            continue
        if kind in grove.HOUSES:
            draw.rectangle((u-r, v-r*.7, u+r, v+r*.7), fill=(141, 72, 56), outline=INK)
            draw.line((u-r, v, u+r, v), (247, 184, 111), width=2)
            continue
        draw.ellipse((u-r, v-r, u+r, v+r), fill=(31, 83, 62) if tree else (71, 77, 82))
        cap = {"WTst": (218, 232, 236), "NTtw": (83, 122, 118), "WTtw": (99, 119, 112),
               "Ffir":(188,210,224), "Frok":(152,178,201), "Fcrg":(155,178,202),
               "Qsrk": (235, 244, 251), "IRrs": (207, 223, 235), "Qmrk": (127, 145, 66), "YOlp": GOLD}
        draw.ellipse((u-r*.9, v-r*.95, u+r*.52, v+r*.35),
                     fill=cap.get(kind, (88, 139, 76) if tree else (160, 164, 159)))
    return img


def labels(img, t, project):
    font = None
    for path in ("C:/Windows/Fonts/msyhbd.ttc", "/System/Library/Fonts/PingFang.ttc",
                 "/System/Library/Fonts/STHeiti Medium.ttc",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if Path(path).is_file():
            font = ImageFont.truetype(path, 18)
            break
    draw = ImageDraw.Draw(img)
    for r in t["blueprint"].get("regions", []):
        if not r.get("marker", True):
            continue
        x, y = r["center"]
        u, v = project(x, y, sample(t["elevation"], x, y, t["ox"]))
        title = r.get("label", r["id"]) if font else r["id"]
        f = font or ImageFont.load_default(size=17)
        w = math.ceil(draw.textlength(title, font=f)/2) + 12
        a = max(w+3, min(img.width-w-3, u))
        offset = 128 if t.get("buildings") else 42
        b = v-offset if v > offset+22 else v+42
        if t.get("buildings"):
            v = b + (26 if b < v else -26)
        draw.line((a, b, u, v), fill=INK, width=4)
        draw.line((a, b, u, v), fill=GOLD, width=2)
        draw.ellipse((u-6, v-6, u+6, v+6), fill=GOLD, outline=INK, width=2)
        draw.rounded_rectangle((a-w, b-16, a+w, b+16), 6, fill=INK, outline=GOLD)
        draw.text((a, b-1), title, anchor="mm", font=f, fill=(249, 241, 218))


def draw_building(draw, kind, x, y, r):
    """Small faction-specific map symbols, independent of the game model files."""
    team = landmarks.BUILDINGS[kind].color
    s = r * (1 if kind in ("hcas", "ofrt", "ogre", "unp2", "unpl") else .66)
    roof, shade, wall = {
        1: ((46,116,203), (26,61,115), (225,218,199)),
        0: ((202,67,38), (123,41,30), (147,87,48)),
        3: ((135,83,180), (66,40,105), (86,101,115)),
    }[team]

    def turret(cx, cy, w, h, tip):
        top = cy-h
        draw.rectangle((cx-w, top, cx+w, cy), fill=wall, outline=INK)
        draw.rectangle((cx+.44*w, top, cx+w, cy), fill=shade)
        draw.polygon(((cx-w*1.3,top), (cx,top-tip), (cx+1.3*w,top)), fill=roof, outline=INK)
        draw.polygon(((cx,top), (cx,top-tip), (cx+1.3*w,top)), fill=shade)
        draw.rectangle((cx-w*.23,cy-h*.53,cx+w*.23,cy),fill=INK)
        draw.line((cx-w*.48,top+1,cx+w*.46,top+1),fill=GOLD if team!=3 else (95,247,213))

    if kind in ("hcas","unp2","unpl"):
        turret(x,y-s*.45,s*1.31,s*2.6,s*1.65)
        turret(x,y,s*1.95,s*1.35,s)
        for sign in (-1,1):
            turret(x+sign*1.85*s,y+s*.1,s*.52,s*2.25,s*1.2)
        if team==1:
            draw.line((x,y-4.5*s,x,y-5.6*s), INK, 2)
            draw.polygon(((x,y-5.6*s),(x+s*1.25,y-5.32*s),(x,y-5.04*s)),roof)
    elif team==0:
        w = s*2 if kind in ("ofrt","ogre") else s*1.36
        turret(x,y,w,s*1.55,s*1.95)
        for sign in (-1,1):
            draw.line((x+sign*w*.7,y,x+sign*w*1.2,y-2.3*s), (241,212,155),max(1,int(.25*s)))
    else:
        turret(x,y,s*1.02,s*2.3,s*(2.55 if team==3 else 1.65))


def structure_symbol(draw, obj, project, scale):
    """Keep the assembly silhouette and Z offsets visible in the quick oblique view."""
    kind, size = obj["id"], obj["scale"]
    sz = obj.get("scaleZ",size)
    cs, sn = math.cos(obj["angle"])*size, math.sin(obj["angle"])*size

    def point(x,y,z):
        return project(obj["x"]+x*cs-y*sn,obj["y"]+x*sn+y*cs,obj["z"]+z*sz)

    if kind == "Fhex":
        ring = [point(816*math.cos(a),816*math.sin(a),9) for a in np.linspace(0,math.tau,61)]
        draw.polygon(ring,(61,77,107),outline=GOLD)
        for a in np.arange(6)*math.pi/3:
            draw.line([point(0,0,10),point(670*math.sin(a),670*math.cos(a),10)],(160,215,247),
                      max(1,round(75*size*scale)))
        return
    if kind in ("Fgem","Ffin","Fshd"):
        peak = 476 if kind=="Fshd" else 960
        radius = 130 if kind=="Fshd" else 228
        tip = point(126 if kind=="Ffin" else 0,0,peak)
        for s,color in ((-1,(153,231,255)),(1,(37,120,199))):
            draw.polygon([point(0,0,0),point(s*radius,0,peak*.35),tip,point(0,-radius,peak*.31)],color)
        return
    if kind == "Jarc":
        arc=[point(352*math.cos(a),0,352*math.sin(a)) for a in np.linspace(0,math.pi,19)]
        draw.line(arc,(82,80,67),max(1,round(142*size*scale)))
        draw.line(arc,(197,182,138),max(1,round(101*size*scale)))
        return
    if kind == "Jsun":
        ring=[point(145*math.cos(a),0,145*math.sin(a)) for a in np.linspace(0,math.tau,18)]
        draw.line(ring,GOLD,max(1,round(46*size*scale)))
        return
    if kind == "Jivy":
        draw.line((point(-52,0,0),point(-33,0,-146)),(44,87,43),max(1,round(71*size*scale)))
        return
    lo,hi=grove.STRUCTURES[kind]["bounds"]
    rim=[(lo[0],lo[1]),(hi[0],lo[1]),(hi[0],hi[1]),(lo[0],hi[1])]
    top=[point(x,y,hi[2]) for x,y in rim]
    bottom=[point(x,y,lo[2]) for x,y in rim]
    color=(150,87,49) if kind=="Jurn" else (137,128,99)
    for i in range(4):
        draw.polygon([bottom[i-1],bottom[i],top[i],top[i-1]],color)
    if kind in grove.FROST:
        draw.polygon(top,{"Fbra":(255,143,37),"Ften":(218,166,111),"Fped":GOLD,
                          "Fstr":(74,90,114),"Fway":(98,112,134)}.get(kind,(210,227,248)))
    else:
        draw.polygon(top,(195,181,144) if kind!="Jurn" else (91,59,39))


def perspective(t, size=1800, exaggeration=1.55, annotate=True):
    """Far-to-near orthographic terrain mesh. Each prop is anchored on its own tile."""
    n = t["mx"]-1
    span = -2*t["ox"]
    z = surface(t)
    scale = size*.91/span/1.34
    h = int(size*.70)
    vertical = scale*exaggeration
    # Fit the complete terrain even when a short map contains very high peaks.
    vertical = min(vertical, h*.28/max(1, np.ptp(z)))
    center = (float(z.max()) + float(z.min()))/2

    def project(x, y, height):
        return (size*.5 + (x*.91+y*.415)*scale,
                h*.49 + (x*.415-y*.91)*scale*.57 - (height-center)*vertical)

    img = Image.new("RGB", (size, h), INK)
    draw = ImageDraw.Draw(img)
    coords = [[project(i*TILE+t["ox"], j*TILE+t["oy"], z[j, i]) for i in range(n+1)] for j in range(n+1)]
    colors = shaded(t)
    props = {}
    for d in grove.objects(t):
        key = int((d["x"]-t["ox"])//TILE), int((d["y"]-t["oy"])//TILE)
        props.setdefault(key, []).append(d)
    buildings = []
    for i, j in sorted(((i, j) for j in range(n) for i in range(n)), key=lambda k: .415*k[0]-.91*k[1]):
        a, b = coords[j][i], coords[j][i+1]
        c, d = coords[j+1][i], coords[j+1][i+1]
        for start, end, edge, tint in ((a, b, j == 0, (56, 61, 65)), (b, d, i == n-1, (38, 46, 53))):
            if edge:
                base_z = z.min() - min(350, h*.04/vertical)
                if start is a:
                    ends = [project((k+i)*TILE+t["ox"], t["oy"], base_z) for k in (0, 1)]
                else:
                    ends = [project(-t["ox"], (k+j)*TILE+t["oy"], base_z) for k in (0, 1)]
                draw.polygon((start, end, ends[1], ends[0]), tint)
        ca, cb, cc, cd = colors[j, i], colors[j, i+1], colors[j+1, i], colors[j+1, i+1]
        draw.polygon((a, b, c), tuple(((ca+cb+cc)/3).astype(int)))
        draw.polygon((c, b, d), tuple(((cc+cb+cd)/3).astype(int)))
        for obj in props.get((i, j), ()):
            u, v = project(obj["x"], obj["y"], obj["z"])
            r = max(1.4, obj["scale"]*scale*83)
            kind = obj["id"]
            if kind in landmarks.BUILDINGS:
                buildings.append((kind, u, v, r))
            elif ((kind in grove.RUINS and kind not in ("Jfrn","Jtre","Jrbl")) or
                  (kind in grove.FROST and kind not in grove.COVER and kind!="Ffir")):
                structure_symbol(draw,obj,project,scale)
            elif kind in WALLS:
                angle=obj["angle"]
                length=grove.DISTRICT_BOXES[kind][0]*obj["scale"]
                dx,dy=math.cos(angle)*length,math.sin(angle)*length
                anchors=[project(obj["x"]+s*dx,obj["y"]+s*dy,obj["z"]) for s in (-1,1)]
                points=anchors+[(x,y-1.7*r) for x,y in reversed(anchors)]
                draw.polygon(points,fill=tuple(int(c*.76) for c in WALLS[kind]))
                draw.line(points[2:],WALLS[kind],max(1,int(r*.86)))
            elif kind in grove.DISTRICTS:
                color=DISTRICT_COLORS[kind]
                if kind in ("Kpit","Ksun","Ksig","Krug"):
                    draw.ellipse((u-r*3,v-r*1.8,u+r*3,v+r*1.8),outline=color,width=max(1,int(r*.6)))
                elif kind in ("Ktwr","Kobl"):
                    draw_building(draw,"ndgt" if kind=="Ktwr" else "uzig",u,v,r*1.6)
                else:
                    dx=3.1*r if kind in ("Karc","Kcit","Ktus") else 1.6*r
                    draw.rectangle((u-dx,v-r*1.9,u+dx,v),fill=(115,102,86),outline=INK)
                    draw.polygon(((u-dx,v-r*1.8),(u,v-r*3.3),(u+dx,v-r*1.8)),color)
            elif kind in landmarks.BOXES:
                w, depth = landmarks.BOXES[kind]
                dx = (w if w > depth else 0)*obj["scale"]
                dy = (depth if w <= depth else 0)*obj["scale"]
                if round(math.degrees(obj["angle"])/90)%2:
                    dx,dy = dy,dx
                left, right = [project(obj["x"]+s*dx, obj["y"]+s*dy, obj["z"]) for s in (-1,1)]
                stone = kind in ("YSw0","YSw2")
                draw.line((left,right), (86,80,71), max(2,int(r*.9)))
                draw.line((left[0],left[1]-r*.42,right[0],right[1]-r*.42),
                          (223,213,193) if stone else (159,105,60), max(1,int(r*.44)))
            elif kind in grove.COVER:
                tint = {"Qbsh": (224, 234, 243), "Qflw": (221, 177, 245), "LPwh": GOLD,
                        "Fgrs":(178,145,93),"Fsno":(232,242,251),"Fflo":(151,218,247)}.get(kind, (126, 151, 63))
                draw.ellipse((u-r*.5, v-r*.6, u+r*.5, v), tint)
            elif kind in grove.HOUSES:
                r *= 1.85 if kind=="YSca" else 1.45
                draw.rectangle((u-r, v-r*1.45, u+r, v), (222, 197, 151), outline=INK)
                draw.rectangle((u-r*.24, v-r*.65, u+r*.24, v), INK)
                draw.polygon(((u-r*1.35, v-r*1.4), (u, v-r*2.6), (u+r*1.35, v-r*1.4)), (147, 73, 51))
                if kind == "LSwm":
                    for sign in (1,-1):
                        draw.line((u-1.6*r, v-1.75*r+sign*r, u+1.6*r, v-1.75*r-sign*r), (255,229,184), max(1,int(r*.25)))
            elif kind.startswith("NWi") or kind == "NRic":
                draw.polygon(((u-r,v),(u+.23*r,v-r*2.6),(u+r,v)),(117,187,216))
                draw.polygon(((u-r,v),(u+.23*r,v-r*2.6),(u+.1*r,v-.3*r)),(235,251,254))
            elif kind in grove.TREES:
                draw.line((u, v, u, v-r*2), (62, 57, 45), max(1, int(r*.4)))
                tip = (u, v-r*3.7)
                lit, shade = (60, 120, 80), (24, 71, 60)
                if kind in ("WTst", "YTst", "Ffir"):
                    lit, shade = (224, 236, 243), (93, 134, 151)
                elif kind in ("NTtw", "WTtw"):
                    lit, shade = (81, 128, 115), (42, 74, 84)
                draw.polygon((tip, (u-r, v-r), (u, v-r*.62)), lit)
                draw.polygon((tip, (u+r, v-r), (u, v-r*.62)), shade)
            elif kind in grove.ROCKS:
                draw.polygon(((u-r,v), (u-r*.4,v-r), (u+r*.8,v-r*.5), (u+r,v+r*.2)), (82, 89, 96))
                cap = (235, 243, 250) if kind in ("Qsrk", "IRrs") else (167, 170, 164)
                draw.polygon(((u-r,v), (u-r*.4,v-r), (u+r*.8,v-r*.5)), cap)
            else:
                draw.line((u, v, u, v-r*2), (58, 60, 72), int(r))
                draw.ellipse((u-r*.4, v-r*2.5, u+r*.4, v-r*1.7), fill=GOLD)
    # The map symbols span multiple terrain cells. Paint them after the ground.
    for kind, u, v, r in buildings:
        draw_building(draw, kind, u, v, r*1.22)
    if annotate:
        labels(img, t, project)
    return img
