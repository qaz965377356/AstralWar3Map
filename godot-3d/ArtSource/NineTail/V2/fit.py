"""Read the exported GLB in a clean Blender scene and localize contact zones."""
import sys
from pathlib import Path
from collections import defaultdict
import bpy
import numpy as np
import json
from mathutils.bvhtree import BVHTree

here = Path(__file__).resolve().parent
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(here/'NineTail.V2.glb'))
bpy.context.view_layer.update()
parts = {o.name[:2]:o for o in bpy.context.scene.objects if o.type=='MESH'}
cache = {}


def tree(k):
    if k not in cache:
        obj=parts[k]
        cache[k] = BVHTree.FromPolygons([obj.matrix_world@v.co for v in obj.data.vertices],
                                         [t.vertices[:] for t in obj.data.loop_triangles],
                                         all_triangles=True)
    return cache[k]


def mat(k,tri):
    mesh = parts[k].data
    return mesh.materials[mesh.loop_triangles[tri].material_index].name


def bounds(points):
    mm = np.array(points)*1000
    return [mm.min(0).round(2).tolist(),mm.max(0).round(2).tolist()]


findings = {}
for a,b in [('02','05'),('08','22'),('08','23'),('22','24'),('23','25'),
            ('11','24'),('11','25'),('11','26'),('11','22'),('11','23'),
            ('14','15'),('10','12'),('12','13'),('12','15'),('06','07'),
            ('16','20'),('17','21')]:
    hits = tree(a).overlap(tree(b))
    buckets = defaultdict(list)
    for x,y in hits:
        o = parts[b]
        tri = o.data.loop_triangles[y]
        buckets[mat(a,x)+' / '+mat(b,y)].append(o.matrix_world@tri.center)
    key = a+'-'+b
    findings[key]={'contacts':len(hits),'regions':{k:bounds(v) for k,v in buckets.items()}}
    print(key,len(hits),findings[key]['regions'] if key=='02-05' else '')
for k in ('20','21'):
    o=parts[k]
    verts=[o.matrix_world@v.co for v in o.data.vertices]
    findings[k] = {label:round(1000*min(p.z for p in verts if test(p)),4)
                   for label,test in [('heel_mm',lambda p:p.y>0),('sole_mm',lambda p:p.y<-.075)]}
    print(k,findings[k])
review = here.parents[2]/'Review'/'NineTail'/'V2'
review.mkdir(parents=True,exist_ok=True)
(review/'fit.json').write_text(json.dumps(findings,indent=2)+'\n',encoding='utf8')
for pair in ('02-05','11-22','11-23','11-24','11-25','11-26','14-15'):
    assert not findings[pair]['contacts'], (pair,findings[pair])
for pair in ('08-22','08-23','22-24','23-25','10-12','12-13','12-15','06-07'):
    assert findings[pair]['contacts'], f'Missing connection {pair}'
for shoe in ('20','21'):
    assert all(abs(z)<.1 for z in findings[shoe].values()), (shoe,findings[shoe])
