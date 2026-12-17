"""Offline GLB round trip. Never calls the game engine."""
import bpy, sys, math
from pathlib import Path
from mathutils import Vector
root=Path(__file__).resolve().parents[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.fps=30
detail='--detail' in sys.argv
asset='ArtSource/CenJi.high.glb' if detail else 'Game/Assets/CenJi.glb'
out=root/'Review' if detail else root/'Review/Battle'
out.mkdir(exist_ok=True)
bpy.ops.import_scene.gltf(filepath=str(root/asset))
rig=next(o for o in scene.objects if o.type=='ARMATURE')
print('ACTIONS',list(bpy.data.actions.keys()),flush=True)
for t in rig.animation_data.nla_tracks:t.mute=True
scene.render.engine='CYCLES'
scene.cycles.samples=8
scene.cycles.use_denoising=True
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Filmic'
scene.view_settings.look='Medium High Contrast'
scene.view_settings.exposure=-.45
world=bpy.data.worlds.new('Studio')
scene.world=world
world.use_nodes=True
world.node_tree.nodes.get('Background').inputs[0].default_value=(.19,.21,.29,1)
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.data.type='ORTHO'
def look(o,loc,aim):
    o.location=loc
    o.rotation_euler=(Vector(aim)-o.location).to_track_quat('-Z','Y').to_euler()
for p,c,e,s in [((-2,-3,4),(1,.85,.74),215,3),((2,-1,2),(.66,.76,1),85,2),((1,2,3),(1,.8,.6),135,2)]:
    bpy.ops.object.light_add(type='AREA')
    o=bpy.context.object
    look(o,p,(0,0,1))
    o.data.energy=e
    o.data.color=c
    o.data.shape='DISK'
    o.data.size=s
bpy.ops.mesh.primitive_plane_add(size=400,location=(0,0,-.005))
m=bpy.data.materials.new('Slate')
m.diffuse_color=(.1,.125,.18,1)
bpy.context.object.data.materials.append(m)
def render(label,anim,frame,p,aim,w,h,size):
    rig.animation_data.action=next(a for a in bpy.data.actions if anim.lower() in a.name.lower())
    scene.frame_set(frame)
    look(cam,p,aim)
    cam.data.ortho_scale=size
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.render.filepath=str(out/(label+'.png'))
    bpy.ops.render.render(write_still=True)
render('Portrait','Idle',1,(.85,-3,1.9),(0,0,1.68),660,660,.51)
render('Front','Idle',1,(.63,-5,1.24),(-.145,0,.93),1260,1260,2.08)
render('Guard','Guard',9,(2.6,-3.7,2.2),(0,-.19,.93),850,890,2.22)
render('Back','Idle',1,(.6,4,1.45),(-.145,0,.93),1260,1260,2.08)
render('Strike','Slash',8,(1.3,-2,4.2),(0,-.15,.93),900,720,2.65)
if detail:
    render('Close','Idle',1,(1.85,-3.5,1.95),(0,0,1.68),980,1040,.519)
else:
    cam.data.type='PERSP'
    cam.data.sensor_fit='VERTICAL'
    cam.data.angle=math.radians(38)
    render('AtScale','Guard',9,(0,-10,14),(0,0,.0),1440,810,1)
