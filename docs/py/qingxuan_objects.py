"""Sync only H008's four active commands and A050. Keep all original orders and ranks."""
import math
import subprocess

from PIL import Image, ImageDraw, ImageFilter
import numpy as np


def glyph(slot):
    # Native card artwork at 4x resolution, with separate blade bevels.
    v,u = np.mgrid[-32:32:256j,-32:32:256j]
    a,r = np.arctan2(v,u),np.hypot(u,v)
    ink = [6,13,32] + (np.exp(-r**2/510)*(.6+.27*np.cos(10*a+r*.14)**8))[...,None]*[12,147,157]
    img = Image.fromarray(ink.astype("uint8"))
    layer = Image.new("RGBA",img.size)
    d = ImageDraw.Draw(layer)
    ivory,cyan,gold,green,navy = "#fffde8","#7affed","#ffbe54","#0f9dc2","#102443"

    def poly(points, color):
        d.polygon([(128+4*x,128+4*y) for x,y in points],color)

    def blade(x,y,ang,size,accent):
        s,c = math.sin(ang),math.cos(ang)
        def form(pts,color):
            poly([(x+size*(c*a-s*b),y+size*(s*a+c*b)) for a,b in pts],color)
        form([(-16,-1.6),(-5,-1.6),(-5,1.6),(-16,1.6)],gold)
        form([(-7,-4),(18,-2),(27,0),(18,2),(-7,4)],ivory)
        form([(-6,-1),(25,0),(18,2),(-6,4)],accent)
        form([(-8,-2),(-8,-7),(-1,-10),(-5,-4),(-3,0),(-5,4),(-1,10),(-8,7),(-8,2)],gold)
        form([(-13,0),(-7,-4),(-2,0),(-7,4)],navy)
        form([(-10,0),(-7,-2),(-4,0),(-7,2)],cyan)

    def arc(x,y,start,span,radius,width,color):
        points=[]
        for side in (1,-1):
            for i in range(71):
                t = i/70 if side == 1 else 1-i/70
                angle = start + span*t
                distance = radius + side*width*math.sin(t*math.pi)
                points.append((x+distance*math.cos(angle),y+distance*math.sin(angle)))
        poly(points,color)

    if slot=="p":
        blade(-8,5,-1.89,1,cyan)
        blade(8,5,-1.25,1,gold)
        arc(0,-3,.27,2.6,19,1.9,ivory)
    elif slot=="q":
        arc(-5,-1,-2.01,3.71,22,5,cyan)
        arc(-5,-1,-1.7,3.1,25,1.9,ivory)
        blade(-7,5,-.78,1.05,green)
    elif slot=="w":
        for i,col in enumerate((cyan,"#ff7738")):
            arc(0,0,i*math.pi,2.9,22,2.2,gold if i else green)
            arc(0,(-1)**i*5,i*math.pi-.36,3.68,13,4.3,col)
            arc(0,(-1)**i*5,i*math.pi-.33,3.6,15,1.35,ivory)
    elif slot=="e":
        for i in range(5):
            t = i*math.tau/5
            arc(0,0,t,1.18,23,2.4,cyan)
        poly([(0,-19),(13,-12),(10,6),(0,19),(-10,6),(-13,-12)],gold)
        poly([(0,-14),(9,-10),(6,5),(0,14),(-6,5),(-9,-10)],navy)
        poly([(0,-12),(4,-3),(0,9),(-4,-3)],ivory)
    else:
        for side in (-1,1):
            blade(side*16,-6,1.57+side*.23,.65,cyan)
        blade(0,-5,1.57,1.22,gold)
        arc(0,4,.29,2.55,20,1.5,cyan)
    img.paste(layer.filter(ImageFilter.GaussianBlur(8)),mask=layer.getchannel("A").filter(ImageFilter.GaussianBlur(8)))
    img.paste(layer,mask=layer.getchannel("A"))
    return img.resize((64,64),Image.Resampling.LANCZOS)


def sync():
    from build_spire_regalia import kits,button,RES,ROOT
    from add_astral_maiden_obj import W3A_PATH,w3a_lib
    version,tables = w3a_lib.parse_w3a(W3A_PATH.read_bytes())
    commands = {e["cust"]:{m[0]:m for m in e["mods"]} for e in tables[1]}
    def update(key,name,tip,slot,art):
        mods=commands[key]
        mods["anam"][4] = name
        hotkey = slot.upper() if slot!="p" else "天赋"
        mods["atp1"][4] = f"{name} [|cffffd880{hotkey}|r]"
        mods["aub1"][4] = tip
        assert mods["aart"][4]==art
        button(RES/art,glyph(slot))
    for hero,_,slot,aid,art,name,tip,cd,mp,reach,_,radius,anim in kits():
        if hero!="H008":
            continue
        mods=commands[aid]
        assert float(reach)==mods["aran"][4] and float(radius)==mods["aare"][4]
        assert abs(float(cd)-mods["acdn"][4])<.0001 and int(mp)==mods["amcs"][4]
        assert mods["aani"][4]==anim.replace(" ",",")
        update(aid,name,tip+f"|n|n|cff8fcaff法力 {mp}    冷却 {float(cd):g} 秒|r",slot,art)
    src = "local p=dofile('scripts/config/spire_balance_cfg.lua').heroes.H008.flyingSwords;print(p.id,p.name,p.tip)"
    key,name,tip=subprocess.check_output(["lua","-e",src],cwd=ROOT,encoding="utf8").strip().split("\t")
    update(key,name,tip,"p",r"swordimmortal\icons\PASBTNSwordImmortalPassive.blp")
    raw=w3a_lib.encode_w3a(version,tables)
    assert w3a_lib.encode_w3a(*w3a_lib.parse_w3a(raw))==raw
    W3A_PATH.write_bytes(raw)


if __name__=="__main__":
    sync()
