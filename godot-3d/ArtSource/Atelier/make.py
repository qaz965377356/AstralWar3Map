import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from studio import *
from portrait import portrait
from stance import LIFT
portrait()
if 'head' not in args:
    from couture import dress
    dress()
# Lift the existing torso, hair, hands and clothes as a rigid assembly.
rise=LIFT*.001
for part in scene.objects:
    if part.type=='MESH' and part.name[:2] not in {'13','14','17'}:
        part.location.z=rise
scene.render.engine='CYCLES'
scene.cycles.samples=6 if is_test else 28
scene.cycles.use_denoising=True
scene.render.image_settings.file_format='PNG'
scene.view_settings.view_transform='Filmic'
scene.view_settings.look='Medium High Contrast'
scene.view_settings.exposure=-.55
scene.world=bpy.data.worlds.new('Mist')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs[0].default_value=(.32,.27,.33,1)
def look(o,p,f):
    o.location=p;o.rotation_euler=(V(f)-V(p)).to_track_quat('-Z','Y').to_euler()
for p,c,e,s in [((-1.75,-2.3,3.4),(1,.91,.84),164,2.2),((1.4,-2.4,1.8),(.84,.81,1),67,2.5),
                 ((.6,1.5,2.85),(1,.84,.74),155,1.36),((-2,.6,1.81),(.74,.87,1),72,1.4)]:
    bpy.ops.object.light_add(type='AREA')
    o=bpy.context.object
    look(o,p,(0,0,1.25))
    o.data.energy=e;o.data.color=c;o.data.size=s
def camera(label,p,f,w,h,ortho):
    if label in {'Study','Profile','Cranium'}:
        p=V(p)+V((0,0,rise))
        f=V(f)+V((0,0,rise))
    look(cam,p,f)
    cam.data.ortho_scale=ortho
    factor=.56 if is_test else 1
    if not is_test:scene.cycles.samples=24 if label in {'Atelier','Study'} else 14
    scene.render.resolution_x=int(w*factor)
    scene.render.resolution_y=int(h*factor)
    scene.render.filepath=str(review/(('Draft' if is_test else '')+label+'.png'))
    bpy.ops.render.render(write_still=True)
bpy.ops.object.camera_add()
cam=scene.camera=bpy.context.object
cam.data.type='ORTHO'
mat('studio','c1b2ae',rough=.89)
bpy.ops.mesh.primitive_plane_add(size=400,location=(0,0,-.002))
floor=bpy.context.object
floor.name='Studio floor'
floor.data.materials.append(palette['studio'])
if 'final' in args or 'export' in args:
    from archive import save
    look(cam,(0,-6,1.22),(0,0,.946+rise/2))
    cam.data.ortho_scale=2.04
    scene.render.resolution_x=1280
    scene.render.resolution_y=1920
    save(floor)
if 'head' in args or 'beauty' in args or 'final' in args:
    camera('Study',(.80,-5,1.82),(-.02,-.008,1.68),1460,1540,.448)
    camera('Profile',(-4,-.2,1.69),(-.01,.03,1.702),1200,1200,.429)
if 'head' not in args and 'sheet' not in args:
    camera('Front',(0,-6,1.22),(0,0,.946+rise/2),1280,1920,2.04)
    camera('Back',(.98,6,1.29),(0,0,.946+rise/2),1280,1920,2.04)
    camera('Angle',(-2.05,-6,1.15),(0,0,.946+rise/2),1320,1920,2.04)
    camera('Side',(-5,-.4,1.25),(0,.01,.946+rise/2),1240,1920,2.04)
if 'final' in args:
    camera('Top',(0,-3,4.35),(0,.025,.95+rise/2),1200,1400,2.18)
    hidden=[o for o in scene.objects if o.name[:2] in {'03','04','05','06','07','08'}]
    for obj in hidden:obj.hide_render=True
    camera('Cranium',(.80,-5,1.82),(-.02,-.008,1.68),1460,1540,.448)
    for obj in hidden:obj.hide_render=False
if 'sheet' in args or 'final' in args:
    figures=[o for o in scene.objects if o.type=='MESH' and o!=floor]
    for obj in figures:
        for scale,x,y,z,yaw in [(4.06,-1.256,.75,-5.815,-.215),(.995,1.417,-.04,0,3.6)]:
            duplicate=obj.copy()
            scene.collection.objects.link(duplicate)
            duplicate.scale=(scale,)*3
            duplicate.location=(x,y,z+scale*obj.location.z-(scale*rise if scale>1 else 0))
            duplicate.rotation_euler.z=yaw
        obj.location=(.237,-.37,obj.location.z)
        obj.rotation_euler.z=-.042
    camera('Atelier',(0,-18,1.35),(0,0,.946+rise/2),2720,1360,4.13)
