"""Pack editable UV meshes and the same local animation curves as the MDX in Blender."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector

cache, output = map(Path,sys.argv[sys.argv.index("--")+1:])
data = json.loads((cache/"rig.json").read_text(encoding="utf8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_end = round(max(seq[2] for seq in data["sequences"])*.03)
rig_name = data["name"]
scene.view_settings.view_transform = "Standard"
scene.render.engine = "BLENDER_EEVEE"
collection = scene.collection
arm = bpy.data.armatures.new(rig_name)
rig = bpy.data.objects.new(rig_name,arm)
collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
for info in data["bones"]:
    bone = arm.edit_bones.new(info["name"])
    bone.head = info["pivot"]
    # Parallel local bases keep the original Warcraft XYZ quaternion convention.
    bone.tail = bone.head+Vector((0,5,0))
    if "parent" in info:
        bone.parent = arm.edit_bones[data["bones"][info["parent"]]["name"]]
bpy.ops.object.mode_set(mode="OBJECT")
for info in data["bones"]:
    bone = rig.pose.bones[info["name"]]
    previous = None
    for t,x,y,z in info["rot"]:
        bone.rotation_quaternion = Euler(tuple(map(math.radians,(x,y,z))),"XYZ").to_quaternion()
        if previous is not None and previous.dot(bone.rotation_quaternion)<0:
            bone.rotation_quaternion.negate()
        previous = bone.rotation_quaternion.copy()
        bone.keyframe_insert("rotation_quaternion",frame=t*.03,group=bone.name)
    for t,x,y,z in info.get("trn",[]):
        bone.location = (x,y,z)
        bone.keyframe_insert("location",frame=t*.03,group=bone.name)
for fc in rig.animation_data.action.fcurves:
    for pt in fc.keyframe_points:
        pt.interpolation = "LINEAR"
for label,t,*_ in data["sequences"]:
    scene.timeline_markers.new(label,frame=round(t*.03))
for g in data["geosets"]:
    layer_info = data["materials"][g["material_id"]]
    name = Path(data["textures"][layer_info["tex_id"]]).stem
    verts,faces,uv = g["geo"]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob = bpy.data.objects.new(g.get("name",name),mesh)
    collection.objects.link(ob)
    ob.parent = rig
    ob.modifiers.new(rig_name,"ARMATURE").object = rig
    groups = g["vert_groups"] if "vert_groups" in g else [g["bone_id"]]*len(verts)
    matrices = g.get("matrix_groups")
    for gid in sorted(set(groups)):
        members = matrices[gid] if matrices else [gid]
        indices = [j for j,b in enumerate(groups) if b==gid]
        for i in members:
            name_i = data["bones"][i]["name"]
            group = ob.vertex_groups.get(name_i) or ob.vertex_groups.new(name=name_i)
            group.add(indices,1.0/len(members),"REPLACE")
    layer = mesh.uv_layers.new()
    for poly,coords in zip(mesh.polygons,uv):
        for j,(u,v) in zip(poly.loop_indices,coords):
            layer.data[j].uv = (u,1-v)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    tex = tree.nodes.new("ShaderNodeTexImage")
    image = bpy.data.images.load(str(cache/(name+".png")))
    image.pack()
    tex.image = image
    tex.location.x = -500
    shader = tree.nodes.new("ShaderNodeEmission")
    shader.location.x = -170
    colour = tex.outputs[0]
    switches = layer_info.get("texture_keys",[])
    if switches:
        alternate = next(texid for _,texid in switches if texid != layer_info["tex_id"])
        extra = tree.nodes.new("ShaderNodeTexImage")
        extra.location = (-500,-320)
        extra.image = bpy.data.images.load(str(cache/(Path(data["textures"][alternate]).stem+".png")))
        extra.image.pack()
        mix = tree.nodes.new("ShaderNodeMixRGB")
        mix.location = (-280,-170)
        tree.links.new(colour,mix.inputs[1])
        tree.links.new(extra.outputs[0],mix.inputs[2])
        for ms,key in switches:
            mix.inputs[0].default_value = float(key == alternate)
            mix.inputs[0].keyframe_insert("default_value",frame=ms*.03)
        for fc in tree.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation = "CONSTANT"
        colour = mix.outputs[0]
    tree.links.new(colour,shader.inputs[0])
    surface = shader.outputs[0]
    if layer_info.get("glow"):
        mat.blend_method = "BLEND"
        mix = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(tex.outputs["Alpha"],mix.inputs[0])
        tree.links.new(tree.nodes.new("ShaderNodeBsdfTransparent").outputs[0],mix.inputs[1])
        tree.links.new(surface,mix.inputs[2])
        surface = mix.outputs[0]
    tree.links.new(surface,tree.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    mesh.materials.append(mat)
scene.frame_set(1)
bpy.ops.object.camera_add(location=(245,-62,93))
camera = bpy.context.object
camera.rotation_euler = (Vector((0,0,62))-camera.location).to_track_quat("-Z","Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 148
scene.camera = camera
scene.render.resolution_x = scene.render.resolution_y = 1080
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        space = area.spaces.active
        space.region_3d.view_location = (0,0,60)
        space.region_3d.view_distance = 182
        space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
        space.shading.color_type = "TEXTURE"
        space.shading.light = "FLAT"
        space.overlay.show_overlays = False
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
