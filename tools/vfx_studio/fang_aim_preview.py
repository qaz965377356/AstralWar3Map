"""Verify the runtime guide mesh against native-event Lua probes and render the same samples."""
import json
import math
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw

import render_preview as studio
from skill_replay import find_lua_binary

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "map/resource"
TITLES = {
    "q": "Q   毒华爪", "qWide": "Q   毒华爪 · 腐毒", "w": "W   光鞭",
    "e": "E   风之伤", "r": "R   爆碎牙 · 首刀", "spread": "R   命中后 0.4 秒",
}


def probe_rows():
    task = subprocess.run([find_lua_binary(), "tests/spire_fang_aim_spec.lua", "--trace"],
                          cwd=ROOT, encoding="utf-8", capture_output=True, check=True)
    return json.loads(task.stdout)


def verify(row, model):
    """All guides are convex. Test against actual MDX vertices, not a reconstructed outline."""
    if row["key"] == "spread":
        for p in row["points"]:
            distance = math.hypot(p["x"]-row["cx"],p["y"]-row["cy"])
            assert p["hit"] == (distance <= row["radius"])
        return
    p = np.asarray(model["geosets"][0]["verts"]).reshape(-1,3)[:,:2]
    delta = np.roll(p, -1, axis=0)-p
    normals = np.stack([-delta[:,1],delta[:,0]],axis=1)/np.linalg.norm(delta,axis=1)[:,None]
    for probe in row["points"]:
        signed = (normals * (np.array([probe["x"],probe["y"]])-p)).sum(axis=1)
        inside = signed.min() >= -.05  # 1 degree chords on the 760u arc deviate by < 0.03u.
        assert inside == probe["hit"], (row["key"],probe,signed.min())
    for g in model["geosets"][1:]:
        v = np.asarray(g["verts"]).reshape(-1,3)[:,:2]
        distance = (normals[None,:,:]*(v[:,None,:]-p[None,:,:])).sum(axis=2)
        assert distance.min() >= -.05, (row["key"],g["id"],distance.min())


def render(row, cache, hero, model, width=494, height=356):
    key, d = row["key"], row["reach"]
    span = {"q":756, "qWide":902, "w":1060, "e":1040, "r":918, "spread":900}[key]
    cx = .51*d
    cam = studio._build_camera((cx,-span*.57,span*.90),(cx,0,12),38,width,height)
    fb = studio._court_backdrop(cam,RES,cache,"flat")
    depth = np.full((height,width),1e9,np.float32)
    items = []
    light = np.array([.48,-.42,.77],np.float32)
    for m,x,y,anim in (
        (hero,0,0,studio._pick_seq_for_anim(hero,"stand",.44)),
        (model,row.get("cx",0),row.get("cy",0),studio._pick_vfx_time(model,.12)),
    ):
        studio._collect_instance_draw_items(items,m,cache,cam,light,*anim,studio._unit_world_mat4(x,y,0,0))
    for _,_,args in sorted(items,key=lambda item:(item[0],item[1])):
        studio._rasterize_triangle(fb,depth,*args[:11],two_sided=args[11],no_depth_test=args[12],
                                   no_depth_set=args[13],simulate_addalpha=False,wrap_uv=args[14])
    out = Image.fromarray(np.uint8(np.clip(fb*255,0,255)))
    draw = ImageDraw.Draw(out)
    def xy(x,y):
        sx,sy,_ = studio._project_points(np.array([[x,y,7]],np.float32),cam)
        return round(sx[0]),round(sy[0])
    if key!="spread":
        for vx,vy,_ in np.asarray(model["geosets"][0]["verts"]).reshape(-1,3):
            px,py=xy(vx,vy)
            assert 5<px<width-5 and 5<py<height-5, (key,px,py)
    if key == "spread":
        circle = [xy(row["cx"]+row["radius"]*math.cos(a),row["cy"]+row["radius"]*math.sin(a))
                  for a in np.linspace(0,math.tau,121)]
        for i in range(0,120,4):
            draw.line(circle[i:i+3],fill="#e4c47d",width=2)
        picks = [0,1,2,3,4,5,7]
    else:
        # Omit pairs 1u apart on the poster, retain them in the assertions.
        picks = [0,1,4,8,12,13,14,15,16,17]
        if key=="r":
            picks.extend([6,10])
    for i in picks:
        p=row["points"][i]
        x,y=xy(p["x"],p["y"])
        assert 6<x<width-6 and 6<y<height-6, (key,x,y)
        if p["hit"]:
            draw.ellipse([x-5,y-5,x+5,y+5],fill="#69f6ac",outline="#081a20",width=2)
        else:
            for sign in (-1,1):
                line=[(x-4,y-sign*4),(x+4,y+sign*4)]
                draw.line(line,fill="#200812",width=5)
                draw.line(line,fill="#ff8793",width=3)
    return out


def main():
    cache = studio.BlpCache(RES)
    hero = studio.parse_mdx_file(RES/"wave/models/Sesshomaru.mdx",RES)
    rows=probe_rows()
    assert len(rows)==6
    sheet=Image.new("RGB",(1554,974),"#0a111f")
    draw=ImageDraw.Draw(sheet)
    draw.text((20,15),"杀生丸   /   指示范围与实际命中",font=studio._load_font(29),fill="#ffe6b2")
    draw.text((792,25),"绿点  命中",font=studio._load_font(18),fill="#69f6ac")
    draw.text((922,25),"红叉  未命中",font=studio._load_font(18),fill="#ff8793")
    draw.text((1534,25),"星庭地砖   ·   Lua 判定与 MDX 离屏预览",font=studio._load_font(17),fill="#b0c9e9",anchor="ra")
    for i,row in enumerate(rows):
        key=row["key"]
        model=studio.parse_mdx_file(RES/row["path"].replace("\\","/"),RES)
        verify(row,model)
        panel=render(row,cache,hero,model)
        x,y=18+512*(i%3),74+424*(i//3)
        draw.rectangle((x-1,y-1,x+494,y+403),fill="#121e30",outline="#374c66")
        draw.text((x+13,y+11),TITLES[key],font=studio._load_font(20),fill="#e9f2ff")
        if key=="spread":
            desc=f"随首刀命中者移动   ·   半径 {row['radius']}"
        elif row.get("half"):
            desc=f"半径 {row['reach']}   ·   {2*row['half']}°"
        else:
            desc=f"长度 {row['reach']}   ·   宽度 {2*row['width']}"
        draw.text((x+478,y+13),desc,font=studio._load_font(17),fill="#9cdff2",anchor="ra")
        sheet.paste(panel,(x,y+46))
    count=sum(len(r["points"]) for r in rows)
    draw.text((18,927),f"校验 {count} 个目标位置，图中省略间距仅 1 码的重叠样本。金色虚线标注崩坏范围，仅供核对。",font=studio._load_font(17),fill="#a6bad5")
    output=ROOT/"docs/art/wave/H015_Aim.png"
    output.parent.mkdir(exist_ok=True,parents=True)
    sheet.save(output)
    print("H015 aim geometry verified:",count,"samples",output.name)


if __name__=="__main__":
    main()
