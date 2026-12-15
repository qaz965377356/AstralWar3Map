"""Inspect the actual H009 binaries from a map/resource tree at fixed angles."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
from functools import lru_cache
from math import cos, sin, radians
from pathlib import Path
import sys
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/vfx_studio'))
import render_preview as v


def render(root,out):
    cache = v.BlpCache(root)
    hero = v.parse_mdx_file(root/'astral/models/AstralMaiden.mdx',root)
    portrait = v.parse_mdx_file(root/'astral/models/AstralMaiden_Portrait.mdx',root)
    out.mkdir(parents=True,exist_ok=True)

    def sheet(file,views,cols,w,h,span,center):
        page = Image.new('RGB',(w*cols,(h+38)*(len(views)//cols)),'#10121e')
        draw = ImageDraw.Draw(page)
        for i,(label,action,ms,yaw,pitch) in enumerate(views):
            model = portrait if action.startswith('Portrait') else hero
            clip = next(s for s in model['seqs'] if s['name']==action)
            if model is hero:
                a,b = radians(yaw),radians(pitch)
                axis = cos(a)*cos(b),sin(a)*cos(b),sin(b)
                focus = (-60,0,12) if action in ('Death','Decay') else center
                eye = tuple(x+8*span*d for x,d in zip(focus,axis))
                model['cameras'] = [dict(position=eye,target=focus,fovDeg=7.15,
                                          nearClip=.01*span,farClip=20*span)]
            im = v.render_model_frame(model,cache,clip['start']+ms,seq_range=(clip['start'],clip['end']),
                                      width=w*2,height=h*2,camera_preset='cams',ground='slate')
            x,y = i%cols*w,i//cols*(h+38)
            page.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
            draw.text((x+14,y+h+6),label,font=v._load_font(17),fill='#ffe1ab')
        page.save(out/file)
    sheet('Lumina.png',[('露米娜  /  待机','Stand',0,-21,1),('战斗视角','Stand Ready',420,17,51),
                         ('星冠扫射  /  展翼','Spell Channel',230,10,4),('3D 头像','Portrait',300,0,0)],
          2,528,506,162,(0,0,65))
    sheet('Motion.png',[(n+'  '+str(t)+' ms',n,t,y,p) for n,t,y,p in [
          ('Stand',250,0,0),('Stand',250,90,0),('Stand',250,180,0),('Walk',65,82,0),
          ('Walk',265,82,0),('Attack - 1',156,-54,5),('Attack - 1',220,-54,5),
          ('Attack - 2',285,-54,5),('Spell',220,-20,4),('Spell Channel',220,0,2),
          ('Death',730,90,40),('Decay',1200,90,40)]],4,304,340,166,(-13,0,65))


def compare_heads(before, after, out):
    """Match both meshes to the same camera, including distance, projection and look-at point."""
    w,h=370,402
    sheet=Image.new('RGB',(w*4,2*(h+41)),'#101523')
    draw=ImageDraw.Draw(sheet)
    for j,root in enumerate((before,after)):
        cache=v.BlpCache(root)
        hero=v.parse_mdx_file(root/'astral/models/AstralMaiden.mdx',root)
        seq=next(s for s in hero['seqs'] if s['name']=='Stand')
        for i,(title,yaw,pitch,span,z) in enumerate([
                ('全身',-12,2,142,65),('正面',0,0,36,106),('转侧',-42,1,36,106),
                ('战斗视角',18,46,65,94)]):
            a,b=radians(yaw),radians(pitch)
            center=(0,0,z)
            axis=cos(a)*cos(b),sin(a)*cos(b),sin(b)
            eye=tuple(c+span*8*d for c,d in zip(center,axis))
            hero['cameras']=[dict(position=eye,target=center,fovDeg=7.15,
                                  nearClip=.01*span,farClip=20*span)]
            frame=v.render_model_frame(hero,cache,seq['start'],seq_range=(seq['start'],seq['end']),
                                       width=w*3,height=h*3,camera_preset='cams',ground='slate')
            x,y=w*i,j*(h+41)
            draw.text((x+16,y+8),('调整前' if j==0 else '调整后')+'  /  '+title,
                      font=v._load_font(17),fill='#c0c6df' if j==0 else '#ffdc90')
            sheet.paste(frame.resize((w,h),Image.Resampling.LANCZOS),(x,y+41))
    sheet.save(out/'HeadComparison.png')


# Cache only inside each render worker. The source is the packaged MDX, including CAMS.
@lru_cache(None)
def model(root, suffix):
    return v.parse_mdx_file(root/('astral/models/AstralMaiden'+suffix+'.mdx'),root)


@lru_cache(None)
def cached_textures(root):
    return v.BlpCache(root)


def movie_frame(job):
    root, folder, n = job
    size = 720
    cache = cached_textures(root)
    if n < 120:
        portrait=n>=84
        m=model(root,'_Portrait' if portrait else '')
        seq=m['seqs'][0]
        if not portrait:
            a=radians(-14+360*n/84)
            m['cameras']=[dict(position=(1270*cos(a),1270*sin(a),180),target=(0,0,64),
                               fovDeg=6.60,nearClip=1,farClip=2550)]
        image=v.render_model_frame(m,cache,(n*50)%2100,seq_range=(seq['start'],seq['end']),
                                   width=size*2,height=size*2,camera_preset='cams',ground='slate')
        label='3D 头像' if portrait else '模型转台   /   待机'
    else:
        q=n<180
        rec=json.loads((folder/('q.json' if q else 'r.json')).read_text())
        idx=n-(120 if q else 180)
        if q and idx>=20: idx=round((idx-20)*.35)
        sheet=v.render_skill_storyboard(rec,root,cache,cell=size*2,ground='slate',frame_indices=[idx],guides=False)
        image=sheet.crop((8,54,8+size*2,54+size*2))
        label=('Q    星芒折射  ·  '+('原速' if n<140 else '0.35× 慢放')) if q else 'R    天穹极光 · 星冠扫射'
    page=Image.new('RGB',(size,800),'#101828')
    draw=ImageDraw.Draw(page)
    draw.text((22,20),'星穹圣女 · 露米娜',font=v._load_font(23),fill='#f6d997')
    draw.text((size-22,21),label,anchor='rt',font=v._load_font(19),fill='#e7f2ff')
    page.paste(image.resize((size,size),Image.Resampling.LANCZOS),(0,61))
    draw.line((0,789,size*(n+1)/293,789),width=3,fill='#6adeeb')
    page.save(folder/f'{n:03d}.png')


def video(root,out,ffmpeg):
    from skill_replay import SkillReplayClient
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        client=SkillReplayClient(root)
        try:
            for key in ('q','r'):
                rec=client.record_skill('H009',key,terrain_mode='slope',dummy_mode='pack',dt=.05)
                if rec['audit']['errors'] or not rec['castOk']:
                    raise ValueError(rec['audit'])
                (folder/(key+'.json')).write_text(json.dumps(rec))
        finally:
            client.close()
        with ProcessPoolExecutor(5) as pool:
            list(pool.map(movie_frame,((root,folder,n) for n in range(293)),chunksize=5))
        subprocess.run([ffmpeg,'-v','error','-framerate','20','-i',str(folder/'%03d.png'),
                        '-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',
                        '-y',str(out/'Lumina.mp4')],check=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource',type=Path,default=ROOT/'map/resource')
    parser.add_argument('--before',type=Path,help='Previous map/resource tree for fixed camera comparison')
    parser.add_argument('--out',type=Path,default=ROOT/'docs/art/lumina')
    parser.add_argument("--ffmpeg",help="Also render the 20 fps turntable and Q/R replay")
    args = parser.parse_args()
    render(args.resource,args.out)
    if args.before: compare_heads(args.before,args.resource,args.out)
    if args.ffmpeg: video(args.resource,args.out,args.ffmpeg)
