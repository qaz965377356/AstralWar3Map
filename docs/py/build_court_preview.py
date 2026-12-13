"""星穹古庭地形生成与独立回读打包，正式地图由 spire_terrain_baker --bake 更新。"""
import hashlib
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFilter

import build_map as pack
from check_resource_imports import audit_resources
import spire_court_art as art
import spire_court_ruins as ruins
import spire_terrain_baker as base
import war3_art_lib as blp

ROOT = base.ROOT
TARGET = ROOT / "AstralSpire-Court.w3x"
PLAN = ROOT / "docs/art/astral_court_layout.png"


def decorate(t):
    rng = random.Random(971)
    for j in range(t["my"]):
        for i in range(t["mx"]):
            x, y = i-48, j-48
            t["gt"][j][i] = t["ground_tiles"].index("Yblm")
            # 不跨原生 cliff 层，否则 1.27a 会在门槛和台阶之间插入泥土崖壁。
            # 仅在 WPM 封锁区用顶点高度下沉 128 码，保留门柱和星空的相对高度。
            t["layer"][j][i] = 2
            if max(abs(x),abs(y)) > 21:
                t["gh"][j][i] = 8192 - 4*128
            v = rng.randrange(12)
            if max(abs(x+.5),abs(y+.5)) > rng.uniform(16,20):
                v = (13 if x>=0 else 15) if abs(x+.5)>abs(y+.5) else (12 if y>=0 else 14)
            # 深蓝釉石勾勒星盘和四条环形轨道，浅色镶边集中在圣泉与道路。
            u,w = sorted((abs(x+.5),abs(y+.5)))
            radius = math.hypot(u,w)
            if radius < 4.9 or (u > 1 and 9.8 < radius < 12.7):
                v = 8 + (v % 2)
            elif radius < 6.1 or (u < 1 and w < 16) or math.hypot(u,w-16) < 3.1:
                v = 10 + (v % 2)
            elif 8 <= v < 12:
                v -= 8
            t["var"][j][i] = v
            # 起伏只在四象限的空地缓慢过渡。镶件、泉台及四边基座均留平地。
            if 4 <= min(abs(x),abs(y)) and 8 <= max(abs(x),abs(y)) <= 18 and not (abs(x)==abs(y)==11):
                t["gh"][j][i] = 8192 + round(12*math.sin(.67*x)*math.sin(.81*y))

    def add(kind, x, y, scale):
        lo, hi = base.VERIFIED_DOODADS[kind]
        if max(abs(x),abs(y)) - base.DOODAD_BLOCK_RADIUS[kind]*scale < 2688:
            raise ValueError("装饰物侵入平台")
        t["doodads"].append(dict(id=kind, var=rng.randint(lo,hi), x=x, y=y, z=-128,
                                  angle=rng.uniform(0,2*math.pi), scale=scale))

    for side in range(4):
        # 从北沿顺时针绕场，保留圣泉后方的开口。
        def place(kind, u, v, scale):
            x, y = [(u,v), (v,-u), (-u,-v), (-v,u)][side]
            add(kind, x, y, scale)
        for sign in (-1, 1):
            place("YOlp", sign*480, 2870, 1.52)
            place("YTst", sign*1990, 2950, 1.27)
            for u in (645, 1260, 2390):
                for du, dv, scale in ((0, 0, 1.65), (135, -55, 1.06), (-120, 86, 0.87)):
                    place("LRrk", sign*(u+du), 3032+dv+rng.randint(-40,40), scale*0.83)
            for u in (860, 1170, 1620, 2190):
                if side == 1:
                    place("LTlt", sign*u, rng.randint(2920,3120), rng.uniform(1.0,1.33))
                    place("LTlt", sign*(u+140), 3230, rng.uniform(0.83,1.2))
                elif side == 0:
                    place("YTft", sign*u, 3180, rng.uniform(0.89,1.15))
                elif side == 3 and u < 1500:
                    place("YOlp", sign*u, 3100, 1.2)


def shadows(t):
    n = t["wpm_w"]
    img = Image.new("L", (n,n))
    d = ImageDraw.Draw(img)
    # shd 按西南到东北存储。外沿压暗，逐步过渡到远处的暗场。
    for i in range(n//2):
        edge = (n//2-i)*32
        d.rectangle((i,i,n-1-i,n-1-i), outline=max(0,min(230,(edge-2432)//7)))
    for obj in t["doodads"]:
        x = (obj["x"]-t["ox"])/32
        y = (obj["y"]-t["oy"])/32
        r = max(1.4,base.DOODAD_BLOCK_RADIUS[obj["id"]]*obj["scale"]/32)
        d.ellipse((x-r,y-2*r,x+2*r,y+r),fill=141)
    return img.filter(ImageFilter.GaussianBlur(1.3))


def layout(t, shadow):
    """从地砖、阴影、镶件及摆件坐标生成小地图底图和俯视示意图。"""
    size = t["wpm_w"]*8
    img = Image.new("RGB", (size,size))
    d = ImageDraw.Draw(img)
    for j, row in enumerate(t["gt"]):
        for i, idx in enumerate(row):
            tile = t["ground_tiles"][idx]
            rgb = base.TILE_COLORS[tile]
            x, y = i*32, size-(j+1)*32
            if t["var"][j][i] in (8,9):
                rgb = (34,50,84)
            elif t["var"][j][i] in (10,11):
                rgb = (92,110,129)
            shade = .72 + t["var"][j][i]*.008 - shadow.getpixel((min(i*4,383),min(j*4,383)))/360
            color = tuple(round(c*shade) for c in rgb)
            d.rectangle((x,y,x+31,y+31), fill=color)
            if tile.startswith("Y") or tile == "Vcbp":
                d.line([(x,y+31),(x,y),(x+31,y)],fill=tuple(int(c*1.13) for c in color))
                d.line([(x,y+31),(x+31,y+31),(x+31,y)],fill=tuple(int(c*.73) for c in color))

    # 小地图只标注真实的道路、星盘和四泉，避免用一张全场图冒充实机地表。
    c = size//2
    for dx,dy,color in ((0,-1,"#81d7ff"),(1,0,"#5ee6b0"),(0,1,"#ff8044"),(-1,0,"#c985ff")):
        for sign in (-1,1):
            d.line([(c+dx*r+dy*sign*30,c+dy*r+dx*sign*30) for r in (199,410)],"#b18d58",5)
        x,y = c+512*dx,c+512*dy
        d.ellipse((x-100,y-100,x+100,y+100),outline=color,width=10)
    for r in (50,158,197):
        d.ellipse((c-r,c-r,c+r,c+r),outline="#dfb773",width=6)
    d.polygon([(c+r*math.cos(j*math.pi/8),c+r*math.sin(j*math.pi/8))
               for j in range(16) for r in [44 if j%2 else (158 if j%4==0 else 108)]],fill="#daa960")
    colors = {"YOlp":"#ffe79a","YTst":"#a79779","LTlt":"#3e804f","LRrk":"#545566","YTft":"#b3bcc9"}
    for obj in t["doodads"]:
        x, y = (obj["x"]-t["ox"])/4, (t["oy"]*-1-obj["y"])/4
        r = base.DOODAD_BLOCK_RADIUS[obj["id"]]*obj["scale"]/4
        d.ellipse((x-r,y-r,x+r,y+r),fill=colors[obj["id"]],outline="#1c202c",width=3)
    return img


def bake(stage, plan_path):
    bp = json.loads(base.BLUEPRINT_PATH.read_text(encoding="utf8"))
    t = base.build_terrain(bp)
    if len(bp["rooms"]) != 1 or t["mx"] != 97 or t["ox"] != -6144 or bp["rooms"][0]["hx"] != 2688:
        raise ValueError("蓝图尺寸或房间已修改，请重新匹配古庭")
    data = stage/"map"
    for ext in ("wpm","w3r"):
        if (data/("war3map."+ext)).read_bytes() != getattr(base,"encode_"+ext)(t):
            raise ValueError("源地图与蓝图不一致，停止覆盖试玩版 " + ext)
    count = len(t["doodads"])
    decorate(t)
    shadow = shadows(t)
    (data/"war3map.shd").write_bytes(shadow.tobytes())
    (data/"war3map.w3e").write_bytes(base.encode_w3e(t))
    (data/"war3map.doo").write_bytes(base.encode_doo(t))
    base.MAP_DIR, base.W3I_PATH = data, stage/"table/w3i.ini"
    problems = base.audit_terrain(bp)
    if problems:
        raise ValueError(problems)
    print(f"[OK] Pathing unchanged, 4 fountains + 8 spawn points reachable. Added {len(t['doodads'])-count} exterior props.")
    folder = stage/"resource/court"
    folder.mkdir(exist_ok=True)
    ruins.write(folder)
    with Image.open(ROOT/"docs/art/astral_court_slate.png") as slate:
        tile = art.paving_atlas(slate)
    path = stage/"resource"/art.TILE_PATH
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(blp.encode_blp1_jpeg(tile,quality=95))
    blp.decode_and_verify_blp1(path,tile)
    plan = layout(t, shadow)
    plan.crop((704,704,2368,2368)).save(plan_path)
    mini = plan.resize((256,256),Image.Resampling.LANCZOS)
    (stage/"resource/war3mapMap.blp").write_bytes(blp.encode_blp1_jpeg(mini,quality=92))


def verify_archive(w2l, stage, output):
    if output.read_bytes()[:4] != b"HM3W":
        raise ValueError("地图头无效")
    pack.verify_display_font(w2l,stage,output)
    files = [("war3map."+ext,stage/"map"/("war3map."+ext)) for ext in ("w3e","wpm","shd","doo","w3r")]
    files += [(str(p.relative_to(stage/"resource")),p) for p in (stage/"resource/court").iterdir() if p.is_file()]
    files.append((str(Path(art.TILE_PATH)),stage/"resource"/art.TILE_PATH))
    files.append(("war3mapMap.blp", stage/"resource/war3mapMap.blp"))
    files += [(str(p.relative_to(stage)),p) for p in (stage/"scripts").rglob("*.lua")]
    runner = r"""
package.path = '?.lua;?/init.lua;' .. package.path
package.cpath = '../bin/?.dll;' .. package.cpath
local fs = require 'bee.filesystem'
package.loaded['backend.w2l_path'] = fs.current_path():parent_path()
local archive = assert(require('ffi.stormlib').open(fs.path([[ARCHIVE]]), true))
local function check(entry,path)
    local f = assert(io.open(path,'rb'))
    assert(f:read('a') == archive:load_file(entry),entry)
    f:close()
end
""".replace("ARCHIVE", str(output))
    for entry, path in files:
        runner += f"check([[{entry}]],[[{path.as_posix()}]])\n"
    subprocess.run([str(w2l/"bin/w3x2lni-lua.exe"),"-"], input=runner+"archive:close()\n",
                   text=True, encoding="utf8", cwd=w2l/"script", check=True)
    print(f"[OK] Verified {len(files)} files from MPQ against staged inputs.")


def main():
    w2l = pack.find_w2l_root()
    with tempfile.TemporaryDirectory(prefix="spire_court_") as tmp:
        temp = Path(tmp)
        stage = temp/"map"
        shutil.copytree(ROOT/"map",stage)
        pack.MAP_DIR, pack.RES_DIR, pack.IMP_PATH = stage, stage/"resource", stage/"table/imp.ini"
        pack.SCRIPTS_MIRROR = stage/"scripts"
        pack.mirror_scripts()
        bake(stage, temp/PLAN.name)
        pack.sync_imp_ini()
        errors = audit_resources(pack.RES_DIR,pack.IMP_PATH)
        if errors:
            raise ValueError(errors)
        for p in pack.RES_DIR.rglob("*.blp"):
            if p.read_bytes()[:4] != b"BLP1":
                raise ValueError(p)
        output = temp/TARGET.name
        pack.run_w2l_obj(w2l,stage,output)
        verify_archive(w2l,stage,output)
        shutil.copy2(output,TARGET)
        shutil.copy2(temp/PLAN.name,PLAN)
        raw = TARGET.read_bytes()
        print(f"[OK] {TARGET.name} {len(raw)/1048576:.2f} MiB sha256={hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
