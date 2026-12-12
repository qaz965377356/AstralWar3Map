"""Procedural Spire interface textures. Run with python docs/py/build_spire_ui.py."""
from math import cos, sin, pi, exp
from pathlib import Path
import random

import numpy as np
from PIL import Image, ImageDraw
from war3_art_lib import encode_blp1_jpeg, encode_blp1_paletted

DEST = Path(__file__).resolve().parents[2] / "map/resource/ui"
S = 3


def save(name, img, size, flat=False):
    img = img.resize(size, Image.Resampling.LANCZOS)
    data = encode_blp1_paletted(img.convert("RGBA"), include_alpha=False) if flat else encode_blp1_jpeg(img, quality=95)
    (DEST / f"{name}.blp").write_bytes(data)


def rgb(hexcode):
    return np.array(list(bytes.fromhex(hexcode)))


def field(w, h, top, bottom, pools=()):
    y, x = np.mgrid[0:h*S, 0:w*S] / S
    col = rgb(top) + (rgb(bottom) - rgb(top)) * (y/h)[..., None]
    for cx, cy, dx, dy, amount in pools:
        col += np.exp(-(((x-cx)/dx)**2 + ((y-cy)/dy)**2))[..., None] * amount
    return Image.fromarray(np.clip(col, 0, 255).astype('uint8'))


class Ink:
    def __init__(self, img):
        self.pen = ImageDraw.Draw(img, "RGBA")

    def line(self, pts, color, thickness=1):
        self.pen.line([(round(x*S), round(y*S)) for x,y in pts], color, max(1, round(S*thickness)))

    def shape(self, pts, color):
        self.pen.polygon([(round(x*S), round(y*S)) for x,y in pts], color)

    def ring(self, x, y, r, color, thickness=1, fill=None):
        self.pen.ellipse(tuple(int(v*S) for v in (x-r,y-r,x+r,y+r)), fill, color, max(1, round(S*thickness)))

    def star(self, x, y, r, color):
        self.shape([(x+r*k*cos(a*pi/4),y+1.35*r*k*sin(a*pi/4)) for a,k in enumerate([1,.24]*4)],color)

    def dial(self, x, y, r):
        for radius,opacity in ((r,148),(r+4,89),(r*1.25,62)):
            self.ring(x,y,radius,(236,207,146,opacity),.8)
        for k in range(120):
            angle = pi*k/60
            length = 7 if k%10 == 0 else 4 if k%5 == 0 else 1.5
            self.line([(x+cos(angle)*d,y+sin(angle)*d) for d in (r+5,r+5+length)],(234,208,155,145),.75)
        for dx in (-r-4,r+4):
            self.star(x+dx,y,5,"#f6d899")

    def sky(self, w, h, count, seed):
        rng = random.Random(seed)
        for i in range(count):
            x,y = rng.random()*w,rng.random()*h
            if i%17 == 0:
                self.star(x,y,rng.uniform(1.8,3.8),(255,229,169,210))
            else:
                self.ring(x,y,rng.uniform(.22,.78), (214,237,255,rng.randint(60,200)))


def skyline():
    img = field(1088,132,"081221","27465d",[
        (770,82,365,73,[25,61,70]), (785,80,148,64,[139,99,53]),
        (420,50,159,85,[6,24,35]), (972,64,95,55,[24,27,36])])
    p = Ink(img)
    p.sky(1088,105,310,873)
    for pts in ([(320,0),(367,36),(431,20),(486,51),(552,27),(576,0)],
                [(919,0),(942,31),(986,18),(1033,44),(1088,21)]):
        p.line(pts,(213,201,154,115),.85)
        for x,y in pts:
            p.star(x,y,3.8,"#ead3a3")
    cx,cy = 785,67
    p.dial(cx,cy,53)
    p.ring(cx,cy,39,"#ffebbc",1.5,"#ffe5ab")
    p.ring(cx+5,cy-4,36,"#f2cc94",1,(91,116,136,220))
    for r in (95,122,238,302):
        p.ring(cx,cy,r,(219,203,153,67),.8)
    rng = random.Random(926)
    for layer,color in enumerate(("#557586","#3b5a70","#223d52","#13293e","#0d1b2b")):
        heights = []
        drift = [rng.uniform(-1,1) for _ in range(23)]
        for x in range(0,1091,2):
            t = x/50
            j = int(t)
            ridge = drift[j]*(1-t+j) + drift[j+1]*(t-j)
            y = 74+layer*12+19*ridge + 14*exp(-((x-cx)/116)**2)
            y += sum(a*sin(x/b+layer*2+b) for a,b in ((6,16),(3,6),(1.5,1.8)))+rng.uniform(-2,2)
            heights.append((x,y))
        p.shape(heights+[(1090,133),(0,133)],color)
        for x,y in heights:
            if layer<3 and rng.random()<.18:
                p.line([(x,y),(x+(6 if x>cx else -6),y+7)],(237,217,168,75),1)
            if layer>=3:
                v=rng.uniform(2,11)
                p.shape([(x-2,y+2),(x,y-v),(x+2,y+2)],color)
        if layer<3:
            for j in range(36):
                x,y=rng.randint(290,1030),rng.randint(78,112)
                p.line([(x,y),(x+rng.randint(15,120),y-1)],(255,241,214,37),rng.uniform(.4,1.6))
    for x,base,h,w in ((721,122,43,4),(740,120,57,6),(839,124,49,6),(804,120,78,7),
                       (763,122,72,8),(785,125,105,11),(816,126,57,6),(753,124,44,5)):
        tip = base-h
        p.shape([(x-w*1.5,base),(x-w,tip+h*.47),(x-w*1.4,tip+h*.4),(x-w*.6,tip+h*.42),
                 (x,tip),(x+w*.65,tip+h*.42),(x+w*1.4,tip+h*.4),(x+w,tip+h*.47),(x+w*1.5,base)],"#0a1829")
        p.shape([(x-w,base),(x-w*.52,tip+h*.46),(x,tip+6),(x,base)],"#294052")
        p.line([(x-w*.7,tip+h*.4),(x,tip)],"#ecc886")
        for j in range(3):
            y=tip+h*(.48+j*.15)
            p.line([(x-w*.45,y),(x-w*.45,y+4)],"#f7cb82",1.3)
    p.star(cx,18,6,"#fff9d5")
    p.shape([(651,132),(740,113),(775,107),(824,114),(912,132)],"#081422")
    a = np.asarray(img).astype(float)
    fade = np.clip((np.arange(a.shape[1])/S-102)/440,0,1)[None,:,None]
    a = a*(.27+.73*fade) + [8,13,22]*(1-fade)
    save("skyline",Image.fromarray(a.astype('uint8')),(512,128))


def inlays():
    img = field(960,56,"1b3043","102131",[(480,70,300,69,[15,24,27])])
    p = Ink(img)
    p.sky(960,56,51,76)
    for x,d in ((110,1),(850,-1)):
        for r in (35,39,54):
            p.ring(x,28,r,(229,193,130,56),.8)
        p.line([(x-66,28),(x+66,28)],(231,202,145,130))
        p.star(x,28,9,"#e7c98f")
        p.star(x+d*65,28,2.5,"#e7c98f")
    save("fill_header",img,(512,64))
    for over in (False,True):
        img=field(296,360,"1e3448" if not over else "305168","0c1726",
                  [(148,78,98,83,[25,36,39]),(148,355,135,55,[8,12,18])])
        p=Ink(img)
        p.sky(296,154,76,394)
        p.dial(148,74,58)
        for r in (118,136,168):
            p.ring(148,1,r,(211,192,142,54),.7)
        for x,d in ((8,1),(288,-1)):
            p.line([(x,350),(x,10),(x+d*30,10)],(224,203,159,96),.8)
            p.line([(x,320),(x,350),(x+d*32,350)],"#8d7b60")
            p.line([(x+d*35,337),(148-d*11,337)],(225,193,131,139))
            p.line([(x+d*48,177),(148-d*10,177)],(224,203,159,120))
        for y in (177,337):
            p.star(148,y,5,"#ddbf84")
        save("oracle_hover" if over else "oracle",img,(256,512))


def crests():
    # Two original class emblems for portraits that previously depended on MPQ art.
    for ranger in (True, False):
        tone = [8,74,64] if ranger else [29,55,113]
        img = field(96,96,"081523","10101a",[(48,45,34,40,tone)])
        p = Ink(img)
        p.sky(96,96,80,392)
        p.ring(48,48,37,(234,200,128,112))
        for i in (1,5):
            p.pen.rectangle((i*S,i*S,(96-i)*S,(96-i)*S),outline="#dcb475" if i==1 else "#82644b",width=S*2)
        for x in (6,90):
            for y in (6,90):
                p.star(x,y,4,"#ffdea2")
        if ranger:
            p.line([(12,28),(27,74),(73,85)],"#f2cf8e",1)
            for flip in (0,1):
                def reflect(pts):
                    return [(96-y,96-x) for x,y in pts] if flip else pts
                p.shape(reflect([(11,24),(30,32),(50,31),(63,48),(50,43),(39,39),(27,38)]),"#f9cd76")
                p.shape(reflect([(19,30),(32,34),(50,34),(60,46),(44,37)]),"#956135")
                for i in range(3):
                    p.shape(reflect([(18+i*6,59-i*6),(20+i*6,71-i*6),(27+i*6,65-i*6)]),"#72efcf")
            p.line([(18,78),(76,20)],"#f5fff5",3)
            p.shape([(81,15),(72,41),(68,29),(55,25)],"#95ffdb")
            p.shape([(81,15),(68,29),(55,25)],"#ffffff")
            p.star(47,49,5,"#fffbc9")
        else:
            for k in (1,-1):
                for i in range(3):
                    p.shape([(48+15*k,38+i*8),(48+(36-3*i)*k,22+i*11),
                             (48+30*k,39+i*8),(48+18*k,54+i*5)],"#f4dfad")
            for scale,color in ((1,"#ffe3a0"),(.91,"#8f602e"),(.82,"#7bcff9"),(.73,"#233f77")):
                p.shape([(48+x*scale,47+y*scale) for x,y in
                         ((0,-33),(25,-20),(21,8),(15,19),(0,34),(-15,19),(-21,8),(-25,-20))],color)
            p.shape([(48,24),(64,34),(60,55),(48,69)],"#162750")
            p.shape([(48,24),(52,42),(63,45),(52,48),(48,65),(44,48),(33,45),(44,42)],"#ffdd82")
            p.star(48,45,9,"#ffffff")
        save("wind_crest" if ranger else "aegis_crest",img,(64,64))


def console():
    # Faceted resource counter on the dark mechanism strip.
    gem = Image.new("RGB", (32*S,32*S), "#0b1620")
    p = Ink(gem)
    p.shape([(16,0),(31,16),(16,32),(1,16)],"#dcb678")
    p.shape([(16,4),(27,16),(16,28),(5,16)],"#52b4c9")
    p.shape([(16,4),(16,16),(5,16)],"#fff8d3")
    p.shape([(16,16),(27,16),(16,28)],"#306489")
    save("resource_gem",gem,(32,32))
    # Native buttons are drawn on top, so leave the centre of each empty socket quiet.
    img = field(96,96,"081321","142433",[(48,48,30,36,[6,14,15])])
    p = Ink(img)
    for x,d in ((3,1),(93,-1)):
        for y,e in ((3,1),(93,-1)):
            p.line([(x+15*d,y),(x,y),(x,y+15*e)],"#6f838d",1.6)
    p.shape([(48,30),(64,48),(48,66),(32,48)],"#253a47")
    p.shape([(48,33),(61,48),(48,63),(35,48)],"#122431")
    p.star(48,48,8,"#344952")
    save("console_socket", img, (64,64))
    img = field(128,128,"263c4d","0c1925",[(64,34,50,38,[12,18,24])])
    p = Ink(img)
    for x,d in ((2,1),(126,-1)):
        for y,e in ((2,1),(126,-1)):
            p.shape([(x,y),(x+35*d,y),(x+12*d,y+4*e),(x,y+27*e)],"#cda56a")
            p.line([(x+24*d,y),(x,y),(x,y+24*e)],"#ffedbc",2)
        p.star(x,64,5,"#edd49a")
    save("portrait_mount",img,(128,128))
    img = field(224,32,"1d3345","122432",[(112,0,68,22,[8,11,13])])
    p = Ink(img)
    for x,d in ((12,1),(212,-1)):
        p.line([(x,16),(x+41*d,16)],"#756d59")
        p.star(x+39*d,16,3,"#d7bb82")
    p.line([(0,31),(224,31)],"#415360")
    save("console_header",img,(256,32))
    img = field(432,78,"122332","0e1b29")
    p = Ink(img)
    for x in (144,288):
        p.line([(x,6),(x,72)],"#314857")
        p.star(x,39,2.6,"#8f825f")
    for y in (26,52):
        for x in (0,144,288):
            p.line([(x+8,y),(x+136,y)],"#233645")
    save("stat_panel",img,(512,128))


def surfaces():
    colors = dict(border_gold="887659",border_gold_bright="e4c388",border_slate="42596b",
                  border_dim="2d4051",accent_white="8396a4",accent_green="549b87",
                  accent_blue="558ca9",accent_purple="9d89ba",accent_orange="c59056",
                  accent_red="b36760")
    for name,code in colors.items():
        save(name, Image.new("RGB",(8,8),"#"+code),(8,8),True)
    gradients = dict(fill_obsidian="101f2c 0a131e",fill_obsidian_hud="132432 0b1521",
        fill_slate="1d3244 112131",fill_slate_hover="324f64 1b3344",
        fill_inset="09131f 101e2b",fill_tab_active="5b4831 332920",
        fill_btn_gold="936934 584025",fill_btn_green="255850 143531",
        fill_btn_red="653936 3c2427",bar_track="070f19 101d27",bar_gold="e3c88f a17c48",
        bar_hp="54c5a4 20775d",bar_mp="559ed9 2d548c",bar_flame="efae76 b75a43")
    for name,pair in gradients.items():
        glow = [34,27,14] if name in ("fill_btn_gold","fill_tab_active") else [4,7,9]
        img = field(128,64,*pair.split(),[(64,0,53,36,glow)])
        p = Ink(img)
        if name.startswith("fill_btn") or name=="fill_tab_active":
            p.line([(0,1),(127,1)],(255,227,172,95),1.5)
            for x,d in ((3,1),(124,-1)):
                p.line([(x,9),(x,4),(x+6*d,4)],(248,224,166,112))
                p.line([(x,54),(x,59),(x+6*d,59)],(248,224,166,112))
        save(name,img,(128,64))


def motion_textures():
    # 透明度图集保留直通 alpha。亮部和细线在按钮文字后方，避免覆盖文字。
    y,x = np.mgrid[-1:1:64j,-1:1:128j]
    skew = x + .27*y
    gleam = (.85*np.exp(-(skew/.13)**2) + .30*np.exp(-(skew/.41)**2)
             + .52*np.exp(-((skew-.26)/.04)**2))
    gleam *= np.clip((1-abs(x))*5,0,1)
    star = np.exp(-((x-.42)/.17)**2-(y/.38)**2)
    streak = .84*np.exp(-((x-.18)/.61)**2-(y/.13)**2)
    rays = np.exp(-((x-.42)/.034)**2-(y/.87)**2)
    flare = np.minimum(1,star+streak+rays)*np.clip((1-abs(x))*5,0,1)
    for name,color,alpha in [("sun_sweep",(255,227,146),gleam),
                             ("tide_sweep",(176,255,249),gleam),
                             ("star_trail",(255,241,186),flare)]:
        image = Image.new("RGBA",(128,64),color)
        image.putalpha(Image.fromarray(np.uint8(np.clip(alpha*255,0,255))))
        (DEST/(name+".blp")).write_bytes(encode_blp1_paletted(image))


if __name__ == "__main__":
    console()
    crests()
    skyline()
    inlays()
    surfaces()
    motion_textures()
