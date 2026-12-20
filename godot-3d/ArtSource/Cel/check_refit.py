"""Compare the two shipping GLBs against the pre-refit meshes and motion."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from streams import Glb, ROOT

BEFORE = '83bf4d6167bf6cb487ac5fab99a77dc04aae66c5'


def compare(before, after):
    old, new = Glb(before), Glb(after)
    for key in ('nodes', 'skins', 'animations'):
        if old.doc[key] != new.doc[key]:
            raise ValueError(f'{after.name}: changed {key}')
    rig = new.doc['skins'][0]
    tracks = {}
    streams = {rig['inverseBindMatrices']}
    for clip in new.doc['animations']:
        tracks[clip['name']] = len(clip['channels'])
        for sampler in clip['samplers']:
            streams.update([sampler['input'], sampler['output']])
    for i in sorted(streams):
        if old.array(i).tobytes() != new.array(i).tobytes():
            raise ValueError(f'{after.name}: key or bind data changed in accessor {i}')
    result = dict(bones=len(rig['joints']), channels=tracks, identical_streams=len(streams))
    if after.stem == 'CenJiBattle':
        for mesh in new.doc['meshes']:
            p = new.part(mesh,'face')
            x,y,z = new.attr(p,'POSITION').T
            u = new.attr(p,'TEXCOORD_0')[:,0]
            valid = (z>.057)&(y>1.68)&(y<1.83)&(u>.04)&(u<.96)
            residual = (x+.009-.165*(u-.5))[valid]*1000
            if len(residual)<300 or np.max(abs(residual))>1.5:
                raise ValueError(f'Check the local face plane of {mesh["name"]}')
            # Merged field materials have separate accessory streams. In
            # particular, the inner eye corners must stay with the face.
            surface = 'lid' if mesh['name']=='CenJiBattle' else 'FieldTint_2'
            points = new.attr(new.part(mesh,surface),'POSITION')
            corners = []
            for side in (-1,1):
                d = side*(points[:,0]+.009)
                keep = (d>.005)&(points[:,1]>1.738)&(points[:,2]>.06)
                corners.append(points[keep][np.argmin(d[keep])])
            delta = (corners[1]-corners[0])*1000
            if not (36<delta[0]<40 and np.linalg.norm(delta[1:])<.25):
                raise ValueError(f'Check eye corner alignment for {surface}')
            result[mesh['name']] = dict(checked=len(residual),
                chart_rms_mm=round(float(np.mean(residual**2)**.5),4),
                corner_delta_mm=delta.astype(float).round(4).tolist())
    else:
        mesh, = new.doc['meshes']
        joints = set()
        for p in mesh['primitives']:
            joints.update(new.attr(p,'JOINTS_0')[new.attr(p,'WEIGHTS_0')>0].tolist())
        if joints != set(range(len(rig['joints']))):
            raise ValueError('Missing boss skin influences')
        result['triangles'] = sum(len(new.array(p['indices']))//3 for p in mesh['primitives'])
    result['sha256'] = hashlib.sha256(after.read_bytes()).hexdigest()
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--assets',type=Path,default=ROOT/'Game/Assets')
    ap.add_argument('--report',type=Path)
    args = ap.parse_args()
    report = dict(baseline=BEFORE)
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('CenJiBattle.glb','ScarletVesper.glb'):
            path = Path(tmp)/name
            ref = BEFORE+':godot-3d/Game/Assets/'+name
            path.write_bytes(subprocess.check_output(['git','cat-file','blob',ref],cwd=ROOT))
            report[name] = compare(path,args.assets/name)
            print('UNCHANGED MOTION', name, sum(report[name]['channels'].values()), 'channels')
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
