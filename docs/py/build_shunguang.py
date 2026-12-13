"""H012 · 青溟剑主. Rebuild from the same CC0 Victoria Rubin extract as H009."""
import functools
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import build_vrm_astral_maiden as vrm
import build_astral_maiden as bam
import mdx800_codec as codec
import war3_art_lib as art

RES = vrm.RES_DIR
OUT = RES / "shunguang"
ART = vrm.ART_DIR / "shunguang"
TAU = math.tau
sin, cos = math.sin, math.cos


def write_model(spec):
    raw = codec.compile_model(spec)[1]
    assert codec.parse_mdx_binary(raw)["format_version"] == 800
    path = OUT / "models" / (spec["name"] + ".mdx")
    path.write_bytes(raw)
    print(path.name, len(raw))


def texture(name, im, opaque=False):
    vrm.save_blp(im, f"shunguang/textures/{name}.blp", opaque=opaque, quality=94)
    return "shunguang\\textures\\" + name + ".blp"


def icon(name, frame, passive=False):
    card = bam.draw_icon_frame(frame.convert("RGB"), passive=passive)
    for path, im in [(OUT/"icons"/name, card),
                     (RES/"ReplaceableTextures/CommandButtonsDisabled"/("DIS"+name), art.make_disabled_icon(card))]:
        path.with_suffix(".blp").write_bytes(art.encode_blp1_jpeg(im.convert("RGB"), quality=94, has_alpha=False))


class Mesh:
    def __init__(self):
        self.geo = ([], [], [])

    def face(self, pts, uv=None):
        verts, faces, uvs = self.geo
        faces.append(tuple(range(len(verts), len(verts)+len(pts))))
        verts.extend(pts)
        uvs.append(uv or [(0, 0), (1, 0), (1, 1), (0, 1)][:len(pts)])

    def strip(self, rows, v0=0, v1=1):
        for i, ((a,b),(c,d)) in enumerate(zip(rows, rows[1:])):
            u, w = i/(len(rows)-1), (i+1)/(len(rows)-1)
            self.face([a,c,d,b], [(u,v0),(w,v0),(w,v1),(u,v1)])

    def silk(self, rows, band):
        # Rounded ridge and two different edge tones along each curved lock/fold.
        a, b = [], []
        for x,y,z,w,d in rows:
            mid = (x+d,y,z)
            a.append(((x,y-w,z),mid))
            b.append((mid,(x,y+w,z)))
        self.strip(a, (band+.04)/8, (band+.48)/8)
        self.strip(b, (band+.48)/8, (band+.96)/8)


def material(t, mode="None", **options):
    return dict(tex_id=t, filter_mode=mode, unshaded=True, two_sided=True,
                no_depth_set=mode in ("Blend", "AddAlpha"), **options)


def ani(bone, mat, mesh):
    return dict(geo=mesh.geo, bone_id=bone, material_id=mat)


def atlas(silver=False):
    v,u = np.mgrid[:512,:512]/512
    k = (v*8).astype(int)
    ridge = np.sin(np.pi*v*8 % np.pi)**.75
    bands = np.array([[137,76,58],[255,104,96],[255,210,106],[33,29,52],
                      [255,249,239],[255,144,156],[133,204,250],[255,252,230]])
    if silver:
        bands[0] = [229,232,255]
    rgb = bands[k]*(.45+.56*ridge[...,None])
    rgb += 38*np.exp(-((u-.34)/.055)**2)[...,None]
    rgb[(k==5)&(ridge<.3)] = (255,207,101)
    return texture("MoonSilk" if silver else "Brocade", Image.fromarray(rgb.clip(0,255).astype("uint8")), True)


def hero_textures():
    def base(name):
        return np.array(art.decode_blp1_to_rgba(RES/f"astral/textures/AstralVrm{name}.blp"))
    iris = base("FaceDetail")
    c = iris[:256,:256,:3]
    lum = c.mean(axis=2)/255
    c[:] = np.stack([lum*365,lum**1.6*260,lum**1.3*150+15],2).clip(0,255)
    dress = base("Outfit")
    v,u = np.mgrid[:512,:512]/512
    mask = (u<.65)&(v<.65) | (u<.5)&(v>=.65)
    r,g,b = dress[:,:,:3].astype(float).transpose(2,0,1)
    shade = np.clip((g+28)/260,.32,1)
    silk = np.where(((b-r)>32)[...,None], [255,119,121], [255,246,222])
    silk[(b-r)>90] = [88,47,66]
    silk[v>.65] = [65,39,59]
    dress[mask,:3] = (silk*shade[...,None])[mask]
    hair = base("Hair")
    value = hair[:,:,:3].mean(axis=-1)/255
    strand = .037*np.sin(311*u+5*v)+.025*np.cos(170*u)
    hair[:,:,:3] = (np.array([105,66,57])*(value**3+strand)[...,None]+[33,18,29]).clip(0,255)
    # Silver layer is selected by the unit's Alternate animation property.
    return [r"astral\textures\AstralVrmFace.blp",texture("Amber",Image.fromarray(iris)),
            texture("Silk",Image.fromarray(dress)),texture("Chestnut",Image.fromarray(hair)),
            atlas(),r"astral\textures\AstralVrmHair.blp",atlas(True)]


@functools.lru_cache(maxsize=1)
def sculptures():
    builder = Path(__file__).with_name("shunguang_sculpt.py")
    cache = vrm.EXTRACT_DIR/"qingming.json"
    source = ART/"Qingming.blend"
    if any(not p.exists() or p.stat().st_mtime < builder.stat().st_mtime for p in (source,cache)):
        subprocess.run([str(art.find_blender()), "--background", "--factory-startup", "-t", "2",
                        "--python-exit-code", "1", "--python", str(builder), "--", str(cache), str(source)], check=True)
    return json.loads(cache.read_text())


def instance(mesh, name, transform, bands=range(8), glow=None):
    vertices, faces = sculptures()[name]
    points = [transform(*v) for v in vertices]
    for tone, *idx in faces:
        v = bands[tone]
        xyz = [points[i] for i in idx]
        uv = [(.11+.76*vertices[i][2], (v+(.23 if j in (0,3) else .74))/8) for j,i in enumerate(idx)]
        mesh.face(xyz, uv)
        if glow and tone in (1,2,7):
            glow.face(xyz, uv)


def ornament():
    ears, locks, tail, cloth, sword, jewel = [Mesh() for _ in range(6)]
    for s in (-1,1):
        def fold(mesh, rows, band):
            mesh.silk([(x,s*y,z,w,d) for x,y,z,w,d in rows],band)
        # Folded ears, contrasting inner fur and knotted hairpins.
        fold(ears, [(-2,5,106,3,3),(-2,8,111,3.4,2),(-4,11,116,2,1),(-6,15,119,0,0)],3)
        fold(ears, [(0,6,108,1,.6),(.4,8,111,2,.6),(-2.5,11,115,.8,.4),(-5,14,118,0,0)],5)
        # Gold loops at the temple and a second row of fine, wind-swept tips.
        fold(ears, [(2,6,109,.15,.1),(3,8,108,1,.45),(3,11,109,.75,.4),(2,13,110,0,0)],2)
        fold(ears, [(1,7,106,.45,.2),(1,11,104,1.05,.5),(0,14,104,0,0)],1)
        fold(ears, [(3,7,110,.2,.4),(4,8,107,2.2,1),(4,7,104,.3,.1)],2)
        fold(ears, [(4,8,107,.5,.4),(4,10,106,1.5,.3),(3,11,103,0,0)],1)
        fold(ears, [(4,8,106,.28,.12),(5,8,99,.22,.2),(5,9,97,.85,.5),(4,9,94,0,0)],2)
        fold(locks, [(-4,4,112,2,2),(-8,7,103,5,2),(-10,8,90,5,2),(-13,10,79,4,2),
                     (-17,15,66,4,1),(-19,19,59,1,.5),(-17,21,57,0,0)],0)
        fold(locks, [(-5,6,110,1,1),(-10,10,98,2,1),(-12,12,89,3,1),(-18,15,78,2,1),
                     (-21,21,72,0,0)],0)
        fold(cloth, [(0,9,73,1,1),(0,11,65,3,2),(-5,15,54,4,2),(-12,21,41,5,2),
                     (-21,25,29,4,1),(-26,23,19,0,0)],5)
        fold(cloth, [(1,10,69,2,1),(-4,15,55,1,1),(-11,21,41,1,1),(-24,24,21,0,0)],2)
        fold(cloth, [(7,4,77,3,1),(10,3,70,3,1),(10,6,64,3,1),(13,9,53,2,1),(14,10,47,0,0)],3)
        fold(cloth, [(8,5,77,.8,.5),(11,3,70,.7,.5),(11,6,64,.5,.5),(14,9,53,0,0)],2)
    # Side swept forelock, in front of the VRM fringe but clear of the pupils.
    fringe = Mesh()
    fringe.silk([(1,2,113,1,.5),(6,2,111,2,.8),(8,1.6,108,2.1,.85),
                (8,.7,105,1,.65),(7,-.2,102,0,0)],0)
    # Plumed tail fans away from the robe and bends independently during turns.
    for i in range(5):
        off = (i-2)*2.8
        tail.silk([(-6,0,65,2,1),(-16,1+off*.4,58,4,3),(-25,3+off,51+i,6,3),
                   (-37,10+off,47+i,5,4),(-45,19+off,50+i,4,2),(-50+i,25+off,56+i*2,0,0)],0)
    instance(sword, "Edict", lambda x,y,z:(81-93*z,-25+96*y,65+93*x-(81-93*z)*.18),
             (3,7,6,2,0,1,4,7))
    jewel.silk([(13,0,77,0,.1),(13,0,72,3,1),(13,0,66,0,.1)],1)
    return [ani(4,4,ears),ani(4,5,fringe),ani(5,5,locks),ani(14,5,tail),ani(1,4,cloth),ani(9,4,sword),ani(2,6,jewel)]


def body(data, portrait):
    parts = data["portrait_parts" if portrait else "hero_parts"]
    # Atlas rectangles follow the VRM extractor's face, details, garment and hair maps.
    maps = [
        {"Face_00_SKIN":(0,0,.7,.7),"EyeWhite":(.7,0,1,.5),"FaceMouth":(.7,.5,1,1)},
        {"EyeIris":(0,0,.5,.5),"EyeHighlight":(.5,0,1,.5),"FaceEyelash":(0,.5,.5,.75),
         "FaceEyeline":(.5,.5,1,.75),"FaceBrow":(0,.75,.5,1),"EyeExtra":(.5,.75,1,1)},
        {"Tops":(0,0,.65,.65),"Body":(.65,0,1,.65),"Shoes":(0,.65,.5,1)},
        {"HAIR_01":(0,0,.5,.5),"HAIR_02":(.5,0,1,.5),"HAIR_03":(0,.5,.5,1),"HairBack":(.5,.5,1,1)}]
    result = []
    for i in (2,0,1,3):
        boxes = {p["material"]:rect for p in parts for key,rect in maps[i].items() if key in p["material"]}
        geo, groups = vrm.merge_part_group([p for p in parts if p["material"] in boxes], boxes,
                                            z_min_filter=83 if portrait else None)
        result.append(dict(geo=geo,vert_groups=groups,matrix_groups=[[k] for k in range(14)],material_id=i))
    return result + ornament()[:3 if portrait else 7]


def hero():
    cache = vrm.EXTRACT_DIR/"victoria_extracted.json"
    if not cache.exists():
        subprocess.run([str(art.find_blender()),"--background","--python",str(Path(__file__).with_name("vrm_extract_blender.py")),
                        "--",str(vrm.VRM_FILE),str(vrm.EXTRACT_DIR)],check=True)
    data = json.loads(cache.read_text(encoding="utf8"))
    bones = vrm.build_bones(data["pivots"])[:14]
    bones.append(dict(name="Plume",parent=1,pivot=(-6,0,65),
                      rot=[(0,0,0,-8),(1000,0,6,14),(2000,0,0,-8),(4333,5,8,-12),(4833,-5,4,10),(5333,5,8,-12),
                           (9833,0,0,-12),(10833,0,28,25),(11833,0,0,-12)]))
    bones[9]["rot"] += [(1,0,0,28),(2000,0,0,28)]
    seq = [("Stand",0,2000,False),("Stand Ready",2333,4000,False),("Walk",4333,5333,False,320.),
           ("Attack - 1",5666,6666,True),("Attack - 2",7000,8000,True),("Spell",8333,9500,True),
           ("Spell Channel",9833,11833,False),("Death",12166,13666,True),("Dissipate",14000,15800,True),
           ("Decay",16000,16600,True),("Spell Slam",16800,17800,True)]
    # Strike at the native attack/cast points. The left arm counters the sword arc.
    for n, bone_id in enumerate((3,6,7,8,9)):
        b = bones[bone_id]
        tracks = b.get("rot",[])
        for i, (lo,hi) in enumerate(((5666,6666),(7000,8000),(8333,9500),(9833,11833))):
            tracks = [k for k in tracks if not lo <= k[0] <= hi]
            sign = -1 if i==1 else 1
            ready, contact = (156,285) if i<2 else (117,222)
            wind = [(0,3,-19),(12,-12,20),(5,-14,-12),(-13,-18,-29),(0,12,-38)][n]
            cut = [(0,11,26),(23,-28,-12),(7,8,10),(-24,-34,43),(1,-9,24)][n]
            if i>=2:
                cut = [(0,-9,-10),(41,-14,9),(12,-22,6),(-27,-45,-5),(-16,-39,-17)][n]
            tracks.extend([(lo,0,0,0),(lo+ready,wind[0],wind[1],wind[2]*sign),
                           (lo+contact,cut[0],cut[1],cut[2]*sign),
                           (lo+395,cut[0]*.93,cut[1]*.94,cut[2]*sign*.84),(hi,0,0,0)])
            if i==3:
                tracks.extend([(lo+890,*cut),(hi-160,*cut)])
        b["rot"] = sorted(tracks)
    # Body weight, gaze, hair and tail follow the leading hand on separate beats.
    def pose(index, channel, start, duration, keys):
        bone = bones[index]
        track = [k for k in bone.get(channel,[]) if not start <= k[0] <= start+duration]
        bone[channel] = sorted(track + [(start+ms,*v) for ms,v in keys])
    for i, (start,length) in enumerate(((5666,1000),(7000,1000),(8333,1167),(9833,2000),(16800,1000))):
        side = -1 if i==1 else 1
        step = [9,12,22,0,6][i]
        rise = [3,4,14,6,38][i]
        apex = [285,285,222,222,255][i]
        settle = 1680 if i==3 else 460
        pose(1,"trn",start,length,[(0,(0,0,0)),(117,(-4,0,-5)),(apex,(step,0,rise)),
                (settle,(step*.55,0,5 if i==3 else -4)),(length,(0,0,0))])
        for idx,turn in [(2,(0,[8,11,22,-13,-16][i],9*side)),(4,(-6,-6,-18*side)),
                (5,(8,20,23*side)),(14,(-14,31,42*side)),
                (10,(9,-[19,18,38,42,54][i],0)),(11,(0,32,0)),
                (12,(-6,[9,10,30,13,19][i],0)),(13,(0,24 if i>1 else 6,0))]:
            lag = 70 if idx in (5,14) else 0
            pose(idx,"rot",start,length,[(0,(0,0,0)),(110,tuple(-.25*v for v in turn)),
                 (apex+lag,turn),(settle+lag,tuple((.96 if i==3 else .18)*v for v in turn)),(length,(0,0,0))])
    for idx,wind,drop in [(3,(0,-12,-29),(0,21,35)),(6,(28,-14,25),(5,-34,-12)),
            (7,(12,-21,8),(5,14,-26)),(8,(-43,-59,-27),(-9,-25,54)),(9,(12,-27,-18),(6,25,16))]:
        pose(idx,"rot",16800,1000,[(0,(0,0,0)),(122,wind),(315,wind),(440,drop),(540,drop),(1000,(0,0,0))])
    # Explicit resets prevent interpolation from the last Dissipate pose.
    for channel in ("rot","trn"):
        pose(0,channel,16800,1000,[(0,(0,0,0)),(1000,(0,0,0))])
    pose(1,"rot",16800,1000,[(0,(0,0,0)),(1000,(0,0,0))])
    for bone in bones:
        for key in ("rot","trn","scl"):
            keys = bone.get(key,[])
            keys.extend([(t+18000,*v) for t,*v in keys])
    seq += [(name.replace(" - "," Alternate - ") if " - " in name else name+" Alternate",start+18000,end+18000,*args)
            for name,start,end,*args in seq]
    tx = hero_textures()
    def switch(base, alternate):
        return [(t,alternate if start>=18000 else base) for _,start,end,*_ in seq for t in (start,end)]
    mats = [material(0),dict(material(1,"Blend"),priority_plane=2),material(2,"Transparent"),
            material(3,"Transparent",texture_keys=switch(3,5)),
            material(4),material(4,texture_keys=switch(4,6)),material(4,"AddAlpha")]
    geo = body(data,False)
    spec = dict(name="YeShunguang",bounds_radius=175,sequences=seq,textures=tx,materials=mats,bones=bones,
                geosets=geo,geoset_anims=[dict(geoset_id=i,alpha=[(0,1),(14000,1),(15800,0),(16000,1),(16600,0),(16800,1),(17800,1),
                    (18000,1),(32000,1),(33800,0),(34000,1),(34600,0),(34800,1),(35800,1)]) for i in range(len(geo))],
                attachments=[dict(name=n+" Ref",parent=b,pivot=p) for n,b,p in [
                    ("Origin",0,(0,0,0)),("Chest",3,(2,0,82)),("Head",4,(3,0,106)),("Overhead",4,(0,0,127)),
                    ("Weapon",9,(7,-25,63)),("Hand Left",7,(0,25,65)),("Hand Right",9,(0,-25,65))]],
                collisions=[dict(name="CollisionSphere",parent=0,pivot=(0,0,58),shape_type=2,verts=((0,0,58),),radius=44)])
    write_model(spec)
    # The two crossing afterimages use the posed VRM mesh and no unit handles.
    ghost = dict(name="SwordEcho",bounds_radius=425,sequences=[("Birth",0,570,True),("Death",580,710,True)],
                 bones=[{k:v for k,v in b.items() if k not in ("rot","trn","scl")} for b in bones],
                 textures=tx,materials=[dict(material(m["tex_id"],"Blend")) for m in mats],
                 geosets=geo,geoset_anims=[dict(geoset_id=i,alpha=[(0,0),(55,.92),(210,.79),(420,0),(710,0)])
                                          for i in range(len(geo))])
    ghost["bones"][0].update(trn=[(0,-298,0,30),(165,-85,0,6),(365,240,0,30)],rot=[(0,0,19,-44),(270,0,5,48)])
    ghost["bones"][8]["rot"] = [(0,-18,-22,-40),(180,-12,-28,20),(345,0,0,57)]
    for idx in (1,2,3,4,5,6,7,9,10,11,12,13,14):
        for track in ("rot","trn"):
            keys = [(t-8333,*v) for t,*v in bones[idx].get(track,[]) if 8333<=t<=8800]
            if keys:
                ghost["bones"][idx][track]=keys
    write_model(ghost)
    pb = [{k:v for k,v in bone.items() if k not in ("rot","trn","scl")} for bone in bones]
    pb[4]["rot"] = [(0,0,0,0),(1200,0,-2,4),(2400,0,0,0),(2600,0,0,0),(3200,0,3,-3),(3800,0,0,0)]
    cam = dict(name="PortraitCam",position=(64,-11,108),target=(1,0,104),fov=.51,near_clip=4,far_clip=500)
    port = dict(name="YeShunguang_Portrait",bounds_radius=145,sequences=[("Portrait",0,2400,False),("Portrait Talk",2600,3800,False)],
                textures=tx,materials=[{k:v for k,v in m.items() if k!="texture_keys"} for m in mats],bones=pb,geosets=body(data,True),cameras=[cam])
    write_model(port)
    images = {path:art.decode_blp1_to_rgba(RES/path.replace("\\","/")) for path in tx}
    close = codec.render_character_frame(port,images,400,(*cam["position"],*cam["target"]),size=360,perspective_fov=cam["fov"])
    icon("BTNYeShunguang",close)
    sheet = Image.new("RGB",(1440,360))
    for i,(t,cam) in enumerate([(650,(185,-56,80,0,0,62)),(800,(124,-155,215,0,0,60)),(28800,(155,-98,145,0,0,87))]):
        preview = dict(spec,materials=list(port["materials"]))
        if t>=18000:
            preview["materials"][3] = material(5,"Transparent")
            preview["materials"][5] = material(6)
        sheet.paste(codec.render_character_frame(preview,images,t,cam,size=360,ortho_half=104 if i==2 else 83),(i*360,0))
    sheet.paste(close,(1080,0))
    sheet.save(ART/"hero.png")


if __name__ == "__main__":
    for folder in (ART,OUT/"models",OUT/"icons",OUT/"textures"):
        folder.mkdir(parents=True,exist_ok=True)
    hero()
    import sys
    import shunguang_fx
    shunguang_fx.build(sys.modules[__name__])
    for i,key in enumerate("QWERP"):
        canvas = Image.new("RGB",(256,256),"#191527")
        pen = ImageDraw.Draw(canvas)
        tone = "#ff8466" if i<2 else "#90caff"
        def blade(x,y,w,h):
            pen.polygon([(x-w,y+12),(x,y+h),(x+w,y+12),(x,y)],fill=tone)
            pen.polygon([(x,y+4),(x,y+h-5),(x+w,y+13)],fill="#fff5dd")
            pen.line((x-w*2,y+11,x+w*2,y+11),fill="#ffde97",width=7)
            pen.line((x,y-14,x,y+12),fill="#fff4ba",width=7)
        for r in range(115,0,-1):
            a = (1-r/115)**2
            pen.ellipse((128-r,128-r,128+r,128+r),fill=(int(26+115*a),int(20+47*a),int(39+78*a)))
        if i<2:
            for j in range(i+1):
                angle=180*j+33
                for k,color in enumerate(("#9a3746",tone,"#fff7cc")):
                    pen.arc((23+k*4,32+k*4,233-k*4,224-k*4),angle,angle+152,fill=color,width=17-k*5)
            blade(128,56,18,148)
        elif i==2:
            for j in range(-2,3):
                blade(128+38*j,50+17*abs(j),9,158-33*abs(j))
        else:
            for r in (76,88,103):
                pen.arc((128-r,128-r,128+r,128+r),r*4,r*4+312,fill=tone,width=6)
            if i==3:
                blade(128,49,22,182)
            else:
                for j in range(6):
                    x,y=128+55*cos(TAU*j/6),128+55*sin(TAU*j/6)
                    pen.polygon([(x-11,y),(x,y-24),(x+11,y),(x,y+24)],fill="#ffe097")
        canvas=canvas.rotate(-35 if i<3 else 0, resample=Image.Resampling.BICUBIC, fillcolor="#191527")
        icon("BTNH012"+key if i<4 else "PASBTNH012",canvas,i==4)
