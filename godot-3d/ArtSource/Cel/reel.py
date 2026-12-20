"""Render an offline portrait turn and normal-speed pose reel from the GLBs.

Each actor gets a separate camera, near framing and full-body scale. The panels
are an animation review, not an illustration of relative heights or movement speed.
"""
import argparse
from pathlib import Path
import math
import sys
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from review import BOSS, KEY, CENTERS, NAMES, ROOT, filename, load, lighting, orbit

FRAMES = 180
CUTS = [('Slash1',18),('Slash2',18),('Slash3',20),('Slash4',24)]


def pose(clip, frame, rig, sc, actions):
    rig.data.pose_position = 'POSE'
    a = actions[clip]
    rig.animation_data.action = a
    sc.frame_set(round(a.frame_range[0])+frame)


def record(name, output, start=0, stop=FRAMES):
    sc, cam, obj, rig = load(name,ROOT/'Game/Assets'/filename(name),'Battle',640,4)
    lights = lighting(obj,name)
    actions = {a.name.split('_')[0]:a for a in bpy.data.actions}
    sc.render.resolution_x,sc.render.resolution_y = 480,680
    sc.render.use_persistent_data = True
    sc.render.image_settings.compression = 9
    output.mkdir(exist_ok=True, parents=True)
    def frame_pose(frame):
        if frame<60:
            # Offset the head by the same amount in each direction, under
            # one camera-space key. No animation from other clips is layered.
            # The bounds pass ends on Dive / Slash4. Don't inherit its pose.
            rig.data.pose_position = 'REST'
            target,span = CENTERS[name]
            span *= 1.83 if name==BOSS else 1.20
            yaw = -38*math.cos(math.pi*frame/59.)
            pitch = 2
        elif name==BOSS:
            # Two full attack phases from one clip each. The wings must fit
            # even when projected nearly face-on to the camera.
            if frame<100:
                pose('Hover',frame-60,rig,sc,actions)
            elif frame<135:
                pose('Lance',frame-100,rig,sc,actions)
            else:
                pose('Dive',min(frame-135,round(actions['Dive'].frame_range[1])),rig,sc,actions)
            target,span,yaw,pitch = (0,0,1.51),5.54,18.-32*(frame-60)/119,4.
        else:
            target = (0,0,.97)
            if frame<100:
                pose('Run',(frame-60)%20,rig,sc,actions)
                yaw = 158.-76*(frame-60)/39.
                pitch,span = 15.,2.72
            else:
                tick = frame-100
                for clip,length in CUTS:
                    if tick<length:
                        pose(clip,tick,rig,sc,actions)
                        break
                    tick -= length
                yaw,pitch = -28.+62*(frame-100)/79.,14.
                span = {'CenJi':4.35,'Redwing':4.80,'NineTail':3.58}[name]
        return orbit(cam,target,span,yaw,pitch,KEY)

    # One fixed orthographic lens per cut, sized against every deformed
    # frame, not just Idle. Keep wrists, hems and wingtips inside the crop.
    def segment(frame):
        return (0 if frame<100 else 1) if name!=BOSS else 0
    bounds = {}
    xyz = np.empty((len(obj.data.vertices),3),np.float32)
    for frame in range(60,FRAMES):
        frame_pose(frame)
        bpy.context.view_layer.update()
        proxy = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        proxy.data.vertices.foreach_get('co',xyz.ravel())
        mat = np.array(cam.matrix_world.inverted() @ proxy.matrix_world)
        xy = xyz@mat[:2,:3].T+mat[:2,3]
        lo,hi = bounds.get(segment(frame),(np.inf,-np.inf))
        bounds[segment(frame)] = np.minimum(lo,xy.min(0)),np.maximum(hi,xy.max(0))
    for frame in range(start,stop):
        vec = frame_pose(frame)
        if frame>=60:
            lo,hi = bounds[segment(frame)]
            dx,dy = (lo+hi)/2.
            cam.location += cam.rotation_euler.to_quaternion() @ Vector((dx,dy,0.))
            cam.data.ortho_scale = max((hi-lo)*[680./480.,1.])*1.095
        for light in lights:
            light.default_value = vec
        sc.render.filepath = str(output/f'{frame:04d}.png')
        bpy.ops.render.render(write_still=True)
    print('REEL',name,start,stop,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('hero',choices=NAMES)
    parser.add_argument('--start',type=int,default=0)
    parser.add_argument('--stop',type=int,default=FRAMES)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    record(args.hero,ROOT/'Dist/CelCut/Reel'/args.hero,args.start,args.stop)
