"""Check the exported skin, clip seams, planted ankles and ground in Blender."""
import json
import struct
from math import degrees
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import actions, bpy, body, here, rig, sample
from choreography import BONES, DURATION, FPS, VELOCITY, P, V, pose, WALK_FLAT, WALK_OFF, rot

data=(here/'CenJi.Motion.glb').read_bytes()
assert struct.unpack_from('<4sII',data)==(b'glTF',2,len(data))
length=struct.unpack_from('<I',data,12)[0]
doc=json.loads(data[20:20+length])
assert len(doc['images'])==3 and len(doc['skins'])==len(doc['meshes'])==1
assert all('bufferView' in im for im in doc['images'])
joints=doc['skins'][0]['joints']
assert len(joints)==len(BONES) and {doc['nodes'][i]['name'] for i in joints}==set(BONES)
assert sorted(a['name'] for a in doc['animations'])==sorted(DURATION)

# This exporter writes one tightly packed buffer view per accessor.
arrays=[]
for acc in doc['accessors']:
    view=doc['bufferViews'][acc['bufferView']]
    assert 'byteStride' not in view and 'sparse' not in acc
    offset=28+length+view.get('byteOffset',0)+acc.get('byteOffset',0)
    width={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[acc['type']]
    dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[acc['componentType']]
    values=np.frombuffer(data,dtype,acc['count']*width,offset).reshape(-1,width)
    assert np.isfinite(values).all()
    arrays.append(values)
triangles=0
for prim in doc['meshes'][0]['primitives']:
    attr=prim['attributes']
    indices=arrays[prim['indices']]
    assert indices.max()<len(arrays[attr['POSITION']]) and len(indices)%3==0
    triangles+=len(indices)//3
    assert arrays[attr['JOINTS_0']].max()<len(joints) and 'JOINTS_1' not in attr
    weights=arrays[attr['WEIGHTS_0']]
    assert weights.min()>=0 and np.allclose(weights.sum(axis=1),1,atol=1e-6)
print('GLB',triangles,'triangles',len(doc['materials']),'materials',len(joints),'joints',len(arrays),'finite arrays',flush=True)

def transform(b):
    return rig.matrix_world @ b.matrix @ b.bone.matrix_local.inverted()

def gait(mats,f,n,contacts,samples):
    # Track heel, sole and toe independently. During the two rolls the
    # ankle moves relative to the floor even though the pivot stays planted.
    slip=0
    for s,offset in [('L',0),('R',n//2)]:
        tick=(f+offset)%n
        phase=tick/n
        h,k,a=(mats[b+s]@P[b+s] for b in ('Thigh','Shin','Foot'))
        if tick in (0,6,7):
            assert 5<degrees((k-h).angle(a-k))<22, (s,tick,'support knee')
        if phase>WALK_OFF:continue
        heel,toe=(.043,-.152) if s=='L' else (.042,-.151)
        # Include the flat interval in both checks to bridge the pivots.
        for y,active in [(heel,phase<=WALK_FLAT[1]),(toe,phase>=WALK_FLAT[0])]:
            if not active:continue
            rest=P['Foot'+s]+rot(z=6 if s=='L' else -13)@V((0,y,-.15))
            point=mats['Foot'+s]@rest
            point.y-=VELOCITY['Walk']*tick/FPS
            start=contacts.setdefault((s,y),point)
            slip=max(slip,(point-start).length)
    left,right=(mats['Hand'+s]@P['Hand'+s] for s in ('L','R'))
    tip=mats['Parasol']@V((-.454608,-.29044,.004))
    assert tip.z>.085 and tip.y>right.y+.3, (f,'parasol clearance')
    samples.append((left.y,right.y))
    return slip

for name,n in DURATION.items():
    a,b=actions[name].frame_range
    assert abs(b-a-n)<1e-4
    error=0
    floor=100
    slip=0
    contacts={}
    samples=[]
    for f in range(n+1):
        sample(name,f)
        mats={b.name:transform(b) for b in rig.pose.bones}
        reference=pose(name,f/n)
        state=np.array([mats[k] for k in BONES])
        error=max(error,np.abs(state-np.array([reference[k] for k in BONES])).max())
        if f==0:first=state
        assert np.isfinite(state).all()
        if name=='Walk':
            slip=max(slip,gait(mats,f,n,contacts,samples))
        if name=='Run':
            for s,offset in [('L',0),('R',n//2)]:
                tick=(f+offset)%n
                if tick>n*.29*.68:continue
                ankle=mats['Foot'+s]@P['Foot'+s]
                ankle.y-=VELOCITY[name]*tick/FPS
                start=contacts.setdefault(s,ankle)
                slip=max(slip,(ankle-start).length)
        if name=='Idle':
            tip=mats['Parasol']@V((-.454608,-.29044,.004))
            slip=max(slip,(tip-V((-.454608,-.29044,0))).length)
        evaluated=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        points=np.empty(3*len(evaluated.data.vertices),dtype='f')
        evaluated.data.vertices.foreach_get('co',points)
        assert np.isfinite(points).all()
        z=np.array(evaluated.matrix_world[2])
        floor=min(floor,float((points.reshape(-1,3)*z[:3]).sum(axis=1).min()+z[3]))
    seam=np.abs(state-first).max()
    print(f'{name} {n/FPS:.3f}s max pose error={error:.7f} seam={seam:.7f} support drift={slip*1000:.3f}mm minZ={floor*1000:.3f}mm',flush=True)
    if name=='Run':assert set(contacts)=={'L','R'}
    if name=='Walk':
        left,right=np.array(samples[:-1]).T
        assert len(contacts)==4
        print(f'Walk wrist range L={np.ptp(left):.3f}m R={np.ptp(right):.3f}m')
        assert left[0]-left[n//2]>.38 and right[n//2]-right[0]>.24
        assert np.ptp(left)>np.ptp(right)
        assert np.corrcoef(left,right)[0,1]<-.9
    assert seam<1e-4 and error<1e-4 and slip<.001 and floor>-.003
print('PASS')
