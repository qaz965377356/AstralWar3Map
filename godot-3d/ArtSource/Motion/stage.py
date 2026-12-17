"""Load the exported GLB in a clean offline scene. All study stills and film use this rig."""
from pathlib import Path
import bpy,sys
from mathutils import Vector as V
from math import radians
here=Path(__file__).resolve().parent
out=here.parents[1]/'Review/Motion'
out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(here/'CenJi.Motion.blend'))
scene=bpy.context.scene
for o in list(scene.objects):
    if o.type=='ARMATURE' or (o.type=='MESH' and o.name!='Studio floor'):bpy.data.objects.remove(o,do_unlink=True)
for a in list(bpy.data.actions):bpy.data.actions.remove(a)
scene.render.fps=30
bpy.ops.import_scene.gltf(filepath=str(here/'CenJi.Motion.glb'))
rig=next(o for o in scene.objects if o.type=='ARMATURE')
body=next(o for o in scene.objects if o.type=='MESH' and o.name!='Studio floor')
for track in rig.animation_data.nla_tracks:track.mute=True
actions={n:next(a for a in bpy.data.actions if n.lower() in a.name.lower()) for n in ['Idle','Walk','Run','Dodge']}
print('CLIPS',[(key,tuple(a.frame_range)) for key,a in actions.items()],flush=True)
def sample(name,f):
    act=actions[name]
    rig.animation_data.action=act
    time=f+act.frame_range[0]
    scene.frame_set(int(time),subframe=time%1)
def look(p,q):
    cam=scene.camera
    cam.location=p
    cam.rotation_euler=(V(q)-V(p)).to_track_quat('-Z','Y').to_euler()
def photo(label,poses,w=1920,h=648,span=6.40,quality=5,overhead=False,offsets=None):
    scene.cycles.samples=quality
    scene.cycles.max_bounces=3
    scene.render.resolution_x=w;scene.render.resolution_y=h
    scene.camera.data.ortho_scale=span
    aim=.952 if len(poses)>2 else .944
    if overhead:
        look((0,-10,14.88),(0,0,.88))
    else:
        look((0,-9,1.58),(0,0,aim))
    objs=[]
    for i,(name,f,angle) in enumerate(poses):
        sample(name,f)
        mesh=bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        inst=bpy.data.objects.new(name+' study',mesh)
        scene.collection.objects.link(inst)
        inst.location.x=((i+.5)/len(poses)-.5)*span
        if offsets:inst.location.x+=offsets[i]
        inst.rotation_euler.z=radians(angle)
        objs.append(inst)
    body.hide_render=True
    scene.render.filepath=str(out/(label+'.png'))
    bpy.ops.render.render(write_still=True)
    for o in objs:
        m=o.data;bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(m)
    body.hide_render=False
if __name__=='__main__':
    if 'distance' not in sys.argv:
        photo('Keys',[('Idle',6,0),('Walk',1,23),('Run',4,49),('Dodge',7,13)],
              w=2440,h=795,span=6.72,quality=10,offsets=[0,.035,.10,-.05])
        photo('Walk',[('Walk',0,-68),('Walk',7,-68),('Walk',13,-68),('Walk',20,-68)],
              w=2048,h=780,span=5.9,quality=7,offsets=[-.09,-.1,-.1,-.1])
        photo('Stride',[('Walk',8,-15),('Walk',15,60),('Run',0,-90),('Run',12,66)],span=6.76)
        photo('Recovery',[('Run',6,0),('Dodge',3,-40),('Dodge',10,-75),('Dodge',14,10)],span=6.2)

        photo('Rear',[('Idle',0,180),('Walk',2,-150),('Run',6,123),('Dodge',9,-168)],span=7.1)
        photo('Overhead',[('Idle',0,-30),('Walk',1,-38),('Run',6,132),('Dodge',8,14)],
              span=7.6,h=666,overhead=True)
        photo('Close',[('Idle',30,18),('Walk',10,-22)],w=1500,h=1220,span=2.58,quality=10)

    # Match the training camera at a centred hero. Four independent
    # copies at the same depth make the projected size easy to compare.
    # Broaden the portrait lights so the flanking poses are also lit.
    for light in scene.objects:
        if light.type!='LIGHT' or light.data.type!='AREA':continue
        centre=V((0,0,1))
        light.location=centre+3.5*(light.location-centre)
        light.data.size*=3.5
        light.data.energy*=11
    camera=scene.camera.data
    camera.type='PERSP'
    camera.sensor_fit='VERTICAL'
    camera.angle_y=radians(38)
    look((0,-10,14),(0,0,0))
    scene.render.resolution_x=1920
    scene.render.resolution_y=1080
    scene.cycles.samples=8
    for i,(name,f,angle) in enumerate([('Idle',0,20),('Walk',2,48),('Run',6,48),('Dodge',7,10)]):
        sample(name,f)
        mesh=bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        inst=bpy.data.objects.new(name+' at scale',mesh)
        scene.collection.objects.link(inst)
        inst.location.x=(i-1.5)*3.45
        inst.rotation_euler.z=radians(angle)
    body.hide_render=True
    scene.render.filepath=str(out/'Distance.png')
    bpy.ops.render.render(write_still=True)
