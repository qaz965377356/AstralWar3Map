"""Bake the two repeating bump inputs and extract the packed G maps, without saving any master."""
from pathlib import Path
import sys

import bpy
import numpy as np

ART = Path(__file__).resolve().parent.parent
DEST = ART.parent / "Dist" / "CourtMaps"


def bump_tile(material, meters, dest):
    # One square tile at representative UV density. Reuse the actual height,
    # distance, strength and colour conversion in the approved material.
    mat = bpy.data.materials[material].copy()
    nodes = mat.node_tree.nodes
    bsdf = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    if bsdf.inputs['Normal'].links[0].from_node.type != 'BUMP':
        raise ValueError(f"{material} has no height input")
    scene = bpy.context.scene
    for obj in scene.objects:
        obj.hide_render = True
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.mesh.primitive_plane_add(size=meters)
    plane = bpy.context.object
    plane.data.materials.append(mat)
    target = bpy.data.images.new(dest.stem, 1024, 1024, alpha=False, is_data=True)
    node = nodes.new('ShaderNodeTexImage')
    node.image = target
    nodes.active = node
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 4
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_cage = False
    scene.render.bake.use_clear = True
    scene.render.bake.normal_space = 'TANGENT'
    scene.render.bake.normal_g = 'POS_Y'
    if 'FINISHED' not in bpy.ops.object.bake(type='NORMAL', margin=0):
        raise RuntimeError(f"Normal bake failed for {material}")
    target.filepath_raw = str(dest)
    target.file_format = 'PNG'
    target.save()
    bpy.data.objects.remove(plane, do_unlink=True)


def export(name):
    DEST.mkdir(parents=True, exist_ok=True)
    masters = {
        'CenJi': 'Motion/CenJi.Motion.blend',
        'Redwing': 'Redwing/V4/Redwing.V4.blend',
        'NineTail': 'NineTail/V2/NineTail.V2.blend',
    }
    bpy.ops.wm.open_mainfile(filepath=str(ART / masters[name]), load_ui=False, use_scripts=False)
    if name == 'CenJi':
        bump_tile('moon', .17, DEST / 'HairNormal.png')
        bump_tile('silk', .39, DEST / 'BrocadeNormal.png')
        return
    key = 'Redwing_knit_roughness' if name == 'Redwing' else 'NineTail_stocking_roughness'
    image = bpy.data.images[key]
    rgba = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(rgba)
    if not image.packed_file or np.ptp(rgba[1::4]) < .01 or rgba[2::4].max() != 0:
        raise ValueError(f"{key} must have varied G and zero B")
    (DEST / (name + 'MR.png')).write_bytes(image.packed_file.data)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    for hero in args or ['CenJi', 'Redwing', 'NineTail']:
        export(hero)
        print('MAPS', hero, flush=True)
