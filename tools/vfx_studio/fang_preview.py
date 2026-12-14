"""H015 contact sheet. Direct MDX rendering, including PRE2, RIBB and the five real E transforms."""
from math import radians, cos, sin, tan
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import render_preview as v
from skill_replay import SkillReplayClient

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "map/resource"
COLORS = {"Q":"#6affbd","W":"#ffcc6c","E":"#86e6ff","R":"#ff94cc"}
SHOTS = [
    ("Q", "毒华爪", "VenomClaw", 190),
    ("Q", "腐毒 · 觉醒", "VenomFan", 214),
    ("Q", "侵蚀", "VenomBite", 135),
    ("W", "光鞭", "LightWhip", 238),
    ("E", "风之伤 · 主刃", "WindScar", 438),
    ("E", "风切命中", "WindHit", 116),
    ("R", "开刃", "FangCut", 142),
    ("R", "崩坏路径", "FangPath", 173),
    ("R", "首轮崩坏", "FangCrack", 132),
    ("R", "晶柱终爆", "FangBreak", 191),
    ("E", "风之伤 · 五刃合击", None, 450),
]


def draw_scene(instances, cache, width, height):
    poses, meshes = [], []
    for name,t,mat in instances:
        model = v.parse_mdx_file(RES / name, RES)
        ms, seq = v._pick_vfx_time(model, t*.001)
        bones = v.eval_node_matrices(model, ms, seq)
        for geo in model["geosets"]:
            mesh, _ = v.skin_geoset(geo,bones)
            meshes.append(v._transform_points_mat4(mesh,mat))
        poses.append((model,ms,seq,mat))

    # Fit projected geometry with extra headroom for flying embers.
    pts = np.vstack(meshes)
    target = (pts.min(axis=0)+pts.max(axis=0))*.5
    theta, pitch = radians(-12), radians(46)
    axis = np.array([sin(theta)*cos(pitch),-cos(theta)*cos(pitch),sin(pitch)])
    distance = 980.
    for _ in range(4):
        cam=v._build_camera(target+axis*distance,target,32,width,height)
        px,py,_=v._project_points(pts,cam)
        scale = distance*tan(radians(16))*2/height
        target += (cam["right"]*(px.min()+px.max()+1-width)*.5
                   -cam["up"]*(py.min()+py.max()+1-height)*.5)*scale
        distance *= max(np.ptp(px)/(width*.86),np.ptp(py)/(height*.84))
    cam=v._build_camera(target+axis*distance,target,32,width,height)
    y,x=np.mgrid[-1:1:complex(height),-1:1:complex(width)]
    light=np.exp(-1.7*(x*x+y*y))
    fb=np.asarray(([10,16,28]+light[...,None]*[12,16,25])/255,np.float32)
    zbuf=np.full((height,width),1e9,np.float32)
    items=[]
    for m,ms,seq,mat in poses:
        v._collect_instance_draw_items(items,m,cache,cam,np.array([.48,-.42,.77]),ms,seq,mat)
    for _,_,args in sorted(items,key=lambda item:(item[0],item[1])):
        v._rasterize_triangle(fb,zbuf,*args[:11],two_sided=args[11],no_depth_test=args[12],
                               no_depth_set=args[13],simulate_addalpha=False,wrap_uv=args[14])
    return Image.fromarray(np.uint8(np.clip(fb*255,0,255)))


def main():
    cache=v.BlpCache(RES)
    client=SkillReplayClient(RES)
    try:
        cast=client.record_skill("H015","e",target_x=760,target_y=0,dummy_mode="none")
    finally:
        client.close()
    sheet=Image.new("RGB",(1500,1708),"#070d17")
    draw=ImageDraw.Draw(sheet)
    draw.text((28,19),"杀生丸   /   风之伤与爆碎牙",fill="#f4f8ff",font=v._load_font(34))
    draw.text((1470,28),"H015     ·     技能特效重制",fill="#a9c9ea",font=v._load_font(22),anchor="ra")
    draw.text((30,73),"11 个战斗模型    /    立体刀光、骨骼动画、粒子与动态拖尾    /    MDX800 离屏渲染",
              fill="#95afce",font=v._load_font(18))
    for i,(slot,label,name,t) in enumerate(SHOTS):
        x,y=24+488*(i%3),118+394*(i//3)
        w=964 if name is None else 476
        if name is not None:
            instances=[(f"wave/vfx/H015_{name}.mdx",t,None)]
        else:
            frame=min(cast["frames"],key=lambda f:abs(f["t"]*1000-t))
            instances=[(e["modelPath"],e["ageSec"]*1000,e["mat4"]) for e in frame["effects"]]
            assert len(instances)==5
        panel=draw_scene(instances,cache,w,320)
        draw.rectangle((x-1,y-1,x+w,y+380),fill="#0f1929",outline="#30445d")
        sheet.paste(panel,(x,y))
        draw.rectangle((x+14,y+337,x+18,y+363),fill=COLORS[slot])
        draw.text((x+31,y+333),slot+"  "+label,fill="#edf4ff",font=v._load_font(22))
        draw.text((x+w-15,y+341),f"{t} ms",anchor="ra",fill="#a2bade",font=v._load_font(16))
    out = ROOT/"docs/art/wave/H015_VFX.png"
    out.parent.mkdir(exist_ok=True,parents=True)
    sheet.save(out)
    print(out.name, sheet.size)


if __name__=="__main__":
    main()
