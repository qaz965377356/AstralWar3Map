"""Static contact sheets rendered from the actual exported MDX and BLP data."""
import argparse,sys
from pathlib import Path
from math import cos,sin,radians
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/vfx_studio"))
import render_preview as v
VIEWS=[("正面",0,0),("前侧",38,0),("左侧",90,0),("后侧",140,0),("背面",180,0),("右侧",-90,0)]
def frame(inputs):
    res,yaw,pitch,span,center,w,h,portrait,aa=inputs
    f="Jinhsi_Portrait.mdx" if portrait else "Jinhsi.mdx"
    m=v.parse_mdx_file(res/"jinhsi/models"/f,res)
    if not portrait:
        a,b=radians(yaw),radians(pitch)
        direction=(cos(a)*cos(b),sin(a)*cos(b),sin(b))
        eye=tuple(c+span*9*d for c,d in zip(center,direction))
        m["cameras"]=[dict(position=eye,target=center,fovDeg=6.36,nearClip=.01*span,farClip=span*18)]
    seq=m["seqs"][0]
    image=v.render_model_frame(m,v.BlpCache(res),seq['start'],seq_range=(seq['start'],seq['end']),
              width=w*aa,height=h*aa,ground="slate",camera_preset="cams")
    return image.resize((w,h),Image.Resampling.LANCZOS)
def run(res,out,quick):
    out.mkdir(exist_ok=True,parents=True)
    w,h=(358,630) if quick else (574,1010)
    aa=1 if quick else 2
    views=[(res,a,b,132,(0,0,61),w,h,False,aa) for _,a,b in VIEWS]
    views +=[(res,a,b,34,(0,0,104.2),w,w,False,aa) for a,b in [(0,0),(37,0),(90,0),(180,0)]]
    views +=[(res,0,0,0,0,w,w,True,aa),(res,146,52,96,(-7,0,61),w,w,False,aa)]
    with ProcessPoolExecutor(max_workers=6) as pool:
        pics=list(pool.map(frame,views))
    for i,im in enumerate(pics):
        im.save(out/("angle_%02d.png"%i))
    for name,idxs,labels,cols in [
        ("Turnaround",[0,1,2,3,4,5],[v[0] for v in VIEWS],3),
        ("Details",list(range(6,12)),["正面","四分之三","侧脸","后脑与发饰","游戏头像","战斗俯视"],3),
        ("Model",[0,1,4],["正面","前侧","背面"],3)]:
        height=pics[idxs[0]].height
        pad=14;bar=52
        canvas=Image.new('RGB',((w+pad)*cols+pad,76+(height+bar)*(len(idxs)//cols)+8),'#101928')
        draw=ImageDraw.Draw(canvas)
        draw.text((20,16),"今汐    J I N H S I",font=v._load_font(31),fill="#ffe7bb")
        draw.text((canvas.width-18,26),"H011    /    MDX 800     ·     3D 模型离屏预览",anchor="ra",font=v._load_font(18),fill="#aec7d9")
        for i,j in enumerate(idxs):
            x=pad+(i%cols)*(w+pad);y=76+(i//cols)*(height+bar)
            canvas.paste(pics[j],(x,y))
            draw.text((x+w//2,y+height+7),labels[i],anchor='ma',font=v._load_font(21),fill="#d5e6ec")
        canvas.save(out/(name+".png"))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument('--resource',type=Path,default=ROOT/'map/resource')
    p.add_argument('--out',type=Path,default=ROOT/'docs/art/jinhsi_rework/preview')
    p.add_argument('--quick',action='store_true')
    args=p.parse_args()
    run(args.resource,args.out,args.quick)
