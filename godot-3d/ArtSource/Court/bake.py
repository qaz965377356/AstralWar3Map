"""Blender 3.4.1 -b --factory-startup --python-exit-code 1 -P ArtSource/Court/bake.py -- [CenJi|Redwing|NineTail]"""
import bpy, sys, json, struct
import os
import shutil
import subprocess
from collections import defaultdict
from math import tau, sin, cos, sqrt
from mathutils.bvhtree import BVHTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'Motion'), str(HERE.parent / 'NineTail' / 'Battle')]

from retarget import (
    FPS, CLIP_FRAMES, LOOP_CLIPS, ease, load_mocap_library, set_smooth_fcurves,
)
from choreography import V, M, pose as cenji_pose, BONES as CENJI_BONES
from movement import RED as REDWING_BONES, weights as redwing_weights, redwing as redwing_pose
from rig import (
    NINE as NINETAIL_BONES, DECIMATE_RATIO as NINETAIL_RATIO,
    weights as ninetail_weights, ninetail as ninetail_pose,
)

# Load Quaternius CC0 mocap library into pure-Python cache once before opening character blends.
load_mocap_library()


def simplify(o, ratio, face_box=None):
    bpy.context.view_layer.objects.active = o
    if o.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    if o.data.uv_layers:
        o.data.uv_layers.active.name = 'UVMap'
    mod = o.modifiers.new('Battle mesh', 'DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    if face_box is not None:
        z_min, y_max, x_abs = face_box
        mask = o.vertex_groups.new(name='FaceMask')
        mask.add(
            [v.index for v in o.data.vertices
             if not (v.co.z > z_min and v.co.y < y_max and abs(v.co.x) < x_abs)],
            1.0, 'REPLACE',
        )
        mod.vertex_group = mask.name
        mod.vertex_group_factor = 1.0
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if o.vertex_groups.get('FaceMask'):
        o.vertex_groups.remove(o.vertex_groups['FaceMask'])


def _assign_normalized_weights(o, bones_dict, weight_fn, part_idx):
    batches = defaultdict(list)
    for vertex in o.data.vertices:
        wmap = weight_fn(part_idx, vertex.co)
        top = sorted(((k, x) for k, x in wmap.items() if x > 1e-4), key=lambda kv: -kv[1])[:4]
        total = sum(x for _, x in top)
        assert total > 0, (part_idx, vertex.index, wmap)
        for k, x in top:
            batches[k, round(x / total, 4)].append(vertex.index)
    o.vertex_groups.clear()
    groups = {k: o.vertex_groups.new(name=k) for k in bones_dict}
    for (k, w), indices in batches.items():
        groups[k].add(indices, w, 'REPLACE')


def _build_armature(name, bones_dict):
    scene = bpy.context.scene
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for key, (parent, head, tail) in bones_dict.items():
        b = arm.edit_bones.new(key)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    return rig


def upgrade_cenji(body, rig):
    """Add Neck, ShoulderL/R, ToeL/R to CenJi's armature and blend weights cleanly."""
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for new_key in ('Neck', 'ShoulderL', 'ShoulderR', 'ToeL', 'ToeR'):
        if new_key not in eb:
            parent, head, tail = CENJI_BONES[new_key]
            b = eb.new(new_key)
            b.head = head
            b.tail = tail
            b.parent = eb[parent]
    # Reparent Head -> Neck, ArmL -> ShoulderL, ArmR -> ShoulderR
    eb['Head'].parent = eb['Neck']
    eb['ArmL'].parent = eb['ShoulderL']
    eb['ArmR'].parent = eb['ShoulderR']
    # Update Foot tails to forefoot hinge
    eb['FootL'].tail = CENJI_BONES['FootL'][2]
    eb['FootR'].tail = CENJI_BONES['FootR'][2]
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)

    # Ensure all vertex groups exist on CenJi_Motion
    for k in CENJI_BONES:
        if k not in body.vertex_groups:
            body.vertex_groups.new(name=k)
    idx_to_name = {vg.index: vg.name for vg in body.vertex_groups}

    batches = defaultdict(list)
    for v in body.data.vertices:
        wmap = {idx_to_name[g.group]: g.weight for g in v.groups if g.weight > 1e-5}
        x, y, z = v.co

        # 1) Neck transition between Chest and Head (z in 1.56..1.645)
        if ('Chest' in wmap or 'Head' in wmap) and 1.555 <= z <= 1.645 and abs(x) < 0.085:
            ch_w = wmap.get('Chest', 0.0)
            hd_w = wmap.get('Head', 0.0)
            pool = ch_w + hd_w
            if pool > 0.01:
                u = (z - 1.560) / 0.082
                if u < 0.5:
                    k = ease(u * 2.0)
                    wmap['Chest'] = pool * (1.0 - k)
                    wmap['Neck'] = wmap.get('Neck', 0.0) + pool * k
                    wmap.pop('Head', None)
                else:
                    k = ease((u - 0.5) * 2.0)
                    wmap['Neck'] = wmap.get('Neck', 0.0) + pool * (1.0 - k)
                    wmap['Head'] = pool * k
                    wmap.pop('Chest', None)

        # 2) Clavicle / ShoulderL & ShoulderR transition between Chest and ArmL/R
        for side, s in (('L', 1), ('R', -1)):
            arm_k = 'Arm' + side
            sh_k = 'Shoulder' + side
            if ('Chest' in wmap or arm_k in wmap) and 1.43 <= z <= 1.58 and x * s > 0.055 and x * s < 0.195:
                pool = wmap.get('Chest', 0.0) + wmap.get(arm_k, 0.0)
                if pool > 0.05:
                    u = (x * s - 0.058) / 0.125
                    if u < 0.52:
                        k = ease(u / 0.52)
                        wmap['Chest'] = pool * (1.0 - k)
                        wmap[sh_k] = wmap.get(sh_k, 0.0) + pool * k
                        wmap.pop(arm_k, None)
                    else:
                        k = ease((u - 0.52) / 0.48)
                        wmap[sh_k] = wmap.get(sh_k, 0.0) + pool * (1.0 - k)
                        wmap[arm_k] = pool * k
                        wmap.pop('Chest', None)

        # 3) Forefoot ToeL / ToeR split forward of ball hinge (never touches Parasol!)
        if 'Parasol' not in wmap and z < 0.072:
            for side, ball_y in (('L', -0.185), ('R', 0.055)):
                fk = 'Foot' + side
                tk = 'Toe' + side
                if fk in wmap and y < ball_y + 0.015:
                    tw = ease((ball_y - y) / 0.036) * ease((0.068 - z) / 0.032)
                    if tw > 0.01:
                        fw = wmap[fk]
                        wmap[fk] = fw * (1.0 - tw)
                        wmap[tk] = wmap.get(tk, 0.0) + fw * tw

        top = sorted(((k, w) for k, w in wmap.items() if w > 1e-4 and k in CENJI_BONES), key=lambda kv: -kv[1])[:4]
        total = sum(w for _, w in top)
        assert total > 0, (v.index, v.co, wmap)
        for k, w in top:
            batches[k, round(w / total, 4)].append(v.index)

    body.vertex_groups.clear()
    groups = {k: body.vertex_groups.new(name=k) for k in CENJI_BONES}
    for (k, w), indices in batches.items():
        groups[k].add(indices, w, 'REPLACE')


REDWING_FACE = (1.62, -.01, .09)


def bind_redwing():
    scene = bpy.context.scene
    parts = sorted((o for o in scene.objects if o.type == 'MESH' and o.name[:2].isdigit()), key=lambda o: o.name)
    assert len(parts) == 31
    rig = _build_armature('Redwing', REDWING_BONES)
    ratios = {1: 0.32, 2: 0.36, 7: 0.26, 12: 0.18, 18: 0.37, 23: 0.064, 24: 0.064,
              25: 0.18, 26: 0.13, 27: 0.16, 30: 0.24, 31: 0.24}
    for o in parts:
        i = int(o.name[:2])
        o.select_set(True)
        o.data.transform(o.matrix_world)
        o.matrix_world = M.Identity(4)
        simplify(o, ratios.get(i, 0.105), face_box=REDWING_FACE if i == 1 else None)
        if i == 1:
            for poly in o.data.polygons:
                poly.use_smooth = True
        _assign_normalized_weights(o, REDWING_BONES, redwing_weights, i)
    body = parts[0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.parent = rig
    body.modifiers.new('Rig', 'ARMATURE').object = rig
    return body, rig


def bind_ninetail():
    scene = bpy.context.scene
    parts = sorted((o for o in scene.objects if o.type == 'MESH' and o.name[:2].isdigit()), key=lambda o: o.name)
    assert len(parts) == 26, f'Expected 26 NineTail V2 parts, found {len(parts)}'
    rig = _build_armature('NineTail', NINETAIL_BONES)
    for o in parts:
        i = int(o.name[:2])
        o.select_set(True)
        o.data.transform(o.matrix_world)
        o.matrix_world = M.Identity(4)
        # Protect facial contours on part 01 during decimation
        fbox = (1.60, -0.02, 0.095) if i == 1 else None
        simplify(o, NINETAIL_RATIO[i], face_box=fbox)
        _assign_normalized_weights(o, NINETAIL_BONES, ninetail_weights, i)
    body = parts[0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.parent = rig
    body.modifiers.new('Rig', 'ARMATURE').object = rig
    return body, rig


def bake_light(mesh, face_box=None):
    """Cosine-weighted hemisphere AO against the rest mesh into COLOR_0."""
    mesh.update()
    mesh.calc_normals()
    mesh.calc_loop_triangles()
    bvh = BVHTree.FromPolygons(
        [v.co[:] for v in mesh.vertices],
        [tri.vertices[:] for tri in mesh.loop_triangles],
        all_triangles=True,
    )
    rays = []
    for i in range(16):
        r = sqrt((i + 0.5) / 16)
        phi = tau * i * 0.618033989
        rays.append(V((r * cos(phi), r * sin(phi), sqrt(1 - r * r))))
    colors = mesh.vertex_colors.new(name='Cavity')
    mesh.vertex_colors.active = colors
    up = V((0, 0, 1))
    values = []
    for v in mesh.vertices:
        if face_box is not None:
            z_min, y_max, x_abs = face_box
            if v.co.z > z_min and v.co.y < y_max and abs(v.co.x) < x_abs:
                # Preserve the painted facial gradients underneath the fringe.
                values.append((1.0, 1.0, 1.0, 1.0))
                continue
        n = v.normal.normalized()
        if n.length < 0.5:
            n = up
        q = up.rotation_difference(n)
        origin = v.co + n * 0.0012
        hits = 0.0
        for ray in rays:
            distance = bvh.ray_cast(origin, q @ ray, 0.063)[3]
            if distance is not None:
                hits += 1.0 - distance / 0.063
        strength = 0.055 if v.co.z > 1.6 and v.co.y < -0.01 else 0.21
        shade = 1.0 - strength * hits / len(rays)
        values.append((shade, shade, shade, 1.0))
    for loop in mesh.loops:
        colors.data[loop.index].color = values[loop.vertex_index]
    print('BAKED', len(values), 'vertices, light range', round(min(values)[0], 4), round(max(values)[0], 4), flush=True)


def animate(rig, joints, pose_fn):
    rig.animation_data_create()
    rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    for label, n in CLIP_FRAMES.items():
        action = bpy.data.actions.new(label)
        assert action.name == label
        rig.animation_data.action = action
        prev = {}
        for i in range(n + 1):
            d = pose_fn(label, i / n)
            for k, spec in joints.items():
                b = rig.pose.bones[k]
                parent_name = spec[0]
                parent_m = d.get(parent_name, M.Identity(4)) if parent_name else M.Identity(4)
                local = rest[k].inverted() @ parent_m.inverted() @ d[k] @ rest[k]
                b.rotation_mode = 'QUATERNION'
                q = local.to_quaternion()
                if k in prev and q.dot(prev[k]) < 0:
                    q.negate()
                prev[k] = q.copy()
                b.rotation_quaternion = q
                b.location = local.to_translation()
                for prop in ('location', 'rotation_quaternion'):
                    b.keyframe_insert(prop, frame=i + 1, group=k)
        set_smooth_fcurves(action, is_loop=label in LOOP_CLIPS)
        rig.animation_data.action = None
        track = rig.animation_data.nla_tracks.new()
        track.name = label
        track.strips.new(label, 1, action)


def read_doc(raw):
    size = struct.unpack_from('<I', raw, 12)[0]
    return json.loads(raw[20:20 + size]), raw[20 + size:]


def export(name):
    masters = {
        'CenJi': HERE.parent / 'Motion' / 'CenJi.Motion.blend',
        'Redwing': HERE.parent / 'Redwing' / 'V4' / 'Redwing.V4.blend',
        'NineTail': HERE.parent / 'NineTail' / 'V2' / 'NineTail.V2.blend',
    }
    master = masters[name]
    bpy.ops.wm.open_mainfile(filepath=str(master))
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = CLIP_FRAMES['Idle'] + 1
    bpy.ops.object.select_all(action='DESELECT')

    if name == 'Redwing':
        body, rig = bind_redwing()
        joints, pose_fn = REDWING_BONES, redwing_pose
    elif name == 'NineTail':
        body, rig = bind_ninetail()
        joints, pose_fn = NINETAIL_BONES, ninetail_pose
    else:
        body = bpy.data.objects['CenJi_Motion']
        rig = body.parent
        rig.animation_data_clear()
        for old in list(bpy.data.actions):
            bpy.data.actions.remove(old)
        for b in rig.pose.bones:
            b.matrix_basis = M.Identity(4)
        body.modifiers.clear()
        upgrade_cenji(body, rig)
        simplify(body, 0.39, face_box=(1.60, -0.02, 0.108))
        body.modifiers.new('Rig', 'ARMATURE').object = rig
        joints, pose_fn = CENJI_BONES, cenji_pose

    body.name = body.data.name = name + 'Battle'
    bpy.context.view_layer.objects.active = body
    if body.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    body.data.use_auto_smooth = False
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

    animate(rig, joints, pose_fn)
    bake_light(body.data, REDWING_FACE if name == 'Redwing' else None)
    scene.frame_set(1)

    folder = HERE.parents[1] / 'Dist'
    folder.mkdir(exist_ok=True)
    tmp = folder / (name + '.glb')
    bpy.ops.export_scene.gltf(
        filepath=str(tmp), export_format='GLB', use_selection=True,
        export_animations=True, export_skins=True, export_force_sampling=True,
        export_nla_strips=True, export_tangents=True, export_colors=True,
    )

    doc, binary = read_doc(tmp.read_bytes())
    binary = bytearray(binary)
    inputs = {s['input'] for a in doc['animations'] for s in a['samplers']}
    for index in inputs:
        a = doc['accessors'][index]
        v = doc['bufferViews'][a['bufferView']]
        assert a['type'] == 'SCALAR' and a['componentType'] == 5126 and 'byteStride' not in v
        for i in range(a['count']):
            offset = 8 + v.get('byteOffset', 0) + a.get('byteOffset', 0) + 4 * i
            assert abs(struct.unpack_from('<f', binary, offset)[0] - (i + 1) / FPS) < 0.00001
            struct.pack_into('<f', binary, offset, i / FPS)
        a['min'], a['max'] = [0], [(a['count'] - 1) / FPS]

    ref, _ = read_doc(master.with_suffix('.glb').read_bytes())
    materials = {m['name']: m for m in ref['materials']}
    for m in doc['materials']:
        prev = materials.get(m['name'])
        if prev is not None:
            pbr = m['pbrMetallicRoughness']
            for key in ('baseColorFactor', 'roughnessFactor', 'metallicFactor'):
                if key in prev['pbrMetallicRoughness']:
                    pbr[key] = prev['pbrMetallicRoughness'][key]
            if 'extensions' in prev:
                m['extensions'] = prev['extensions']
        m['doubleSided'] = True
    if 'extensionsUsed' in ref:
        doc['extensionsUsed'] = ref['extensionsUsed']
    for i, im in enumerate(doc['images']):
        im['name'] = f'{name}_{i:02d}'

    assert len(doc['meshes']) == 1
    prims = doc['meshes'][0]['primitives']
    assert all('COLOR_0' in p['attributes'] and 'WEIGHTS_0' in p['attributes'] for p in prims)
    assert set(a['name'] for a in doc['animations']) == set(CLIP_FRAMES)

    chunk = json.dumps(doc, separators=(',', ':')).encode()
    chunk += b' ' * (-len(chunk) % 4)
    blob = struct.pack('<I4s', len(chunk), b'JSON') + chunk + bytes(binary)
    dest = folder / 'CourtRaw' / (name + 'Battle.glb')
    dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(struct.pack('<4sII', b'glTF', 2, len(blob) + 12) + blob)
    tris = sum(doc['accessors'][p['indices']]['count'] // 3 for p in prims)
    print('EXPORTED', dest.name, 'prims=', len(prims), 'tris=', tris,
          'joints=', len(doc['skins'][0]['joints']), 'clips=', len(doc['animations']),
          'images=', len(doc['images']), flush=True)


args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
heroes = args or ['CenJi', 'Redwing', 'NineTail']
for name in heroes:
    assert name in ('CenJi', 'Redwing', 'NineTail'), f'Unknown hero: {name}'
    export(name)

# Finish outside Blender's bundled Python to keep native meshoptimizer dependencies isolated.
import bake_maps
for name in heroes:
    bake_maps.export(name)
python = os.environ.get('ASTRAL_PYTHON') or shutil.which('python3') or shutil.which('python')
if not python:
    raise RuntimeError("Set ASTRAL_PYTHON or run finish.py with your host Python")
subprocess.run([python, str(HERE / 'finish.py'), *heroes], check=True)
