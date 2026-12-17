"""Both exported meshes, matched camera, no rescaling, no retouching."""
import bpy
from pathlib import Path
from mathutils import Vector
here=Path(__file__).resolve().parent
out=here.parents[1]/'Review/Atelier'
bpy.ops.wm.open_mainfile(filepath=str(here/'CenJi.Atelier.blend'))
scene=bpy.context.scene
for o in list(scene.objects):
    if o.type=='MESH' and o.name!='Studio floor':bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.import_scene.gltf(filepath=str(here.parent/'CenJi.high.glb'))
rig=next(o for o in scene.objects if o.type=='ARMATURE')
for t in rig.animation_data.nla_tracks:t.mute=True
rig.animation_data.action=next(a for a in bpy.data.actions if 'idle' in a.name.lower())
scene.frame_set(1)
rig.rotation_euler.z=-.13
bpy.ops.import_scene.gltf(filepath=str(here/'CenJi.Atelier.glb'))
fresh=[o for o in scene.objects if o.type=='MESH' and o.name[:2].isnumeric()]
assert len(fresh)==16
cam=scene.camera
scene.cycles.samples=14
for label,x,w,h,mid,scale in [('Comparison',.584,1850,1460,.961,2.60),('Heads',.167,1760,986,1.725,.678)]:
    rig.location.x=-x+(.095 if label=="Comparison" else 0)
    for obj in fresh:obj.location.x=x
    cam.location=(0,-9,mid+(.23 if label=="Comparison" else 0))
    cam.rotation_euler=(Vector((0,0,mid))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=scale
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(out/(label+'.png'))
    bpy.ops.render.render(write_still=True)
