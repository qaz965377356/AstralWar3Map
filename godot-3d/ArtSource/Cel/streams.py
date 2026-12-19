"""Edit local packed GLBs without re-exporting the skeleton through a second DCC."""
import json
from pathlib import Path
import struct
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
NAMES = ('CenJi', 'Redwing', 'NineTail', 'ScarletVesper')
TYPES = {5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def filename(hero):
    return hero + ('.glb' if hero == 'ScarletVesper' else 'Battle.glb')


def unit(a):
    size = np.linalg.norm(a, axis=-1, keepdims=True)
    if not np.all(np.isfinite(size) & (size > 1e-10)):
        raise ValueError('Degenerate vector')
    return a/size


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


class Glb:
    def __init__(self, path):
        raw = Path(path).read_bytes()
        magic, version, total, n, head = struct.unpack_from('<4sIII4s', raw)
        assert (magic, version, total, head) == (b'glTF', 2, len(raw), b'JSON')
        self.doc = d = json.loads(raw[20:20+n])
        size, kind = struct.unpack_from('<I4s', raw, 20+n)
        assert kind == b'BIN\0' and size+28+n == total and len(d['buffers']) == 1
        self.buffer = bytearray(raw[28+n:])
        self.views, self.access = d['bufferViews'], d['accessors']
        self.blocks = {}
        self.appended = []

    def name(self, part):
        return self.doc['materials'][part['material']]['name']

    def part(self, mesh, name):
        item, = (p for p in mesh['primitives'] if self.name(p) == name)
        return item

    def array(self, i):
        a = self.access[i]
        v = self.views[a['bufferView']]
        if v.get('buffer', 0) or 'sparse' in a:
            raise ValueError('Packed local buffers only')
        t = np.dtype(TYPES[a['componentType']])
        w = WIDTH[a['type']]
        offset = a.get('byteOffset', 0)
        stride = v.get('byteStride', t.itemsize*w)
        assert (a['count']-1)*stride + w*t.itemsize + offset <= v['byteLength']
        if a['bufferView'] in self.blocks:
            source = self.blocks[a['bufferView']]
        else:
            source = self.buffer
            offset += v.get('byteOffset', 0)
        return np.ndarray((a['count'], w), t, source, offset, (stride, t.itemsize))

    def attr(self, p, key):
        return self.array(p['attributes'][key])

    def bones(self):
        return {self.doc['nodes'][i]['name']: i for i in self.doc['skins'][0]['joints']}

    def block(self, i, data):
        # Only the boss generator uses independent, replaceable buffer views.
        self.blocks[i] = data
        self.views[i]['byteLength'] = len(data)

    def put(self, i, a, kind='VEC3', component=5126, bounds=False):
        if i is None:
            i = len(self.access)
            self.access.append(dict(bufferView=len(self.views), type=kind, componentType=component))
            self.views.append(dict(buffer=0))
        spec = self.access[i]
        assert not spec.get('byteOffset') and not self.views[spec['bufferView']].get('byteStride')
        dtype = np.dtype(TYPES[spec['componentType']])
        if dtype.kind == 'u':
            assert np.min(a) >= 0 and np.max(a) <= np.iinfo(dtype).max
        a = np.ascontiguousarray(a, dtype).reshape(-1, WIDTH[spec['type']])
        assert len(a) and np.isfinite(a).all()
        spec['count'] = len(a)
        if bounds or 'min' in spec or 'max' in spec:
            spec.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        self.block(spec['bufferView'], a.tobytes())
        return i

    def control(self, part, values):
        # One extra skin-independent paint coordinate, no additional surface.
        # A readback must see a VEC2 for every vertex in this primitive.
        values = np.asarray(values, '<f4')
        assert values.shape == (len(self.attr(part,'POSITION')),2)
        assert np.all(np.isfinite(values)) and 0. <= values.min() <= values.max() <= 1.
        assert 'TEXCOORD_1' not in part['attributes']
        if self.blocks:
            i = self.put(None,values,'VEC2')
        else:
            i = len(self.access)
            start = len(self.buffer)+sum(len(b) for b in self.appended)
            self.access.append(dict(bufferView=len(self.views), type='VEC2',
                                    count=len(values), componentType=5126))
            self.views.append(dict(buffer=0,byteOffset=start,byteLength=values.nbytes,target=34962))
            self.appended.append(values.tobytes())
        part['attributes']['TEXCOORD_1'] = i

    def save(self, path):
        # Hero detail and training views deliberately overlap. Never repack them.
        data = self.buffer
        if self.appended:
            assert not self.blocks
            data = self.buffer+b''.join(self.appended)
            self.doc['buffers'][0]['byteLength'] = len(data)
        if self.blocks:
            assert len(self.doc['meshes']) == 1
            data = bytearray()
            for i, v in enumerate(self.views):
                start = v.get('byteOffset', 0)
                v['byteOffset'] = len(data)
                data.extend(self.blocks[i] if i in self.blocks else
                            self.buffer[start:start+v['byteLength']])
                data.extend(bytes(-len(data) % 4))
            self.doc['buffers'][0]['byteLength'] = len(data)
        j = json.dumps(self.doc, separators=(',', ':'), allow_nan=False).encode()
        j += b' ' * (-len(j) % 4)
        tmp = path.with_suffix('.glb.tmp')
        with tmp.open('wb') as out:
            out.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(j)+len(data), len(j), b'JSON'))
            out.write(j)
            out.write(struct.pack('<I4s', len(data), b'BIN\0'))
            out.write(data)
        tmp.replace(path)
