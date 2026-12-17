from studio import *
import json,struct
def save(floor):
    figures=[o for o in scene.objects if o.type=='MESH' and o!=floor]
    bpy.ops.object.select_all(action='DESELECT')
    for o in figures:o.select_set(True)
    bpy.context.view_layer.objects.active=figures[0]
    for im in bpy.data.images:
        if im.source=='FILE' and im.filepath:
            if not im.packed_file:im.pack()
            assert im.packed_file,im.name
            im.filepath='//../Textures/'+Path(im.filepath).name
    bpy.context.preferences.filepaths.save_version=0
    scene.render.filepath='//../../Review/Atelier/Front.png'
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'CenJi.Atelier.blend'),compress=True,relative_remap=False)
    glb=HERE/'CenJi.Atelier.glb'
    bpy.ops.export_scene.gltf(filepath=str(glb),export_format='GLB',use_selection=True,export_animations=False,export_skins=False)
    data=glb.read_bytes()
    size=struct.unpack_from('<I',data,12)[0]
    doc=json.loads(data[20:20+size])
    assert len(doc['meshes'])==len(figures)
    assert len(doc['images'])==3
    # MixRGB Multiply nodes in the Blender 3.4 master need an explicit glTF colour factor.
    for m in doc['materials']:
        pbr=m['pbrMetallicRoughness']
        if 'baseColorTexture' in pbr:
            pbr['baseColorFactor']=list(palette[m['name']].diffuse_color)
        m['doubleSided']=True
    simplify_neutral_specular(doc)
    chunk=json.dumps(doc,separators=(',',':')).encode()
    chunk+=b' '*(-len(chunk)%4)
    blob=struct.pack('<I4s',len(chunk),b'JSON')+chunk+data[20+size:]
    glb.write_bytes(struct.pack('<4sII',b'glTF',2,len(blob)+12)+blob)

def simplify_neutral_specular(doc):
    # Store achromatic F0 as a single IOR. Avoid Blender 3.4 deriving a
    # specular-tint texture via 0/0 at neutral pixels of the painted face.
    for m in doc['materials']:
        ext=m.get('extensions',{})
        spec=ext.get('KHR_materials_specular',{})
        rgb=spec.get('specularColorFactor',[])
        if list(spec)!=['specularColorFactor'] or len(set(rgb))!=1:continue
        n=ext.get('KHR_materials_ior',{}).get('ior',1.5)
        r=(n-1)/(n+1)*rgb[0]**.5
        ext['KHR_materials_ior']={'ior':(1+r)/(1-r)}
        del ext['KHR_materials_specular']
    if not any('KHR_materials_specular' in m.get('extensions',{}) for m in doc['materials']):
        doc['extensionsUsed']=[k for k in doc.get('extensionsUsed',[]) if k!='KHR_materials_specular']
