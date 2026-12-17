"""Blender 3.4.1 -b --python-exit-code 1 -P ArtSource/Court/bake.py -- [CenJi|Redwing]"""
import bpy, sys, json, struct
from collections import defaultdict
from math import tau, sin, cos, sqrt
from mathutils.bvhtree import BVHTree
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'Motion')]
from choreography import DURATION, FPS, V, M, pose, BONES
from movement import RED, weights, redwing, combat

def simplify(o,ratio):
    bpy.context.view_layer.objects.active=o
    if o.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    if o.data.uv_layers:o.data.uv_layers.active.name='UVMap'
    mod=o.modifiers.new('Battle mesh','DECIMATE')
    mod.ratio=ratio
    mod.use_collapse_triangulate=True
    if o.name=='CenJi_Motion':
        # Protect the eye lines and complexion during global edge collapse.
        mask=o.vertex_groups.new(name='FaceMask')
        mask.add([v.index for v in o.data.vertices if not (v.co.z>1.60 and v.co.y<-.02 and abs(v.co.x)<.108)],1,'REPLACE')
        mod.vertex_group=mask.name
        mod.vertex_group_factor=1
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if o.vertex_groups.get('FaceMask'):o.vertex_groups.remove(o.vertex_groups['FaceMask'])

def bind_redwing():
    scene=bpy.context.scene
    parts=sorted((o for o in scene.objects if o.type=='MESH' and o.name[:2].isdigit()),key=lambda o:o.name)
    assert len(parts)==31
    arm=bpy.data.armatures.new('Redwing')
    rig=bpy.data.objects.new('Redwing',arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for key,(parent,origin) in RED.items():
        b=arm.edit_bones.new(key)
        b.head=origin
        b.tail=b.head+V((0,0,.095))
        if parent:b.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for o in parts:
        i=int(o.name[:2])
        o.select_set(True)
        o.data.transform(o.matrix_world)
        o.matrix_world=M.Identity(4)
        ratio={1:.32,2:.36,7:.26,12:.18,18:.37,23:.064,24:.064,25:.18,26:.13,27:.16,30:.24,31:.24}
        simplify(o,ratio.get(i,.105))
        batches=defaultdict(list)
        for vertex in o.data.vertices:
            for name,w in weights(i,vertex.co).items():
                if w>0:batches[name,round(w,4)].append(vertex.index)
        groups={k:o.vertex_groups.new(name=k) for k in RED}
        for (k,w),indices in batches.items():groups[k].add(indices,w,'REPLACE')
    body=parts[0]
    bpy.context.view_layer.objects.active=body
    bpy.ops.object.join()
    body.parent=rig
    body.modifiers.new('Rig','ARMATURE').object=rig
    return body,rig

def bake_light(mesh):
    # Cosine-weighted hemisphere against the actual rest mesh. Short rays
    # retain creases while suppressing shadows from moving arms and weapons.
    mesh.update()
    mesh.calc_normals()
    mesh.calc_loop_triangles()
    bvh=BVHTree.FromPolygons([v.co[:] for v in mesh.vertices],
          [tri.vertices[:] for tri in mesh.loop_triangles],all_triangles=True)
    rays=[]
    for i in range(16):
        r=sqrt((i+.5)/16)
        phi=tau*i*.618033989
        rays.append(V((r*cos(phi),r*sin(phi),sqrt(1-r*r))))
    colors=mesh.vertex_colors.new(name='Cavity')
    mesh.vertex_colors.active=colors
    up=V((0,0,1))
    values=[]
    for v in mesh.vertices:
        n=v.normal.normalized()
        if n.length<.5:n=up
        q=up.rotation_difference(n)
        origin=v.co+n*.0012
        hits=0
        for ray in rays:
            distance=bvh.ray_cast(origin,q@ray,.063)[3]
            if distance is not None:hits+=1-distance/.063
        strength=.055 if v.co.z>1.6 and v.co.y<-.01 else .21
        shade=1-strength*hits/len(rays)
        values.append((shade,shade,shade,1))
    for loop in mesh.loops:colors.data[loop.index].color=values[loop.vertex_index]
    print('BAKED',len(values),'vertices, light range',min(values)[0],max(values)[0],flush=True)

def animate(rig,red):
    rig.animation_data_create()
    base=redwing if red else pose
    joints=RED if red else BONES
    rest={b.name:b.matrix_local for b in rig.data.bones}
    for label,n in dict(DURATION,Slash=10,Guard=24).items():
        action=bpy.data.actions.new(label)
        assert action.name==label
        rig.animation_data.action=action
        prev={}
        for i in range(n+1):
            d=(combat(i/n,label=='Guard',red,base('Idle',i/n if label=='Guard' else 0))
               if label in ('Guard','Slash') else base(label,i/n))
            for k,spec in joints.items():
                b=rig.pose.bones[k]
                local=rest[k].inverted()@d.get(spec[0],M.Identity(4)).inverted()@d[k]@rest[k]
                b.rotation_mode='QUATERNION'
                q=local.to_quaternion()
                if k in prev and q.dot(prev[k])<0:q.negate()
                prev[k]=q.copy()
                b.rotation_quaternion=q
                b.location=local.to_translation()
                for prop in ('location','rotation_quaternion'):
                    b.keyframe_insert(prop,frame=i+1,group=k)
        for f in action.fcurves:
            for pt in f.keyframe_points:pt.interpolation='LINEAR'
        rig.animation_data.action=None
        track=rig.animation_data.nla_tracks.new()
        track.name=label
        track.strips.new(label,1,action)

def read_doc(raw):
    size=struct.unpack_from('<I',raw,12)[0]
    return json.loads(raw[20:20+size]),raw[20+size:]

def export(name):
    red=name=='Redwing'
    master=HERE.parent/('Redwing/V4/Redwing.V4.blend' if red else 'Motion/CenJi.Motion.blend')
    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene=bpy.context.scene
    scene.render.fps=FPS
    scene.frame_start=1
    scene.frame_end=DURATION['Idle']+1
    bpy.ops.object.select_all(action='DESELECT')
    if red:
        body,rig=bind_redwing()
    else:
        body=bpy.data.objects['CenJi_Motion']
        rig=body.parent
        rig.animation_data_clear()
        for old in list(bpy.data.actions):bpy.data.actions.remove(old)
        for b in rig.pose.bones:b.matrix_basis=M.Identity(4)
        body.modifiers.clear()
        simplify(body,.39)
        body.modifiers.new('Rig','ARMATURE').object=rig
    body.name=body.data.name=name+'Battle'
    # Rebuild split normals after joining the V4 pieces. The previous custom
    # loop ordering is not valid for the reduced mesh.
    bpy.context.view_layer.objects.active=body
    if body.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    body.data.use_auto_smooth=False
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    animate(rig,red)
    bake_light(body.data)
    scene.frame_set(1)
    folder=HERE.parents[1]/'Dist'
    folder.mkdir(exist_ok=True)
    tmp=folder/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(tmp),export_format='GLB',use_selection=True,export_animations=True,
        export_skins=True,export_force_sampling=True,export_nla_strips=True,export_tangents=True,export_colors=True)
    doc,binary=read_doc(tmp.read_bytes())
    # Blender's first sample is at frame 1. Godot plays from t=0, so remove
    # that one-frame hold on every loop (especially the 18-frame run).
    binary=bytearray(binary)
    inputs={s['input'] for a in doc['animations'] for s in a['samplers']}
    for index in inputs:
        a=doc['accessors'][index]
        v=doc['bufferViews'][a['bufferView']]
        assert a['type']=='SCALAR' and a['componentType']==5126 and 'byteStride' not in v
        for i in range(a['count']):
            offset=8+v.get('byteOffset',0)+a.get('byteOffset',0)+4*i
            assert abs(struct.unpack_from('<f',binary,offset)[0]-(i+1)/FPS)<.00001
            struct.pack_into('<f',binary,offset,i/FPS)
        a['min'],a['max']=[0],[(a['count']-1)/FPS]
    ref,_=read_doc(master.with_suffix('.glb').read_bytes())
    materials={m['name']:m for m in ref['materials']}
    for m in doc['materials']:
        prev=materials[m['name']]
        pbr=m['pbrMetallicRoughness']
        for key in ('baseColorFactor','roughnessFactor','metallicFactor'):
            if key in prev['pbrMetallicRoughness']:pbr[key]=prev['pbrMetallicRoughness'][key]
        if 'extensions' in prev:m['extensions']=prev['extensions']
        m['doubleSided']=True
    if 'extensionsUsed' in ref:doc['extensionsUsed']=ref['extensionsUsed']
    for i,im in enumerate(doc['images']):im['name']=f'{name}_{i:02d}'
    assert len(doc['meshes'])==1
    prims=doc['meshes'][0]['primitives']
    assert all('COLOR_0' in p['attributes'] and 'WEIGHTS_0' in p['attributes'] for p in prims)
    assert set(a['name'] for a in doc['animations'])==set(DURATION)|{'Slash','Guard'}
    chunk=json.dumps(doc,separators=(',',':')).encode()
    chunk+=b' '*(-len(chunk)%4)
    blob=struct.pack('<I4s',len(chunk),b'JSON')+chunk+bytes(binary)
    dest=HERE.parents[1]/'Game'/'Assets'/(name+'Battle.glb')
    dest.write_bytes(struct.pack('<4sII',b'glTF',2,len(blob)+12)+blob)
    print('EXPORTED',dest,len(prims),sum(doc['accessors'][p['indices']]['count']//3 for p in prims),flush=True)

args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
for name in args or ['CenJi','Redwing']:
    assert name in ('CenJi','Redwing')
    export(name)
