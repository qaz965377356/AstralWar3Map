"""Reimport only the shipping asset and inspect the actual skinned result in Blender."""
from pathlib import Path
import bpy
import json
import math
import numpy as np
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
import sys
vesper="--vespers" in sys.argv
dest = root / ("Review/Refit/Vesper" if vesper else "Review/Scarlet")
dest.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = 30
bpy.ops.import_scene.gltf(filepath=str(root / "Game/Assets" / ("ScarletVesper.glb" if vesper else "Scarlet.glb")))
rig, = [o for o in scene.objects if o.type == "ARMATURE"]
mesh, = [o for o in scene.objects if o.type == "MESH"]
assert len(rig.data.bones) == 28 and len(mesh.data.materials) == (8 if vesper else 5)
if vesper:
    assert {'PorcelainScarlet','IrisScarlet','HairScarlet','LashScarlet','Brocade'} <= set(mesh.data.materials.keys())
    assert len(mesh.data.uv_layers)==2
assert mesh.data.uv_layers and all(abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in mesh.data.vertices)
actions = {a.name.split("_")[0]: a for a in bpy.data.actions}
for t in rig.animation_data.nla_tracks:
    t.mute = True
print("actions", list(actions))
assert set(actions) == {"Hover", "Glide", "Lance", "Rose", "Cast", "Dive", "Fall"}
textures = {i.name:list(i.size) for i in bpy.data.images if i.packed_file}
assert len(textures) == 2
if vesper:
    assert [512,512] in textures.values()
report = dict(textures=textures, bones=len(rig.data.bones), vertices=len(mesh.data.vertices), clips={})


def pose(name, u):
    a = actions[name]
    rig.animation_data.action = a
    start, end = a.frame_range
    f = start + (end - start) * u
    scene.frame_set(int(f), subframe=f % 1)
    bpy.context.view_layer.update()


for name in actions:
    samples = []
    for u in np.linspace(0, 1, 41):
        pose(name, float(u))
        ob = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        xyz = np.empty(len(ob.data.vertices)*3, np.float32)
        ob.data.vertices.foreach_get("co",xyz)
        xyz = xyz.reshape(-1,3) @ np.array(ob.matrix_world.to_3x3()).T + np.array(ob.matrix_world.translation)
        assert np.isfinite(xyz).all() and np.max(np.abs(xyz)) < 4
        samples.append(xyz)
    points = np.array(samples)
    seam = float(np.linalg.norm(points[-1] - points[0], axis=1).max())
    movement = float(np.linalg.norm(np.diff(points, axis=0),axis=2).max())
    if name in ("Hover", "Glide"):
        assert seam < .001 and points[:,:,2].min() > 0
    report["clips"][name] = dict(span=round(float(actions[name].frame_range[1])/30,4),
        zRange=[round(points[:,:,2].min(),4), round(points[:,:,2].max(),4)],
        maxStep=round(movement,5), loopGap=round(seam,6))
print(json.dumps(report))
(dest / "readback.json").write_text(json.dumps(report, indent=2), encoding="utf8")
scene.render.engine = "CYCLES"
scene.cycles.samples = 6
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = True
scene.render.resolution_percentage = 100
scene.render.resolution_x = 600
scene.render.resolution_y = 600
scene.view_settings.view_transform = 'Standard'
scene.world = bpy.data.worlds.new("Neutral")
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (.43, .47, .58, 1)
bg.inputs[1].default_value = .62
bpy.ops.object.light_add(type="AREA",location=(-3,-4,6))
key = bpy.context.object
key.data.energy = 370
key.data.shape = "DISK"
key.data.size = 5
key.rotation_euler = (Vector((0,0,1.25)) - key.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add()
cam = scene.camera = bpy.context.object
cam.data.type = "ORTHO"
for tag, clip, u, az, el, span, h in [
    ("Front","Hover",0,0,0,3.32,1.47),("Back","Hover",0,180,0,3.32,1.47),
    ("Side","Hover",.25,90,0,3.1,1.34),("Face","Hover",.5,16,0,1.19,2.1),
    ("Court","Glide",.5,14,53,4.4,1.2),("Lance","Lance",.46,32,10,3.6,1.42),
    ("Cast","Cast",.56,0,10,3.6,1.36),("Dive","Dive",.48,25,14,3.6,1.35)]:
    pose(clip,u)
    a, b = math.radians(az), math.radians(el)
    look = Vector((0,0,h))
    cam.location = look + Vector((math.sin(a)*math.cos(b),-math.cos(a)*math.cos(b),math.sin(b)))*7
    cam.rotation_euler = (look - cam.location).to_track_quat("-Z","Y").to_euler()
    cam.data.ortho_scale = span
    scene.render.filepath = str(dest / (tag+".png"))
    bpy.ops.render.render(write_still=True)
