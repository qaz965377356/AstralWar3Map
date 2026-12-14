"""Render the active local cursor overlays captured by the real Lua selection callback."""
import json
import subprocess

import numpy as np
from PIL import Image, ImageDraw

from fang_aim_preview import ROOT, RES, find_lua_binary, studio

PANELS = {
    "A041": ("希尔维娅  Q", "贯穿与选点爆炸", 460, 1040),
    "A060": ("大肥鱼  Q", "并行推理 · 三线", 365, 1240),
    "A035": ("赤龙骑士  Q", "龙形吐息", 375, 1100),
    "A075": ("鸦翎  Q", "前方扇扫与翼影回切", -20, 900),
    "A072": ("叶瞬光  E", "明心境 · 飞光贯穿", 365, 1090),
    "A080": ("弥萝  Q", "灯偶落点", 240, 820),
}


def panel(row, cache, w=500, h=320):
    _, _, center, span = PANELS[row["id"]]
    cam = studio._build_camera((center,-span*.57,span*.90), (center,0,12), 38, w, h)
    fb = studio._court_backdrop(cam, RES, cache, "flat")
    depth = np.full((h,w), 1e9, np.float32)
    items = []
    for effect in row["models"]:
        model = studio.parse_mdx_file(RES / effect["path"].replace("\\","/"), RES)
        mat = studio._unit_world_mat4(effect["x"], effect["y"], 0, effect["yaw"])
        for i in range(2):
            mat[i] *= effect["sx"]
            mat[4+i] *= effect["sy"]
        studio._collect_instance_draw_items(items, model, cache, cam, np.array([.48,-.42,.77],np.float32),
                                            *studio._pick_vfx_time(model,.12), mat)
    for _, _, args in sorted(items,key=lambda item:(item[0],item[1])):
        studio._rasterize_triangle(fb,depth,*args[:11],two_sided=args[11],no_depth_test=args[12],
                                   no_depth_set=args[13],simulate_addalpha=False,wrap_uv=args[14])
    image = Image.fromarray(np.uint8(np.clip(fb*255,0,255)))
    x, y, _ = studio._project_points(np.array([[0,0,8]],np.float32),cam)
    x, y = round(x[0]), round(y[0])
    draw = ImageDraw.Draw(image)
    draw.ellipse((x-9,y-9,x+9,y+9),fill="#142338",outline="#ffde92",width=2)
    draw.polygon([(x-3,y-5),(x+5,y),(x-3,y+5)],fill="#ffeab9")
    return image


def main():
    task = subprocess.run([find_lua_binary(),"tests/spire_fang_aim_spec.lua","--gallery"],
                          cwd=ROOT, text=True, capture_output=True, check=True)
    rows = json.loads(task.stdout)
    cache = studio.BlpCache(RES)
    out = Image.new("RGB",(1564,828),"#0c1525")
    draw = ImageDraw.Draw(out)
    draw.text((18,13),"技能范围预瞄",font=studio._load_font(29),fill="#ffe6b2")
    draw.text((1545,22),"金色箭头标记施法者    /    星庭地面 · Lua 预选与 MDX 离屏合成",
              font=studio._load_font(17),anchor="ra",fill="#b6cbe2")
    for i,row in enumerate(rows):
        title, sub, _, _ = PANELS[row["id"]]
        x, y = 16+i%3*516, 62+i//3*382
        draw.rectangle((x,y,x+500,y+365),fill="#19293c")
        draw.text((x+13,y+9),title,font=studio._load_font(20),fill="#f3f5fb")
        draw.text((x+486,y+12),sub,font=studio._load_font(16),anchor="ra",fill="#98dfed")
        out.paste(panel(row,cache),(x,y+45))
    out.save(ROOT / "docs/art/SkillAim.png")


if __name__ == "__main__":
    main()
