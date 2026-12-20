"""Render the two actual GLBs using the same cameras. Blender 3.4 background only."""
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Cel'))
from review import ROOT, orbit, lighting, load, KEY, CENTERS, set_view

OUT = ROOT/'Review/NineTailSculpt'
FIRST = ROOT/'Review/NineTailStudy/NineTailStudy.glb'
SECOND = OUT/'NineTailSculpt.glb'
mode = sys.argv[-1]


def record(path, label, layer='Battle'):
    movie = mode=='movie'
    sc,cam,empty,rig = load('NineTail',path,layer,720,4 if movie else 6)
    obj, = [o for o in sc.objects if o.type=='MESH' and layer in o.name]
    obj.hide_render = False
    lights = lighting(obj,'NineTail')
    key = obj.data.shape_keys
    for tr in key.animation_data.nla_tracks:
        tr.mute = True
    idle, = [a for a in bpy.data.actions if a.name.startswith('Idle') and a.id_root=='KEY' and layer in a.name]
    key.animation_data.action = idle
    sc.frame_set(0)
    print('CHECK',obj.name,len(obj.data.vertices),list(key.key_blocks.keys()),flush=True)

    def pose(name,fr):
        rig.data.pose_position = 'POSE'
        action, = [a for a in bpy.data.actions if a.name.split('_')[0]==name and a.id_root=='OBJECT']
        rig.animation_data.action = action
        sc.frame_set(fr)

    def light(direction):
        for socket in lights:
            socket.default_value = direction

    def shot(name, framing, yaw=0, pitch=0):
        light(orbit(cam,*framing,yaw,pitch,KEY) if framing else game)
        sc.render.filepath = str(OUT/(label+name+'.png'))
        bpy.ops.render.render(write_still=True)

    head = CENTERS['NineTail']
    whole = ((0,0,.98),2.38)
    back = ((0,0,1.435),1.13)
    dress = ((0,0,1.106),1.06)
    if movie:
        # Evaluate the imported shape curves and skeletal Idle together.
        sc.render.use_persistent_data = True
        sc.render.image_settings.file_format = 'FFMPEG'
        sc.render.ffmpeg.format = 'MPEG4'
        sc.render.ffmpeg.codec = 'H264'
        sc.render.ffmpeg.constant_rate_factor = 'HIGH'
        sc.render.filepath = str(OUT/'Review.mp4')
        for i in range(148):
            if i<48:
                view,yaw = head, -18+95*i/47
            elif i<96:
                view,yaw = back, 144+68*(i-48)/47
            elif i<124:
                view,yaw = whole, -35
            else:
                view,yaw = ((0,0,1.),2.65), -20
            direction = orbit(cam,*view,yaw,2,KEY)
            for socket in lights:
                socket.default_value = direction
                socket.keyframe_insert('default_value',frame=i)
            for attr in ('location','rotation_euler'):
                cam.keyframe_insert(attr,frame=i)
            cam.data.keyframe_insert('ortho_scale',frame=i)
        # Skeletal actions change per shot. Use separate object NLA strips for playback.
        rig.data.pose_position = 'POSE'
        rig.animation_data.action = None
        for clip,start,length in [('Idle',0,96),('Walk',96,28),('Slash4',124,24)]:
            act, = [a for a in bpy.data.actions if a.name.split('_')[0]==clip and a.id_root=='OBJECT']
            track = rig.animation_data.nla_tracks.new()
            strip = track.strips.new(clip,start,act)
            strip.extrapolation = 'NOTHING'
            assert abs(strip.frame_end-start-length)<.01
        sc.frame_start,sc.frame_end = 0,147
        bpy.ops.render.render(animation=True)
        return
    shot('Front',head)
    shot('Profile',head,90)
    shot('Hair',back,180)
    shot('Dress',dress,-24)
    if mode=='quick':
        return
    shot('Face',((0,-.04,1.665),.295),64)
    shot('Turn',head,37)
    shot('Rim',dress,74,-9)
    sc.frame_set(22)
    shot('Blink',head)
    sc.frame_set(67)
    shot('Joy',head,-32)
    pose('Idle',5)
    shot('Full',whole)
    shot('Back',whole,180)
    pose('Walk',9)
    shot('Step',whole,55)
    pose('Slash4',12)
    shot('Slash',((0,0,1),2.65),-24)
    game = set_view(sc,cam)
    shot('Arena',None)


if mode=='movie':
    record(SECOND,'')
else:
    record(SECOND,'')
    if mode!='quick':
        record(FIRST,'Before')
        record(SECOND,'Field','Field')
