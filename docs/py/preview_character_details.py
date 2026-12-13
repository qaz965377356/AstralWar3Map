"""Compare actual MDX/BLP assets against a previous resource root at locked cameras."""
import argparse
from math import cos, sin, radians
from pathlib import Path
from PIL import Image, ImageDraw
from preview_character_face import RES, studio

VIEWS = [
    ("shunguang/models/YeShunguang.mdx", (0,0,49), 0, 73, "叶瞬光   正面"),
    ("shunguang/models/YeShunguang.mdx", (0,0,56), 56, 56, "叶瞬光   侧转"),
    ("astra/models/AstraDragon.mdx", (-13,0,83), 201, 77, "群星   后发与袖口"),
]


def compare(roots, out, tile=412):
    sheet = Image.new("RGB", (tile*3, (tile+40)*len(roots)), "#19182b")
    draw = ImageDraw.Draw(sheet)
    for j,root in enumerate(roots):
        cache = studio.BlpCache(root)
        for i,(path,center,yaw,span,label) in enumerate(VIEWS):
            unit = studio.parse_mdx_file(root/path,root)
            a = radians(yaw)
            eye = tuple(c+8*span*d for c,d in zip(center,(cos(a),sin(a),.055)))
            unit["cameras"] = [dict(position=eye,target=center,fovDeg=7.15,nearClip=1,farClip=2000)]
            seq = next(s for s in unit["seqs"] if s["name"] == "Stand")
            frame = studio.render_model_frame(unit,cache,seq["start"],seq_range=(seq["start"],seq["end"]),
                        width=tile*2,height=tile*2,ground="slate",camera_preset="cams")
            x,y = i*tile,j*(tile+40)
            sheet.paste(frame.resize((tile,tile),Image.Resampling.LANCZOS),(x,y+40))
            prefix = ("原版" if j==0 else "新版") if len(roots)>1 else "当前"
            draw.text((x+12,y+6),prefix+"    /    "+label,font=studio._load_font(19),fill="#e8e0ff")
    out.parent.mkdir(parents=True,exist_ok=True)
    sheet.save(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, help="Resource directory containing astra/ and shunguang/")
    parser.add_argument("--out", type=Path, default=Path("docs/art/MaterialCheck.png"))
    args = parser.parse_args()
    compare(([args.before] if args.before else [])+[RES],args.out)
