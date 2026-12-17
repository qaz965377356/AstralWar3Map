"""Three real mesh instances evaluated from the GLB, in one Cycles scene."""
import sys, bpy, math
from mathutils import Vector
from pathlib import Path

root=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=30
bpy.ops.import_scene.gltf(filepath=str(root/'ArtSource/CenJi.high.glb'))
rig=next(o for o in scene.objects if o.type=='ARMATURE')
source=next(o for o in scene.objects if o.type=='MESH')
for t in rig.animation_data.nla_tracks:t.mute=True
def subject(name,frame,scale,x,y,z,angle,lean):
    rig.animation_data.action=next(a for a in bpy.data.actions if name.lower() in a.name.lower())
    scene.frame_set(frame)
    deps=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(source.evaluated_get(deps))
    obj=bpy.data.objects.new(name+' study',mesh)
    scene.collection.objects.link(obj)
    obj.scale=(scale,)*3
    obj.rotation_euler=(0,math.radians(lean),math.radians(angle))
    obj.location=(x-scale*1.68*math.sin(math.radians(lean)),y,z)
    return obj
subject('Idle',1,3.63,-1.56,.55,-5.79,-25,-11)
subject('Idle',1,1,.242,-.66,-.963,17,0)
subject('Idle',1,.99,1.39,-.34,-.95,194,0)
source.hide_render=True
scene.render.engine='CYCLES'
scene.cycles.samples=18
scene.cycles.use_denoising=True
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Filmic'
scene.view_settings.look='Medium High Contrast'
scene.view_settings.exposure=-.30
scene.world=bpy.data.worlds.new('Porcelain')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.47,.39,.43,1)
def look(o,loc,focus):
    o.location=loc
    o.rotation_euler=(Vector(focus)-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.data.type='ORTHO'
cam.data.ortho_scale=4.02
look(cam,(0,-12,.30),(0,0,0))
for p,c,e,s in [((-3,-4,3.5),(1,.89,.86),460,4),((3,-3,1.8),(.78,.81,1),195,3),
                 ((0,2,2.5),(1,.72,.53),350,3)]:
    bpy.ops.object.light_add(type='AREA')
    o=bpy.context.object
    look(o,p,(0,-.4,.3))
    o.data.energy=e
    o.data.color=c
    o.data.size=s
bpy.ops.mesh.primitive_plane_add(size=220,location=(0,0,-.955))
o=bpy.context.object
o.data.materials.append(bpy.data.materials.new('Warm studio'))
o.active_material.diffuse_color=(.44,.373,.339,1)
scene.render.resolution_x=2110
scene.render.resolution_y=1100
scene.render.filepath=str(root/'Review/Lineup.png')
bpy.ops.render.render(write_still=True)
