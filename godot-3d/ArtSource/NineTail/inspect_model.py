"""Blender 3.4.1: empty-scene re-import of NineTail GLB, full audit, and review renders."""
from pathlib import Path
import sys
import json
import bpy
from math import radians
from mathutils import Vector as V, Matrix

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check_nt import verify, run_negative_tests, MODEL

version_tag = 'V1'
target_glb = MODEL
for arg in sys.argv:
    if arg.endswith('.glb'):
        target_glb = Path(arg)
        version_tag = target_glb.stem.split('.')[-1] if '.' in target_glb.stem else 'V1'

report = verify(target_glb)
report['negative_tests'] = run_negative_tests(target_glb)

bpy.ops.wm.read_factory_settings(use_empty=True)
from studio_light import sc, studio, shot, close_head, bust_front, OUT

out_dir = OUT / version_tag
out_dir.mkdir(parents=True, exist_ok=True)


def load_glb(path):
    before = set(sc.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    bpy.context.view_layer.update()
    parts = {o.name[:2]: o for o in sc.objects if o.type == 'MESH' and o not in before}
    for o in parts.values():
        assert o.data.uv_layers, f'Missing UV on {o.name}'
        for m in o.data.materials:
            assert m, f'Missing material on {o.name}'
            for node in m.node_tree.nodes:
                if node.type == 'TEX_IMAGE':
                    assert node.image and min(node.image.size) > 0, f'Empty texture on {m.name}'
    return parts


model = load_glb(target_glb)
assert len(model) == report['meshes'], (len(model), report['meshes'])
assert sum(len(o.data.loop_triangles) for o in model.values()) == report['triangles']

from audit_nt import audit
report.update(audit(model))
print('NineTail GLB verification:', json.dumps(report, indent=2, ensure_ascii=False))
(out_dir / 'inspection.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf8')

if 'audit' in sys.argv:
    sys.exit(0)

studio('quick' in sys.argv)
neutral = {k: o.matrix_world.copy() for k, o in model.items()}


def contact_shadow(x, y, z, sx, sz, weight):
    bpy.ops.mesh.primitive_plane_add(size=2, location=(x, y, z), rotation=(radians(90), 0, 0))
    p = bpy.context.object
    p.scale = (sx, sz, 1)
    p.visible_shadow = False
    p.visible_diffuse = False
    p.visible_glossy = False
    m = bpy.data.materials.new('SoftContact')
    m.use_nodes = True
    nodes = m.node_tree.nodes
    links = m.node_tree.links
    uv = nodes.new('ShaderNodeTexCoord')
    dist = nodes.new('ShaderNodeVectorMath')
    dist.operation = 'DISTANCE'
    dist.inputs[1].default_value = (0.5, 0.5, 0.0)
    links.new(uv.outputs['UV'], dist.inputs[0])
    mr = nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHERSTEP'
    mr.inputs[2].default_value = 0.5
    mr.inputs[3].default_value = 1.0 - weight
    mr.inputs[4].default_value = 1.0
    links.new(dist.outputs['Value'], mr.inputs[0])
    tr = nodes.new('ShaderNodeBsdfTransparent')
    links.new(mr.outputs[0], tr.inputs['Color'])
    links.new(tr.outputs[0], nodes['Material Output'].inputs['Surface'])
    p.data.materials.append(m)
    return p


def show_plate():
    """3:2 presentation plate: left close bust (ear tips to waist sakura) + right full-figure copy."""
    # Ortho width = 1.24m -> height at 1536x1024 = 0.8267m; centered at Z=1.595 covers Z=[1.182, 2.008]!
    # Right scaled full-figure copy: scale=0.382 -> total height 0.751m seated at Z=1.225 -> spans [1.225, 1.976]!
    clones = [contact_shadow(0.56, -0.46, 1.225, 0.19, 0.012, 0.24)]
    for k, o in model.items():
        c = o.copy()
        sc.collection.objects.link(c)
        c.matrix_world = Matrix.Translation((0.56, -0.58, 1.225)) @ Matrix.Scale(0.382, 4) @ neutral[k]
        c.visible_shadow = False
        clones.append(c)
    shot('Plate', (0.28, -5.5, 1.595), (0.28, 0, 1.595), 1536, 1024, 1.24, out_dir=out_dir)
    for obj in clones:
        bpy.data.objects.remove(obj, do_unlink=True)


def scale_view():
    """Offline combat distance view matching AstralSpire Court camera (h=11.6m, d=8.9m, fov=38, target z=0.46m)."""
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -0.001))
    ground = bpy.context.object
    gm = bpy.data.materials.new('CourtSlate')
    gm.diffuse_color = (0.17, 0.16, 0.21, 1.0)
    ground.data.materials.append(gm)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.4, minor_radius=0.04, location=(0.72, 0, 0.014))
    ring = bpy.context.object
    rm = bpy.data.materials.new('DangerRing')
    rm.diffuse_color = (0.86, 0.11, 0.06, 1.0)
    ring.data.materials.append(rm)
    shot('AtScale', (0, -8.9, 12.06), (0, 0, 0.46), 1440, 810, None, samples=8, out_dir=out_dir)
    for obj in (ring, ground):
        bpy.data.objects.remove(obj, do_unlink=True)


show_plate()
if 'quick' not in sys.argv:
    bust_front('Detail', out_dir=out_dir)
    close_head('Head', out_dir=out_dir)
    shot('Angle', (3.0, -5.0, 1.52), (0, 0, 1.50), 960, 1120, 0.96, out_dir=out_dir)
    shot('Front', (0, -6.0, 1.00), (0, 0, 1.00), 1200, 1360, 2.16, out_dir=out_dir)
    shot('Back', (0, 6.0, 1.00), (0, 0, 1.00), 1200, 1360, 2.16, out_dir=out_dir)
    shot('Profile', (5.5, 0.0, 1.00), (0, 0, 1.00), 860, 1360, 2.16, out_dir=out_dir)
    # Close-ups for key structural acceptance items
    shot('Tail', (0.8, 5.5, 1.02), (0, 0.12, 1.02), 960, 1140, 1.08, out_dir=out_dir)
    shot('Hands', (-0.30, -4.5, 1.00), (-0.28, -0.02, 0.99), 640, 720, 0.44, out_dir=out_dir)
    shot('Legs', (0, -5.0, 0.56), (0, 0, 0.56), 880, 1120, 0.88, out_dir=out_dir)
    shot('Shoes', (0.25, 4.8, 0.11), (0, 0.02, 0.11), 840, 620, 0.38, out_dir=out_dir)
    shot('ShoesFront', (-0.12, -4.8, 0.11), (0, -0.04, 0.11), 840, 620, 0.38, out_dir=out_dir)
    # Bare head cranium check (hide hair, fox ears, hair ornaments)
    for k in ('03', '04', '05', '06', '07'):
        model[k].hide_render = True
    shot('Cranium', (3.0, -4.0, 1.735), (0, 0, 1.735), 760, 760, 0.36, out_dir=out_dir)
    for o in model.values():
        o.hide_render = False
    shot('Top', (-0.4, -2.8, 5.2), (0, 0, 1.02), 960, 880, 2.12, out_dir=out_dir)
    scale_view()
