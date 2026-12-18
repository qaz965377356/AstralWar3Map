"""Standard Python + NumPy validation of NineTail GLB geometry, PBR maps, symmetry and negative tests."""
import json
import hashlib
import struct
import sys
import tempfile
from pathlib import Path
import numpy as np

MODEL = Path(__file__).with_name('NineTail.V1.glb')


def verify(path=MODEL):
    path = Path(path)
    blob = path.read_bytes()
    if len(blob) < 28:
        raise AssertionError('GLB too short')
    magic, version, size, json_length, tag = struct.unpack_from('<4sIII4s', blob)
    assert (magic, version, size, tag) == (b'glTF', 2, len(blob), b'JSON'), 'Invalid GLB header'
    g = json.loads(blob[20:20 + json_length])
    base = 28 + json_length
    assert base <= len(blob), 'Truncated before BIN chunk'
    bin_len, bin_tag = struct.unpack_from('<I4s', blob, base - 8)
    assert (bin_len, bin_tag) == (len(blob) - base, b'BIN\0'), 'Invalid BIN chunk'
    assert len(g['buffers']) == 1 and 'uri' not in g['buffers'][0], 'External buffer URI forbidden'
    for v in g['bufferViews']:
        assert v['buffer'] == 0 and 0 <= v.get('byteOffset', 0) <= len(blob) - base - v['byteLength'], 'BufferView bounds'

    def array(index):
        a = g['accessors'][index]
        v = g['bufferViews'][a['bufferView']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        dtype = np.dtype({5126: '<f4', 5125: '<u4', 5123: '<u2', 5121: 'u1'}[a['componentType']])
        stride = v.get('byteStride', n * dtype.itemsize)
        offset = a.get('byteOffset', 0)
        assert 0 <= offset and offset + (a['count'] - 1) * stride + n * dtype.itemsize <= v['byteLength'], 'Accessor bounds'
        data = np.ndarray(
            (a['count'], n), dtype, blob, base + v.get('byteOffset', 0) + offset,
            strides=(stride, dtype.itemsize)
        )
        assert np.isfinite(data).all(), f'Non-finite values in accessor {index}'
        return data

    def texture(ref):
        return g['textures'][ref['index']]['source']

    images = {}
    image_names = set()
    for i, im in enumerate(g['images']):
        pos = base + g['bufferViews'][im['bufferView']].get('byteOffset', 0)
        assert blob[pos:pos + 8] == b'\x89PNG\r\n\x1a\n', f'Image {i} is not embedded PNG'
        images[i] = struct.unpack_from('>II', blob, pos + 16)
        image_names.add(im.get('name', '').removeprefix('NineTail_'))

    required_maps = {
        'face_porcelain', 'violet_iris', 'fox_ear_coat', 'hair_bang', 'hair_sweep', 'hair_fall',
        'skin_torso', 'kimono_sakura', 'streamer_crimson_gold', 'veil_sakura_cloud',
        'fox_tail_fur', 'white_stocking', 'stocking_normal', 'stocking_roughness', 'bare_leg_skin'
    }
    missing = required_maps - image_names
    assert not missing, f'Missing required embedded textures: {missing}'

    used = set()
    groups = {}
    triangles = 0
    for node in g['nodes']:
        if 'mesh' not in node:
            continue
        obj = g['meshes'][node['mesh']]
        k = obj['name'][:2]
        assert not any(key in node for key in ('scale', 'matrix', 'rotation', 'children')), f'Unexpected transform on {obj["name"]}'
        positions = []
        for prim in obj['primitives']:
            assert prim.get('mode', 4) == 4, 'Non-triangle primitive'
            at = prim['attributes']
            coords, normal, uv = [array(at[c]) for c in ('POSITION', 'NORMAL', 'TEXCOORD_0')]
            indices = array(prim['indices'])
            assert len(indices) % 3 == 0 and int(indices.max()) < len(coords), 'Bad indices'
            triangles += len(indices) // 3
            assert len(coords) == len(normal) == len(uv), 'Attribute length mismatch'
            assert float(np.max(np.abs(np.linalg.norm(normal, axis=1) - 1.0))) < 0.002, f'Unnormalized normals in {k}'
            if 'TANGENT' in at:
                tangent = array(at['TANGENT'])
                assert len(tangent) == len(coords), 'Tangent count mismatch'
            mat = g['materials'][prim['material']]
            pbr = mat.get('pbrMetallicRoughness', {})
            for block, key in [
                (pbr, 'baseColorTexture'), (pbr, 'metallicRoughnessTexture'),
                (mat, 'normalTexture'), (mat, 'emissiveTexture')
            ]:
                if key in block:
                    used.add(texture(block[key]))
            if k == '16':
                # Right leg white stocking must carry 3 independent 1024x2048 PBR maps & orthogonal tangents
                maps = {
                    texture(pbr['baseColorTexture']),
                    texture(pbr['metallicRoughnessTexture']),
                    texture(mat['normalTexture'])
                }
                assert len(maps) == 3 and all(images[idx] == (1024, 2048) for idx in maps), 'Stocking PBR maps mismatch'
                assert 'TANGENT' in at, 'Missing tangents on stocking'
                t_norm = np.linalg.norm(tangent[:, :3], axis=1)
                assert float(np.min(t_norm)) > 0.99, 'Degenerate stocking tangent'
                assert float(np.max(np.abs((normal * tangent[:, :3]).sum(axis=1)))) < 0.002, 'Non-orthogonal stocking tangent'
            positions.append(coords + np.asarray(node.get('translation', [0.0, 0.0, 0.0]), dtype=np.float32))
        groups[k] = np.concatenate(positions)

    expected_keys = {f'{i:02}' for i in range(1, 27)}
    assert set(groups) == expected_keys, f'Mesh parts mismatch: got {sorted(groups)}'
    assert used == set(images), f'Unreferenced embedded images: {set(images) - used}'

    # Orientation & grounding checks (GLB: +Y up, +Z front, -X character's right, +X character's left)
    feet = [float(groups[k][:, 1].min()) for k in ('20', '21')]
    assert max(abs(h) for h in feet) < 0.0006, f'Shoes not grounded at Y=0: {feet}'
    assert float(groups['02'][:, 2].max()) > 0.07, 'Eyes not facing +Z front'
    assert float(groups['15'][:, 2].mean()) < -0.10, 'Fox tail not on -Z rear'
    # Strict asymmetry check: right leg stocking cuff/bell on -X, left leg crimson band on +X
    assert float(groups['18'][:, 0].mean()) < -0.02, 'Right stocking ornaments mirrored'
    assert float(groups['19'][:, 0].mean()) > 0.02, 'Left crimson thigh band mirrored'
    # Streamers clearance above floor
    streamer_min = float(groups['14'][:, 1].min())
    assert streamer_min > 0.02, f'Rear streamers clip floor: {streamer_min}'
    # Total height including fox ears & head crown height
    head_height = float(groups['05'][:, 1].max())
    total_height = float(max(a[:, 1].max() for a in groups.values()))
    assert 1.82 < head_height < 1.90, f'Unexpected crown height: {head_height}'
    assert 1.94 < total_height < 2.04, f'Unexpected total height with fox ears: {total_height}'

    return dict(
        file=path.name,
        sha256=hashlib.sha256(blob).hexdigest(),
        meshes=len(groups),
        triangles=triangles,
        materials=len(g['materials']),
        textures=len(images),
        feet_m=[round(h, 6) for h in feet],
        crown_height_m=round(head_height, 5),
        total_height_m=round(total_height, 5),
        streamer_clearance_m=round(streamer_min, 5),
        up='+Y',
        front='+Z',
    )


def run_negative_tests(path=MODEL):
    """Verify five corrupted copies are strictly rejected by verify()."""
    blob = bytearray(Path(path).read_bytes())
    magic, version, size, json_length, tag = struct.unpack_from('<4sIII4s', blob)
    g = json.loads(bytes(blob[20:20 + json_length]))
    base = 28 + json_length

    def test_case(label, mutated_bytes):
        with tempfile.NamedTemporaryFile(suffix='.glb', delete=False) as tf:
            tf.write(mutated_bytes)
            tmp = Path(tf.name)
        try:
            try:
                verify(tmp)
            except Exception:
                return f'REJECTED ({label})'
            raise AssertionError(f'Negative test FAILED to reject: {label}')
        finally:
            tmp.unlink(missing_ok=True)

    results = []
    # 1) Truncated binary chunk
    results.append(test_case('truncated_glb', bytes(blob[:-32])))

    # Helper to find accessor byte offset for mesh 16
    mesh16 = next(m for m in g['meshes'] if m['name'].startswith('16'))
    prim16 = mesh16['primitives'][0]

    def corrupt_float(attr_name, val, label):
        b = bytearray(blob)
        acc = g['accessors'][prim16['attributes'][attr_name]]
        bv = g['bufferViews'][acc['bufferView']]
        off = base + bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
        struct.pack_into('<f', b, off, val)
        return test_case(label, bytes(b))

    # 2) NaN vertex coordinate
    results.append(corrupt_float('POSITION', float('nan'), 'nan_position'))
    # 3) Bad unnormalized normal
    results.append(corrupt_float('NORMAL', 9.0, 'bad_normal'))
    # 4) Infinite tangent
    results.append(corrupt_float('TANGENT', float('inf'), 'inf_tangent'))

    # 5) Missing stocking normal texture in JSON
    g_bad = json.loads(bytes(blob[20:20 + json_length]))
    mat16 = g_bad['materials'][prim16['material']]
    mat16.pop('normalTexture', None)
    new_json = json.dumps(g_bad, separators=(',', ':')).encode('utf8')
    pad = (4 - len(new_json) % 4) % 4
    new_json += b' ' * pad
    bin_chunk = bytes(blob[base - 8:])
    total_len = 20 + len(new_json) + len(bin_chunk)
    rebuilt = struct.pack('<4sIII4s', b'glTF', 2, total_len, len(new_json), b'JSON') + new_json + bin_chunk
    results.append(test_case('missing_stocking_normal', rebuilt))
    return results


if __name__ == '__main__':
    target = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else MODEL
    rep = verify(target)
    if '--self-test' in sys.argv:
        rep['negative_tests'] = run_negative_tests(target)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
