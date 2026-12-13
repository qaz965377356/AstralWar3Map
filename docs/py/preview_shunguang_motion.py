"""Pose and profile checks from the exported MDX, independent of game VFX."""
import math
from pathlib import Path
from PIL import Image, ImageDraw
from preview_character_face import RES, studio
OUT = Path(__file__).resolve().parents[1]/"art/shunguang"
UNIT = "shunguang/models/YeShunguang.mdx"
BEATS = [
    ("Q", "Attack Slam", [145,220,320,465,785]),
    ("W", "Spell", [117,220,320,435,605]),
    ("E", "Spell Throw", [110,220,550,670,765]),
    ("R", "Spell Slam Alternate", [0,350,685,950,1020]),
    ("步", "Walk", [0,105,210,280,420])]


def frame(m,cache,key,t,yaw,at,span,size):
    a=math.radians(yaw)
    axis=(math.cos(a),math.sin(a),.12)
    eye=tuple(c+8*span*d for c,d in zip(at,axis))
    m["cameras"]=[dict(position=eye,target=at,fovDeg=7.15,nearClip=1,farClip=3300)]
    seq=next(s for s in m["seqs"] if s["name"]==key)
    lo,hi=seq["start"],seq["end"]
    return studio.render_model_frame(m,cache,lo+t,seq_range=(lo,hi),width=size*2,height=size*2,
           ground="slate",camera_preset="cams").resize((size,size),Image.Resampling.LANCZOS)


def contact(tile=260,yaw=-53):
    sheet=Image.new("RGB",(5*tile,5*(tile+30)),"#1a182c")
    pen=ImageDraw.Draw(sheet)
    cache=studio.BlpCache(RES)
    m=studio.parse_mdx_file(RES/UNIT,RES)
    for j,(label,name,times) in enumerate(BEATS):
        for i,t in enumerate(times):
            x,y=i*tile,j*(tile+30)
            im=frame(m,cache,name,t,yaw,(10,0,92 if j==3 else 69 if j<4 else 59),212 if j==3 else 181 if j<4 else 140,tile)
            sheet.paste(im,(x,y))
            event=t-220 if j<3 else t+200 if j==3 else t
            pen.text((x+9,y+tile+3),f"{label}    {event:+} ms",fill="#ffdda7",font=studio._load_font(16))
    sheet.save(OUT/"Motion.png")


def profile(before,tile=340):
    sheet=Image.new("RGB",(4*tile,2*(tile+34)),"#19192c")
    pen=ImageDraw.Draw(sheet)
    for j,root in enumerate([Path(before),RES]):
        cache=studio.BlpCache(root)
        m=studio.parse_mdx_file(root/UNIT,root)
        # Compare the same fraction of a stride even when cycle lengths differ.
        walk=next(s for s in m["seqs"] if s["name"]=="Walk")
        stride=round((walk["end"]-walk["start"])*.22)
        for i,(key,t,yaw) in enumerate([("Stand",0,0),("Stand",0,-75),("Stand",0,110),("Walk",stride,85)]):
            x,y=i*tile,j*(tile+34)
            sheet.paste(frame(m,cache,key,t,yaw,(0,0,63),59,tile),(x,y))
            pen.text((x+9,y+tile+5),("原版" if j==0 else "新版")+f"   {key}    {yaw}°",
                     fill="#e4dcff",font=studio._load_font(17))
    sheet.save(OUT/"HipProfiles.png")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--before",type=Path)
    parser.add_argument("--yaw",type=float,default=-53)
    args=parser.parse_args()
    contact(yaw=args.yaw)
    if args.before:
        profile(args.before)
