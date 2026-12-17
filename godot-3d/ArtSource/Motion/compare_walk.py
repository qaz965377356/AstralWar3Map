"""Synchronized comparison from the previous and current GLBs. Pass the old GLB after --."""
from pathlib import Path
import sys
from math import radians
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import actions, look, out, rig, scene
from choreography import DURATION, FPS

reference=Path(sys.argv[sys.argv.index('--')+1]).resolve()
previous=set(bpy.data.actions)
bpy.ops.import_scene.gltf(filepath=str(reference))
old=next(o for o in scene.objects if o.type=='ARMATURE' and o!=rig)
before=next(a for a in bpy.data.actions if a not in previous and 'walk' in a.name.lower())
n=DURATION['Walk']
assert before.frame_range[:]==actions['Walk'].frame_range[:]==(1,n+1)

cam=scene.camera
cam.data.ortho_scale=3.68
look((0,-9,2.15),(0,0,.984))
scene.render.resolution_x=960
scene.render.resolution_y=640
scene.render.resolution_percentage=100
scene.render.fps=FPS
scene.render.use_persistent_data=True
scene.cycles.samples=4
scene.cycles.max_bounces=2
scene.cycles.use_denoising=True
scene.frame_start=1
scene.frame_end=6*n

def label(name,x,color):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    tree=mat.node_tree
    e=tree.nodes.new('ShaderNodeEmission')
    e.inputs[0].default_value=(*color,1)
    e.inputs[1].default_value=2.4
    tree.links.new(e.outputs[0],tree.nodes['Material Output'].inputs[0])
    font=bpy.data.curves.new(name,'FONT')
    font.body=name
    font.size=.078
    font.space_character=1.16
    font.align_x='CENTER'
    font.materials.append(mat)
    obj=bpy.data.objects.new(name,font)
    scene.collection.objects.link(obj)
    obj.parent=cam
    obj.visible_shadow=False
    obj.visible_diffuse=False
    obj.visible_glossy=False
    obj.location=(x,1.061,-1)

for actor,action,side in [(old,before,-1),(rig,actions['Walk'],1)]:
    actor.animation_data_clear()
    track=actor.animation_data_create().nla_tracks.new()
    track.strips.new('Walk',1,action).repeat=6
    actor.rotation_mode="XYZ"
    actor.location.x=side*.91
    label('01    /    ORIGINAL' if side<0 else '02    /    REVISED',actor.location.x,
          (.84,.77,.8) if side<0 else (1,.61,.21))
    # Hold the same fixed angle for two full strides before cutting.
    for shot,angle in enumerate([-74,18,57]):
        actor.rotation_euler.z=radians(angle)
        actor.keyframe_insert('rotation_euler',frame=1+shot*2*n)
    for fc in actor.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='CONSTANT'
scene.frame_set(1)
if 'draft' in sys.argv:
    for f in [2,14,57,114]:
        scene.frame_set(f)
        scene.render.filepath=str(reference.parent/f'Compare{f}.png')
        bpy.ops.render.render(write_still=True)
else:
    scene.render.image_settings.file_format='FFMPEG'
    scene.render.ffmpeg.format='MPEG4'
    scene.render.ffmpeg.codec='H264'
    scene.render.ffmpeg.constant_rate_factor='HIGH'
    scene.render.ffmpeg.audio_codec='NONE'
    scene.render.filepath=str(out/'Walk-01-02.mp4')
    bpy.ops.render.render(animation=True)
