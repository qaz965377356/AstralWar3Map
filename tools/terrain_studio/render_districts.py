"""Local, offline composition QA of native + generated scenery at gameplay camera scale.

Reads installation artwork into memory. No native model or texture is written to
the bundle. This renderer approximates lighting, ignores particles and does not
run the game. The sampled blight mask comes from the exported WPM.
"""
import argparse
import json
import math
from pathlib import Path
import os
import tempfile
import re
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"docs/py"), str(ROOT/"tools"), str(ROOT/"tools/vfx_studio")]
import build_map
import war3_art_lib
from terrain_studio import grove, landmarks, pipeline
from terrain_studio.terrain import BLIGHT, sample
from mdx_parser import parse_mdx_bytes
from software_eval import eval_node_matrices, sample_scalar, skin_geoset
from render_preview import _rasterize_triangle

TILES = {
    "Ldrt":"LordaeronSummer/Lords_Dirt", "Ldro":"LordaeronSummer/Lords_DirtRough",
    "Ldrg":"LordaeronSummer/Lords_DirtGrass", "Lrok":"LordaeronSummer/Lords_Rock",
    "Lgrs":"LordaeronSummer/Lords_Grass", "Lgrd":"LordaeronSummer/Lords_GrassDark",
    "Wsnw":"LordaeronWinter/Lordw_Snow", "Wsng":"LordaeronWinter/Lordw_SnowGrass",
    "Wrok":"LordaeronWinter/Lordw_Rock", "Nsnr":"Northrend/North_SnowRock",
    "Ysqd":"Cityscape/City_SquareTiles", "Yrtl":"Cityscape/City_RoundTiles",
    "Ywmb":"Cityscape/City_WhiteMarble", "Vcbp":"Village/Village_CobblePath",
    "Vrck":"Village/Village_Rocks", "Ddkr":"Dungeon/Cave_DarkRocks",
    "blight":"Blight/Lords_Blight",
}


def client_data(game, w2l, paths):
    """Read only the files referenced by visible objects using the bundled reader."""
    if not paths:
        return {}
    game = game.resolve()
    if not (game/"War3.mpq").is_file():
        raise ValueError("请选择本地经典版 Warcraft III 文件夹")
    reader = r"""
package.path='?.lua;?/init.lua;' .. package.path
package.cpath='../bin/?.dll;' .. package.cpath
local fs=require 'bee.filesystem'
package.loaded['backend.w2l_path']=fs.current_path():parent_path()
local storm=require 'ffi.stormlib'
local archives={}
for _,name in ipairs({'War3Patch.mpq','War3x.mpq','War3.mpq'}) do
 table.insert(archives,assert(storm.open(fs.path(os.getenv('QA_GAME')..'/'..name),true)))
end
local function file(name)
 for _,a in ipairs(archives) do
  local f=a:load_file(name)
  if f then return f end
 end
end

for path in io.lines('paths.txt') do
 local bytes=file(path) or ""
 io.write(string.pack("<I4",#bytes),bytes)
end
for _,a in ipairs(archives) do a:close() end
"""
    # Keep file names separate from executable Lua source.
    with tempfile.TemporaryDirectory() as tmp:
        listing = Path(tmp)/"paths.txt"
        listing.write_text("\n".join(p.replace("/", "\\") for p in paths), encoding="utf8")
        reader = reader.replace("'paths.txt'", "os.getenv('QA_PATHS')")
        result = subprocess.run([str(w2l/"bin/w3x2lni-lua.exe"), "-"], cwd=w2l/"script",
                                env=dict(os.environ, QA_GAME=game.as_posix(), QA_PATHS=listing.as_posix()),
                                input=reader.encode(), capture_output=True, check=True)
    stream = result.stdout.replace(b"\r\n", b"\n")
    files, pos = {}, 0
    for path in paths:
        n, = struct.unpack_from("<I", stream, pos)
        pos += 4
        if n:
            files[path] = stream[pos:pos+n]
        pos += n
    if pos != len(stream):
        raise ValueError("MPQ stream ended at an unexpected offset")
    return files


def lookup(w2l):
    info = {}
    for name in ("unit", "doodad", "destructable"):
        data = (w2l/f"data/zhCN-1.24.4/prebuilt/Custom/{name}.ini").read_text(encoding="utf-8-sig")
        for code, block in re.findall(r"^\[(.{4})\]([^\[]+)", data, re.M):
            fields = {}
            for line in block.splitlines():
                k, _, v = line.partition("=")
                if k in ("file", "texfile", "animprops"):
                    fields[k] = v.strip('"').replace("\\\\","/")
            if "file" in fields:
                info[code] = fields
    return info


def textures_for(model, kind, desc):
    team = landmarks.BUILDINGS[kind].color if kind in landmarks.BUILDINGS else 1
    for tex in model["textures"]:
        path = tex["path"].replace("\\", "/")
        replace = tex.get("replaceableId", 0)
        if replace in (1, 2):
            cat = "TeamColor" if replace == 1 else "TeamGlow"
            path = f"ReplaceableTextures/{cat}/{cat}{team:02}.blp"
        elif not path and desc.get("texfile"):
            path = desc["texfile"]+".blp"
        yield path


def isolate_stand(obj, start, end):
    """An absent Stand key means default visibility, not the last Death/Birth key."""
    if isinstance(obj, dict):
        if "keys" in obj and obj.get("globalSeqId",-1)<0:
            obj["keys"] = [k for k in obj["keys"] if start<=k["t"]<=end]
        else:
            for child in obj.values():
                isolate_stand(child,start,end)
    elif isinstance(obj,list):
        for child in obj:
            isolate_stand(child,start,end)


def prepare(game, props, tiles, lite=False):
    w2l = build_map.find_w2l_root()
    info = lookup(w2l)
    sources, builtins = {}, set()
    for d in props:
        key = code, variant = d["id"], d["var"]
        if code in grove.DISTRICTS:
            sources[key] = [grove.district_path(code,lite)]
        elif code in grove.MODELS:
            sources[key] = ["Grove/"+grove.MODELS[code][0]+".mdx"]
        else:
            path = info[code]["file"].split(".mdl")[0]
            sources[key] = [path+str(variant)+".mdx",path+".mdx"]
            builtins.update(sources[key])
    art = client_data(game,w2l,sorted(builtins))
    textures = set("TerrainArt/"+TILES[k]+".blp" for k in tiles+["blight"])
    prepared = {}
    for key, choices in sources.items():
        code = key[0]
        desc = info.get(code,{})
        path = next((k for k in choices if k in art), choices[0])
        raw = art[path] if path in art else (grove.ASSETS/path).read_bytes()
        model = parse_mdx_bytes(raw, path)
        mapping = list(textures_for(model,code,desc))
        textures.update(p for p in mapping if p and not p.startswith(("Districts/","Grove/")))
        tags = desc.get("animprops","").lower().split(",")
        stands = [s for s in model["seqs"] if "stand" in s["name"].lower()]
        seq = next((s for s in stands if all(tag in s["name"].lower() for tag in tags)),
                   stands[0] if stands else dict(start=0,end=1000))
        isolate_stand(model, seq["start"],seq["end"])
        prepared[key] = model, mapping, (seq["start"],seq["end"])
    raw_textures = client_data(game,w2l,sorted(textures))
    for _, paths, _ in prepared.values():
        for path in paths:
            if path.startswith(("Districts/","Grove/")):
                raw_textures[path] = (grove.ASSETS/path).read_bytes()
    decoded = {path:np.asarray(war3_art_lib.decode_blp1_to_rgba(data),np.float32)/255
               for path,data in raw_textures.items()}
    missing = textures-set(decoded)
    if missing:
        print("Unresolved textures:",sorted(missing)[:10])
    return prepared,decoded


def ground_patch(t, textures, i, j, cursed):
    """Classic atlas coverage order is SE, SW, NE, NW. Blight is the last layer."""
    coords = ((j,i+1),(j,i),(j+1,i+1),(j+1,i))
    ids = [int(t["gt"][at]) for at in coords]
    tile = t["ground_tiles"][min(ids)]
    atlas = textures["TerrainArt/"+TILES[tile]+".blp"]
    u = (4+int(t["var"][j,i]))*64 if atlas.shape[1]==512 else 0
    patch = atlas[:64,u:u+64].copy()
    order = [(t["ground_tiles"][idx], [k==idx for k in ids]) for idx in sorted(set(ids))[1:]]
    order.append(("blight",[cursed[at] for at in coords]))
    for name, bits in order:
        offset = sum((1<<k) for k,on in enumerate(bits) if on)
        if offset:
            layer = textures["TerrainArt/"+TILES[name]+".blp"]
            row,col = divmod(offset,4)
            src = layer[row*64:row*64+64,col*64:col*64+64]
            patch += (src-patch)*src[:,:,3:4]
    return patch


def render(t, prepared, textures, centre, span, width):
    import spire_terrain_baker as base
    h,w = round(width*.58), width
    fb = np.zeros((h,w,3), dtype=np.float32)
    depth = np.full((h,w),1e9,dtype=np.float32)
    cx,cy = centre
    cz = sample(t["elevation"],cx,cy,t["ox"])
    scale = w/span
    sun = np.array([-.44,-.64,.72])
    sine,cosine = math.sin(math.radians(54)), math.cos(math.radians(54))

    def project(x,y,z):
        dx,dy,dz = x-cx,y-cy,z-cz
        return w*.5+dx*scale, h*.56-(sine*dy+cosine*dz)*scale, 12000+cosine*dy-sine*dz

    def visible(x,y):
        return abs(x-cx)<span*.55+600 and abs(y-cy)<span*.42+740

    fixed = [d for d in grove.objects(t) if visible(d["x"],d["y"])]
    white = np.ones(3,np.float32)
    origin = t["ox"]
    z = t["elevation"]
    cursed = np.frombuffer(t["wpm"],np.uint8).reshape(t["wpm_h"],t["wpm_w"])[::4,::4] & BLIGHT
    cursed = np.pad(cursed, ((0,1),(0,1)),mode="edge")
    for j in range(t["my"]-1):
        y=origin+j*128
        for i in range(t["mx"]-1):
            x=origin+i*128
            if not visible(x,y):
                continue
            tex = ground_patch(t,textures,i,j,cursed)
            pts = [project(x+dx*128,y+dy*128,z[j+dy,i+dx]) for dx,dy in [(0,0),(1,0),(1,1),(0,1)]]
            uv = [(0,1),(1,1),(1,0),(0,0)]
            for corners in ((0,1,2),(0,2,3)):
                _rasterize_triangle(fb,depth,*(pts[k] for k in corners),*(uv[k] for k in corners),
                                    tex,0,white,1.,1.,two_sided=True,no_depth_test=False,no_depth_set=False,
                                    simulate_addalpha=False,wrap_uv=False)
    mask=Image.new("L",(w,h))
    brush=ImageDraw.Draw(mask)
    for d in fixed:
        x,y,_=project(d["x"],d["y"],d["z"])
        r=grove.radius(d["id"],base.DOODAD_BLOCK_RADIUS)*d["scale"]*scale
        if r and d["id"] not in ("Kwal","Kpal","Kfns"):
            brush.ellipse((x-r*.76,y-r*.82,x+r*1.23,y+r*.59),fill=94)
    fb *= 1 - np.asarray(mask.filter(ImageFilter.GaussianBlur(max(1,scale*18))),np.float32)[:,:,None]/255
    calls=[]
    for d in fixed:
        parsed, paths, limits=prepared[d["id"],d["var"]]
        frame=limits[0]+(limits[1]-limits[0])*.30
        matrices=eval_node_matrices(parsed,frame,limits)
        seqs=parsed["globalSeqs"]
        anims={g["geosetId"]:g for g in parsed["geosetAnims"]}
        a = d["angle"]
        rot = np.array([[math.cos(a),math.sin(a),0],[-math.sin(a),math.cos(a),0],[0,0,1]])
        for gs in parsed["geosets"]:
            anim=anims.get(gs["id"],{})
            alpha=sample_scalar(anim.get("kgao"),frame,float(anim.get("alpha",1)),seqs,limits)
            if alpha<.01:
                continue
            verts,normals=skin_geoset(gs, matrices)
            pts=(verts@rot)*d["scale"]+[d["x"],d["y"],d["z"]]
            screen=np.stack(project(*pts.T),axis=1)
            if (screen[:,0].max()<0 or screen[:,0].min()>=w or screen[:,1].max()<0 or screen[:,1].min()>=h):
                continue
            uv=np.frombuffer(gs["_uvsBytes"],"<f4").reshape(-1,2)
            indices=np.frombuffer(gs["_indicesBytes"],"<u2").reshape(-1,3)
            light=(normals@rot)@sun
            for layer in parsed["materials"][gs["materialId"]]["layers"]:
                opacity=alpha*sample_scalar(layer["kmta"],frame,layer["alpha"],seqs,limits)
                if opacity<.01:
                    continue
                tid=round(sample_scalar(layer["kmtf"],frame,layer["textureId"],seqs,limits))
                tex=textures.get(paths[tid])
                if tex is None:
                    continue
                fm=layer["filterMode"]
                flags=layer["shadingFlags"]
                for tri in indices:
                    shade=1. if flags&1 else min(1.12,.61+.52*max(0,float(light[tri].mean())))
                    verts2d=screen[tri].copy()
                    if fm>1:
                        verts2d[:,2]-=.04
                    calls.append((fm>1,-verts2d[:,2].mean(),verts2d,uv[tri],tex,fm,opacity,shade,flags))
    for _,__,pts,uv,tex,fm,opacity,shade,flags in sorted(calls,key=lambda c:c[:2]):
        _rasterize_triangle(fb,depth,*pts,*uv,tex,fm,white,opacity,shade,
                            two_sided=bool(flags&16),no_depth_test=bool(flags&64),no_depth_set=bool(flags&128),
                            simulate_addalpha=False)
    return Image.fromarray(np.uint8(np.clip(fb*255,0,255)))


def main():
    parser=argparse.ArgumentParser(description="Render composition studies with a local 1.27a installation")
    parser.add_argument("--game",type=Path,required=True)
    parser.add_argument("--blueprint",type=Path,default=ROOT/"docs/terrain/blueprint_stormwind.json")
    parser.add_argument("--out",type=Path,default=ROOT/"build/terrain/districts")
    parser.add_argument("--width",type=int,default=1440)
    parser.add_argument("--views",default="castle,gate,orc,undead")
    parser.add_argument("--span",type=int,default=3200)
    parser.add_argument("--aa",type=int,choices=(1,2,3),default=2)
    args=parser.parse_args()
    bp=json.loads(args.blueprint.read_text(encoding="utf-8-sig"))
    t,report=pipeline.compile_scene(bp)
    if report["issues"]:
        print(report["issues"])
    prepared,textures=prepare(args.game,grove.objects(t),t["ground_tiles"],bp.get("quality")=="lite")
    args.out.mkdir(parents=True,exist_ok=True)
    for view in args.views.split(","):
        if not re.fullmatch("[a-z0-9_]+",view):
            raise ValueError(view)
        img=render(t,prepared,textures,bp["views"][view],args.span,args.width*args.aa)
        img.thumbnail((args.width, args.width),Image.Resampling.LANCZOS)
        img.save(args.out/(view+".png"))
        print("Rendered",view,flush=True)


if __name__ == "__main__":
    main()
