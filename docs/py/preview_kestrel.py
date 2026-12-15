"""Fixed-camera contact frames rendered from the final H007 binaries."""
from math import cos, radians, sin
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/vfx_studio'))
import render_preview as studio

ART = ROOT/'docs/art/kestrel'
RES = ROOT/'map/resource'


def render():
    cache = studio.BlpCache(RES)
    hero,portrait = [studio.parse_mdx_file(RES/f'ranger/models/WindKestrel{suffix}.mdx',RES)
                     for suffix in ('','_Portrait')]

    def sheet(file,views,cols,w,h):
        page = Image.new('RGB',((w+8)*cols+8,(h+44)*(len(views)//cols)+8),'#0d1822')
        draw = ImageDraw.Draw(page)
        for i,(label,action,ms,yaw,pitch) in enumerate(views):
            model = portrait if action=='Portrait' else hero
            clip = next(s for s in model['seqs'] if s['name']==action)
            if model is hero:
                a,b = radians(yaw),radians(pitch)
                axis = cos(a)*cos(b),sin(a)*cos(b),sin(b)
                focus = (-60,0,12) if action in ('Death','Decay') else (3,0,70)
                eye = tuple(x+1260*d for x,d in zip(focus,axis))
                model['cameras'] = [dict(position=eye,target=focus,fovDeg=7.15,nearClip=2,farClip=2500)]
            frame = studio.render_model_frame(model,cache,clip['start']+ms,
                seq_range=(clip['start'],clip['end']),width=2*w,height=2*h,camera_preset='cams')
            x,y = 8+i%cols*(w+8),8+i//cols*(h+44)
            page.paste(frame.resize((w,h),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+10,y+h+9),label,font=studio._load_font(17),fill='#ffe1ab')
        page.save(ART/file)

    sheet('Sylvia.png',[('希尔维娅  /  待机','Stand',120,-27,3),('战斗视角  /  56°','Stand Ready',350,27,56),
                        ('贯穿普攻  /  285 ms','Attack - 1',285,-59,5),('3D 头像','Portrait',350,0,0)],2,454,506)
    poses = [('Stand',250,0,0),('Stand',250,90,0),('Stand',250,180,0),
             ('Walk',75,85,0),('Walk',295,85,0),('Spell',220,-45,3),
             ('Attack - 1',156,-66,5),('Attack - 1',263,-66,5),('Attack - 1',308,-66,5),
             ('Attack - 2',285,-66,5),('Death',710,90,40),('Decay',1100,90,40)]
    sheet('Motion.png',[(f'{n}   {t} ms',n,t,y,p) for n,t,y,p in poses],3,328,320)


if __name__=='__main__':
    render()
