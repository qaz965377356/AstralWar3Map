"""Read back the generated study. Never write to Game or the original .blend."""
import hashlib
import json
from copy import deepcopy

import numpy as np

from build import Glb, SOURCE, TARGET, OUT, KEYS, GUIDES


def xyz(g, part, index):
    return g.array(part['targets'][index]['POSITION'])


def verify(before, after):
    a, b = before.doc, after.doc
    for key in ('skins','nodes','materials','textures','images','scenes'):
        assert a[key] == b[key], key
    # The base also includes embedded images, UV2, normals, indices, bone weights and TRS keys.
    assert after.buffer[:len(before.buffer)] == before.buffer, 'Base streams changed'
    for key in ('accessors','bufferViews'):
        assert b[key][:len(a[key])] == a[key], key
    assert len(a['animations']) == len(b['animations']) == 9
    assert len(b['meshes']) == len(a['meshes']) == 2
    report = {}
    for old, mesh in zip(a['meshes'], b['meshes']):
        assert mesh['extras']['targetNames'] == KEYS and mesh['weights'] == [0,0]
        assert len(mesh['primitives']) == len(old['primitives'])+1
        for src, part in zip(old['primitives'],mesh['primitives']):
            assert src == {k:v for k,v in part.items() if k!='targets'}
        locks = mesh['primitives'][-1]
        pos = after.attr(locks,'POSITION')
        assert np.isfinite(pos).all() and pos[:,1].min() > 1.56
        faces = after.array(locks['indices']).reshape(-1,3)
        p,q,r = pos[faces].transpose(1,0,2)
        cross = np.cross(q-p,r-p)
        normals = after.attr(locks,'NORMAL')
        assert np.all((cross * normals[faces[:,0]]).sum(1)>0)
        assert np.allclose(np.linalg.norm(normals,axis=1),1)
        assert np.allclose(after.attr(locks,'WEIGHTS_0'),[1,0,0,0])
        head = b['skins'][0]['joints'].index(after.bones()['Head'])
        assert np.all(after.attr(locks,'JOINTS_0')[:,0]==head)
        moved = {}
        for k, key in enumerate(KEYS):
            changes = {}
            for part in mesh['primitives']:
                delta = xyz(after,part,k)
                assert delta.shape == after.attr(part,'POSITION').shape
                assert np.isfinite(delta).all()
                distances = np.linalg.norm(delta,axis=1)
                assert distances.max()<.035
                if distances.max()>1e-6:
                    changes[after.name(part)] = int((distances>1e-6).sum())
            assert set(changes) == {'lash','glaze','kohl','shell','violet_iris','cinnamon'} | (
                {'carmine'} if key=='Smile' else set()), (mesh['name'],key,changes)
            moved[key] = changes
        eye = after.part(mesh,'violet_iris')
        base = after.attr(eye,'POSITION')
        for sign in (-1,1):
            idx = abs(base[:,0]-sign*.042)<.003
            assert np.ptp(base[idx,1])>.015
            assert np.ptp((base+xyz(after,eye,0))[idx,1])<.002, 'Iris not closed'
        report[mesh['name']] = dict(addedTriangles=len(faces), moved=moved)
    for original, clip in zip(a['animations'],b['animations']):
        if original['name'] != 'Idle':
            assert clip == original
            continue
        raw = deepcopy(clip)
        sampler = raw['samplers'].pop()
        targets = [raw['channels'].pop() for _ in b['meshes']]
        assert raw == original
        assert all(c['target']['path']=='weights' and c['sampler']==len(raw['samplers']) for c in targets)
        assert {c['target']['node'] for c in targets} == {i for i,n in enumerate(b['nodes']) if 'mesh' in n}
        t = after.array(sampler['input']).ravel()
        w = after.array(sampler['output']).reshape(len(t),len(KEYS))
        end = max(after.array(s['input']).max() for s in original['samplers'])
        assert t[0]==0 and t[-1]==end and np.all(np.diff(t)>0)
        assert np.all(w[[0,-1]]==0) and np.all(w.max(0)==1) and w.min()==0
        assert np.sum(np.diff((w[:,0]>.95).astype(int))==1)==2
        report['idleSeconds'] = round(float(end),3)
    assert 'idleSeconds' in report
    return report


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without -O to enable checks')
    result = verify(Glb(SOURCE),Glb(TARGET))
    result.update(locks=len(GUIDES), sourceSHA256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                  studySHA256=hashlib.sha256(TARGET.read_bytes()).hexdigest())
    (OUT/'audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
    print(result)
