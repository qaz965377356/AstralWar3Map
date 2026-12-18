"""Install the Redwing game rig on a packed Court GLB; resample all 9 clips.

Run in background Blender after finish.py. Re-running the same bake on the
two-tier battle asset replaces tracks, without subdividing or re-binding again.
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent / 'Motion')]
import redwing_katana as combat
from retarget import CLIP_FRAMES, FPS

XYZ = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
TYPES = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}


class Packed:
    """Read Court's packed accessors. Unchanged field prefixes keep sharing storage."""

    def __init__(self, path):
        buf = path.read_bytes()
        magic, ver, size, n, chunk = struct.unpack_from('<4sIII4s', buf)
        assert (magic, ver, size, chunk) == (b'glTF', 2, len(buf), b'JSON')
        self.doc = g = json.loads(buf[20 : 20 + n])
        self.a = g['accessors']
        self.views = g['bufferViews']
        assert not any(a.get('byteOffset') for a in self.a)
        assert not any(v.get('byteStride') or v['buffer'] for v in self.views)
        data = memoryview(buf)[28 + n :]
        self.blocks = [
            data[v.get('byteOffset', 0) : v.get('byteOffset', 0) + v['byteLength']] for v in self.views
        ]

    def array(self, i):
        a = self.a[i]
        return np.frombuffer(self.blocks[a['bufferView']], TYPES[a['componentType']]).reshape(
            a['count'], -1
        )

    def put(self, i, x):
        a = self.a[i]
        a['count'] = len(x)
        if 'min' in a or 'max' in a:
            a.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        self.blocks[a['bufferView']] = x.astype(TYPES[a['componentType']], copy=False).tobytes()

    def new(self, kind, count):
        self.a.append(
            {'bufferView': len(self.views), 'componentType': 5126, 'type': kind, 'count': count}
        )
        self.views.append({'buffer': 0})
        self.blocks.append(b'')
        return len(self.a) - 1

    def write(self, path):
        data = bytearray()
        parents = {}
        for v, block in zip(self.views, self.blocks, strict=True):
            start = v.get('byteOffset')
            if start in parents:
                pos, size = parents[start]
                if size >= len(block) and data[pos : pos + len(block)] == block:
                    v.update(byteOffset=pos, byteLength=len(block))
                    continue
            if start is not None:
                parents[start] = (len(data), len(block))
            v.update(byteOffset=len(data), byteLength=len(block))
            data.extend(block)
            data.extend(bytes(-len(data) % 4))
        self.doc['buffers'][0]['byteLength'] = len(data)
        j = json.dumps(self.doc, separators=(',', ':')).encode()
        j += b' ' * (-len(j) % 4)
        tmp = path.with_suffix('.glb.tmp')
        with tmp.open('wb') as f:
            f.write(struct.pack('<4sIII4s', b'glTF', 2, len(data) + len(j) + 28, len(j), b'JSON'))
            f.write(j)
            f.write(struct.pack('<I4s', len(data), b'BIN\0'))
            f.write(data)
        tmp.replace(path)


def scabbard(xyz, tri, candidate, material):
    # A few fittings share their material with the left bracer. Split whole
    # connected components so no triangle can bridge from the prop to the cuff.
    ids = candidate & (xyz[:, 2] < 0.918)
    if material in ('blacksteel', 'pewter', 'calfskin'):
        adj = {}
        for face in tri[candidate[tri].all(1)]:
            for v in face:
                adj.setdefault(v, set()).update(face)
        todo = set(adj)
        while todo:
            i = todo.pop()
            comp = [i]
            for v in comp:
                ne = adj[v] & todo
                comp.extend(ne)
                todo.difference_update(ne)
            p = xyz[comp]
            if ids[comp].any() or (p[:, 2].max() < 1.031 and p[:, 0].max() < 0.306):
                ids[comp] = True
    assert not (ids[tri].any(1) & ~ids[tri].all(1)).any()
    return ids


def sleeves(a, faces, mask):
    # Split only long edges of the sleeve & its raised seam. Use one midpoint
    # per shared edge and only one split rule on both neighbouring triangles.
    points = list(a['POSITION'])
    cuts = {}
    pending = list(map(tuple, faces))
    result = []
    valid = list(mask)
    while pending:
        tri = pending.pop()
        for j in range(3):
            v, u, k = tri[j], tri[(j + 1) % 3], tri[(j + 2) % 3]
            if not (valid[v] and valid[u]):
                continue
            dv = points[v] - points[u]
            if dv @ dv <= 0.035**2:
                continue
            edge = (min(v, u), max(v, u))
            if edge not in cuts:
                cuts[edge] = len(points)
                points.append((points[v] + points[u]) * 0.5)
                valid.append(True)
            mid = cuts[edge]
            pending.extend(((v, mid, k), (mid, u, k)))
            break
        else:
            result.append(tri)
    assert len(points) < 65536
    for key, arr in a.items():
        values = list(arr.astype(float))
        for j, k in cuts:
            row = (
                values[j].copy() if key in ('JOINTS_0', 'WEIGHTS_0') else (values[j] + values[k]) * 0.5
            )
            if key in ('NORMAL', 'TANGENT'):
                mag = np.linalg.norm(row[:3])
                if mag < 1e-6:
                    row = values[j].copy()
                else:
                    row[:3] /= mag
                if key == 'TANGENT':
                    row[3] = values[j][3]
            values.append(row)
        a[key] = np.asarray(values, dtype=arr.dtype)
    return np.asarray(result, dtype=np.uint16), np.asarray(valid)


def skin_meshes(model, index):
    visited = set()
    for mesh in model.doc['meshes']:
        count = 0
        for prim in mesh['primitives']:
            attr = prim['attributes']
            if attr['JOINTS_0'] in visited:
                continue
            visited.add(attr['JOINTS_0'])
            material = model.doc['materials'][prim['material']]['name'].split('.')[0]
            a = {k: model.array(i).copy() for k, i in attr.items()}
            tri = model.array(prim['indices']).reshape(-1, 3)
            joints = a['JOINTS_0']
            weights = a['WEIGHTS_0']
            main = joints[np.arange(len(joints)), np.argmax(weights, 1)]
            arm = np.isin(main, [index[b + s] for s in 'LR' for b in ('Arm', 'Shoulder', 'Fore')])
            if material in ('seam', 'serge') and arm.any():
                # Only split edges in the bend region, where both end points
                # get fresh upper-arm and forearm weights below.
                z = a['POSITION'][:, 1]
                active = arm & (z > 1.132) & (z < 1.397)
                tri, active = sleeves(a, tri, active)
                model.put(prim['indices'], tri.reshape(-1, 1))
                joints, weights = a['JOINTS_0'], a['WEIGHTS_0']
                for s, positive in [('L', True), ('R', False)]:
                    choose = active & ((a['POSITION'][:, 0] > 0) == positive)
                    t = np.clip((a['POSITION'][choose, 1] - 1.202) / 0.167, 0, 1)
                    t = t * t * (3 - 2 * t)
                    joints[choose] = [index['Arm' + s], index['Fore' + s], 0, 0]
                    weights[choose] = 0
                    weights[choose, 0] = t
                    weights[choose, 1] = 1 - t
            main = joints[np.arange(len(joints)), np.argmax(weights, 1)]
            xyz = a['POSITION'][:, [0, 2, 1]].copy()
            xyz[:, 1] *= -1
            ids = scabbard(xyz, tri, main == index['HandL'], material)
            count += int(ids.sum())
            joints[ids] = [index['Saya'], 0, 0, 0]
            weights[ids] = [1, 0, 0, 0]
            a['POSITION'][ids] += np.asarray(XYZ @ combat.SHIFT)
            for s in 'RL':
                hand = index['Hand' + s]
                z = xyz[:, 2]
                for i in np.flatnonzero(((joints == hand) & (weights > 0)).any(1)):
                    pairs = {int(j): float(t) for j, t in zip(joints[i], weights[i]) if t > 0}
                    w = pairs.pop(hand)
                    cuff = combat.smooth((z[i] - 0.993) / 0.032)
                    knuckles = 1 - combat.smooth((z[i] - 0.971) / 0.027) if s == 'R' else 0
                    fore = index['Fore' + s]
                    pairs[fore] = pairs.get(fore, 0) + w * cuff
                    pairs[hand] = w * (1 - cuff) * (1 - knuckles)
                    if s == 'R':
                        pairs[index['FistR']] = w * (1 - cuff) * knuckles
                    pairs = sorted(((v, j) for j, v in pairs.items() if v > 0), reverse=True)
                    assert len(pairs) <= 4
                    joints[i] = 0
                    weights[i] = 0
                    for h, (v, j) in enumerate(pairs):
                        joints[i, h], weights[i, h] = j, v
            for k, i in attr.items():
                if (
                    len(a[k]) != model.a[i]['count']
                    or k in ('JOINTS_0', 'WEIGHTS_0')
                    or (k == 'POSITION' and ids.any())
                ):
                    model.put(i, a[k])
        print('Rebound', mesh['name'], count, 'saya vertices')


def rebake(source, destination):
    model = Packed(source)
    g = model.doc
    assert len(g['skins']) == 1 and len(g['meshes']) == 2
    assert {a['name'] for a in g['animations']} == set(CLIP_FRAMES)
    nodes = g['nodes']
    skin = g['skins'][0]
    joint = {nodes[i]['name']: i for i in skin['joints']}
    schema = combat.RED
    bind = skin['inverseBindMatrices']
    rest = {
        k: Matrix(a.reshape(4, 4).T.tolist()).inverted()
        for k, a in zip(joint, model.array(bind), strict=True)
    }
    if 'Saya' not in joint:
        assert set(joint) == set(schema) - {'Saya', 'FistR'}
        nodes[joint['HandR']].pop('children')
        for k in ('FistR', 'Saya'):
            parent = schema[k][0]
            i = joint[k] = len(nodes)
            nodes.append({'name': k})
            nodes[joint[parent]].setdefault('children', []).append(i)
            skin['joints'].append(i)
            rest[k] = rest[parent].copy()
        nodes[joint['FistR']]['children'] = [joint['Blade']]
        for k in ('HandR', 'HandL', 'FistR', 'Blade', 'Saya'):
            rest[k].translation = XYZ @ combat.R[k]
            m = rest[schema[k][0]].inverted() @ rest[k]
            q = m.to_quaternion()
            nodes[joint[k]].update(translation=list(m.translation), rotation=[q.x, q.y, q.z, q.w])
        model.put(bind, np.array([np.array(m.inverted()).T.reshape(16) for m in rest.values()]))
        skin_meshes(model, {k: i for i, k in enumerate(joint)})
    assert set(joint) == set(schema)
    for anim in g['animations']:
        clip = anim['name']
        n = CLIP_FRAMES[clip]
        target = {}
        for ch in anim['channels']:
            dest = ch['target']
            sampler = anim['samplers'][ch['sampler']]
            assert sampler.get('interpolation', 'LINEAR') == 'LINEAR'
            assert np.allclose(model.array(sampler['input']).ravel(), np.arange(n + 1) / FPS)
            target[nodes[dest['node']]['name'], dest['path']] = sampler['output']
        tracks = {}
        for k, node in joint.items():
            for prop, width in [('translation', 3), ('rotation', 4)]:
                if (k, prop) not in target:
                    out = model.new('VEC' + str(width), n + 1)
                    anim['channels'].append(
                        {'sampler': len(anim['samplers']), 'target': {'node': node, 'path': prop}}
                    )
                    anim['samplers'].append({'input': anim['samplers'][0]['input'], 'output': out})
                    target[k, prop] = out
                tracks[k, prop] = np.empty((n + 1, width), dtype=np.float32)
        for i, pose in enumerate(combat.sequence(clip)):
            world = {k: XYZ @ pose[k] @ XYZ.transposed() @ rest[k] for k in joint}
            for k in joint:
                parent = schema[k][0]
                local = world[parent].inverted() @ world[k] if parent else world[k]
                q = local.to_quaternion()
                r = tracks[k, 'rotation']
                r[i] = [q.x, q.y, q.z, q.w]
                if i and r[i] @ r[i - 1] < 0:
                    r[i] *= -1
                tracks[k, 'translation'][i] = local.translation
        for k, v in tracks.items():
            assert np.isfinite(v).all()
            model.put(target[k], v)
        print('Sampled', clip, n + 1, flush=True)
    model.write(destination)


if __name__ == '__main__':
    path = ROOT / 'Game/Assets/RedwingBattle.glb'
    args = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    rebake(Path(args[1]) if len(args) > 1 else path, Path(args[0]) if args else path)
