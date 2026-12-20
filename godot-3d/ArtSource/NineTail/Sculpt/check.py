"""Geometry, expression, skin and pose regression for the second offline study."""
import hashlib
import json

import numpy as np
from scipy.spatial.transform import Rotation

from sculpt import Append, FIRST, TARGET, OUT, HAIR


def matrices(g, animation):
    skin = g.doc['skins'][0]
    bind = g.array(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
    tracks = {}
    for channel in animation['channels']:
        target = channel['target']
        if target['path']=='weights':
            continue
        s = animation['samplers'][channel['sampler']]
        t = g.array(s['input'])
        if tracks:
            assert np.array_equal(t, times)
        times = t
        tracks[target['node'],target['path']] = g.array(s['output'])
    n = len(times)
    world = np.zeros((len(g.doc['nodes']),n,4,4))

    def visit(i,parent):
        node = g.doc['nodes'][i]
        def track(key, fallback):
            return tracks.get((i,key),np.tile(node.get(key,fallback),(n,1)))
        local = np.tile(np.eye(4),(n,1,1))
        local[:,:3,:3] = (Rotation.from_quat(track('rotation',[0,0,0,1])).as_matrix()
                           * track('scale',[1]*3)[:,None,:])
        local[:,:3,3] = track('translation',[0]*3)
        world[i] = parent@local
        for child in node.get('children',[]):
            visit(child,world[i])
    for root in g.doc['scenes'][0]['nodes']:
        visit(root,np.eye(4))
    return (world[skin['joints']]@bind[:,None])[:,:,:3,:]


def check():
    old,g = Append(FIRST),Append(TARGET)
    assert old.buffer==g.buffer[:len(old.buffer)]
    for k in ('skins','animations','nodes','images','textures','materials'):
        assert old.doc[k]==g.doc[k], k
    assert len(g.doc['meshes']) == len(old.doc['meshes']) == 2
    clips = {a['name']:matrices(g,a) for a in g.doc['animations']}
    report = {'frames':{name:mat.shape[1] for name,mat in clips.items()}}
    for prev,mesh in zip(old.doc['meshes'],g.doc['meshes']):
        assert mesh['extras']==prev['extras'] and mesh['weights']==prev['weights']
        count = len(prev['primitives'])
        added = mesh['primitives'][count:]
        assert {'hair_sweep','edging','petal_tint','wine','gold_bright'} <= {g.name(p) for p in added}
        changed = {}
        for a,b in zip(prev['primitives'],mesh['primitives']):
            name = old.name(a)
            if name not in HAIR | {'face_porcelain','carmine'}:
                assert a==b, name
                continue
            for k in ['JOINTS_0','WEIGHTS_0','TEXCOORD_0']:
                assert a['attributes'][k]==b['attributes'][k]
            assert a['indices']==b['indices']
            delta = np.linalg.norm(g.attr(b,'POSITION')-old.attr(a,'POSITION'),axis=1)
            changed[name] = round(float(delta.max()*1000),3)
        assert 4<changed['face_porcelain']<8
        for p in mesh['primitives']:
            pos = g.attr(p,'POSITION')
            assert np.isfinite(pos).all()
            for morph in p['targets']:
                d = g.array(morph['POSITION'])
                assert d.shape == pos.shape and np.isfinite(d).all()
        triangles = 0
        for p in added:
            tri = g.array(p['indices']).reshape(-1,3)
            triangles += len(tri)
            xyz = g.attr(p,'POSITION')
            a,b,c = xyz[tri].transpose(1,0,2)
            n = g.attr(p,'NORMAL')
            assert np.allclose(np.linalg.norm(n,axis=1),1,atol=1e-5)
            assert np.all((np.cross(b-a,c-a)*n[tri].mean(1)).sum(1)>0)
            w,j = g.attr(p,'WEIGHTS_0'),g.attr(p,'JOINTS_0')
            assert np.allclose(w.sum(1),1,atol=1e-5) and w.min()>=0
            assert not np.any(j[w==0]) and j.max()<len(g.bones())
        # Sample every new skinned vertex at all authored skeletal keys.
        def joined(k):
            return np.concatenate([g.attr(p,k) for p in added])
        pos = joined('POSITION')
        hom = np.c_[pos,np.ones(len(pos))]
        weights,joints = joined('WEIGHTS_0'),joined('JOINTS_0')
        peak = 0.
        for mat in clips.values():
            for start in range(0,mat.shape[1],8):
                part = mat[:,start:start+8]
                value = np.zeros((len(pos),part.shape[1],3))
                for k in range(4):
                    active = weights[:,k]>0
                    value[active] += np.einsum('nfij,nj,n->nfi',part[joints[active,k]],
                                              hom[active],weights[active,k])
                assert np.isfinite(value).all()
                peak = max(peak,float(np.abs(value).max()))
        assert peak<3
        report[mesh['name']] = dict(addedTriangles=triangles,addedVertices=len(pos),
                                    maxAbsoluteCoordinateM=round(peak,4),maxEditMM=changed)
    for path in [FIRST,TARGET]:
        report[path.name] = dict(bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (OUT/'check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('Checked',sum(report['frames'].values()),'key samples per mesh,', len(clips),'clips')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    check()
