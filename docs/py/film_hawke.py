"""Render H004 clips and current real Lua casts with the studio renderer at 0.65x."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw
from preview_founders import ROOT, frame, studio
from skill_replay import SkillReplayClient

RES = ROOT / 'map/resource'
SIZE = 480
# Clip duration in 50 ms samples.
SHOTS = [('Stand', 56, '全身转面', '肩腰、腿长与披风'), ('Portrait', 24, '铁幕统帅', '日冠与银鬓'), ('Walk', 21, '持盾行进', '支撑脚与披摆'),
         ('Attack - 1',15,'前送盾击','蓄力 / 接触 / 收势'), ('q',17,'裂阵盾击','盾沿前压，震波外扩'),
         ('w',19,'圣盾壁垒','两层护壁错时升起'), ('e',18,'威慑破甲','紫色裂纹向外崩解'),
         ('eq',31,'震慑','破甲后盾击'), ('r',48,'不屈号令','三次号令逐次减弱')]


def render(job):
    index, first, last, folder = job
    key, count, title, note = SHOTS[index]
    cache = studio.BlpCache(RES)
    ticks = list(range(first,last))
    if key.islower():
        with closing(SkillReplayClient(RES)) as client:
            rec = client.record_skill('H004',key,target_x=240,target_y=90,
                                      terrain_mode='slope',dummy_mode='pack',duration=3)
        if rec['audit']['errors']:
            raise ValueError(rec['audit']['issues'])
        sheet = studio.render_skill_storyboard(rec,RES,cache,cell=SIZE,frame_indices=ticks,guides=False)
    else:
        name = 'SunBastion_Portrait' if key == 'Portrait' else 'SunBastion'
        model = studio.parse_mdx_file(RES/'aegis/models'/f'{name}.mdx',RES)
        seq = next(s for s in model['seqs'] if s['name']==key)
    for col,i in enumerate(ticks):
        if key.islower():
            x=8+col*(SIZE+8)
            tile=sheet.crop((x,54,x+SIZE,54+SIZE))
        else:
            t = i*50 % (seq['end']-seq['start'])
            yaw = 360*i/(count-1) if key=='Stand' else 53 if key=='Walk' else 32
            tile=frame(model,cache,key,t,yaw,7,SIZE,1.44 if key=='Stand' else 1.52)
        image=Image.new("RGB",(800,SIZE),"#101724")
        image.paste(tile,(320,0))
        draw=ImageDraw.Draw(image)
        def text(y, msg, pt, color):
            draw.text((31,y),msg,fill=color,font=studio._load_font(pt))
        text(38,'H004   /   霍克',22,'#f6cd7a')
        text(146,key.upper(),18,'#79d9fa')
        text(185,title,36,'#f3f7ff')
        text(247,note,18,'#bed5e2')
        text(404,'离屏预览   ·   0.65×',17,'#9eadc2')
        draw.line((31,362,285,362),fill='#29394e',width=3)
        draw.line((31,362,31+254*(i+1)/count,362),fill='#f6cd7a',width=3)
        image.save(folder/f'{index}_{i:03}.png')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--ffmpeg',default='ffmpeg')
    parser.add_argument('--out',type=Path,default=ROOT/'build/hawke-v2/Hawke.mp4')
    args=parser.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.out.parent) as tmp:
        folder=Path(tmp)
        jobs=[(idx,i,min(i+10,n),folder) for idx,(_,n,_,_) in enumerate(SHOTS) for i in range(0,n,10)]
        with ProcessPoolExecutor(4) as pool:
            for i,_ in enumerate(pool.map(render,jobs)):
                print(i+1,'/',len(jobs),flush=True)
        target=folder/'out.mp4'
        subprocess.run([args.ffmpeg,'-loglevel','error','-framerate','13','-pattern_type','glob',
                        '-i',str(folder/'*.png'),'-c:v','libx264','-crf','15','-pix_fmt','yuv420p',
                        '-movflags','+faststart',str(target)],check=True)
        target.replace(args.out)


if __name__=='__main__':
    main()
