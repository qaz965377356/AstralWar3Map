"""Sample posed Warcraft geometry, including meshes inherited from earlier tools.

Static extents cannot spot a modelling unit multiplied by a ribbon's width
controller.  Record the actual envelope as well as each peak's time and mesh.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/vfx_studio'))
import software_eval as se
from vfx_audit import parse_mdx_file


def sample(model, steps, path):
    lo, hi = [np.zeros(3) for _ in range(2)]
    track = {a['geosetId']: a for a in model['geosetAnims']}
    peak, stamp, part, frames = 0., 0, -1, 0
    seqs = [s for s in model['seqs'] if not s['name'].lower().startswith(('decay', 'portrait'))]
    for seq in seqs:
        span = seq['start'], seq['end']
        if span[1] <= span[0]:
            continue
        points = set(np.linspace(*span, steps + 1, dtype=int).tolist())
        points.update(min(span[1], span[0]+i) for i in (36, 83, 166, 275, 450, 550, 650, 1150))
        for t in sorted(points):
            mats = se.eval_node_matrices(model, t, span)
            frames += 1
            for g in model['geosets']:
                a = track.get(g['id'])
                if a and se.sample_scalar(a.get('kgao'), t, a['alpha'], model['globalSeqs'], span) <= .012:
                    continue
                if not g['vertexCount']:
                    continue
                v = se.skin_geoset(g, mats)[0]
                if not np.isfinite(v).all():
                    raise ValueError(f"Non-finite vertex in {path}, geoset {g['id']}, {t} ms")
                cur = float(np.abs(v).max())
                lo = np.minimum(lo, v.min(axis=0))
                hi = np.maximum(hi, v.max(axis=0))
                if cur > peak:
                    peak, stamp, part = cur, t, g['id']
    reference = max(1, *np.abs(model['stats']['geomMin']), *np.abs(model['stats']['geomMax']))
    return dict(rel=path, frames=frames, min=np.floor(lo).tolist(), max=np.ceil(hi).tolist(),
                part=part, ms=stamp, peak=round(peak, 1), ratio=round(float(peak/reference), 3))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resource', type=Path, default=ROOT/'map/resource')
    ap.add_argument('--steps', type=int, default=16)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--manifest', action='append', type=Path)
    args = ap.parse_args()
    root = args.resource.resolve()
    selection = sorted({row['rel'] for f in args.manifest for row in json.loads(f.read_text('utf8'))}) if args.manifest else None
    out = []
    for p in ([root / rel for rel in selection] if selection is not None else sorted(root.rglob('*.mdx'))):
        model = parse_mdx_file(p, root)
        rel = p.relative_to(root).as_posix()
        if selection is None and (model['assetType'] != 'vfx' or rel.startswith(('court/', 'visitors/'))):
            continue
        out.append(sample(model, args.steps, rel))
        if len(out) % 40 == 0:
            print(len(out), rel, flush=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(len(out), 'effects;', sum(r['frames'] for r in out), 'sampled times')
    # Report unusually large deformations for artistic review. Do not clamp
    # authored particle size, handed-down paths, or the camera distance.
    for r in out:
        if r['ratio'] > 3.2:
            print('Review', r['rel'], r['part'], r['ms'], r['peak'], r['ratio'])


if __name__ == '__main__':
    main()
