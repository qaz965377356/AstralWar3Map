"""Synchronized MDX pose and Lua replay. Negative times are native pre-roll."""
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
from functools import lru_cache
import subprocess
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw
from preview_shunguang_motion import OUT, RES, studio
from skill_replay import SkillReplayClient

CACHE=studio.BlpCache(RES)
W,H=1120,504
LEFT=426
SLOTS={"q":("斩流光",1.0), "w":("踏影双飞",1.0),
       "e":("飞光剑阵",1.3), "r":("明心境 · 一剑开天",2.1)}


@lru_cache(None)
def model(path):
    return studio.parse_mdx_file(RES/path,RES)


def context(slot,frame):
    u=frame["units"][0]
    fly=u["flyHeight"]
    key=u["anim"]
    age=u["animAgeSec"]
    x=u["x"]
    items=[]
    ult=slot=="r"
    w=W-LEFT-2
    target=(247,0,180 if ult else 62)
    eye=(305,-1490,850 if not ult else 638)
    camera=studio._build_camera(eye,target,36 if ult else 25,w,H)
    light=np.array([.48,-.42,.77],dtype=np.float32)
    hero=model(u["modelPath"])
    track=studio._pick_seq_for_anim(hero,key,age)
    studio._collect_instance_draw_items(items,hero,CACHE,camera,light,*track,
        studio._unit_world_mat4(x,u["y"],u["terrainZ"]+fly,u["facingDeg"],1.15))
    for effect in frame["effects"]:
        m=model(effect["modelPath"])
        studio._collect_instance_draw_items(items,m,CACHE,camera,light,
            *studio._pick_vfx_time(m,effect["ageSec"]),effect["mat4"])
    fb=studio._make_ground_backdrop(w,H,"slate")
    depth=np.full((H,w),1e9,dtype=np.float32)
    for _,_,args in sorted(items,key=lambda v:(v[0],v[1])):
        side,nd,ns,wrap=args[-4:]
        studio._rasterize_triangle(fb,depth,*args[:-4],two_sided=side,no_depth_test=nd,
                                   no_depth_set=ns,simulate_addalpha=False,wrap_uv=wrap)
    canvas=Image.new("RGB",(W,H+68),"#191926")
    canvas.paste(Image.fromarray((255*np.clip(fb,0,1)).astype("uint8")),(LEFT+2,0))
    # Keep a second camera on the actor so VFX cannot hide the hand action.
    close=dict(hero)
    center=(9,0,94 if ult else 71)
    close["cameras"]=[dict(position=(658,-911,290),target=center,fovDeg=11 if ult else 9.4,
                           nearClip=1,farClip=3000)]
    pose=studio.render_model_frame(close,CACHE,track[0],seq_range=track[1],
               width=LEFT,height=H,ground="slate",camera_preset="cams")
    canvas.paste(pose,(0,0))
    pen=ImageDraw.Draw(canvas)
    pen.text((19,H+13),slot.upper()+"   "+SLOTS[slot][0],font=studio._load_font(25),fill="#ffe3ac")
    pen.text((LEFT+20,H+19),"Lua 技能回放   /   0.6 倍速",font=studio._load_font(18),fill="#cccadd")
    pen.text((W-20,H+18),f"{frame['t']:+.3f} s",anchor="ra",font=studio._load_font(20),fill="#ffe4ac")
    pen.rectangle((0,H+64,round(W*(frame["t"]+.225)/(SLOTS[slot][1]+.225)),H+67),fill="#ff996d")
    return canvas.tobytes()


def capture():
    client=SkillReplayClient(RES)
    try:
        for slot,(_,duration) in SLOTS.items():
            rec=client.record_skill("H012",slot,target_x=285,target_y=0,dummy_mode="none",
                                    duration=duration,dt=.025)
            assert rec["castOk"] and not rec["audit"]["errors"],rec["audit"]
            first=rec["frames"][0]["units"][0]
            for i in range(-9,0):
                u=dict(first,x=0,z=0,flyHeight=0,anim=first["anim"].removesuffix(" alternate"),
                       animAgeSec=max(0,.22+i*.025))
                yield slot,dict(units=[u],effects=[],t=i*.025)
            for frame in rec["frames"]:
                yield slot,frame
    finally:
        client.close()


if __name__=="__main__":
    frames=list(capture())
    tmp=OUT/"SkillSync.partial.mp4"
    cmd=[imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-f","rawvideo",
         "-s",f"{W}x{H+68}","-pix_fmt","rgb24","-r","24","-i","-","-pix_fmt","yuv420p",
         "-c:v","libx264","-threads","2","-crf","16","-movflags","+faststart",str(tmp)]
    sheet=Image.new("RGB",(W,4*(H+68)))
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for slot,frame in frames:
            data=context(slot,frame)
            if abs(frame["t"]-dict(q=.1,w=.15,e=.45,r=1.15)[slot])<.001:
                sheet.paste(Image.frombytes("RGB",(W,H+68),data),(0,list(SLOTS).index(slot)*(H+68)))
            proc.stdin.write(data)
    if proc.returncode:
        raise RuntimeError("Video encoding failed")
    tmp.replace(OUT/"SkillSync.mp4")
    sheet.resize((784,round(sheet.height*.7)),Image.Resampling.LANCZOS).save(OUT/"SkillSync.png")
