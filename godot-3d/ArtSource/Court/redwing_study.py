"""Build an editable full-detail Redwing replay from the shipped GLB in Blender 5.2."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from redwing_timing import CUT_TICKS

ROOT = Path(__file__).resolve().parents[2]
COMBAT = '--combat' in sys.argv
OUT = ROOT / 'Dist' / ('Redwing-Tempo/Redwing-Tempo.blend' if COMBAT else 'Redwing-Cadence.blend')


def build():
    if not bpy.app.background:
        raise RuntimeError('Use a separate background Blender process for the study.')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = '赤蝶刀使 · 俯视战斗' if COMBAT else '赤蝶刀使 · 四连斩'
    scene.render.fps = 30
    scene.render.fps_base = 1
    scene.unit_settings.system = 'METRIC'
    bpy.ops.import_scene.gltf(filepath=str(ROOT / 'Game/Assets/RedwingBattle.glb'))
    rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    rig.name = 'Redwing'
    bpy.ops.object.select_all(action='DESELECT')
    hidden = scene.objects['RedwingBattle' if COMBAT else 'RedwingField']
    hidden.hide_set(True)
    hidden.hide_render = True
    if COMBAT:
        # Keep keys at the source frame numbers. Scale only the NLA strips.
        scene.render.fps = 60
    rig.data.display_type = 'STICK'
    bpy.context.view_layer.objects.active = rig
    # Keep all nine imported actions, including those outside the review strip.
    for action in bpy.data.actions:
        action.use_fake_user = True
    ad = rig.animation_data
    ad.action = None
    for track in list(ad.nla_tracks):
        ad.nla_tracks.remove(track)
    ad.use_nla = True
    track = ad.nla_tracks.new()
    track.name = '赤蝶 · 四连斩'
    start = 1
    for i, name in enumerate(('压身拔刀', '换步斜切', '低位回斩', '下劈收鞘'), 1):
        action = bpy.data.actions[f'Slash{i}']
        strip = track.strips.new(name, start, action)
        strip.name = name
        strip.action_slot = action.slots[0]
        if COMBAT:
            strip.scale = CUT_TICKS / (action.frame_range[1] - action.frame_range[0])
        strip.extrapolation = 'NOTHING'
        strip.blend_type = 'REPLACE'
        scene.timeline_markers.new(name, frame=start)
        start = round(strip.frame_end)
    assert start == (1 + 4 * CUT_TICKS if COMBAT else 81)
    scene.frame_start = 1
    scene.frame_end = start - 1 if COMBAT else start
    scene.frame_set(1)
    # A movable viewport with a quiet background. Press space to play,
    # or enable overlays to work with the skeleton.
    target = Vector((-0.08, 0, 1.07))
    direction = Vector((2.1, 7.5, -2.2)).to_track_quat('-Z', 'Y')
    if COMBAT:
        direction = Vector((0, -8.9, -11.6)).to_track_quat('-Z', 'Y')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != 'VIEW_3D':
                continue
            view = area.spaces.active
            view.overlay.show_overlays = False
            view.shading.type = 'MATERIAL'
            view.shading.studio_light = 'studio.exr'
            view.shading.studiolight_background_alpha = 0.0
            view.region_3d.view_perspective = 'ORTHO'
            view.region_3d.view_rotation = direction
            view.region_3d.view_location = target
            view.region_3d.view_distance = 3.65
    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT), compress=True)


if __name__ == '__main__':
    build()
