"""Render both H012 forms from the MDX files the map actually imports."""
from functools import lru_cache
from math import cos, sin, pi
import subprocess
import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
from PIL import Image, ImageDraw
from build_spire_regalia import studio
from build_shunguang import RES, OUT, ART, icon

cache = studio.BlpCache(RES)


@lru_cache(None)
def read_model(portrait):
    return studio.parse_mdx_file(OUT/"models"/("YeShunguang_Portrait.mdx" if portrait else "YeShunguang.mdx"),RES)


def frame(name, phase, eye, target, fov, size):
    m = dict(read_model(name=="Portrait"))
    width,height = (size,size) if isinstance(size,int) else size
    if eye:
        m["cameras"] = [dict(position=eye,target=target,fovDeg=fov,nearClip=1,farClip=2000)]
    a,b = next((s["start"],s["end"]) for s in m["seqs"] if s["name"]==name)
    return studio.render_model_frame(m,cache,a+(b-a)*phase,seq_range=(a,b),width=width,height=height,
                                     ground="slate",camera_preset="cams")


def sheet(d7rs=False, *, write_icons=True):
    tile = 480
    im = Image.new("RGB",(tile*3,2*(tile+42)),"#151623")
    pen = ImageDraw.Draw(im)
    views = [
        ("常态","Stand",.01,(580,0,65),(0,0,61),13.5),
        ("背面","Stand",.01,(-580,0,69),(-4,0,61),13.5),
        ("头像","Portrait",.1,None,None,None),
        ("白发形态","Stand Alternate",.26,(451,-164,90),(0,0,61),16.6),
        ("明心境 · 腾空","Spell Slam Alternate",.441,(348,-176,166),(1,0,94),32),
        ("变身特写","Stand Alternate",0,(100,7,111),(0,0,104),22)]
    if d7rs:
        views = [
            ("常态 · 正面","Stand",0,(475,-70,92),(0,-8,63),18.8),
            ("明心境 · 白形态","Stand Alternate",0,(475,-70,92),(0,-8,63),18.8),
            ("头像 · CAMS","Portrait",0,None,None,None),
            ("行走 · 背面","Walk",.25,(-420,135,97),(-5,0,63),20.5),
            ("战斗俯角 · 斩流光 220 ms","Attack Slam",.22,(260,-300,530),(15,0,68),17),
            ("明心境 · 举剑 684 ms","Spell Slam Alternate",684/1550,(300,-280,166),(0,0,92),30)]
    for i,(label,seq,phase,eye,target,fov) in enumerate(views):
        img = frame(seq,phase,eye,target,fov,tile*2)
        if seq=="Portrait" and write_icons:
            icon("BTNYeShunguang",img.resize((360,360),Image.Resampling.LANCZOS))
        x,y = i%3*tile,i//3*(tile+42)
        im.paste(img.resize((tile,tile),Image.Resampling.LANCZOS),(x,y))
        pen.text((x+18,y+tile+6),label,font=studio._load_font(21),fill="#ffe7c7")
    im.save(ART/("D7RS.png" if d7rs else "hero.png"))


FPS = 24


def movie_frame(i):
    t = i/FPS
    if t<4:
        title,seq,phase = "常态 · 巡行", "Walk", (t/.56)%1
        angle = 2*pi*(t/4-sin(t*pi/2)/(2*pi))-.45
        eye,center,fov = (370*cos(angle),370*sin(angle),107),(0,0,62),22
    elif t<6:
        title,seq,phase = "常态 · 回身", "Stand", (t-4)/2
        eye,center,fov = (110,-16,112),(0,0,104),21
    elif t<8:
        title,seq,phase = "白发 · 变身", "Stand Alternate", (t-6)/2
        eye,center,fov = (110,-16,112),(0,0,104),21
    elif t<10:
        age = t-8
        title = "白发 · 腾空与落地"
        if age < .42:
            seq,phase = "Spell Channel Alternate",age/.9
        else:
            seq,phase = "Spell Slam Alternate",min(1,(age-.42)/1.55)
        eye,center,fov = (294,-298,153),(0,0,93),29
    else:
        title,seq,phase = "常态 · 收势", "Stand", (t-10)/2
        eye,center,fov = (370,110,112),(0,0,62),22
    img = frame(seq,phase,eye,center,fov,(960,540)).convert("RGB")
    draw = ImageDraw.Draw(img)
    draw.text((30,22),"H012    /    叶瞬光",font=studio._load_font(20),fill="#ffddb0")
    draw.text((30,52),title,font=studio._load_font(26),fill="#faf1e6")
    draw.text((934,513),"MDX800   ·   双形态离屏预览",anchor="rs",font=studio._load_font(15),fill="#bbc1d3")
    return img.tobytes()


def movie():
    import imageio_ffmpeg
    with subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),"-y","-loglevel","error","-f","rawvideo",
            "-pix_fmt","rgb24","-s","960x540","-r",str(FPS),"-i","-","-pix_fmt","yuv420p","-c:v","libx264","-threads","2",
            "-crf","16","-movflags","+faststart",str(ART/"Forms.partial.mp4")],stdin=subprocess.PIPE) as ff:
        for i in range(12*FPS):
            ff.stdin.write(movie_frame(i))
    if ff.returncode:
        raise RuntimeError("Failed to encode Forms.mp4")
    (ART/"Forms.partial.mp4").replace(ART/"Forms.mp4")


if __name__=="__main__":
    import sys
    sheet(d7rs=any("D7_" in t["path"] for t in read_model(False)["textures"]))
    if "--movie" in sys.argv:
        movie()

