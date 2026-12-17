"""Bind a new action study, save packed .blend and export sampled skeletal GLB."""
from pathlib import Path
import sys,bpy,json,struct
from collections import defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from choreography import *
args=sys.argv[sys.argv.index('--')+1:]
bpy.ops.wm.open_mainfile(filepath=args[0])
scene=bpy.context.scene
scene.render.fps=FPS
scene.frame_start=1
scene.frame_end=DURATION['Idle']
bpy.context.preferences.filepaths.save_version=0
parts=sorted([o for o in scene.objects if o.type=='MESH' and o.name[:2].isdigit()],key=lambda o:o.name)
assert len(parts)==16
bpy.ops.object.select_all(action='DESELECT')
arm=bpy.data.armatures.new('CenJi')
rig=bpy.data.objects.new('CenJi',arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for name,(parent,p,q) in BONES.items():
    b=arm.edit_bones.new(name)
    b.head=p;b.tail=q
    if parent:b.parent=arm.edit_bones[parent]
bpy.ops.object.mode_set(mode='OBJECT')

def weights(i,p,mat):
    x,y,z=p
    def between(a,b,t):
        t=round(ease(t)*40)/40
        return {a:1-t,b:t}
    if i in (1,2,3,4,5,8):return {'Head':1}
    if i==6:
        if z>1.54:return between('Hair','Head',(z-1.54)/.15)
        return between('Ends','Hair',(z-1.24)/.24)
    if i==7:
        if z>1.52:return between('Braid','Head',(z-1.52)/.18)
        return between('Tassel','Braid',(z-1.35)/.12)
    if i==10:
        if z>1.611:return between('Chest','Head',(z-1.611)/.073)
        return between('Spine','Chest',(z-1.315)/.155)
    if i==11:return between('Hips','Spine',(z-1.172)/.15)
    if i==12:
        # Blend train and pleats separately. Keep the seam at the waist fixed.
        rear=0 if mat=="Pleats" else 1
        active=ease((1.151-z)/(.225 if rear else .172))
        left=ease((x+.05)/.18)
        lower=ease((.847-z)/.30)
        result={'Hips':1-active}
        for s,k in [('L',left),('R',1-left)]:
            result['Skirt'+s]=k*active*(1-rear)
            result['Train'+s]=k*active*rear*(1-lower)
            result['Hem'+s]=k*active*rear*lower
        return result
    if i in (13,14):
        side='L' if i==13 else 'R'
        if z>.33:return between('Shin'+side,'Thigh'+side,(z-.50)/.125)
        return between('Foot'+side,'Shin'+side,(z-.115)/.105)
    if i==15:
        if mat in ('skin','nails','Jewelry'):
            if x<.226:return between('HandL','ForeL',(x-.145)/.064)
            return {'ForeL':1}
        if z>1.436:return between('ArmL','Chest',(.188-x)/.065)
        return between('ArmL','Sleeve',(1.399-z)/.285)
    if i==16:
        if z>1.456:return between('ArmR','Chest',(x+.195)/.081)
        if z>1.15:return between('ForeR','ArmR',(z-1.22)/.104)
        return between('HandR','ForeR',(z-1.014)/.081)
    if i==17:return {'Parasol':1}
    raise ValueError(i)

for o in parts:
    idx=int(o.name[:2])
    batches=defaultdict(list)
    slots=[m.name for m in o.data.materials]
    labels=['']*len(o.data.vertices)
    if idx==12:
        for vertex in o.data.vertices:
            if vertex.groups:labels[vertex.index]='Pleats'
        o.vertex_groups.clear()
    if idx==15:
        for poly in o.data.polygons:
            for vi in poly.vertices:labels[vi]=slots[poly.material_index]
        for vertex in o.data.vertices:
            if vertex.groups:labels[vertex.index]='Jewelry'
        o.vertex_groups.clear()
    for v in o.data.vertices:
        w=weights(idx,v.co,labels[v.index])
        top=sorted(((k,round(x*48)) for k,x in w.items() if x>1/96),key=lambda v:-v[1])[:4]
        total=sum(x for k,x in top)
        assert total
        for k,x in top:batches[k,x/total].append(v.index)
    groups={k:o.vertex_groups.new(name=k) for k in BONES}
    for (k,x),indices in batches.items():groups[k].add(indices,x,'REPLACE')
    o.select_set(True)
rig.select_set(False)
bpy.context.view_layer.objects.active=parts[0]
bpy.ops.object.join()
body=parts[0]
body.name='CenJi_Motion'
body.data.name=body.name
body.parent=rig
body.modifiers.new('Articulation','ARMATURE').object=rig
print('MESH',len(body.data.vertices),len(body.data.polygons),flush=True)
rig.animation_data_create()
for label,n in DURATION.items():
    act=bpy.data.actions.new(label)
    rig.animation_data.action=act
    prev={}
    for i in range(n+1):
        d=pose(label,i/n)
        for k,(parent,_,_) in BONES.items():
            b=rig.pose.bones[k]
            rest=b.bone.matrix_local
            # Convert global displacement fields into parent-relative pose keys.
            local=rest.inverted()@d.get(parent,M.Identity(4)).inverted()@d[k]@rest
            b.rotation_mode='QUATERNION'
            q=local.to_quaternion()
            if k in prev and q.dot(prev[k])<0:q.negate()
            prev[k]=q.copy()
            b.rotation_quaternion=q
            b.location=local.to_translation()
            for prop in ('location','rotation_quaternion'):
                b.keyframe_insert(prop,frame=i+1,group=k)
    for f in act.fcurves:
        for pt in f.keyframe_points:pt.interpolation='LINEAR'
    rig.animation_data.action=None
    track=rig.animation_data.nla_tracks.new()
    track.name=label
    track.strips.new(label,1,act)
    track.mute=True
rig.animation_data.nla_tracks[0].mute=False
scene.frame_set(1)
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
scene.render.filepath='//../../Review/Motion/'
for im in bpy.data.images:
    if im.packed_file:im.filepath='//../Textures/'+Path(im.filepath).name
bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'CenJi.Motion.blend'),compress=True,relative_remap=False)
for t in rig.animation_data.nla_tracks:t.mute=False
glb=HERE/'CenJi.Motion.glb'
bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_animations=True,
    export_skins=True,export_force_sampling=True,export_nla_strips=True)
data=glb.read_bytes()
length=struct.unpack_from('<I',data,12)[0]
doc=json.loads(data[20:20+length])
# Preserve the colour/IOR choices of the approved V6 GLB.
source=(HERE.parent/'Atelier/CenJi.Atelier.glb').read_bytes()
ref=json.loads(source[20:20+struct.unpack_from('<I',source,12)[0]])
by_name={m['name']:m for m in ref['materials']}
for m in doc['materials']:
    original=by_name[m['name']]
    pbr=m['pbrMetallicRoughness']
    if 'baseColorTexture' in pbr:
        pbr['baseColorFactor']=original['pbrMetallicRoughness']['baseColorFactor']
    if 'extensions' in original:m['extensions']=original['extensions']
    m['doubleSided']=True
doc['extensionsUsed']=ref['extensionsUsed']
assert set(a['name'] for a in doc['animations'])==set(DURATION)
chunk=json.dumps(doc,separators=(',',':')).encode()
chunk+=b' '*(-len(chunk)%4)
blob=struct.pack('<I4s',len(chunk),b'JSON')+chunk+data[20+length:]
glb.write_bytes(struct.pack('<4sII',b'glTF',2,len(blob)+12)+blob)
print('EXPORTED',glb,len(doc['skins'][0]['joints']),list(DURATION))
