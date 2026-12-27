"""Rebuild the eight hero kits and the ascended form from the existing rigged models."""
import math
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageColor
from war3_art_lib import encode_blp1_paletted
from add_astral_maiden_obj import ROOT, W3U_PATH, W3A_PATH, parse_w3u, encode_w3u, set_u_mod, w3a_lib

RES = ROOT / "map/resource"
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))
import render_preview as studio

def enamel():
    swatches = "292339 ffc16a fff5c4 e63743 ff712b 2366ac 139a73 38dbbd 6661ec 18ade7 ffb77d d4eafe 54262c 663748 323665 3b5355".split()
    im = Image.new("RGB", (256, 64))
    draw = ImageDraw.Draw(im)
    for i, hexcode in enumerate(swatches):
        for y in range(64):
            c = ImageColor.getrgb("#"+hexcode)
            u = y/63
            shine = math.exp(-((u-.22)/.09)**2)
            rgb = tuple(min(255, int(v*(1.12-.74*u)+shine*68)) for v in c)
            draw.line((16*i,y,16*i+15,y), fill=rgb)
    (RES/"common/textures/CourtEnamel.blp").write_bytes(encode_blp1_paletted(im.convert("RGBA")))
    subprocess.run(["node", str(Path(__file__).with_name("spire_regalia.cjs"))], check=True)


# Pull the actual hotkeys, tips and combo rules from Lua. Do not maintain a second skill list.
def kits():
    src = r'''
local cfg = dofile('scripts/config/spire_balance_cfg.lua')
for _, id in ipairs(cfg.heroOrder) do
    local h = cfg.heroes[id]
    local c = h.combo
    for _, k in ipairs({'q','w','e','r','d'}) do
        local s = h.skills[k]
        if s then
            local tip = s.tip
            if k == c.opener or k == c.finisher then
                tip = tip .. '|n|n|cffffd880' .. c.name .. '  ' .. c.opener:upper() .. ' → ' ..
                    c.finisher:upper() .. '|r  ' .. cfg.comboWindow .. (c.freeAim and ' 秒内，' or ' 秒内命中同一敌人，') .. c.tip .. '。'
            end
            print(id, h.icon, k, s.id, s.icon, s.name, tip, s.cd, s.mp or 0, s.castRange, s.dragonRange or s.castRange, s.radius or 0, s.animation)
        end
    end
end'''
    result = subprocess.run(["lua", "-"], cwd=ROOT, input=src, encoding="utf8", capture_output=True, check=True)
    return [row.split("\t") for row in result.stdout.splitlines()]

# Vector sigils, rasterized at 4x for the native 64-pixel command card.
COLORS = {"H001":"ff553a","H004":"ffb74e","H005":"ff7821","H007":"37dfb7",
          "H008":"52efd6","H009":"9987ff","H010":"369dff","H011":"ffcb77"}
GLYPHS = {"H001":"slash quake drop cleave","H004":"shield tower roar sun",
          "H005":"flame meteor scales volcano wings","H007":"bolt volley feather comet",
          "H008":"rain twin bud lotus","H009":"prism spiral wing star",
          "H010":"jet whirlpool fluke whale","H011":"crescent lift lance moon"}

def glyph(hero, slot):
    if hero == "H008":
        from qingxuan_objects import glyph as lotus_glyph
        return lotus_glyph(slot)
    from PIL import ImageFilter
    import numpy as np
    color = np.array(ImageColor.getrgb("#"+COLORS[hero]))
    y,x = np.mgrid[0:256,0:256]/4-32
    a, r = np.arctan2(y,x), np.hypot(y,x)
    rays = np.maximum(0,np.cos(12*a+.11*r))**14
    power = np.exp(-r*r/480)*(.48+.28*rays)+.14*np.exp(-((r-23)/1.2)**2)
    im=Image.fromarray((np.array([7,12,26])+power[...,None]*color).astype('uint8'))
    layer=Image.new("RGBA",im.size)
    draw=ImageDraw.Draw(layer)
    white=(255,250,222)
    gold=(255,191,91)
    core=tuple(int(v) for v in color)
    def poly(points,fill):
        draw.polygon([(round(128+4*x),round(128+4*y)) for x,y in points],fill)
    def lance(a,length,width,offset=0,start=0,fill=white):
        def p(t,s):
            return (t*math.cos(a)-s*math.sin(a),t*math.sin(a)+s*math.cos(a))
        poly([p(start,offset),p(.6*length,offset-width),p(length,offset),p(.6*length,offset+width)],fill)
        poly([p(start,offset),p(.6*length,offset+width),p(length,offset)],core)
    def arc(radius,theta,span,width,fill=white,cx=0,cy=0):
        pts=[]
        for i in range(81):
            t=i/80
            a=theta+t*span
            def point(r):
                return (cx+r*math.cos(a),cy+r*math.sin(a))
            pts.append((point(radius),point(radius-width*math.sin(t*math.pi)**.7)))
        poly([p[0] for p in pts]+[p[1] for p in reversed(pts)],fill)
    def star(n,r,w,rotate=0):
        for j in range(n):
            lance(math.tau*j/n+rotate,r if j%2==0 else r*.68,w,fill=white if j%2==0 else gold)
    def shield(x,y,w,h):
        for z,c in [(1,white),(.83,core),(.66,(16,30,52))]:
            poly([(x+u*w*z,y+v*h*z) for u,v in [(0,-1),(1,-.6),(.82,.35),(0,1),(-.82,.35),(-1,-.6)]],c)
    shape=GLYPHS[hero].split()["qwerd".index(slot)]
    if shape in ("jet","whirlpool","fluke","whale"):
        def pearl(x,y,r,fill):
            draw.ellipse((128+4*(x-r),128+4*(y-r),128+4*(x+r),128+4*(y+r)),fill)
        ice=(141,226,255)
        navy=(22,49,105)
        if shape=="jet":
            lance(-.76,30,6,0,-30)
            arc(22,1.6,2.8,3,ice)
            arc(22,-1,2.4,3,ice)
            for x,y in [(-4,-9),(9,5),(-16,0)]:
                pearl(x,y,3,ice)
                pearl(x,y,1.8,core)
        elif shape=="whirlpool":
            for i in range(3):
                a=math.tau*i/3
                arc(18,a-1.6,2.8,6,ice,7*math.cos(a),7*math.sin(a))
            star(4,10,3,.78)
        elif shape=="fluke":
            for side in [-1,1]:
                poly([(side*x,y) for x,y in [(0,13),(2,-6),(8,-13),(22,-17),(19,-7),(14,-2),(5,2)]],white)
                poly([(side*x,y) for x,y in [(0,12),(4,-5),(18,-14),(12,-4),(4,1)]],core)
            arc(21,-.48,4.1,5,ice)
        else:
            pearl(-5,2,14,white)
            pearl(-5,0,12,core)
            poly([(0,8),(12,4),(11,-9),(18,-5),(25,-6),(21,3),(15,6),(6,13)],ice)
            pearl(-11,1,2.4,navy)
            for x,y in [(-12,-16),(-5,-20),(2,-16)]: pearl(x,y,2.3,white)
            arc(23,0,3.25,3,ice)
        poly([(13,17),(17,12),(21,17),(17,22)],gold)
    elif shape in ("slash","cleave","crescent","twin","moon"):
        arc(24,-1.1,3.95,9)
        arc(19,-1.4,3.3,4,core)
        if shape in ("twin","moon"): arc(23,2.1,2.95,6,gold)
        if shape in ("slash","twin","cleave"): lance(-.84,28,4,0,-28)
        if shape in ("moon","cleave"): star(8,13,2)
        if shape=="crescent": lance(-1.5,17,3,-9,-11)
    elif shape in ("volley","rain","meteor","comet","bolt","lance"):
        heading={"rain":1.57,"volley":2,"meteor":2.32,"comet":2.1,"bolt":-.7,"lance":.72}[shape]
        for j in [-1,1,0]:
            if shape in ("bolt","lance") and j: continue
            lance(heading,25-10*abs(j),5 if not j else 2.5,j*11,-26,white if not j else core)
        if shape in ("bolt","lance"):
            for j in [-1,1]:lance(heading+j*.52,22,2.5,0,6,gold)
            arc(16,heading+1,4,3)
        if shape in ("meteor","comet"):arc(19,.12,3.4,6,gold)
        if shape in ("comet","rain"):star(6,13,2)
    elif shape in ("shield","tower","scales","drop"):
        if shape=='drop':
            arc(18,-.5,4.2,7,white,0,5)
            lance(-1.57,25,9,0,13)
        else:
            shield(0,0,20,23)
            if shape=='tower':
                for j in [-1,0,1]:lance(-1.57,17-5*abs(j),3,j*7,-9)
            elif shape=='shield':star(4,13,3)
            else:shield(0,-2,10,10)
    elif shape in ("feather","wing","wings","fin","lift"):
        for side in ([-1,1] if shape not in ("feather","wing") else [1]):
            for i in range(5):
                lance(-1.57+side*(.59+i*.24),28-i*2,3,side*3,-8,white if i%2==0 else core)
        if shape=="lift":lance(-1.57,27,4,0,-19)
        if shape in ("fin","wing"):arc(20,0,3.8,5)
        if shape=="feather":lance(-.89,27,3,0,-28)
    elif shape in ("vortex","spiral","tide","wave","roar"):
        n={"vortex":3,"spiral":4,"tide":5,"wave":2,"roar":6}[shape]
        for i in range(n):
            ang=math.tau*i/n
            arc(18,ang-1.6,2.4,6,white if i%2==0 else core,7*math.cos(ang),7*math.sin(ang))
        star(4 if n<5 else 8,11,2)
    elif shape in ("lotus","bud","volcano","flame"):
        count={"lotus":9,"bud":5,"volcano":7,"flame":3}[shape]
        for i in range(count):
            a=-math.pi/2+(i-count//2)*2.9/count
            lance(a,26,4,0,-12,white if i%2==0 else gold)
        arc(20,.26,2.6,5,core)
        if shape in ("lotus","volcano"):arc(25,.3,2.5,3)
    else:
        n={"star":8,"sun":12,"prism":4,"quake":7}[shape]
        star(n,26,4,0 if n!=4 else .78)
        if shape in ("sun","prism"):arc(18,0,math.tau,4,gold)
        if shape=="quake":lance(1.57,17,6,0,-26)
    aura=layer.getchannel("A").filter(ImageFilter.GaussianBlur(12))
    im=Image.composite(Image.new("RGB",im.size,core),im,aura)
    im.paste(layer,mask=layer)
    return im.resize((64,64),Image.Resampling.LANCZOS)

def button(path, im):
    from PIL import ImageEnhance
    im=im.convert("RGB")
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,63,63), outline="#100e19",width=2)
    d.rectangle((2,2,61,61), outline="#aa8350")
    for x,y in [(3,3),(60,3),(3,60),(60,60)]:
        d.polygon([(x-2,y),(x,y-2),(x+2,y),(x,y+2)],fill="#ffe4a1")
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(encode_blp1_paletted(im.convert("RGBA")))
    disabled=RES/"ReplaceableTextures/CommandButtonsDisabled"/("DIS"+path.name)
    disabled.write_bytes(encode_blp1_paletted(ImageEnhance.Brightness(im).enhance(.43).convert("RGBA")))
    return im

def build():
    enamel()
    rows=[row for row in kits() if row[0] in COLORS and row[0] != "H011"]  # H011/H012 has its own builder and icons.
    cache=studio.BlpCache(RES)
    units={row[0]:row[1] for row in rows}
    units["H006"]=r"dragonknight\icons\BTNWyrmAscendantHero.blp"
    ver,tables=parse_w3u(W3U_PATH.read_bytes())
    roster={u["cust"]:u["mods"] for u in tables[1]}
    board=Image.new("RGB",(7*72,9*72),(13,18,29))
    for i,id in enumerate(sorted(units)):
        icon=units[id]
        model=icon.replace("\\icons\\BTN","\\models\\").replace("Hero.blp",".mdx")
        for key,val in [("umdl",model),("uico",icon),("ussi",icon)]:
            set_u_mod(roster[id],key,val,vt=3)
        for key,value in (("udp1",.285), ("ubs1",.36), ("ucpt",.22), ("ucbs",.26)):
            set_u_mod(roster[id],key,value,vt=1)
        if id < "H008":
            set_u_mod(roster[id],"usca",1.22 if id in ("H001","H004") else 1.15,vt=1)
        portrait=studio.parse_mdx_file(RES/model.replace(".mdx","_Portrait.mdx"),RES)
        seq=studio._pick_seq(portrait,("portrait","stand"))
        a,b=seq["start"],seq["end"]
        pic=studio.render_model_frame(portrait,cache,a+(b-a)*.25,seq_range=(a,b),width=256,height=256,
                                      ground="black",camera_preset="cams")
        board.paste(button(RES/icon,pic.resize((64,64),Image.Resampling.LANCZOS)),(4,4+72*i))
    av,at=w3a_lib.parse_w3a(W3A_PATH.read_bytes())
    abilities={e["cust"]:e["mods"] for e in at[1]}
    for hero,_,slot,aid,art,name,tip,cd,mp,reach,dragon_reach,radius,anim in rows:
        assert art == rf"common\icons\BTN{hero}{slot.upper()}.blp", art
        icon=button(RES/art,glyph(hero,slot))
        board.paste(icon,(84+72*"qwerd".index(slot),4+72*sorted(units).index(hero)))
        for cid in ([aid,"A0"+str(int(aid[1:])+6)] if hero=="H005" and slot!="d" else [aid]):
            mods=abilities[cid]
            fields={"aart":art, "anam":name, "atp1":f"{name} [|cffffd880{slot.upper()}|r]",
                    "aub1":tip+f"|n|n|cff8fcaff法力 {mp}    冷却 {float(cd):g} 秒|r"}
            native={m[0]:m[4] for m in mods}
            distance=float(reach if aid==cid else dragon_reach)
            assert (distance==0)==(native["Ncl2"]==0),cid
            # Directional casts have no circular reticle. Keep other ANcl flags intact.
            area=0 if cid in ("A035","A055","A060","A058") else float(radius)
            # Keep the data radius. Local world-space guides own the visible outline.
            fields.update(aani=anim.replace(" ",","),aran=distance,aare=area,
                          Ncl3=native["Ncl3"] & ~2)
            if anim!="spell channel": fields["Ncl1"]=.20
            for mod in mods:
                if mod[0] in fields: mod[4]=fields.pop(mod[0])
            assert not fields,(cid,fields)
    for path,raw,parse in [(W3A_PATH,w3a_lib.encode_w3a(av,at),w3a_lib.parse_w3a),
                           (W3U_PATH,encode_w3u(ver,tables),parse_w3u)]:
        parse(raw)
        path.write_bytes(raw)
    out=ROOT/"docs/art/hero_update"
    out.mkdir(exist_ok=True,parents=True)
    board.save(out/"commands.png")

if __name__ == "__main__":
    build()


