"""H012 · 青溟剑主. Independent body, both forms and the crossing echo."""
import shunguang_surface as surface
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
    def compile_sheet(name, source, box):
        with Image.open(ART/source) as im:
            tile = im.crop(box) if box else im
            return texture(name,tile.resize((512,512),Image.Resampling.LANCZOS),True)
    def panel(name, index, silver=False):
        return compile_sheet(name,"Silver.png" if silver else "Turnaround.png",surface.PANELS[index])
    return [compile_sheet("Amber","Face.png",None),panel("Profile",0),panel("Silk",1),
            panel("Chestnut",2),atlas(),panel("Snow",2,True),atlas(True),
            panel("MoonSilkBack",1,True),panel("FrostProfile",0,True),
            panel("Fringe",3),panel("FrostFringe",3,True),
            compile_sheet("CloudMark","CloudMark.png",None),
            compile_sheet("BrocadePanels","BrocadePanels.png",None),
            compile_sheet("Ornaments","Ornaments.png",None),
            compile_sheet("FrostPlume","Silver.png",(1356,255,1494,573))]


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


def costume(bones):
    geo = surface.sculpt(len(bones))
    sword = Mesh()
    instance(sword,"Edict",lambda x,y,z:(81-93*z,-25+96*y,65+93*x-(81-93*z)*.18),
             (3,7,6,2,0,1,4,7))
    geo.append(ani(21,4,sword))
    # Central hair tie reflects the colour of each form.
    knot = Mesh()
    knot.silk([(-9,0,109,0,.1),(-11,0,106,1.5,.6),(-10,0,104,0,.1)],0)
    geo.append(ani(4,5,knot))
    return geo


def skeleton():
    pivots = [(0,0,862),(0,0,337),(0,0,287),(0,0,245),(0,0,151),
              (-42,0,154),(0,54,192),(10,101,281),(0,-54,192),(10,-101,281),
              (0,42,368),(6,44,565),(0,-42,368),(6,-44,565),(-44,0,357),
              (-90,0,310),(-149,20,493),(-151,70,659),(62,0,409),
              (-24,121,265),(-24,-121,265),(45,-173,393),(0,77,792),(0,-77,792)]
    names = ("Root Hips Spine Chest Head HairFlow UpperArmL LowerArmL UpperArmR LowerArmR "
             "UpperLegL LowerLegL UpperLegR LowerLegR Plume Locks PlumeMid PlumeTip Hem RibbonL RibbonR WristR AnkleL AnkleR").split()
    parents = [None,0,1,2,3,4,3,6,3,8,1,10,1,12,1,5,14,16,1,6,8,9,11,13]
    bones = [dict(name=name,pivot=surface.world(*point),rot=[]) for name,point in zip(names,pivots)]
    for bone,parent in zip(bones,parents):
        if parent is not None:
            bone["parent"] = parent
    return bones


def hero():
    from shunguang_motion import animate, OFFSET
    bones = skeleton()
    seq = animate(bones)
    tx = hero_textures()
    def switch(base, alternate):
        return [(t,alternate if start>=OFFSET else base) for _,start,end,*_ in seq for t in (start,end)]
    mats = [material(0),material(1,texture_keys=switch(1,8)),material(2,texture_keys=switch(2,7)),
            material(3,texture_keys=switch(3,5)),material(4),material(4,texture_keys=switch(4,6)),
            material(9,texture_keys=switch(9,10)),material(11),material(12),
            material(13),material(13,texture_keys=switch(13,14))]
    geo = costume(bones)
    spec = dict(name="YeShunguang",bounds_radius=175,sequences=seq,textures=tx,materials=mats,bones=bones,
                geosets=geo,geoset_anims=[dict(geoset_id=i,alpha=[(base+t,a) for base in (0,OFFSET)
                    for t,a in ((0,1),(14000,1),(15800,0),(16000,1),(16600,0),(16800,1),(19700,1))])
                    for i in range(len(geo))],
                attachments=[dict(name=n+" Ref",parent=b,pivot=p) for n,b,p in [
                    ("Origin",0,(0,0,0)),("Chest",3,(2,0,82)),("Head",4,(3,0,106)),("Overhead",4,(0,0,127)),
                    ("Weapon",21,(7,-25,63)),("Hand Left",7,(0,25,65)),("Hand Right",21,(0,-25,65))]],
                collisions=[dict(name="CollisionSphere",parent=0,pivot=(0,0,58),shape_type=2,verts=((0,0,58),),radius=44)])
    write_model(spec)
    # The two crossing afterimages share the new mesh and use no unit handles.
    ghost = dict(name="SwordEcho",bounds_radius=425,sequences=[("Birth",0,570,True),("Death",580,710,True)],
                 bones=[{k:v for k,v in b.items() if k not in ("rot","trn","scl")} for b in bones],
                 textures=tx,materials=[dict(material(m["tex_id"],"Blend")) for m in mats],
                 geosets=geo,geoset_anims=[dict(geoset_id=i,alpha=[(0,0),(55,.92),(210,.79),(420,0),(710,0)])
                                          for i in range(len(geo))])
    ghost["bones"][0].update(trn=[(0,-298,0,30),(165,-85,0,6),(365,240,0,30)],rot=[(0,0,19,-44),(270,0,5,48)])
    # Echo age zero coincides with the player reaching the destination.
    for idx in range(1,len(bones)):
        for track in ("rot","trn"):
            keys = [(t-8553,*v) for t,*v in bones[idx].get(track,[]) if 8553<=t<=9123]
            if keys:
                ghost["bones"][idx][track]=keys
    write_model(ghost)
    pb = [{k:v for k,v in bone.items() if k not in ("rot","trn","scl")} for bone in bones]
    pb[4]["rot"] = [(0,0,0,0),(1200,0,-2,4),(2400,0,0,0),(2600,0,0,0),(3200,0,3,-3),(3800,0,0,0)]
    cam = dict(name="PortraitCam",position=(91,-5,109),target=(1,0,103),fov=.61,near_clip=4,far_clip=500)
    bust = []
    for g in geo[:-2]:
        verts,faces,uv = g["geo"]
        keep = [(f,u) for f,u in zip(faces,uv) if max(verts[j][2] for j in f)>63]
        if keep:
            bust.append(dict(g,geo=(verts,[f for f,u in keep],[u for f,u in keep])))
    backdrop = Mesh()
    backdrop.face([(-70,-120,0),(-70,120,0),(-70,120,220),(-70,-120,220)],
                  [(.01,.39),(.27,.39),(.27,.48),(.01,.48)])
    bust.append(ani(0,4,backdrop))
    port = dict(name="YeShunguang_Portrait",bounds_radius=145,sequences=[("Portrait",0,2400,False),("Portrait Talk",2600,3800,False)],
                textures=tx,materials=[{k:v for k,v in m.items() if k!="texture_keys"} for m in mats],
                bones=pb,geosets=bust,cameras=[cam])
    write_model(port)
    return spec


def export_blender(spec):
    cache = vrm.CACHE_DIR/"shunguang"
    cache.mkdir(exist_ok=True,parents=True)
    for key in spec["textures"]:
        path = RES/key.replace("\\","/")
        art.decode_blp1_to_rgba(path).save(cache/(path.stem+".png"))
    (cache/"rig.json").write_text(json.dumps(spec),encoding="utf-8")
    subprocess.run([str(art.find_blender()),"--background","--python-exit-code","1",
                    "--python",str(Path(__file__).with_name("astra_blender.py")),
                    "--",str(cache),str(ART/"YeShunguang.blend")],check=True)


if __name__ == "__main__":
    for folder in (ART,OUT/"models",OUT/"icons",OUT/"textures"):
        folder.mkdir(parents=True,exist_ok=True)
    import argparse
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hero-only",action="store_true",help="Keep existing QWER effects and ability icons")
    parser.add_argument("--legacy-sculpt",action="store_true",
                        help="Rebuild the old hand-sculpted body and Blender scene instead of D7RS")
    args = parser.parse_args()
    if args.legacy_sculpt:
        export_blender(hero())
        from preview_shunguang import sheet
        sheet()
    else:
        from import_d7rs_shunguang import build
        build()
    if args.hero_only:
        sys.exit(0)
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
