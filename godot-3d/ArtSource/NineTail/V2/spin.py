"""Offline turntable of the re-imported master. No rig or animation is exported."""
import bpy
import sys
from pathlib import Path
from math import tau

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
out = here.parents[2]/'Review'/'NineTail'/'V2'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
from studio_light import sc, studio, look

bpy.ops.import_scene.gltf(filepath=str(here/'NineTail.V2.glb'))
bpy.context.view_layer.update()
parts = [o for o in sc.objects if o.type=='MESH']
assert len(parts)==26
studio(quick=True)
scene = bpy.context.scene
look(sc.camera, (.31,-5.5,1.58),(.31,0,1.58))
sc.camera.data.ortho_scale=1.34
sc.render.resolution_x,sc.render.resolution_y = 1280,864
sc.render.resolution_percentage=100
sc.render.use_persistent_data=True
sc.render.fps=24
sc.frame_start=1
sc.frame_end=192
sc.cycles.samples=10 if 'optix' in sys.argv else 6
sc.cycles.max_bounces=3

for offset,scale in [((0,0,0),1),((.615,-.68,1.20),.388)]:
    root=bpy.data.objects.new('Review spindle',None)
    sc.collection.objects.link(root)
    root.location=offset
    root.scale=(scale,)*3
    for p in parts:
        if scale==1:
            item=p
        else:
            item=p.copy()
            item.parent=None
            sc.collection.objects.link(item)
            item.visible_shadow=False
        item.parent=root
    for frame,angle in ((1,0),(sc.frame_end+1,tau)):
        root.rotation_euler.z=angle
        root.keyframe_insert('rotation_euler',index=2,frame=frame)
    for fc in root.animation_data.action.fcurves:
        for point in fc.keyframe_points:
            point.interpolation='LINEAR'

if 'optix' in sys.argv:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use=dev.type=='OPTIX'
    sc.cycles.device='GPU'
if 'test' in sys.argv:
    sc.frame_set(23)
    sc.render.filepath=str(out.parent/'DraftV2'/'SpinCheck.png')
    bpy.ops.render.render(write_still=True)
else:
    sc.render.image_settings.file_format='FFMPEG'
    sc.render.ffmpeg.format='MPEG4'
    sc.render.ffmpeg.codec='H264'
    sc.render.ffmpeg.constant_rate_factor='HIGH'
    sc.render.ffmpeg.ffmpeg_preset='GOOD'
    sc.render.ffmpeg.gopsize=24
    sc.render.filepath=str(out/'Turntable.mp4')
    bpy.ops.render.render(animation=True)
