"""Finish raw Court and Vesper GLBs, or build candidates from the previous release."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from streams import Glb, ROOT, NAMES, filename
import heroes
import paint
import vesper


def finish(hero, source, out):
    model = Glb(source)
    meta = model.doc['asset'].setdefault('extras',{})
    if 'celEdition' in meta:
        raise ValueError(f'{source.name} already finished. Start from a fresh bake.')
    result = (vesper.tailor(model) if hero=='ScarletVesper' else heroes.finish(model,hero))
    result['painted_vertices'] = paint.finish(model,hero)
    # glTF requires unused influence slots to carry joint zero. Leave all
    # non-zero weights, active joint IDs and their order exactly as authored.
    fixed = 0
    for mesh in model.doc['meshes']:
        for p in mesh['primitives']:
            ids,weights = (model.attr(p,k) for k in ('JOINTS_0','WEIGHTS_0'))
            unused = (weights==0)&(ids!=0)
            if unused.any():
                fixed += int(unused.sum())
                if model.blocks:
                    model.put(p['attributes']['JOINTS_0'],np.where(unused,0,ids))
                else:
                    ids[unused] = 0
            if model.blocks:
                for i in p['attributes'].values():
                    model.views[model.access[i]['bufferView']]['target'] = 34962
                model.views[model.access[p['indices']]['bufferView']]['target'] = 34963
    result['empty_joint_slots_cleared'] = fixed
    meta['celEdition'] = 1
    result['input_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
    model.save(out)
    result['sha256'] = hashlib.sha256(out.read_bytes()).hexdigest()
    print('CEL',hero,result['painted_vertices'],out.stat().st_size,flush=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('names',nargs='*',default=NAMES)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--out',type=Path,default=ROOT/'Dist/CelCut/Trial')
    parser.add_argument('--report',type=Path)
    args = parser.parse_args()
    if args.source.resolve()==args.out.resolve() or set(args.names)-set(NAMES):
        parser.error('Provide separate input/output directories and known asset names')
    args.out.mkdir(parents=True,exist_ok=True)
    result = {}
    for hero in args.names:
        path = filename(hero)
        result[hero] = finish(hero,args.source/path,args.out/path)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
