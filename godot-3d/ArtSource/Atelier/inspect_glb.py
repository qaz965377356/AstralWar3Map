"""Open both files offline and render the GLB at its actual imported size."""
import bpy,json,struct
import numpy as np
from pathlib import Path
here=Path(__file__).resolve().parent
out=here.parents[1]/'Review/Atelier'
bpy.ops.wm.open_mainfile(filepath=str(here/'CenJi.Atelier.blend'))
assert len([i for i in bpy.data.images if i.packed_file])==3
scene=bpy.context.scene
model=[o for o in scene.objects if o.type=='MESH' and o.name!='Studio floor']
assert len(model)==16
names={o.name for o in model}
for o in model:bpy.data.objects.remove(o,do_unlink=True)
data=(here/'CenJi.Atelier.glb').read_bytes()
size=struct.unpack_from('<I',data,12)[0]
doc=json.loads(data[20:20+size])
assert len(doc['images'])==3 and all('bufferView' in x for x in doc['images'])
assert 'skins' not in doc and 'animations' not in doc
assert {o['name'] for o in doc['nodes']}==names
triangles=0
for m in doc['meshes']:
    for prim in m['primitives']:
        triangles+=doc['accessors'][prim['indices']]['count']//3
        assert {'POSITION','NORMAL','TEXCOORD_0'}<=set(prim['attributes'])
for a in doc['accessors']:
    if a['componentType']!=5126:continue
    view=doc['bufferViews'][a['bufferView']]
    assert 'byteStride' not in view
    vals=np.frombuffer(data,dtype='<f4',offset=28+size+view.get('byteOffset',0)+a.get('byteOffset',0),
                       count=a['count']*{'VEC2':2,'VEC3':3,'VEC4':4}[a['type']])
    assert np.isfinite(vals).all()
bpy.ops.import_scene.gltf(filepath=str(here/'CenJi.Atelier.glb'))
loaded=[o for o in scene.objects if o.name in names]
assert len(loaded)==len(names)
def bounds(group):
    z=[(o.matrix_world@v.co).z for o in group for v in o.data.vertices]
    return min(z),max(z)
chin=bounds([o for o in loaded if o.name.startswith('01')])[0]
feet,crown=bounds(loaded)
assert abs(feet)<.005 and 1.85<crown<1.92
print(f'READBACK {len(loaded)} parts, {len(doc["materials"])} materials, {triangles} tris, {crown-feet:.4f} m tall, {(crown-feet)/(crown-chin):.2f} heads')
scene.render.resolution_x=920
scene.render.resolution_y=1380
scene.cycles.samples=12
scene.render.filepath=str(out/'Glb.png')
bpy.ops.render.render(write_still=True)
