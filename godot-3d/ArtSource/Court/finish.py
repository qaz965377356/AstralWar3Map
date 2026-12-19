"""Finish the Court GLBs using their original skinned vertex streams (host Python).

Input is the single-mesh export from bake.py. Never re-export animation through a
second DCC. Each accessor in this Blender export profile owns a packed bufferView.
"""
import argparse
import ctypes as ct
from copy import deepcopy
import json
from pathlib import Path
import struct
import sys
import tempfile

import meshoptimizer as opt
import numpy as np
from meshoptimizer.simplifier import lib

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Cel'))
from retouch import finish as finish_cel

# meshoptimizer 0.2.30a0 does not declare this overload in its ctypes loader.
if lib.meshopt_simplifyWithAttributes.argtypes is None:
    uints, floats = ct.POINTER(ct.c_uint), ct.POINTER(ct.c_float)
    lib.meshopt_simplifyWithAttributes.argtypes = [
        uints, uints, ct.c_size_t, floats, ct.c_size_t, ct.c_size_t, floats,
        ct.c_size_t, floats, ct.c_size_t, ct.POINTER(ct.c_ubyte), ct.c_size_t,
        ct.c_float, ct.c_uint, floats]
    lib.meshopt_simplifyWithAttributes.restype = ct.c_size_t

ROOT = Path(__file__).resolve().parents[2]
MAPS = ROOT / 'Dist/CourtMaps'
HEROES = ('CenJi', 'Redwing', 'NineTail')
TYPES = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}


class Model:
    def __init__(self, path):
        raw = path.read_bytes()
        magic, version, size, length, chunk = struct.unpack_from('<4sIII4s', raw)
        if (magic, version, size, chunk) != (b'glTF', 2, len(raw), b'JSON'):
            raise ValueError(f'Invalid GLB: {path}')
        self.doc = g = json.loads(raw[20:20 + length])
        if len(g['meshes']) != 1 or len(g['skins']) != 1:
            raise ValueError(f'Expected one raw battle mesh in {path}')
        self.access = g['accessors']
        data = memoryview(raw)[28 + length:]
        self.views = g['bufferViews']
        self.prefixes = {}
        if (any(v.get('byteStride') or v['buffer'] for v in self.views)
                or any(a.get('byteOffset') for a in self.access)
                or len({a['bufferView'] for a in self.access}) != len(self.access)):
            raise ValueError('Expected packed, independent accessors')
        self.blocks = [data[v['byteOffset']:v['byteOffset'] + v['byteLength']] for v in self.views]

    def array(self, i):
        a = self.access[i]
        return np.frombuffer(self.blocks[a['bufferView']], TYPES[a['componentType']]).reshape(a['count'], -1)

    def put(self, index, values, *, append=False):
        a = self.access[index]
        if append:
            index = len(self.access)
            self.access.append(dict(a, bufferView=len(self.views)))
            self.views.append(self.views[a['bufferView']].copy())
            self.blocks.append(b'')
            a = self.access[index]
        a['count'] = len(values)
        if 'min' in a or 'max' in a:
            a['min'] = values.min(axis=0).tolist()
            a['max'] = values.max(axis=0).tolist()
        self.blocks[a['bufferView']] = values.astype(TYPES[a['componentType']], copy=False).tobytes()
        return index

    def share_vertices(self, prim, kept):
        # A collapse never creates new vertex data. Put retained vertices first
        # so both meshes can read tightly packed views of the same bytes.
        count = self.access[prim['attributes']['POSITION']]['count']
        order = np.concatenate([kept, np.setdiff1d(np.arange(count), kept, assume_unique=True)])
        remap = np.empty(count, dtype=np.uint32)
        remap[order] = np.arange(count)
        self.put(prim['indices'], remap[self.array(prim['indices'])])
        for index in prim['attributes'].values():
            self.put(index, self.array(index)[order])

    def save(self, path):
        data = bytearray()
        for i, (v, block) in enumerate(zip(self.views, self.blocks, strict=True)):
            if i in self.prefixes:
                parent = self.views[self.prefixes[i]]
                v.update(byteOffset=parent['byteOffset'], byteLength=len(block))
                continue
            v.update(byteOffset=len(data), byteLength=len(block))
            data.extend(block)
            data.extend(bytes(-len(data) % 4))
        self.doc['buffers'][0]['byteLength'] = len(data)
        j = json.dumps(self.doc, separators=(',', ':')).encode()
        j += b' ' * (-len(j) % 4)
        tmp = path.with_suffix('.glb.tmp')
        with tmp.open('wb') as f:
            f.write(struct.pack('<4sIII4s', b'glTF', 2, len(j) + len(data) + 28, len(j), b'JSON'))
            f.write(j)
            f.write(struct.pack('<I4s', len(data), b'BIN\0'))
            f.write(data)
        tmp.replace(path)

    def materials(self, hero):
        g = self.doc
        if hero != 'CenJi':
            fabric = 'nylon' if hero == 'Redwing' else 'white_stocking'
            m = next(m for m in g['materials'] if m['name'] == fabric)
            p = m['pbrMetallicRoughness']
            tex = g['textures'][p['metallicRoughnessTexture']['index']]
            image = g['images'][tex['source']]
            self.blocks[image['bufferView']] = (MAPS / f'{hero}MR.png').read_bytes()
            image['mimeType'] = 'image/png'
            p.update(metallicFactor=0, roughnessFactor=1)
            return
        for tile, parts in [('Hair', {'roots', 'moon', 'frost', 'pearlgrey', 'slate'}),
                            ('Brocade', {'pearl', 'garnet', 'silk', 'leather', 'poppy'})]:
            key = tile + 'Normal'
            source = len(g['images'])
            g['images'].append(dict(name=key, mimeType='image/png', bufferView=len(self.views)))
            self.views.append(dict(buffer=0))
            self.blocks.append((MAPS / (key + '.png')).read_bytes())
            mats = [m for m in g['materials'] if m['name'] in parts]
            if len(mats) != len(parts):
                raise ValueError(f'Missing {tile} material')
            for m in mats:
                # The legacy exporter emitted separate texture entries for the same image.
                normal = m['normalTexture']['index']
                base = m['pbrMetallicRoughness']['baseColorTexture']['index']
                if normal == base:
                    raise ValueError('Normal and colour use the same texture slot')
                g['textures'][normal]['source'] = source


def compact(streams, triangles):
    used, ids = np.unique(triangles.ravel(), return_inverse=True)
    return {k: v[used] for k, v in streams.items()}, ids.astype(np.uint32).reshape(-1, 3), used


def clean(hero, material, a, faces):
    # Work per material. Keep back-to-back faces, authored hard edges and UV splits.
    if hero == 'CenJi' and material in ('gold', 'onyx'):
        pos = a['POSITION'][faces]
        points = pos.view('V12').reshape(-1, 3)
        key = np.sort(points, axis=1).copy().view('V36').ravel()
        _, first, count = np.unique(key, return_index=True, return_counts=True)
        if count.max() > 1:
            if count.max() != 2:
                raise ValueError('Unexpected ornament multiplicity')
            pairs = np.argsort(key)[np.repeat(count == 2, count)].reshape(-1, 2)
            n = np.cross(pos[:, 1] - pos[:, 0], pos[:, 2] - pos[:, 0])
            if np.any((n[pairs[:, 0]] * n[pairs[:, 1]]).sum(axis=1) <= 0):
                raise ValueError('Opposed ornament faces require review')
            for attr in ['JOINTS_0', 'WEIGHTS_0', 'TEXCOORD_0']:
                # Sort by position so a cyclic change in triangle start is harmless.
                ids = np.take_along_axis(faces, np.argsort(points, axis=1), axis=1)
                values = a[attr][ids[pairs]]
                if not np.array_equal(values[:, 0], values[:, 1]):
                    raise ValueError(f'Incompatible ornament {attr}')
            faces = faces[np.sort(first)]
    if hero == 'NineTail' and material == 'shoe_sole':
        v0, v1, v2 = a['POSITION'][faces].astype(np.float64).transpose(1, 0, 2)
        faces = faces[np.any(np.cross(v1 - v0, v2 - v0) != 0, axis=1)]
    return compact(a, faces)


def high(hero, path):
    model = Model(path)
    model.materials(hero)
    for prim in model.doc['meshes'][0]['primitives']:
        a = {k: model.array(i) for k, i in prim['attributes'].items()}
        tris = model.array(prim['indices']).reshape(-1, 3)
        material = model.doc['materials'][prim['material']]['name']
        clean_a, cleaned, _ = clean(hero, material, a, tris)
        if len(tris) != len(cleaned):
            print(hero, material, 'removed', len(tris) - len(cleaned))
            for k, i in prim['attributes'].items():
                model.put(i, clean_a[k])
            model.put(prim['indices'], cleaned.reshape(-1, 1))
    return model


def surface_fields(a, shared, bones):
    # Conservative across material boundaries. The solver already handles seams
    # internal to a primitive. Keep toes and weapon tips on the original profile.
    pos = a['POSITION']
    lock = shared.copy()
    lock |= pos[:, 1] < .018
    lock |= pos[:, 1] > pos[:, 1].max() - .0002
    joint = a['JOINTS_0']
    weights = a['WEIGHTS_0']
    for i, bone in enumerate(bones):
        if bone in ('Blade', 'Parasol'):
            lock |= ((joint == i) & (weights > .5)).any(axis=1)
    # UV, shading and skin channels penalise disruptive collapses even in flat areas.
    # Limit to 16 scalar channels. Use the joints with most variation in this surface.
    varying = []
    for j in np.unique(joint):
        w = ((joint == j) * weights).sum(axis=1)
        if np.ptp(w) > .01:
            varying.append((float(w.std()), w))
    varying.sort(key=lambda pair: -pair[0])
    columns = [a['NORMAL'], a['TEXCOORD_0'], a['COLOR_0'][:, :1] / 65535.]
    columns.extend(w[:, None] for _, w in varying[:10])
    factors = [.002] * 3 + [.004] * 2 + [.003] + [.018] * min(10, len(varying))
    return np.hstack(columns).astype('f4'), np.array(factors, 'f4'), lock.astype('u1')


def flat_uv(uv, faces):
    origin, x, y = uv[faces].astype(np.float64).transpose(1, 0, 2)
    x -= origin
    y -= origin
    return np.abs(x[:, 0] * y[:, 1] - y[:, 0] * x[:, 1]) < 1e-12


def simplify(a, triangles, shared, bones, name):
    if len(triangles) < 100:
        return a, triangles, None
    attrs, factors, locked = surface_fields(a, shared, bones)
    face = name in ('face', 'rose porcelain', 'face_porcelain')
    positions = a['POSITION']
    if name in ('rose porcelain', 'face_porcelain'):
        # The facial atlas has straight latitude rows. Make UV winding dominate
        # the collapse test while still penalising metric XYZ error and bends.
        positions = np.column_stack((a['TEXCOORD_0'] * .175, positions[:, 2] * .04))
        _, ids, counts = np.unique(positions, axis=0, return_inverse=True, return_counts=True)
        locked[counts[ids.ravel()] > 1] = 1
        attrs = np.hstack((attrs[:, :3], a['POSITION'], attrs[:, 5:]))
        factors = np.array([.02] * 3 + [1.] * 3 + list(factors[5:]), 'f4')
    ratio = .25 if face else .40
    error = .0012 if face else .0018
    indices = triangles.ravel().astype(np.uint32)
    dst = np.empty_like(indices)
    # A few source islands intentionally clamp the texture at the back of the
    # head or the ends of a strand. Do not create new collapsed UV regions.
    clamped = np.zeros(len(a['POSITION']), dtype=bool)
    clamped[triangles[flat_uv(a['TEXCOORD_0'], triangles)]] = True
    for attempt in range(15):
        n = opt.simplify_with_attributes(
            dst, indices, positions, attrs, factors, vertex_lock=locked,
            target_index_count=3 * round(len(triangles) * ratio),
            target_error=error, options=opt.SIMPLIFY_ERROR_ABSOLUTE)
        if not n or n >= len(indices):
            break
        result = dst[:n].reshape(-1, 3)
        # Decimating tiny closed strands can flatten both sides onto one plane.
        # Retry with the original one-ring locked rather than opening a hole.
        pos = a['POSITION'][result]
        keys = np.sort(pos.view('V12').reshape(-1, 3), axis=1).copy().view('V36').ravel()
        _, ids, count = np.unique(keys, return_inverse=True, return_counts=True)
        v0, v1, v2 = pos.astype(np.float64).transpose(1, 0, 2)
        bad = (count[ids.ravel()] > 1) | ~np.any(np.cross(v1 - v0, v2 - v0), axis=1)
        bad |= flat_uv(a['TEXCOORD_0'], result) & ~clamped[result].all(axis=1)
        if not bad.any():
            return compact(a, result)
        neighbours = np.isin(triangles, result[bad]).any(axis=1)
        locked[triangles[neighbours]] = 1
        if attempt >= 4:
            ratio += .035
    return a, triangles, None


def field_groups(model, parts):
    # Only plain surfaces with identical shader settings can share a draw.
    # Fold linear RGB into the existing AO, never into weights or the UV stream.
    groups = {}
    for prim, a, faces, kept in parts:
        m = deepcopy(model.doc['materials'][prim['material']])
        m.pop('name')
        pbr = m['pbrMetallicRoughness']
        key = prim['material']
        if 'baseColorTexture' not in pbr and pbr.get('baseColorFactor', [1]*4)[3] == 1:
            pbr.pop('baseColorFactor', None)
            key = json.dumps(m, sort_keys=True)
        groups.setdefault(key, []).append((prim, a, faces, kept))
    for group in groups.values():
        if len(group) == 1:
            yield group[0]
            continue
        base = deepcopy(group[0][0])
        merged = deepcopy(model.doc['materials'][base['material']])
        merged['name'] = f"FieldTint_{base['material']}"
        merged['pbrMetallicRoughness']['baseColorFactor'] = [1, 1, 1, 1]
        base['material'] = len(model.doc['materials'])
        model.doc['materials'].append(merged)
        ids, offset = [], 0
        for p, a, faces, _ in group:
            mat = model.doc['materials'][p['material']]['pbrMetallicRoughness']
            if model.access[p['attributes']['COLOR_0']]['componentType'] != 5123:
                raise ValueError('Expected normalized ushort vertex colors')
            a['COLOR_0'] = np.rint(a['COLOR_0'] * mat.get('baseColorFactor', [1]*4)).astype('uint16')
            ids.append(faces.astype('uint32') + offset)
            offset += len(a['POSITION'])
        if offset > 65535:
            raise ValueError('Field surface exceeds 16-bit indices')
        data = {k: np.vstack([a[k] for _, a, _, _ in group]) for k in base['attributes']}
        yield base, data, np.vstack(ids), None


# The inner and outer cloth shells are only millimetres apart. Simplifying them
# separately lets the pink lining and red pleats show through during Run and Slash4.
LAYERED_SILK = {'cream', 'wine', 'pleat_crimson', 'kimono_sakura', 'hanging_silk',
                'lining', 'edging', 'veil_sakura_cloud', 'streamer_crimson_gold'}


def field_mesh(model, hero):
    g = model.doc
    detail = g['meshes'][0]['primitives']
    bones = [g['nodes'][i]['name'] for i in g['skins'][0]['joints']]
    positions = [model.array(p['attributes']['POSITION']) for p in detail]
    all_pos = np.concatenate(positions)
    # Protect positions shared across different material primitives.
    _, unique = np.unique(all_pos.view('V12').ravel(), return_inverse=True)
    unique = unique.ravel()
    spans = np.cumsum([len(p) for p in positions])
    ids = np.split(unique, spans[:-1])
    shared = np.bincount(np.concatenate([np.unique(i) for i in ids])) > 1
    parts = []
    for original, points in zip(detail, ids):
        a = {k: model.array(i) for k, i in original['attributes'].items()}
        tris = model.array(original['indices']).reshape(-1, 3)
        material = g['materials'][original['material']]['name']
        if hero == 'NineTail' and material in LAYERED_SILK:
            small, new, kept = a, tris, None
        else:
            small, new, kept = simplify(a, tris, shared[points], bones, material)
        parts.append((original, small, new, kept))
    prims = []
    for original, small, new, kept in field_groups(model, parts):
        p = deepcopy(original)
        if kept is not None:
            model.share_vertices(original, kept)
        if kept is not None or original not in detail:
            p['indices'] = model.put(original['indices'], new.reshape(-1, 1), append=True)
            for key, i in original['attributes'].items():
                slot = model.put(i, small[key], append=True)
                p['attributes'][key] = slot
                if kept is not None:
                    model.prefixes[model.access[slot]['bufferView']] = model.access[i]['bufferView']
        prims.append(p)
    label = hero + 'Field'
    g['meshes'].append(dict(name=label, primitives=prims))
    body = next(i for i, node in enumerate(g['nodes']) if node.get('mesh') == 0)
    root = next(node for node in g['nodes'] if body in node.get('children', []))
    root['children'].append(len(g['nodes']))
    g['nodes'].append(dict(g['nodes'][body], name=label, mesh=1))
    counts = [sum(model.access[p['indices']]['count'] // 3 for p in mesh['primitives'])
              for mesh in g['meshes']]
    print(hero, 'detail / field:', *counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('heroes', nargs='*', default=list(HEROES))
    parser.add_argument('--source', type=Path, default=ROOT / 'Dist/CourtRaw')
    parser.add_argument('--out', type=Path, default=ROOT / 'Game/Assets')
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for hero in args.heroes:
        if hero not in HEROES:
            parser.error(f'Unknown hero {hero}')
        file = hero + 'Battle.glb'
        model = high(hero, args.source / file)
        field_mesh(model, hero)
        # Complete both mesh levels in memory, then publish only the dressed
        # asset. A failed transfer leaves the previous playable GLB in place.
        with tempfile.TemporaryDirectory(prefix='court-cel-') as scratch:
            raw = Path(scratch)/file
            model.save(raw)
            finish_cel(hero,raw,args.out/file)


if __name__ == '__main__':
    main()
