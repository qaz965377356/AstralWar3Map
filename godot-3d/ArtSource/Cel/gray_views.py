"""Offline four-way geometry review for a named mesh in a packed GLB (Blender 3.4)."""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review import orbit


def review(args):
    if not bpy.app.background:
        raise RuntimeError('Use a fresh background process')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source.resolve()), import_shading='NORMALS')
    sc = bpy.context.scene
    for obj in sc.objects:
        if obj.type == 'ARMATURE':
            obj.data.pose_position = 'REST'
        if obj.type != 'ARMATURE':
            obj.hide_render = True
    # A morph animation can introduce an empty with the original mesh name.
    obj, = [o for o in sc.objects if o.type=='MESH' and o.name.split('.')[0]==args.mesh]
    obj.hide_render = False
    keys = obj.data.shape_keys
    if keys:
        keys.animation_data_clear()
        for key in keys.key_blocks[1:]:
            key.value = 0
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 6
    sc.cycles.max_bounces = 0
    sc.cycles.use_denoising = False
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = sc.render.resolution_y = 600
    sc.render.image_settings.color_mode = 'RGB'
    sc.view_settings.view_transform = 'Standard'
    sc.world = bpy.data.worlds.new('Studio')
    sc.world.color = (.045,.05,.075)
    cam = sc.camera = bpy.data.objects.new('Camera', bpy.data.cameras.new('Lens'))
    sc.collection.objects.link(cam)
    cam.data.type = 'ORTHO'
    # Broad lighting on actual surface normals. Ignore texture and custom face normals.
    clay = bpy.data.materials.new('Clay')
    clay.use_nodes = True
    nt = clay.node_tree
    nt.nodes.clear()
    normal = nt.nodes.new('ShaderNodeNewGeometry')
    dot = nt.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    nt.links.new(normal.outputs['True Normal'], dot.inputs[0])
    scale = nt.nodes.new('ShaderNodeMapRange')
    scale.inputs[1].default_value = -.45
    scale.inputs[3].default_value = .085
    scale.inputs[4].default_value = .84
    nt.links.new(dot.outputs['Value'], scale.inputs[0])
    emit = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(scale.outputs[0], emit.inputs[0])
    nt.links.new(emit.outputs[0], nt.nodes.new('ShaderNodeOutputMaterial').inputs[0])
    hair = [i for i,mat in enumerate(obj.data.materials)
            if args.hide_prefix and mat.name.startswith(args.hide_prefix)]
    for slot in obj.material_slots:
        slot.material = clay
    args.out.mkdir(parents=True, exist_ok=True)

    def take(title, framing, angles):
        x,y,z,span = framing
        for name,yaw in angles:
            dot.inputs[1].default_value = orbit(cam,Vector((x,y,z)),span,yaw,0,(-.48,.66,.59))
            sc.render.filepath = str((args.out / (title+name+'.png')).resolve())
            bpy.ops.render.render(write_still=True)
    angles = [('Front',0),('Left',90),('Back',180),('Right',-90)]
    take('Head', args.head, angles)
    take('Body', args.body, angles)
    if hair:
        clear = bpy.data.materials.new('Hidden')
        clear.use_nodes = True
        nodes = clear.node_tree.nodes
        clear.node_tree.links.new(nodes.new('ShaderNodeBsdfTransparent').outputs[0],
                                  nodes.get('Material Output').inputs[0])
        sc.cycles.transparent_max_bounces = 96
        for idx in hair:
            obj.material_slots[idx].material = clear
        take('Bare', args.head, [('Front',0),('Turn',40),('Profile',90)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('mesh')
    parser.add_argument('out',type=Path)
    parser.add_argument('--head',type=float,nargs=4,required=True,metavar=('X','Y','Z','SPAN'))
    parser.add_argument('--body',type=float,nargs=4,required=True,metavar=('X','Y','Z','SPAN'))
    parser.add_argument('--hide-prefix')
    review(parser.parse_args(sys.argv[sys.argv.index('--')+1:]))
