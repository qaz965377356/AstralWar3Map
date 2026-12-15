"""Rebuild H007 from the original cage, two texture references and a keyed bow draw."""
import argparse
import json
import subprocess
import sys
from math import atan2, cos, degrees, sin, sqrt, tau
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from scipy.spatial.transform import Rotation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/vfx_studio'))
from hero_asset_pipeline import HeroPipeline, HeroPlan, Part
from hero_mdx_finalize import portrait_camera
from hero_rig_retarget import Rig, calibrate, matrix_groups
from kestrel_sculpt import ART, sculpt, sheets, textures


def skeleton():
    joints, ids = [], {}
    def joint(name,parent,pivot):
        ids[name] = len(joints)
        joints.append((name,ids.get(parent),pivot))
    joint('Root',None,(0,0,0))
    joint('Pelvis','Root',(0,0,68))
    joint('Spine','Pelvis',(0,0,75))
    joint('Chest','Spine',(0,0,87))
    joint('Head','Chest',(0,0,100))
    joint('Pony','Head',(-8,0,120))
    joint('Curl','Pony',(-17,2,106))
    joint('End','Curl',(-16,4,88))
    for s,k in ((1,'L'),(-1,'R')):
        joint('Arm'+k,'Chest',(0,s*10,94))
        joint('LowerArm'+k,'Arm'+k,(0,s*10,77))
        joint('Hand'+k,'LowerArm'+k,(0,s*10,58))
        joint('Thigh'+k,'Pelvis',(0,s*5,68))
        joint('Calf'+k,'Thigh'+k,(1,s*7,42))
        joint('Foot'+k,'Calf'+k,(0,s*10,9))
        joint('Cape'+k,'Pelvis',(-5,s*6,74))
        joint('Hem'+k,'Cape'+k,(-12,s*16,42))
    joint('Bow','HandL',(0,10,58))
    joint('String','Bow',(-10,10,58))
    return joints,ids


def down_to(v):
    v = v/np.linalg.norm(v)
    return Rotation.from_quat([v[1],-v[0],0,1-v[2]])


def solve_arm(side,goal):
    shoulder = np.array([0,side*10,94])
    delta = goal-shoulder
    dist = np.linalg.norm(delta)
    assert 2 < dist < 36
    axis = delta/dist
    pole = np.array([-.55,side,-.35])
    perp = pole-axis*np.dot(pole,axis)
    d = (17**2-19**2+dist**2)/(2*dist)
    elbow = shoulder+d*axis+sqrt(17**2-d*d)*perp/np.linalg.norm(perp)
    upper,fore = down_to(elbow-shoulder),down_to(goal-elbow)
    return upper, upper.inv()*fore, fore.inv()


def motion(bones,ids):
    clips = []
    for name,dur in [('Stand',2000),('Stand Ready',1300),('Walk',440),('Attack - 1',690),('Attack - 2',690),
                     ('Spell',690),('Spell Channel',1320),('Death',920),('Decay',1400)]:
        start = clips[-1][2]+100 if clips else 0
        walk = name=='Walk'
        strike = name.startswith('Attack') or name=='Spell'
        channel = name=='Spell Channel'
        death = name in ('Death','Decay')
        clips.append((name,start,start+dur,death or strike))
        times = [round(i*dur/12) for i in range(13)]
        if strike:
            times = [0,60,120,175,220,263,285,308,360,440,570,690]
        if walk:
            times = list(range(0,441,20))
        for t in times:
            phase = tau*t/dur
            breath = sin(phase)
            lift = np.interp(t,[0,120,220,285,360,570,690],[0,.59,1,1,.92,.24,0]) if strike else 0
            draw = np.interp(t,[0,120,220,263,285,308,690],[0,.16,.96,1,.98,0,0]) if strike else 0
            if channel:
                lift = np.interp(t,[0,110,220,660,1100,1320],[.62,.65,1,.96,.81,.62])
                draw = lift*.9
            fall = min(t/710,1) if name=='Death' else int(name=='Decay')
            height = -3.45-3.8*breath**2 if walk else fall*(9-30*(t/dur if name=='Decay' else 0))
            angles = dict(Root=(0,-88*fall,0),Chest=(0,6*walk+9*fall-4*lift,-22*lift),
                          Head=(0,1.3*breath+3*lift-4*walk,21*lift+3*breath),
                          Pony=(3*breath,4*breath+9*walk+6*lift,0),
                          Curl=(7*sin(phase-.7),5*breath+10*walk,0),
                          End=(8*sin(phase-1.35),7*cos(phase)+5*walk,0))
            cant = Rotation.from_euler('xyz',[-16-lift*(1 if name=='Attack - 2' else -14),10*(1-lift)-channel*18,14+lift*12],degrees=True)
            grip = np.array([24,22,72+breath])*(1-lift)+np.array([31,7,100+channel*3])*lift
            knot = grip+cant.apply([-10-17*draw,0,0])
            for s,k in ((1,'L'),(-1,'R')):
                pull = draw if t<=285 or channel else 0
                right = np.array([9-10*walk*cos(phase),-17,65+1.6*breath])
                if strike or channel:
                    right = right*(1-lift)+(np.array([1,-7,99]) if strike and t>285 else np.array([18,2,99]))*lift
                    right = right*(1-pull)+knot*pull
                goal = grip if s==1 else right
                for n,r in zip(('Arm','LowerArm','Hand'),solve_arm(s,goal)):
                    angles[n+k] = r.as_euler('xyz',degrees=True)
                angles['Cape'+k] = (s*(2+4*breath),7+18*walk+9*lift+4*s*breath,0)
                angles['Hem'+k] = (s*6*sin(phase-.8),6*cos(phase)+9*walk,0)
                angles['Thigh'+k] = (0,0,0)
                angles['Calf'+k] = (0,0,0)
                angles['Foot'+k] = (0,0,0)
                if walk:
                    # A planted foot travels backwards at 325 / 1.15 units per second.
                    q = ((t+(0 if s>0 else 220)+220)%440-220)/1000
                    swing = max(0,(abs(q)-.072)/.148)
                    x = -q*325/1.15
                    if swing:
                        x += (1 if q>0 else -1)*.22*325/1.15*swing**2*(3-2*swing)
                    z = 59+height-10*sin(swing*tau/4)**2
                    a = atan2(x,z)
                    d = min(59,np.hypot(x,z))
                    hip = 2.2-degrees(a+np.arccos((d*d+26**2-33**2)/(52*d)))
                    knee = -1.74-degrees(a-np.arccos((d*d+33**2-26**2)/(66*d)))-hip
                    angles['Thigh'+k]=(0,hip,0)
                    angles['Calf'+k]=(0,knee,0)
                    angles['Foot'+k]=(0,-hip-knee+8*swing,0)
            angles['Bow'] = cant.as_euler('xyz',degrees=True)
            for key,value in angles.items():
                bones[ids[key]]['rot'].append((start+t,*value))
            bones[0].setdefault('trn',[]).append((start+t,0,0,height))
            bones[ids['String']].setdefault('trn',[]).append((start+t,-17*draw,0,0))
    return clips


def build(folder):
    joints,ids = skeleton()
    parts = sculpt(ids)
    model = dict(pivots=[j[2] for j in joints],nodesById={},geosets=[p.data() for p in parts.values()])
    cal = calibrate(parts['Legs'].vertices,(0,0,110),(1,0),target_height=110)
    rig = Rig(model,joints,cal,{i:i for i in range(len(ids))})
    sequences = motion(rig.bones,ids)
    plan = HeroPlan('WindKestrel','ranger',[
        Part(key,p.sheet,None,None,{i:len(p.faces)},'AddAlpha' if key=='Light' else 'None',
             portrait=key not in ('Legs','Longbow','Cloak'),full_detail=True,portrait_only=key=='Sky')
        for i,(key,p) in enumerate(parts.items())],textures(folder),
        max_kib=280,portrait_kib=260,portrait_cut=82,collision=((0,0,61),43),
        camera=portrait_camera((68,-5,113),(0,0,110),.61),
        sockets={'Weapon':(ids['Bow'],(0,10,58)),'Overhead':(ids['Head'],(0,0,135))})
    result = HeroPipeline(plan,[model],rig,sequences,udp1=.285,ucpt=.22,
                          contacts={n:[220,285] for n in ('Attack - 1','Attack - 2')},rotation_tolerance=lambda i,n:.35).build()
    for path in list(result.files):
        if path.name.endswith('WindKestrel.blp'):
            result.files[path.with_name(path.stem+'Hero.blp')] = result.files.pop(path)
    return result


def master(pipeline, folder, blender, dest):
    # Three subdivisions between each pair of control knots. Retain local UV/skin boundaries.
    dense=sculpt(skeleton()[1],detail=3)
    bones=[{k:v for k,v in b.items() if v is not None} for b in pipeline.bones]
    data=dict(name='Sylvia',bones=bones,sequences=pipeline.sequences,textures=[],materials=[],geosets=[])
    for key,im in sheets():
        im.save(folder/(key+'.png'))
        data['textures'].append(key+'.png')
    for name,part in dense.items():
        if name=='Sky':
            continue
        idx,groups=matrix_groups(part.weights,len(bones))
        coords=[[part.uv[i] for i in tri] for tri in part.faces]
        data['geosets'].append(dict(name=name,material_id=len(data['materials']),
            geo=[part.vertices,part.faces,coords],vert_groups=idx,matrix_groups=groups))
        data['materials'].append(dict(tex_id=data['textures'].index(part.sheet+'.png'),glow=name=='Light'))
    (folder/'rig.json').write_text(json.dumps(data,default=float),encoding='utf8')
    dest.parent.mkdir(exist_ok=True,parents=True)
    script=Path(__file__).with_name('astra_blender.py')
    subprocess.run([blender,'-b','--factory-startup','--python-exit-code','1','-P',str(script),'--',
                    str(folder),str(dest.resolve())],check=True)


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--output',type=Path,default=ROOT/'map')
    cli.add_argument('--blender', help='Optional Blender 3.4 executable to export the dense rig')
    cli.add_argument('--scene', type=Path, default=ART/'Sylvia.blend')
    args = cli.parse_args()
    with TemporaryDirectory() as tmp:
        hero = build(Path(tmp))
        if args.blender:
            master(hero,Path(tmp),args.blender,args.scene)
        for name,stats in hero.stats.items():
            print(name,stats['triangles'],'triangles')
        print('Imports:',hero.export(args.output))
