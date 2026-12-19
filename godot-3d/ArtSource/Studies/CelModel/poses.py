"""A static combat-camera study, using actual skeletal keys with no hit effects.

Each 480 x 448 PNG is a 1:1 render region of the same 1440 x 810 camera.
The character is not rescaled per pose or per hero. No engine, pose blending,
gameplay offsets, spring-bone simulation or extra equipment effects.
"""
from pathlib import Path
import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector, Matrix, Euler
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0,str(Path(__file__).resolve().parent))
from portraits import load, shaded_material
from inspect_assets import OUTPUT, CASES

POSES = {'Idle': .17, 'Run': .16, 'Guard': .52, 'Slash2': .39}
# These angles are posing exercises, not production defaults. Use the same
# standing frame for each variant. Redwing intentionally includes a failure.
TEST_POSES = {
    'Redwing': {
        'Study': [('Hair',(13,3,0)),('Ends',(15,3,0))],
        'Extreme': [('Hair',(24,6,0)),('Ends',(35,1,0))]},
    'NineTail': {
        'Study': [('Tail01',(19,0,0)),('Tail02',(18,0,0)),
                  ('Tail03',(28,0,0)),('Tail04',(12,0,0))],
        'Extreme': [('Tail01',(26,-7,0)),('Tail02',(29,0,0)),
                    ('Tail03',(27,-3,0)),('Tail04',(15,0,0))]},
    'CenJi': {
        'Study': [('TrainL',(24,0,0)),('TrainR',(24,0,0)),
                  ('HemL',(13,0,0)),('HemR',(13,0,0))],
        'Extreme': [('TrainL',(32,0,0)),('TrainR',(32,0,0)),
                    ('HemL',(19,0,0)),('HemR',(19,0,0))]},
}
WIDTH, HEIGHT = 1440, 810
X0, Y0, W, H = 288, 106, 480, 448


def set_view(scene, cam):
    # Equivalent to the stationary diagonal arena opening, after settling.
    # Undo the hero yaw by orbiting the camera rather than changing the rig.
    # Godot (X,Y,Z) -> Blender (X,-Z,Y).
    axis = Matrix.Rotation(-math.atan2(.8, -.6), 3, 'Z')
    target = axis @ Vector((3.64*.425, 2.73*.425, .91))
    distance = max(.785, .49 + max(3.64*.69, 2.73)*.112)
    cam.location = target + (axis @ Vector((0, -10.88, 8.74)))*distance
    q = (target-cam.location).to_track_quat('-Z', 'Y')
    cam.rotation_euler = q.to_euler()
    cam.data.type = 'PERSP'
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 36
    cam.data.lens = 18 / math.tan(math.radians(19))
    r = scene.render
    r.resolution_x, r.resolution_y = WIDTH, HEIGHT
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (X0+.1)/WIDTH, (X0+W+.1)/WIDTH
    r.border_min_y, r.border_max_y = (Y0+.1)/HEIGHT, (Y0+H+.1)/HEIGHT
    bpy.context.view_layer.update()
    return q @ Vector((-.48,.66,.59)).normalized()


def bounds(scene, cam, obj):
    proxy = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = proxy.to_mesh()
    try:
        coords = np.empty((len(mesh.vertices),3), np.float32)
        mesh.vertices.foreach_get('co',coords.ravel())
        matrix = np.asarray(cam.matrix_world.inverted() @ proxy.matrix_world)
        view = coords@matrix[:3,:3].T + matrix[:3,3]
        xy = view[:,:2] * (-.5 * HEIGHT / math.tan(math.radians(19)) / view[:,2:])
        xy += (WIDTH/2-X0, HEIGHT/2-Y0)
        point = world_to_camera_view(scene,cam,proxy.matrix_world @ mesh.vertices[0].co)
        assert np.max(np.abs(xy[0]-[point.x*WIDTH-X0,point.y*HEIGHT-Y0]))<.02
        lo, hi = xy.min(0), xy.max(0)
        return dict(width=round(hi[0]-lo[0],1), height=round(hi[1]-lo[1],1),
                    margin=round(min(*lo,W-hi[0],H-hi[1]),1))
    finally:
        proxy.to_mesh_clear()

def offset_chains(rig, controls):
    for name, angles in controls:
        b = rig.pose.bones[name]
        pivot = b.matrix.translation.copy()
        rotation = Euler([math.radians(i) for i in angles]).to_matrix().to_4x4()
        b.matrix = Matrix.Translation(pivot) @ rotation @ Matrix.Translation(-pivot) @ b.matrix
        bpy.context.view_layer.update()


def poses(name):
    sc, obj, cam = load(name, WIDTH)
    light = set_view(sc, cam)
    rig = obj.parent
    rig.data.pose_position = 'POSE'
    rig.animation_data_create()
    for track in rig.animation_data.nla_tracks:
        track.mute=True
    for mat in obj.data.materials:
        shaded_material(mat, CASES[name][1], False).default_value=light
    ink = bpy.data.materials.new('Paper silhouette')
    ink.use_nodes = True
    nodes = ink.node_tree.nodes
    em = nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = (.78,.82,.93,1.)
    ink.node_tree.links.new(em.outputs[0],next(n for n in nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    rows = {}
    def capture(clip,u):
        extent = bounds(sc,cam,obj)
        if extent['margin'] < 0:
            raise ValueError(f'Crop would cut off {name} {clip}: {extent}')
        rows[clip]=dict(key_fraction=u,**extent)
        for layer,material in (('paint',None),('silhouette',ink)):
            bpy.context.view_layer.material_override = material
            sc.render.filepath = str(OUTPUT/f'{name}-{clip}-{layer}.png')
            bpy.ops.render.render(write_still=True)
    for clip,u in POSES.items():
        action = bpy.data.actions[f'{clip}_{name}']
        rig.animation_data.action = action
        start,end=action.frame_range
        f = start + u*(end-start)
        sc.frame_set(math.floor(f), subframe=f-math.floor(f))
        bpy.context.view_layer.update()
        if clip == 'Idle':
            neutral = {bone.name:bone.matrix_basis.copy() for bone in rig.pose.bones}
            fixed = {bone.name:bone.matrix.copy() for bone in rig.pose.bones
                     if bone.name.startswith(('Foot','Hand','Head','Hips'))}
        capture(clip,u)
    rig.animation_data_clear()
    for variant, controls in TEST_POSES[name].items():
        for bone in rig.pose.bones:
            bone.matrix_basis=neutral[bone.name]
        bpy.context.view_layer.update()
        offset_chains(rig, controls)
        for key, baseline in fixed.items():
            if not np.allclose(np.array(rig.pose.bones[key].matrix), np.array(baseline), atol=1e-5):
                raise ValueError(f'Unexpected movement of {key}')
        capture(variant,POSES['Idle'])
        rows[variant]['pose_offsets_xyz_degrees']=controls
    return rows


if __name__ == '__main__':
    OUTPUT.mkdir(parents=True,exist_ok=True)
    rows={name:poses(name) for name in CASES}
    (OUTPUT/'framing.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    print('FRAMING',rows)
