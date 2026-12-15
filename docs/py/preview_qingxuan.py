"""Record the actual H008 replay, including the persistent swords. Requires ffmpeg."""
import argparse
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "map/resource"
sys.path.insert(0, str(ROOT/"tools/vfx_studio"))
from skill_replay import SkillReplayClient
import render_preview as studio

FPS = 24
SIZE = 640
SHOTS = [
    ("q", -85, -455, (0,0,257), 3.50, 4.96, "双剑随心", "青、金双剑各自悬浮", "背后双剑"),
    ("q", 390, -76, (244,-32,941), 0., 3.58, "一剑开莲", "施法同时发出青剑", "青剑归位"),
    ("wqer", 487, -63, (375,-42,1210), 0., 4.37, "并蒂 · 归宗", "W 聚敌，Q 落下巨剑", "金剑归位"),
    ("e", 22, -315, (0,-113,604), 0., 3.65, "御风还真", "护身期间收剑回蓝", "御风护身"),
    ("q", 154, -460, (0,0,259), 3.48, 4.67, "双剑随心", "每剑离身 3 秒归位", "清玄"),
]


def take(job):
    scene, folder, first, last = job
    key,tx,ty,framing,begin,end,title,subtitle,still = SHOTS[scene]
    client = SkillReplayClient(RES)
    try:
        rec = client.record_skill("H008",key,target_x=tx,target_y=ty,duration=end,dt=1/FPS,
                                  terrain_mode="flat",dummy_mode="single")
    finally:
        client.close()
    assert not rec["audit"]["errors"], rec["audit"]
    indices = list(range(first,last))
    sheet = studio.render_skill_storyboard(rec,RES,studio.BlpCache(RES),cell=SIZE,
            ground="slate",frame_indices=indices,framing=framing,guides=False)
    for col,tick in enumerate(indices):
        x=8+col*(SIZE+8)
        board=Image.new("RGB",(960,SIZE),"#0e1724")
        board.paste(sheet.crop((x,54,x+SIZE,54+SIZE)),(320,0))
        pen=ImageDraw.Draw(board)
        def label(x,y,text,pt,color):
            pen.text((x,y),text,font=studio._load_font(pt),fill=color)
        label(33,43,"青莲剑仙    /    清玄",21,"#eac886")
        label(33,175,"H008    "+("待机" if begin else key.upper()),19,"#9dacc4")
        label(30,220,title,36,"#e6fff9")
        t=tick/FPS
        if len(key)>1 and t>=1.2:
            subtitle = "E 开盾，R 锁定剑阵" if t<2.3 else "剑阵内收，巨剑镇落" if t<3 else "双剑依次归位"
        label(32,291,subtitle,18,"#b1c6d7")
        if not begin:
            casts=[event["time"] for event in rec["telemetry"]["castAreas"] if event["phase"]=="cast"]
            for i,(name,color,at) in enumerate([("青剑","#60eddf",casts[0]),("金剑","#ffcb74",casts[1] if len(casts)>1 else 10)]):
                left = at+3-t if at<=t<at+3 else 0
                y=399+i*58
                label(33,y,name,18,color)
                label(154,y,("归位 %.1f s"%max(.1,left)) if left>.001 else "就绪",17,color)
                pen.line((34,y+32,263,y+32),fill="#304051",width=4)
                pen.line((34,y+32,34+int(229*(1-left/3)),y+32),fill=color,width=4)
        label(33,568,"Lua 技能回放    /    0.75×",16,"#9dacc4")
        pen.line((320,SIZE-2,320+(SIZE-1)*(t-begin)/(end-begin),SIZE-2),fill="#c5a66e",width=3)
        board.save(Path(folder)/f"{scene}_{tick:04}.png")
    return scene,first,last


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--ffmpeg",default="ffmpeg")
    p.add_argument("--out",type=Path,default=ROOT/"build/qingxuan")
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as temp:
        jobs=[(i,temp,k,min(k+12,round(end*FPS))) for i,(_,_,_,_,begin,end,*_) in enumerate(SHOTS)
              for k in range(round(begin*FPS),round(end*FPS),12)]
        with ProcessPoolExecutor(5) as pool:
            for scene,first,last in pool.map(take,jobs): print("Rendered",scene,first,last,flush=True)
        seq=sorted(Path(temp).glob("*.png"))
        with subprocess.Popen([args.ffmpeg,"-loglevel","error","-y","-f","image2pipe","-framerate","18",
                "-vcodec","png","-i","-","-c:v","libx264","-crf","15","-pix_fmt","yuv420p","-movflags","+faststart",
                str(args.out/"Qingxuan.mp4")],stdin=subprocess.PIPE) as proc:
            for f in seq: proc.stdin.write(f.read_bytes())
            proc.stdin.close()
            if proc.wait(): raise RuntimeError("ffmpeg")
        for name in ("0_0096","1_0003","2_0018","2_0046","2_0069","3_0005"):
            (args.out/(name+".png")).write_bytes((Path(temp)/(name+".png")).read_bytes())
        print(len(seq),"frames")


if __name__=="__main__":
    main()
