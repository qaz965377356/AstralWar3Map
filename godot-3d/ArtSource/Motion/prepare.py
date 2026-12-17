"""Make a lightweight staging mesh from the approved V6 master without saving over it."""
import bpy,sys
from pathlib import Path

here=Path(__file__).resolve().parent
bpy.ops.wm.open_mainfile(filepath=str(here.parent/'Atelier/CenJi.Atelier.blend'))
scene=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
ratios=[0,.36,.55,.25,.225,.28,.236,.31,.45,0,.43,.38,.43,.40,.40,.52,.52,.31]
bpy.ops.object.select_all(action='DESELECT')
for obj in list(scene.objects):
    if obj.type!='MESH' or not obj.name[:2].isdigit():continue
    idx=int(obj.name[:2])
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    if 4<=idx<=7:
        # These sub-millimetre highlights collapse into spikes under decimation.
        # Keep the textured primary locks and the complete plait.
        slots={k for k,m in enumerate(obj.data.materials) if m.name in {'light','wisp','strand'}}
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.object.mode_set(mode='OBJECT')
        for face in obj.data.polygons:
            if face.material_index in slots:face.select=True
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.delete(type='FACE')
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.material_slot_remove_unused()
    if idx==15:
        # The two fan edges precede rings and bracelets in V6's gold material.
        ornaments=sorted({i for p in obj.data.polygons if obj.data.materials[p.material_index].name=='gold'
                          for i in p.vertices})
        assert len(ornaments)==2*137*7+2*16+4*30
        obj.vertex_groups.new(name='Jewelry').add(ornaments[2*137*7:],1,'REPLACE')
    if idx==12:
        # In Atelier the red pleated skirt precedes the two long panels in
        # the silk material. The piping and decorations use separate materials.
        slots=[m.name for m in obj.data.materials]
        sheet=set()
        garnet=set()
        for face in obj.data.polygons:
            k=slots[face.material_index]
            if k=='garnet':garnet.update(face.vertices)
            if k=='shadow' or (k=='silk' and face.vertices[0]<304*33):
                sheet.update(face.vertices)
        # 19 seams, then the short hem. Remaining garnet belongs to the train.
        sheet.update(sorted(garnet)[:19*33*6+305*7])
        assert len(sheet)==304*33+38*33*6+305*7
        obj.vertex_groups.new(name='Pleats').add(list(sheet),1,'REPLACE')
    mod=obj.modifiers.new('Motion topology','DECIMATE')
    mod.ratio=ratios[idx]
    bpy.ops.object.modifier_apply(modifier=mod.name)
    print(obj.name,len(obj.data.vertices),flush=True)
    obj.select_set(False)
assert len([i for i in bpy.data.images if i.packed_file])==3
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index('--')+1],compress=True)
