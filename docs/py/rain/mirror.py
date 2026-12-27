"""Bake the reflection from Tinglan's actual posed geometry, without her full rig."""
import json
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path[:0]=[str(ROOT/'tools/vfx_studio'),str(HERE.parent)]
from mdx_parser import parse_mdx_file
from software_eval import eval_node_matrices, skin_geoset
from hero_mesh_optimizer import optimize_part_mesh

def bake(out):
    actor=parse_mdx_file(out/'rain/models/Tinglan.mdx')
    seq=actor['seqs'][0]
    mats=eval_node_matrices(actor,seq['start']+142,(seq['start'],seq['end']))
    groups=[]
    for g in actor['geosets']:
        pos,norm=skin_geoset(g,mats)
        uv=np.frombuffer(g['_uvsBytes'],dtype='<f4').reshape(-1,2)
        f=np.frombuffer(g['_indicesBytes'],dtype='<u2').reshape(-1,3)
        label=actor['textures'][actor['materials'][g['materialId']]['layers'][0]['textureId']]['path']
        if label.endswith("CourtSilk.blp"):continue
        if 'TwinCarp' not in label:
            p,t,b,f,_=optimize_part_mesh(pos,uv,np.zeros(len(pos),np.uint8),f,max(12,int(len(f)*.34)))
        else:
            p=pos
        groups.append(dict(name=PureWindowsPath(label).stem,xyz=p.ravel().tolist(),idx=f.ravel().astype(int).tolist()))
    subprocess.run(['node',HERE/'mirror.cjs',out],input=json.dumps(groups,separators=(',',':')),text=True,check=True)

if __name__=='__main__':
    bake(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'map/resource')
