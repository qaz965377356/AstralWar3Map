"""Blender 3.4.1 background worker. Called only by import_d7rs_shunguang.py."""
import sys

import bmesh
import bpy
import numpy as np


def reduce_part(data, limit):
    # MDX duplicates vertices at UV and normal seams. Keep UVs on loops so a
    # geometric edge can collapse on both sides of a seam at once.
    mesh = bpy.data.meshes.new("surface")
    mesh.from_pydata(data[:, :3].tolist(), [], np.arange(len(data)).reshape(-1, 3).tolist())
    mesh.uv_layers.new().data.foreach_set("uv", data[:, 3:5].astype("f").ravel())
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0002)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new("part", mesh)
    bpy.context.collection.objects.link(obj)
    dec = obj.modifiers.new("collapse", "DECIMATE")
    dec.ratio = min(1., limit / len(mesh.polygons))
    dec.use_collapse_triangulate = True
    deps = bpy.context.evaluated_depsgraph_get()
    out = obj.evaluated_get(deps).data
    out.calc_loop_triangles()
    corners = [i for tri in out.loop_triangles for i in tri.loops]
    uv = out.uv_layers.active.data
    result = np.array([(*out.vertices[out.loops[i].vertex_index].co, *uv[i].uv)
                       for i in corners], dtype="f")
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    return result


if __name__ == "__main__":
    src, dest = sys.argv[-2:]
    with np.load(src) as parts:
        np.savez(dest, **{k: reduce_part(parts[k], int(k.split("_")[-1])) for k in parts.files})
