"""Reimport both layers in Blender 3.4 using the project's portrait/court cameras."""
from pathlib import Path
import sys
import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'Cel'))
from review import ROOT, orbit, load, lighting, CENTERS, KEY, set_view

out = ROOT / 'Review/NineTailStudy'
trial = out/'NineTailStudy.glb'
base = ROOT/'Game/Assets/NineTailBattle.glb'
args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []


def render(path, layer, tag, movie=False):
    sc, cam, obj, rig = load('NineTail', path, layer, 480 if movie else 680, 3 if movie else 6)
    print('OBJECTS', [(o.name,o.type,o.parent and o.parent.name) for o in sc.objects][:12],
          [(a.name,a.id_root) for a in bpy.data.actions if a.name.startswith('Idle')],flush=True)
    if obj.type != 'MESH':
        obj, = [o for o in sc.objects if o.type=='MESH' and layer in o.name]
        obj.hide_render = False
    lights = lighting(obj, 'NineTail')
    key = obj.data.shape_keys
    if path == trial:
        assert list(key.key_blocks.keys())[1:] == ['Blink','Smile']
        for tr in key.animation_data.nla_tracks:
            tr.mute = True
        action, = [a for a in bpy.data.actions if a.name.startswith('Idle') and
                   a.id_root == 'KEY' and layer in a.name]
        key.animation_data.action = action
        sc.frame_set(22)
        assert key.key_blocks['Blink'].value > .97
        sc.frame_set(54)
        assert key.key_blocks['Smile'].value > .97
        sc.frame_set(0)
        print('READBACK', obj.name, action.name, len(obj.data.vertices), flush=True)

    def shot(label, light):
        for socket in lights:
            socket.default_value = light
        sc.render.filepath = str(out/(tag+label+'.png'))
        bpy.ops.render.render(write_still=True)

    def portrait(label, yaw=0):
        shot(label, orbit(cam, *CENTERS['NineTail'], yaw, 0, KEY))

    def pose(clip, frame):
        rig.data.pose_position = 'POSE'
        action, = [a for a in bpy.data.actions if a.name.split('_')[0]==clip and a.id_root=='OBJECT']
        rig.animation_data.action = action
        sc.frame_set(frame)

    if movie:
        sc.render.use_persistent_data = True
        sc.render.image_settings.file_format = 'FFMPEG'
        sc.render.ffmpeg.format = 'MPEG4'
        sc.render.ffmpeg.codec = 'H264'
        sc.render.ffmpeg.constant_rate_factor = 'HIGH'
        sc.render.filepath = str(out / 'Idle.mp4')
        pose('Idle',0)
        light = orbit(cam, *CENTERS['NineTail'], 18, 0, KEY)
        for socket in lights:
            socket.default_value = light
        sc.frame_start, sc.frame_end = 0, 95
        bpy.ops.render.render(animation=True)
        return

    portrait('Front')
    if key:
        sc.frame_set(22)
        portrait('Closed')
        portrait('ClosedTurn', 48)
        sc.frame_set(21)
        portrait('Half')
        sc.frame_set(54)
        portrait('Smile')
        sc.frame_set(67)
        portrait('Joy', -30)
        sc.frame_set(0)
    if layer=='Field' or 'quick' in args:
        return
    for label, yaw in [('Turn',37),('Profile',90),('Left',-90),('Rear',180)]:
        portrait(label, yaw)
    pose('Idle', 5)
    for label,yaw in [('Body',0), ('Back',180), ('Side',90), ('OtherSide',-90)]:
        shot(label, orbit(cam, (0,0,.98), 2.4, yaw, 4, KEY))
    light = set_view(sc,cam)
    for clip, f in [('Walk',3),('Slash2',7)]:
        pose(clip,f)
        shot(clip,light)


if 'movie' in args:
    render(trial, 'Battle', '', True)
else:
    render(trial, 'Battle', '')
    if 'quick' not in args:
        render(base, 'Battle', 'Base')
        render(trial, 'Field', 'Field')
