"""Build the game model and portrait from the project's folding-parasol rig."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = ROOT/"assets"
SOURCE = ASSETS/"heroes/SpireHero_CrystalArcher.mdx"
sys.path[:0] = [str(HERE),str(HERE.parent),str(ROOT/"tools/vfx_studio")]
from mdx_parser import parse_mdx_file
from hero_mesh_optimizer import optimize_part_mesh
from motion import author

# Tiny distal joints only drive the last two finger rings. Keep the hand pose,
# fold the end of each chain into its nearest driven parent and use the slots
# for the hinged canopy and fin ornaments instead.
def replaced(d):
    out={}
    for i,n in d["nodesById"].items():
        if "Finger3_" in n["name"] or ("Finger2_" in n["name"] and "Thumb" not in n["name"]):
            out[i]=n["parentId"]
    return out

def part(geo,budget,remap):
    def array(name,tp,width):
        return np.frombuffer(geo["_"+name+"Bytes"],tp).reshape(-1,width)
    faces=array("indices","<u2",3)
    v,t,n=(array(name,"<f4",size) for name,size in (("verts",3),("uvs",2),("norms",3)))
    skin=array("vgroups","u1",1).ravel()
    if len(faces)>budget:
        pos,uv,weights,f,_=optimize_part_mesh(v,t,skin,faces,budget,uv_weights=(.4,.4))
        ids={(tuple(p),tuple(u),w):k for k,(p,u,w) in enumerate(zip(v,t,skin))}
        keep=np.array([ids[(tuple(p),tuple(u),w)]for p,u,w in zip(pos,uv,weights)])
        v,t,n,skin,faces=pos,uv,n[keep],weights,f
    def weight(i):
        while i in remap:
            i=remap[i]
        return i
    groups=[sorted(set(map(weight,g))) for g in geo["matrixGroups"]]
    ids=[groups[i] for i in skin]
    return dict(v=v.ravel().tolist(),uv=t.ravel().tolist(),normals=n.ravel().tolist(),ids=ids,
                faces=faces.ravel().astype(int).tolist(),mat=geo["materialId"],source=geo["id"])

def pieces(d,portrait,remap):
    out=[]
    for i,g in enumerate(d["geosets"]):
        if i>=57:continue # Replace the old switchable umbrella meshes.
        if portrait:
            if i in (4,5,10,15,21,22,27,28,30,31,32,33,35,37,38,39,40,41,42):continue
            ratio=1 if i>=43 else .46
        else:
            ratio=.16
            if i in (0,6,11,17,34):ratio=.30
            if i in (10,13,28,37,42):ratio=.26
            if i in (23,30,35,40):ratio=.102
            if 43<=i<=47:ratio=.42 if i==46 else .63
            if 48<=i<=56:ratio=.286
        out.append(part(g,max(5,round(g["triangleCount"]*ratio)),remap))
    return out

def build(out,cache=None):
    from pigment import weave
    out.mkdir(parents=True,exist_ok=True)
    d=parse_mdx_file(SOURCE)
    assert (d["stats"]["bones"],len(d["geosets"]))==(225,60)
    remap=replaced(d)
    weave(d,out)
    def compile_to(folder):
        for portrait in [False,True]:
            p=folder/("portrait.json" if portrait else "hero.json")
            if not p.exists():
                payload=author(d,portrait)
                payload.update(meshes=pieces(d,portrait,remap),remove=list(remap),portrait=portrait)
                p.write_text(json.dumps(payload,separators=(",",":")),"utf8")
            subprocess.run(["node",str(HERE/"hero.cjs"),str(SOURCE),str(p),str(out)],check=True)
    if cache:
        cache.mkdir(exist_ok=True,parents=True)
        compile_to(cache)
    else:
        with tempfile.TemporaryDirectory(prefix="tinglan-")as tmp:
            compile_to(Path(tmp))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out",type=Path,default=ROOT/"map/resource")
    ap.add_argument("--work-cache",type=Path,help="Reuse motion and geometry for material-only look development")
    o=ap.parse_args()
    build(o.out.resolve(),o.work_cache)
