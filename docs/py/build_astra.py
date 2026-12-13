"""Generate the white dragon, editable Blender rig, portrait and celestial miracles."""
import json
import subprocess
from pathlib import Path
from math import sin,cos,pi,tau

from PIL import Image, ImageDraw
import add_astral_maiden_obj as obj
import war3_art_lib as art
from build_spire_regalia import studio
from mdx800_codec import compile_model
from astra_surface import PANELS,LEG_BOX,NAMES,BONES,world,sculpt

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT/"map/resource"
ART = ROOT/"docs/art/astra"
CACHE = ROOT/"tools/vfx_toolkit/cache/astra"
MODEL = RES/"astra/models"


def save_blp(im,path,opaque=True):
    dst = RES/path
    dst.parent.mkdir(exist_ok=True,parents=True)
    dst.write_bytes(art.encode_blp1_jpeg(im.convert("RGB" if opaque else "RGBA"),quality=95,has_alpha=not opaque))


def atlas():
    # Direct panel-to-BLP conversion for UV projection, one sampler per view.
    sheet = Image.open(ART/"Turnaround.png")
    assert sheet.size==(1774,887)
    maps = [sheet.crop(box) for box in PANELS]+[Image.open(ART/"Face.png")]
    maps.append(Image.new("RGB",(32,32),(110,72,172)))
    maps.extend(Image.open(ART/f) for f in ("Silk.png","SilverLocks.png","WingSilk.png"))
    maps.append(sheet.crop(LEG_BOX))
    for name,im in zip(NAMES,maps,strict=True):
        tex = im.resize((512,512),Image.Resampling.LANCZOS) if name!="Starlight" else im
        tex.save(CACHE/(name+".png"))
        save_blp(tex,f"astra/textures/{name}.blp")
    sky = Image.new("RGB",(256,256),"#362355")
    stars = ImageDraw.Draw(sky)
    for i in range(135):
        x,y = (i*47)%256,(i**3+17*i)%251
        stars.point((x,y),fill="#d4c8fa")
    save_blp(sky,"astra/textures/Night.blp")

SEQS = [("Stand",0,3000,False),("Walk",3200,4600,False,306),("Attack",4800,5800,True),
        ("Spell",6000,7700,True),("Spell Channel",8000,9700,True),
        ("Death",10000,11400,True),("Decay",11600,13000,True)]


def rig(tail, sequences):
    parents = [None,0,1,2,3,4,3,6,3,8,1,10,1,12,3,3,1,5,1,18,19,20,21]
    pivots = [(0,0,0)]+[world(*p) for p in [
        (0,0,342),(0,0,303),(0,0,260),(0,0,158),(-52,0,162),
        (0,53,201),(0,81,299),(0,-53,201),(0,-81,299),
        (0,30,431),(0,19,559),(0,-30,431),(0,-19,559),
        (-36,38,220),(-36,-38,220),(0,0,431),(-86,0,295)]]+tail
    bones = [dict(name=n,pivot=p,rot=[]) for n,p in zip(BONES,pivots)]
    for b,parent in zip(bones,parents):
        if parent is not None:
            b["parent"] = parent
    bones[0]["trn"] = []
    for name,start,end,*_ in sequences:
        walk = name == "Walk"
        cast = name in ("Spell","Spell Channel","Attack")
        full = name == "Spell Channel"
        for k in range(13):
            f = k/12
            t = round(start+(end-start)*f)
            a = tau*f
            # Anticipation -> wrist releases at 0.5s -> wing beats and eases back.
            lift = sin(pi*f)**2 if cast else 0
            reach = (sin(pi*min(1,f*1.65))**2+.55*lift) if cast else 0
            fall = (1-cos(pi*f))/2 if name=="Death" else float(name=="Decay")
            def rot(i,x=0,y=0,z=0):
                bones[i]["rot"].append((t,x,y,z))
            height = (0 if name.startswith("Portrait") else 3*sin(a))+lift*(23 if full else 12) - 22*fall
            bones[0]["trn"].append((t,0,0,height-80*(f if name=="Decay" else 0)))
            rot(0,y=-75*fall)
            # In a bust shot, full-body lateral sway carries the horns outside
            # the studio's inset 4:5 guide. Preserve the head turn and breathing.
            sway = .25 if name.startswith("Portrait") else 1
            rot(1,2*sin(a)*sway,6*walk,3*cos(a))
            rot(2,1.5*cos(a)*sway,-2*sin(a)-5*lift,7*reach)
            rot(3,1.5*sin(a)*sway,-5*reach,-14*lift*(not full))
            rot(4,2*cos(a),-3-3*sin(a-.4)+10*lift,5*sin(a)+8*reach)
            rot(5,5*sin(a-.6),2+5*walk+3*cos(a)-4*lift)
            rot(16,4*sin(a-1),5*walk+3*sin(a-.6)+6*lift)
            rot(17,8*sin(a-1.2),6*cos(a-1),4*sin(a))
            for side,arm,leg,wing in [(1,6,10,14),(-1,8,12,15)]:
                hand = reach*(1 if full or side==-1 else .36)
                rot(arm,side*(2+3*sin(a)+hand*(30 if full else 10)),
                    -6+walk*15-58*hand+3*cos(a),side*10*hand)
                rot(arm+1,side*(-2+3*cos(a-.3)), -8-26*hand-6*lift+4*sin(a-.5))
                rot(leg,side*1.5,side*(4+5*walk)*sin(a-.3)-5*lift+5*walk)
                rot(leg+1,y=3+(2+walk*6)*(1+side*sin(a-.9))+8*lift)
                rot(wing,side*(2+sin(a-.4)*(23 if walk else 9)+38*lift),
                    5*cos(a),side*(4+11*sin(a)+14*lift-13*walk))
            for j in range(5):
                rot(18+j,2*sin(a-j*.63),4*cos(a-.7*j)+lift*2,6*sin(a-.76*j))
    return bones


def build(portrait):
    name = "AstraDragon"+("_Portrait" if portrait else "")
    gs,tail = sculpt()
    seqs = [("Portrait",0,3000,False),("Portrait Talk",3300,5300,False)] if portrait else SEQS
    bones = rig(tail,seqs)
    mats = [dict(tex_id=i,filter_mode="AddAlpha" if i==4 else "None",unshaded=True,
                 two_sided=True,no_depth_set=(i==4),alpha=.32 if i==4 else 1) for i in range(len(NAMES)+1)]
    tex = ["astra\\textures\\"+n+".blp" for n in NAMES+["Night"]]
    if portrait:
        # Crop below bust, preserve original skin groups and compact unused vertices in codec.
        for g in gs:
            v,faces,uv = g["geo"]
            pairs = [(f,u) for f,u in zip(faces,uv) if max(v[i][2] for i in f)>79]
            g["geo"] = (v,[p[0] for p in pairs],[p[1] for p in pairs])
        gs = [g for g in gs if g["geo"][1]]
        gs.append(dict(geo=([(-66,-120,0),(-66,120,0),(-66,120,210),(-66,-120,210)],
                            [(0,1,2,3)],[[(0,1),(1,1),(1,0),(0,0)]]),bone_id=0,material_id=len(NAMES)))
    spec = dict(name=name,bounds_radius=180,sequences=seqs,bones=bones,geosets=gs,
                textures=tex if portrait else tex[:-1],materials=mats if portrait else mats[:-1])
    if portrait:
        spec["cameras"] = [dict(name="PortraitCam",position=(78,-6,110),target=(0,0,106),
                                fov=.62,near_clip=3,far_clip=500)]
    else:
        spec["attachments"] = [dict(name=key+" Ref",parent=i,pivot=p) for key,i,p in [
            ("Origin",0,(0,0,0)),("Chest",3,(4,0,84)),("Head",4,(4,0,107)),
            ("Weapon",9,(0,-20,59)),("Overhead",4,(0,0,130))]]
        spec["collisions"] = [dict(name="Body",parent=0,pivot=(0,0,63),shape_type=2,
                                   verts=((0,0,63),),radius=45)]
        spec["geoset_anims"] = [dict(geoset_id=i,alpha=[(0,1),(11600,1),(13000,0)]) for i in range(len(gs))]
    if not portrait:
        (CACHE/"rig.json").write_text(json.dumps(spec),encoding="utf-8")
    save(spec)


def save(spec):
    _,raw = compile_model(spec)
    path = MODEL / (spec["name"]+".mdx")
    path.write_bytes(raw)
    tris = sum(len(f)-2 for g in spec["geosets"] for f in g["geo"][1])
    print(path.name, tris, "triangles,",len(raw),"bytes")


def preview():
    cache = studio.BlpCache(RES)
    tile = 486
    sheet = Image.new("RGB",(3*tile,2*tile+84),"#171329")
    draw = ImageDraw.Draw(sheet)
    views = [
        ("正面","Stand",0,((920,0,65),(0,0,62),8.9)),
        ("侧面","Stand",0,((0,920,65),(-16,0,62),8.9)),
        ("背面","Stand",0,((-920,0,65),(0,0,62),8.9)),
        ("巡游","Walk",.37,((150,-108,275),(0,0,60),31)),
        ("群星降临","Spell Channel",.4,((310,-125,128),(0,0,78),28)),
        ("头像","Portrait",.02,None)]
    for i,(label,key,t,cam) in enumerate(views):
        m = studio.parse_mdx_file(MODEL/("AstraDragon.mdx" if cam else "AstraDragon_Portrait.mdx"),RES)
        if cam:
            m["cameras"] = [dict(position=cam[0],target=cam[1],fovDeg=cam[2],nearClip=2,farClip=2500)]
        seq = next(s for s in m["seqs"] if s["name"]==key)
        a,b = seq["start"],seq["end"]
        im = studio.render_model_frame(m,cache,a+(b-a)*t,seq_range=(a,b),width=tile*2,height=tile*2,
                                       ground="slate",camera_preset="cams")
        x,y = i%3*tile,i//3*(tile+42)
        sheet.paste(im.resize((tile,tile),Image.Resampling.LANCZOS),(x,y))
        draw.text((x+18,y+tile+6),label,font=studio._load_font(21),fill="#eadeff")
        if not cam:
            icon = im.convert("RGB").resize((64,64),Image.Resampling.LANCZOS)
            save_blp(icon,"astra/icons/BTNAstraDragon.blp",opaque=True)
            save_blp(art.make_disabled_icon(icon),"ReplaceableTextures/CommandButtonsDisabled/DISBTNAstraDragon.blp",opaque=True)
    sheet.save(ART/"Astra.png")


def unit():
    version,tables = obj.parse_w3u(obj.W3U_PATH.read_bytes())
    mods = []
    for field,value in dict(unam="群星大人·阿斯特拉",umdl=r"astra\models\AstraDragon.mdx",
                            uico=r"astra\icons\BTNAstraDragon.blp",uabi="Aloc,Avul",umvt="fly",
                            umvh=58.,umvf=58.,usca=1.23,ucol=0.,uaen=0,umvs=306,ufoo=0,
                            usid=0,usin=0,ushu="",usnd="",uble=0.22).items():
        kind = 2 if field in ("umvh","umvf","ucol") else {str:3,float:1,int:0}[type(value)]
        obj.set_u_mod(mods,field,value,vt=kind)
    tables[1][:] = [u for u in tables[1] if u["cust"]!="nAst"]
    tables[1].append(dict(orig="hfoo",cust="nAst",mods=mods))
    obj.W3U_PATH.write_bytes(obj.encode_w3u(version,tables))


if __name__ == "__main__":
    ART.mkdir(exist_ok=True,parents=True)
    MODEL.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(parents=True,exist_ok=True)
    atlas()
    for portrait in (False,True):
        build(portrait)
    import astra_fx
    astra_fx.build(save,save_blp)
    preview()
    unit()
    subprocess.run([art.find_blender(),"--background","--python-exit-code","1","--python",
                    Path(__file__).with_name("astra_blender.py"),"--",CACHE,ART/"Astra.blend"],check=True)