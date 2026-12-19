"""Read-only comparison of the Court GLBs and their matching authoring sources.

Runs in stock Python + NumPy or in Blender's bundled Python. No engine launch.
The measurements are per exported vertex, not a screen-space quality score.
"""
import hashlib
import json
import os
from pathlib import Path
import struct

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
ASSETS = Path(os.environ.get('ASTRAL_STUDY_ASSETS', ROOT/'Game/Assets'))
OUTPUT = ROOT / 'Review/CelModel'
CASES = {
    'Redwing': ('Redwing/V4/Redwing.V4.glb', 'rose porcelain'),
    'NineTail': ('NineTail/V2/NineTail.V2.glb', 'face_porcelain'),
    'CenJi': ('Motion/CenJi.Motion.glb', 'face'),
}


class MeshFile:
    """Small reader for these uncompressed, little-endian GLB 2.0 assets."""
    def __init__(self, path):
        self.path = path
        raw = path.read_bytes()
        magic, version, length, n, head = struct.unpack_from('<4sIII4s', raw)
        if (magic, version, length, head) != (b'glTF', 2, len(raw), b'JSON'):
            raise ValueError(f'Unexpected GLB layout in {path}')
        self.doc = json.loads(raw[20:20+n])
        size, kind = struct.unpack_from('<I4s', raw, 20+n)
        if kind != b'BIN\0' or size+28+n != length:
            raise ValueError(f'Unexpected binary layout in {path}')
        self.buffer = memoryview(raw)[28+n:]
        self.digest = hashlib.sha256(raw).hexdigest()

    def read(self, index):
        a = self.doc['accessors'][index]
        v = self.doc['bufferViews'][a['bufferView']]
        if v.get('buffer', 0) or a.get('sparse') or a['componentType'] != 5126:
            raise ValueError('Expected a dense float32 attribute')
        width = {'VEC2': 2, 'VEC3': 3}[a['type']]
        return np.ndarray((a['count'], width), '<f4', self.buffer,
                          offset=v.get('byteOffset', 0)+a.get('byteOffset', 0),
                          strides=(v.get('byteStride', width*4), 4))

    def face(self, material, mesh_name=None):
        hits = []
        for i, mesh in enumerate(self.doc['meshes']):
            if mesh_name and mesh['name'] != mesh_name:
                continue
            for p in mesh['primitives']:
                if self.doc['materials'][p['material']]['name'] != material:
                    continue
                node, = [n for n in self.doc['nodes'] if n.get('mesh') == i]
                if any(k in node for k in ('matrix', 'translation', 'rotation', 'scale')):
                    raise ValueError('Match in a common rest frame before using this study')
                hits.append(tuple(self.read(p['attributes'][k]) for k in
                                  ('POSITION', 'TEXCOORD_0', 'NORMAL')))
        face, = hits
        return face


def unit(a):
    a = a.astype(np.float64)
    s = np.linalg.norm(a, axis=1, keepdims=True)
    if not np.all(np.isfinite(s) & (s > 1e-7)):
        raise ValueError('Bad normal')
    return a / s


def degrees(a, b):
    x, y = unit(a), unit(b)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(x, y), axis=1),
                                 np.einsum('ij,ij->i', x, y)))


def vertex_keys(pos, uv):
    # Byte-exact rest position AND UV, not nearest-neighbour or a 2D warp.
    return [v.tobytes() for v in np.column_stack((pos, uv)).astype('<f4')]


def compare(name):
    src, skin = CASES[name]
    master = MeshFile(ROOT/'ArtSource'/src)
    game = MeshFile(ASSETS/f'{name}Battle.glb')
    source, uv, ref = master.face(skin)
    p, tex, before = game.face(skin, name+'Battle')
    lookup = {}
    for i, key in enumerate(vertex_keys(source, uv)):
        lookup[key] = -1 if key in lookup else i
    idx = np.asarray([lookup.get(key, -1) for key in vertex_keys(p, tex)])
    # Shared sampling convention for all three heads, in bind-space metres.
    # Keep the brow-to-chin strip away from the skull seam, ears and neck.
    h = p[:, 1] - p[:, 1].min()
    front = (p[:, 2] > .070) & (h > .011) & (h < .130)
    matched = front & (idx >= 0)
    if not matched.any() or matched.sum() != front.sum():
        raise ValueError(f'{name}: recheck source alignment or ambiguous front UVs')
    d = degrees(before[matched], ref[idx[matched]])
    # Preview only. Use the original cheek design where correspondence is exact.
    # A soft transition at the temples prevents a hard join to the cranium.
    t = np.clip((p[:, 2:3] - .034)/.036, 0., 1.)
    w = t*t*(3.-2.*t) * (idx >= 0)[:, None]
    after = unit((1.-w)*before + w*ref[np.maximum(idx, 0)])
    if np.max(degrees(after[matched], ref[idx[matched]])) > .001:
        raise ValueError('Unfaithful transfer')
    detail, field = (next(m for m in game.doc['meshes'] if m['name'] == name+suffix)
                     for suffix in ('Battle', 'Field'))
    def count(mesh):
        return sum(game.doc['accessors'][p['indices']]['count']//3 for p in mesh['primitives'])
    info = dict(
        reference=master.path.relative_to(ROOT).as_posix(), source_sha256=master.digest,
        runtime='Game/Assets/'+game.path.name, runtime_sha256=game.digest,
        material=skin, mesh=detail['name'], total_triangles=count(detail),
        training_triangles=count(field), front_vertices=int(front.sum()), matched=int(matched.sum()),
        angle_median_deg=round(float(np.median(d)), 4),
        angle_p95_deg=round(float(np.percentile(d, 95)), 4),
        angle_over_15_deg=int((d>15).sum()),
        morph_targets=any(bool(pr.get('targets')) for pr in detail['primitives']),
        animated_paths=sorted({c['target']['path'] for clip in game.doc['animations']
                               for c in clip['channels']}),
        bones=[game.doc['nodes'][j]['name'] for j in game.doc['skins'][0]['joints']],
    )
    if name == 'Redwing':
        # Keep the authoring assignment separate from any inferred shader tag.
        regions = {}
        for mesh in master.doc['meshes']:
            if mesh['name'][:2] not in ('04', '05', '06'):
                continue
            for pr in mesh['primitives']:
                key = master.doc['materials'][pr['material']]['name']
                regions.setdefault(key, []).append(mesh['name'])
        info['source_hair_regions'] = regions
        info['face_and_hair_triangle_counts'] = {
            game.doc['materials'][pr['material']]['name']: game.doc['accessors'][pr['indices']]['count']//3
            for pr in detail['primitives']
            if game.doc['materials'][pr['material']]['name'] in {*regions,skin,'sclera','faceted garnet','eyeliner'}
        }
    return info, p, before, after


def run():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for name in CASES:
        info, *_ = compare(name)
        report[name] = info
        print(name, info['matched'], 'matches', info['angle_median_deg'], 'median deg',
              info['angle_p95_deg'], 'p95 deg')
    (OUTPUT/'asset-audit.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    run()
