"""Original H009 master. Run with Python 3.10+ and --output for an isolated map tree."""
import argparse
import json
import subprocess
from math import acos, atan2, cos, degrees, hypot, pi, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/vfx_studio'))

from hero_asset_pipeline import HeroPipeline, HeroPlan, Part
from hero_mdx_finalize import portrait_camera
from hero_rig_retarget import Rig, calibrate, matrix_groups
from lumina_sculpt import TIARA, head_space, sculpt
from lumina_surface import sheets, write_textures


def skeleton():
    joints, ids = [], {}
    def add(name,parent,xyz):
        ids[name] = len(joints)
        joints.append((name,ids.get(parent),xyz))
    add('Root',None,(0,0,0))
    add('Pelvis','Root',(0,0,66))
    add('Spine','Pelvis',(0,0,76))
    add('Chest','Spine',(0,0,91))
    add('Head','Chest',(0,0,98))
    add('Halo','Head',head_space((-8,0,110)))
    add('Skirt','Pelvis',(0,0,71))
    add('Train','Skirt',(-8,0,51))
    for s,k in [(-1,'R'),(1,'L')]:
        add('Arm'+k,'Chest',(0,s*8.6,95.5))
        add('LowerArm'+k,'Arm'+k,(-.73,s*13.47,82.12))
        add('Hand'+k,'LowerArm'+k,(3.2,s*21.3,67.5))
        add('Thigh'+k,'Pelvis',(0,s*4.24,66))
        add('Calf'+k,'Thigh'+k,(1.8,s*3.8,40.5))
        add('Foot'+k,'Calf'+k,(0,s*4.84,9))
        add('Hair'+k,'Head',head_space((-7,s*5,102)))
        add('Tip'+k,'Hair'+k,head_space((-11,s*6,87.5)))
        add('Wing'+k,'Chest',(-6,s*7,88))
    add('Focus','HandR',(9,-28,66))
    return joints, ids


def stride(phase, height):
    """315 u/s at usca=1.15. The supporting ankle travels backwards against unit motion."""
    speed = 315/1.15
    time = (phase+.2)%.4-.2
    lift = max(0,(abs(time)-.072)/.128)
    x = -speed*time
    if lift:
        # Hermite return from the end of stance to the midpoint of swing.
        x += (1 if time>0 else -1)*speed*.2*lift*lift*(3-2*lift)
    drop = 57+height-10*sin(lift*pi/2)**2
    a,b = hypot(25.5,1.8),hypot(31.5,1.8)
    d = min(a+b,hypot(x,drop))
    direction = atan2(x,drop)
    upper = direction+acos((d*d+a*a-b*b)/(2*d*a))
    lower = direction-acos((d*d+b*b-a*a)/(2*d*b))
    hip = degrees(atan2(1.8,25.5)-upper)
    knee = degrees(atan2(-1.8,31.5)-lower)-hip
    return hip,knee,-hip-knee+9*lift


def movement(bones,ids):
    # Pin the ANcl cast point (220ms) and the attack launch (285ms) in both attack variants.
    clips = []
    def sample(name, duration, times, loop=True):
        start = clips[-1][2]+100 if clips else 0
        clips.append((name,start,start+duration,not loop))
        for t in times:
            angles, height = pose(t,name,duration,-1 if name=='Attack - 2' else 1)
            for key,value in angles.items():
                bones[ids[key]]['rot'].append((start+t,*value))
            bones[0].setdefault('trn',[]).append((start+t,0,0,height))

    def pose(t,kind,duration,side=1):
        phase = tau*t/duration
        breath = sin(phase)
        walk = kind=='Walk'
        channel = kind=='Spell Channel'
        death = kind in ('Death','Decay')
        strike = kind in ('Attack - 1','Attack - 2','Spell')
        spell = kind=='Spell'
        step = cos(phase) if walk else 0
        fall = min(1,t/730) if kind=='Death' else int(kind=='Decay')
        attack = {0:0,117:-.33,156:-.35,220:.95,285:1,425:.56,680:0}.get(t,0) if strike else 0
        cast = {0:.83,117:.68,220:1,510:.96,970:.91,1430:1,1900:.83}.get(t,0) if channel else 0
        # During channel the upper torso twists about Z. The neck counters this turn to keep the crown on axis.
        twist = (23-3*side)*attack + 7*step + (cast-.83)*30*int(channel)
        height = (-3.2-3.6*sin(phase)**2 if walk else .5*breath) if not strike else -.85*attack
        if channel or kind.startswith('Stand'): height = 0
        if death: height = -1.5*fall - (30*t/duration if kind=='Decay' else 0)
        angles = {
            'Chest':(0,0 if channel else 8*attack + 5*int(walk),twist),
            'Head':(0,0 if channel else -5*attack + 1.8*breath, -twist if channel else -twist*.62),
            'Pelvis':(0,0,0),
            'Halo':(4*breath,0,0),
            'Skirt':(0,5*int(walk)+3*cast+2*breath,2*step),
            'Train':(0,6*int(walk)+4*breath,4*breath),
            'Focus':(22*breath,0,0),
        }
        if death:
            angles['Root']=(0,-87*fall,0)
            angles['Chest']=(0,9*fall,0)
            angles['Head']=(0,12*fall,0)
            height += 9*fall
        for s,k in [(-1,'R'),(1,'L')]:
            lead = s<0 or spell
            ext = attack*(1 if lead else -.35)
            spread = cast*33 + (14 if spell else 2)*attack
            angles['Arm'+k]=(s*(spread+3*breath-5*step-19*ext),-40*ext-22*cast+s*20*step,6*ext)
            angles['LowerArm'+k]=(s*4,-9-19*ext-28*cast+3*breath,-s*15*attack)
            angles['Hand'+k]=(s*7,4+18*ext+9*cast,0)
            angles['Thigh'+k]=(s*2*cast, -s*26*step-(12 if s<0 else -5)*cast,0)
            angles['Calf'+k]=(0, max(0,-s*sin(phase))*31*int(walk)+17*cast,0)
            angles['Foot'+k]=(0,s*20*step-21*cast,0)
            if walk:
                hip,knee,ankle = stride(t/1000+(0 if s>0 else .20),height)
                angles['Thigh'+k]=(0,hip,0)
                angles['Calf'+k]=(0,knee,0)
                angles['Foot'+k]=(0,ankle,0)
            angles['Hair'+k]=(s*(4*breath+4*cast),5*int(walk)+5*attack+3*breath,0)
            angles['Tip'+k]=(s*(5*sin(phase-.6)+5*cast),6*cos(phase)+4*int(walk),0)
            angles['Wing'+k]=(s*(-45+4*breath+61*cast+27*attack),0,s*(24-15*cast+3*breath-36*fall))
        return angles,height

    for kind,duration in [('Stand',2100),('Stand Ready',1450),('Walk',400),('Attack - 1',680),
                          ('Attack - 2',680),('Spell',680),('Spell Channel',1900),('Death',940),('Decay',1400)]:
        if kind=='Walk':
            times=sorted(set(range(0,401,20))|{72,128,272,328})
        elif duration==680:
            times=[0,117,156,220,285,425,680]
        elif kind=='Spell Channel':
            times=[0,117,220,510,970,1430,1900]
        else:
            times=[round(i*duration/8) for i in range(9)]
        sample(kind,duration,times,
               kind in ('Stand','Stand Ready','Walk','Spell Channel'))
    return clips


def build(folder):
    joints,ids = skeleton()
    pieces = sculpt(ids)
    model = dict(pivots=[joint[2] for joint in joints],nodesById={},
                 geosets=[surface.data() for surface in pieces.values()])
    cal = calibrate(pieces['Legs'].vertices, TIARA,(1,0),target_height=126/1.15)
    rig = Rig(model,joints,cal,{i:i for i in range(len(ids))})
    sequences = movement(rig.bones,ids)
    parts = []
    for i,(name,surf) in enumerate(pieces.items()):
        tex = surf.sheet
        parts.append(Part(name,tex,None,None,{i:len(surf.faces)},'AddAlpha' if name=='Light' else 'None',
                          portrait=name not in ('Legs','Coat','Train'),full_detail=True,portrait_only=name=='Backdrop'))
    plan = HeroPlan('AstralMaiden','astral',parts,write_textures(folder),
                    max_kib=280,portrait_kib=270,portrait_cut=84,
                    camera=portrait_camera((65,-6,108),(0,0,107.5),.592),
                    sockets={'Head':(ids['Head'],(0,0,105)),'Overhead':(ids['Head'],(0,0,135)),
                             'Weapon':(ids['Focus'],(9,-28,66))},
                    collision=((0,0,60),42))
    pipeline = HeroPipeline(plan,[model],rig,sequences,udp1=.285,ucpt=.22,
                            contacts={'Attack - 1':[220,285],'Attack - 2':[220,285]},
                            rotation_tolerance=lambda i,n:.42)
    pipeline.build()
    for key in list(pipeline.files):
        if key.name.endswith('AstralMaiden.blp'):
            pipeline.files[key.with_name(key.stem+'Hero.blp')] = pipeline.files.pop(key)
    return pipeline


def master(pipeline, folder, blender, dest):
    # Three subdivisions between each pair of control knots. Retain local UV/skin boundaries.
    dense=sculpt(skeleton()[1],detail=3)
    bones=[{k:v for k,v in b.items() if v is not None} for b in pipeline.bones]
    data=dict(name='Lumina',bones=bones,sequences=pipeline.sequences,textures=[],materials=[],geosets=[])
    for key,im in sheets():
        im.save(folder/(key+'.png'))
        data['textures'].append(key+'.png')
    for name,part in dense.items():
        if name=='Backdrop':
            continue
        idx,groups=matrix_groups(part.weights,len(bones))
        coords=[[part.uv[i] for i in tri] for tri in part.faces]
        data['geosets'].append(dict(name=name,material_id=len(data['materials']),
            geo=[part.vertices,part.faces,coords],vert_groups=idx,matrix_groups=groups))
        data['materials'].append(dict(tex_id=data['textures'].index(part.sheet+'.png'),glow=name=='Light'))
    (folder/'rig.json').write_text(json.dumps(data),encoding='utf8')
    dest.parent.mkdir(exist_ok=True,parents=True)
    script=Path(__file__).with_name('astra_blender.py')
    subprocess.run([blender,'-b','--factory-startup','--python-exit-code','1','-P',str(script),'--',
                    str(folder),str(dest.resolve())],check=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'map')
    parser.add_argument('--blender',help='Optional path to the Blender 3.4 executable')
    parser.add_argument('--scene',type=Path,default=ROOT/'docs/art/lumina/Lumina.blend')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        pipeline = build(Path(tmp))
        if args.blender:
            master(pipeline,Path(tmp),args.blender,args.scene)
        for name,stats in pipeline.stats.items():
            print(name,stats['triangles'],'triangles',len(pipeline.files[Path('astral/models/'+name+'.mdx')]),'bytes')
        print('Imports:',pipeline.export(args.output))
