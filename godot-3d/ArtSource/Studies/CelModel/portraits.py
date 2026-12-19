"""Offline A/B under one directional illustration key, using Blender 3.4.1.

Run with --factory-startup, see the accompanying notes. No blend or GLB save.
Only the active face material's split normals change between the two outputs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inspect_assets import ASSETS, CASES, OUTPUT, compare, degrees

VIEWS = {
    # Orbit in degrees. Light in camera coordinates (right/up/towards lens).
    'front': (0, 0, (-.48, .66, .59)),
    'turn': (37, 3, (-.48, .66, .59)),
    'reverse': (-42, 3, (-.48, .66, .59)),
    'side': (0, 0, (-.91, .35, .16)),
}
CENTERS = {
    'NineTail': ((0, -.025, 1.724), .508),
    'Redwing': ((0, -.015, 1.736), .393),
    'CenJi': ((-.009, -.022, 1.761), .407),
}


def load(name, res):
    if not bpy.app.background:
        raise RuntimeError('Use a fresh background Blender process, not an open artist scene.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 6
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.cycles.seed = 7301
    sc.render.resolution_percentage = 100
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.film_transparent = False
    sc.render.dither_intensity = 0
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.exposure = -.085
    sc.world = bpy.data.worlds.new('Slate')
    sc.world.color = (.038, .047, .085)
    path = ASSETS / (name+'Battle.glb')
    bpy.ops.import_scene.gltf(filepath=str(path), import_shading='NORMALS')
    obj = bpy.data.objects[name+'Battle']
    for other in sc.objects:
        if other.type == 'MESH':
            other.hide_render = other != obj
    obj.parent.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    if np.max(np.abs(np.array(obj.matrix_world)-np.eye(4))) > 1e-7:
        raise ValueError('Expected the original common rest space')
    cam = bpy.data.objects.new('Study', bpy.data.cameras.new('Portrait'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = 'ORTHO'
    return sc, obj, cam


def orbit(cam, target, span, yaw, pitch, key):
    a, b = np.radians([yaw, pitch])
    cam.location = Vector(target) + 4*Vector((np.sin(a)*np.cos(b), -np.cos(a)*np.cos(b), np.sin(b)))
    q = (Vector(target)-cam.location).to_track_quat('-Z', 'Y')
    cam.rotation_euler = q.to_euler()
    cam.data.ortho_scale = span
    return q @ Vector(key).normalized()


def shaded_material(mat, skin, diagnostic):
    """Reuse imported glTF albedo, UV and vertex colour. No rig or maps authored."""
    bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    output = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    face = mat.name == skin
    name = mat.name.lower()
    hair = name.startswith('hair') or name in ('blue','bang','sweep','fall','under','frost','slate','moon')
    lens = name in ('violet_iris', 'glaze', 'sclera', 'eyeliner', 'kohl', 'lash', 'faceted garnet',
                    'irisscarlet', 'lashscarlet')
    geometry = nodes.new('ShaderNodeNewGeometry')
    dot = nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    links.new(geometry.outputs['Normal'], dot.inputs[0])
    # Put signed N.L in [0,1] before evaluating the three paint colours.
    shift = nodes.new('ShaderNodeMath')
    shift.operation = 'MULTIPLY_ADD'
    shift.inputs[1].default_value = .5
    shift.inputs[2].default_value = .5
    links.new(dot.outputs['Value'], shift.inputs[0])
    paint = nodes.new('ShaderNodeValToRGB')
    links.new(shift.outputs[0], paint.inputs[0])
    ramp = paint.color_ramp
    ramp.interpolation = 'EASE'
    line = .235
    soft = .032
    low, mid, high = (.32,.26,.43), (.827,.79,.913), (1.21,1.14,1.06)
    if face and diagnostic:
        # A deliberately unforgiving two-value lighting test for modelling.
        low, mid, high = (.50,.258,.35), (1.06,.965,.925), (1.06,.965,.925)
        line, soft = .23, .018
    elif face:
        line, soft = -.12, .119
        warm = np.array([1.125,.978,.958])
        low, mid, high = [tuple(.47*np.array(c)+.53*warm) for c in
                          ((.72,.389,.454), (1.05,.917,.899), (1.14,1.04,.963))]
    elif hair:
        low = (.338,.287,.51)
    elif lens:
        low = mid = high = (1.09,1.09,1.16)
    ramp.elements.remove(ramp.elements[1])
    for j,(value, colour) in enumerate(((line-soft,low),(line+soft,mid),(.706,mid),(.770,high))):
        pt = ramp.elements.new((1+value)*.5) if j else ramp.elements[0]
        pt.position = (1+value)*.5
        pt.color = (*colour, 1.)
    mix = nodes.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs[0].default_value = 1.
    base = bs.inputs['Base Color']
    if base.is_linked:
        links.new(base.links[0].from_socket, mix.inputs[1])
    else:
        mix.inputs[1].default_value = base.default_value
    links.new(paint.outputs['Color'], mix.inputs[2])
    emission = nodes.new('ShaderNodeEmission')
    links.new(mix.outputs['Color'], emission.inputs[0])
    links.new(emission.outputs[0], output.inputs['Surface'])
    return dot.inputs[1]


def array_of(seq, field, components, dtype=np.float32):
    a = np.empty(len(seq)*components, dtype=dtype)
    seq.foreach_get(field, a)
    return a.reshape(-1,components) if components > 1 else a


def geometry_key(me):
    h = hashlib.sha256()
    for a in (array_of(me.vertices,'co',3), array_of(me.loops,'vertex_index',1,np.int32),
              array_of(me.polygons,'material_index',1,np.int32), array_of(me.uv_layers.active.data,'uv',2)):
        h.update(a.tobytes())
    return h.hexdigest()


def blender_axes(points):
    return np.column_stack((points[:,0], -points[:,2], points[:,1])).astype(np.float32)


def transfer(obj, name):
    info, original, source_normals, target_normals = compare(name)
    mesh = obj.data
    mesh.calc_normals_split()
    vertices = array_of(mesh.vertices,'co',3)
    corners = array_of(mesh.loops,'vertex_index',1,np.int32)
    poly = array_of(mesh.polygons,'material_index',1,np.int32)
    if len(corners) != 3*len(poly):
        raise ValueError('This check expects an imported triangle mesh')
    faces = np.repeat(poly == mesh.materials.find(info['material']), 3)
    xyz = vertices[corners[faces]]
    original = blender_axes(original)
    table = {p.tobytes():i for i,p in enumerate(original)}
    mapping = np.fromiter((table.get(p.tobytes(), -1) for p in xyz), np.int32, count=len(xyz))
    if np.min(mapping) < 0:
        raise ValueError(f'{(mapping<0).sum()} unmatched imported face corners')
    # Skip the seam around the back of the skull. This copy is never exported.
    selected = (-xyz[:,1] > .034) & (xyz[:,2] > original[:,2].min()+.003)
    dst = np.flatnonzero(faces)[selected]
    indices = mapping[selected]
    old = array_of(mesh.loops,'normal',3)
    error = degrees(old[dst], blender_axes(source_normals)[indices])
    if np.percentile(error,99) > .1:
        raise ValueError('Import changed the lighting normals, cannot compare')
    new = old.copy()
    new[dst] = blender_axes(target_normals)[indices]
    mesh.normals_split_custom_set(new.tolist())
    mesh.update()
    mesh.calc_normals_split()
    actual = array_of(mesh.loops,'normal',3)
    error = degrees(new[dst], actual[dst])
    drift = degrees(old[~faces], actual[~faces])
    if np.percentile(error,99) > .1 or np.percentile(drift,99) > .1:
        raise ValueError(f'Check custom normals {np.percentile(error,99)} {np.percentile(drift,99)}')
    return dict(updated_corners=int(len(dst)), p99_normal_error=float(np.percentile(error,99)),
                p99_nonface_error=float(np.percentile(drift,99)))


def study(name, views, resolution, diagnostic):
    scene, obj, camera = load(name, resolution)
    skin = CASES[name][1]
    keys = [shaded_material(m,skin,diagnostic) for m in obj.data.materials]
    label = 'test' if diagnostic else 'soft'
    result = {'hero':name, 'mode':label, 'views':views, 'pixels':resolution}
    digest = geometry_key(obj.data)
    for variant in ('live', 'guide'):
        if variant == 'guide':
            result.update(transfer(obj, name))
        if geometry_key(obj.data) != digest:
            raise ValueError('A/B geometry, material indices or UVs changed')
        for v in views:
            light = orbit(camera, *CENTERS[name], *VIEWS[v])
            for key in keys:
                key.default_value = light
            scene.render.filepath = str(OUTPUT / f'{name}-{v}-{label}-{variant}.png')
            bpy.ops.render.render(write_still=True)
    result['shared_geometry_sha256'] = digest
    (OUTPUT/f'{name}-{label}.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print('STUDY',result)


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--heroes', nargs='+', choices=list(CASES), default=['Redwing','NineTail'])
    args.add_argument('--views', nargs='+', choices=list(VIEWS), default=list(VIEWS))
    args.add_argument('--resolution', type=int, default=800)
    args.add_argument('--diagnostic', action='store_true')
    options = args.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    OUTPUT.mkdir(parents=True,exist_ok=True)
    for hero in options.heroes:
        study(hero, options.views, options.resolution, options.diagnostic)
