"""Render the actual H011 Lua casts and MDX, with no added combat effects."""
import argparse
import sys
import subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"tools/vfx_studio"))
import render_preview as studio
from skill_replay import SkillReplayClient

RES = ROOT/"map/resource"
OUT = ROOT/"docs/art/jinhsi_rework/preview"
SIGNS = [
    ("q", "踏光斩", "沿途斩击，点亮光印", 470, (295,0,820), .66, .13),
    ("w", "游龙护身", "护盾持续 4 秒，命中点亮龙印", 175, (0,0,805), 1.02, .15),
    ("e", "贯日龙息", "消耗双印，贯穿至落点", 650, (135,0,1390), .80, .12),
    ("r", "岁龙天降", "0.65 秒后落地，命中补满双印", 545, (370,120,1570), 1.38, .55),
]


def render(item, folder):
    out_tmp = Path(folder)
    key, name, text, reach, framing, duration, contact = item
    size = 640
    client = SkillReplayClient(RES)
    try:
        rec = client.record_skill("H011", key, target_x=reach, target_y=0,
                                  terrain_mode="flat", dt=.025, duration=2.)
    finally:
        client.close()
    assert not rec["audit"]["errors"], rec["audit"]
    indices = list(range(round(duration/.025)))
    board = studio.render_skill_storyboard(rec, RES, studio.BlpCache(RES),
                    cell=size, ground="slate", frame_indices=indices, framing=framing, guides=False)
    for i in indices:
        x = 8 + i*(size+8)
        scene = board.crop((x,54,x+size,54+size))
        card = Image.new("RGB", (960,640), "#101622")
        card.paste(scene, (320,0))
        pen = ImageDraw.Draw(card)
        def label(x,y,s,pt,color):
            pen.text((x,y),s,fill=color,font=studio._load_font(pt))
        label(32,42,"今汐    /    J I N H S I",21,"#edcf99")
        label(32,168,key.upper(),68,"#78e6ee")
        label(32,263,name,37,"#ffebc8")
        label(32,338,text,16,"#c1cedc")
        label(32,526,"技能回放    /    0.5×",17,"#a5bdcd")
        label(32,564,f"H011     ·     {i*25:04d} ms",16,"#8aa7ba")
        pen.line((320,638,320+639*(i+1)/len(indices),638),fill="#edcf99",width=3)
        card.save(out_tmp/f"{key}{i:03}.png")
        if i == round(contact/.025):
            scene.save(out_tmp/f"{key}.png")
    return [out_tmp/f"{key}{i:03}.png" for i in indices]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    import tempfile
    with tempfile.TemporaryDirectory() as temp:
        with ProcessPoolExecutor(max_workers=4) as pool:
            clips = list(pool.map(render, SIGNS, [temp]*len(SIGNS)))
        sheet = Image.new("RGB",(1328,1496),"#101622")
        pen = ImageDraw.Draw(sheet)
        pen.text((16,14),"今汐    /    J I N H S I",font=studio._load_font(31),fill="#ffe7bb")
        pen.text((1312,27),"H011     ·     技能离屏回放",anchor="ra",font=studio._load_font(18),fill="#aec7d9")
        for i, (key,name,*_) in enumerate(SIGNS):
            x,y = 16+(i%2)*656,76+(i//2)*702
            sheet.paste(Image.open(Path(temp)/f"{key}.png"),(x,y))
            pen.text((x+320,y+648),f"{key.upper()}    {name}",anchor="ma",font=studio._load_font(24),fill="#ffdfaa")
        sheet.save(OUT/"Skills.png")
        cmd = [args.ffmpeg,"-loglevel","error","-y","-f","image2pipe","-vcodec","png",
               "-r","20","-i","-","-c:v","libx264","-crf","16","-pix_fmt","yuv420p",
               "-movflags","+faststart",str(OUT/"Skills.mp4")]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            for clip in clips:
                for f in clip+clip[-1:]*4:
                    proc.stdin.write(f.read_bytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("ffmpeg encoding failed")
