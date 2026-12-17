"""Compare V5 with V6, or pass both V4 and V5 for the historical comparison."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector
import numpy as np

here=Path(__file__).resolve().parent
out=here.parents[1]/'Review/Atelier'
sys.path.insert(0,str(here))
from stance import ANKLE, KNEE, HIP, SHIN_GAIN, THIGH_GAIN, LIFT, fraction, raised
inputs=sys.argv[sys.argv.index('--')+1:]
assert len(inputs) in (1,2)
baseline=Path(inputs[0])
bpy.ops.wm.open_mainfile(filepath=str(here/'CenJi.Atelier.blend'))
scene=bpy.context.scene
for obj in list(scene.objects):
    if obj.type=='MESH' and obj.name!='Studio floor':
        bpy.data.objects.remove(obj,do_unlink=True)

def load_model(path):
    before=set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes={obj.name[:2]:obj for obj in scene.objects if obj not in before and obj.type=='MESH'}
    assert len(meshes)==16
    return meshes

def coords(obj):
    points=np.empty(len(obj.data.vertices)*3,dtype=np.float32)
    obj.data.vertices.foreach_get('co',points)
    return points.reshape(-1,3)

def section(obj,z):
    # Intersect every edge that spans this height rather than sampling nearest rings.
    xyz=coords(obj)
    ij=np.empty(len(obj.data.edges)*2,dtype=np.int32)
    obj.data.edges.foreach_get('vertices',ij)
    a,b=xyz[ij.reshape(-1,2)].transpose(1,0,2)
    mask=(a[:,2]<z)!=(b[:,2]<z)
    a,b=a[mask],b[mask]
    x=a[:,0]+(b[:,0]-a[:,0])*(z-a[:,2])/(b[:,2]-a[:,2])
    return x.min()*1000,x.max()*1000

def width(obj,z):
    left,right=section(obj,z)
    return right-left

def spacing(model,z):
    centres=[sum(section(model[k],z))*.5 for k in ('13','14')]
    return centres[0]-centres[1]

def undo_length(z):
    # Inverse of the two vertical intervals used to build V6. Keep the same
    # X/Y pose, boot widths, heel height and ground contact.
    z*=1000
    return (z-SHIN_GAIN*fraction(z,ANKLE,raised(KNEE))
            -THIGH_GAIN*fraction(z,raised(KNEE),raised(HIP)))/1000

def pose_only(old,new):
    middle={}
    for k in old:
        if k in ('13','14'):
            obj=new[k].copy()
            obj.data=obj.data.copy()
            for v in obj.data.vertices:
                v.co.z=undo_length(v.co.z)
            obj.data.update()
            for z in (.78,.60,.375,.205):
                assert abs(width(obj,z)-width(new[k],raised(z*1000)/1000))<.15
        else:
            obj=old[k].copy()
            if k!='17':
                assert np.array_equal(coords(old[k]),coords(new[k])),k
                delta=new[k].location-old[k].location
                assert (delta-Vector((0,0,LIFT/1000))).length<1e-6,k
        scene.collection.objects.link(obj)
        middle[k]=obj
    print('PASS rigid lift of 13 parts, unchanged leg widths after lengthening')
    for label,model,knee in [('V5',old,KNEE),('pose',middle,KNEE),('V6',new,raised(KNEE))]:
        print(f'{label} knee centre spacing {spacing(model,knee/1000):.1f} mm, '
              f'ankle spacing {spacing(model,ANKLE/1000):.1f} mm')
    return middle


old=load_model(baseline)
new=load_model(Path(inputs[1]) if len(inputs)==2 else here/'CenJi.Atelier.glb')
assert old.keys()==new.keys()
cam=scene.camera
if len(inputs)==2:
    for k in old:
        assert old[k].matrix_world==new[k].matrix_world
        if k not in {'11','12','13','14'}:
            assert np.array_equal(coords(old[k]),coords(new[k])),k
    for k in ['13','14']:
        for z in [.78,.60,.375,.205]:
            w0,w1=width(old[k],z),width(new[k],z)
            print(f'Part {k} at {z:.3f}m: {w0:.1f} to {w1:.1f} mm ({w1/w0-1:+.1%})')
    subjects=[(old,-.578),(new,.578)]
    label,scale,mid,w,h='Proportions',2.31,.945,1850,1640
else:
    subjects=[(old,-1.145),(pose_only(old,new),0),(new,1.145)]
    label,scale,mid,w,h='Stance',3.51,.956,2700,1590
for models,x in subjects:
    for obj in models.values():obj.location.x=x
cam.location=(0,-9,mid+.235)
cam.rotation_euler=(Vector((0,0,mid))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.ortho_scale=scale
scene.render.resolution_x=w
scene.render.resolution_y=h
scene.cycles.samples=14
scene.render.filepath=str(out/(label+'.png'))
bpy.ops.render.render(write_still=True)
