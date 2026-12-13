"""Offline MDX motion study • python docs/py/preview_astra.py (imageio-ffmpeg)."""
import os
import subprocess
from concurrent.futures import ProcessPoolExecutor
from math import pi, sin, cos
from functools import lru_cache

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image, ImageDraw
from build_astra import ART, MODEL, RES, studio

W,H,FPS = 960,540,24
cache = studio.BlpCache(RES)


@lru_cache(None)
def model(key):
    path = RES/"dafeiyu/models/DeepSeekWhale.mdx" if key=="Whale" else MODEL/(key+".mdx")
    return studio.parse_mdx_file(path,RES)


def frame(idx):
    items = []
    time = idx/FPS
    if time<4:
        cam = studio._build_camera((374,0,145),(0,0,66),23,W,H)
    else:
        cam = studio._build_camera((0,-820,517),(0,0,100),33,W,H)
    light = np.array([.48,-.42,.77],dtype=np.float32)

    def place(key,anim,age,x,y,z,angle=0,scale=1):
        m = model(key)
        track = studio._pick_seq_for_anim(m,anim,age) if anim else studio._pick_vfx_time(m,age)
        studio._collect_instance_draw_items(items,m,cache,cam,light,*track,
                                            studio._unit_world_mat4(x,y,z,angle,scale))

    if time<4:
        title = "白龙巡游"
        place("AstraDragon","Walk",time,0,0,0,360*(time/4-sin(time*pi/2)/(2*pi))-20)
    else:
        k = int((time-4)/3)
        t = time-4-3*k
        title = ["星露回春","白龙庇佑","群星降临"][k]
        anim = "Spell Channel" if k==2 else "Spell"
        place("AstraDragon",anim if t<1.7 else "Stand",t if t<1.7 else t-1.7,-184,62,58,-35,1.23)
        place("Whale","Stand",time,181,-62,0,-125,1.10)
        if t<1.48:
            place("Invocation",None,t,-184,62,0,0,.83)
        if .5 <= t < 1:
            q = 2*t-1
            place("GuidingStar",None,t-.5,-184+365*q,62-124*q,156-110*q+175*sin(pi*q))
        if t>=1:
            place(["StarDew","ScaleWard","Starfall"][k],None,t-1,181,-62,0)
    fb = studio._make_ground_backdrop(W,H,"slate")
    zbuf = np.full((H,W),1e9,dtype=np.float32)
    for _,_,args in sorted(items,key=lambda q:(q[0],q[1])):
        side,nd,ns,wrap = args[-4:]
        studio._rasterize_triangle(fb,zbuf,*args[:-4],two_sided=side,no_depth_test=nd,
                                   no_depth_set=ns,simulate_addalpha=False,wrap_uv=wrap)
    im = Image.fromarray((255*np.clip(fb,0,1)).astype("uint8"))
    d = ImageDraw.Draw(im)
    d.text((28,20),"ASTRA   /   群星大人",font=studio._load_font(17),fill="#c9bcfa")
    d.text((28,46),title,font=studio._load_font(28),fill="#ffedc9")
    d.text((W-26,H-24),"MDX800   ·   离屏动作预览",anchor="rs",font=studio._load_font(14),fill="#b0aac4")
    return im.tobytes()


if __name__ == "__main__":
    import imageio_ffmpeg
    with ProcessPoolExecutor(3) as pool:
        ff = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo",
            "-s",f"{W}x{H}","-pix_fmt","rgb24","-r",str(FPS),"-i","-","-pix_fmt","yuv420p","-c:v",
            "libx264","-crf","16","-movflags","+faststart",str(ART/"Astra.partial.mp4")],stdin=subprocess.PIPE)
        for i,buf in enumerate(pool.map(frame,range(FPS*13))):
            ff.stdin.write(buf)
            if i in (0,132,204,276):
                Image.frombytes("RGB",(W,H),buf).save(MODEL.parents[3]/"tools/vfx_toolkit/cache"/f"astra{i}.png")
        ff.stdin.close()
        if ff.wait()!=0:
            raise RuntimeError("Failed to encode Astra.mp4")
    (ART/"Astra.partial.mp4").replace(ART/"Astra.mp4")
