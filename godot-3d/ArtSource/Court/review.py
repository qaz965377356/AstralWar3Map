"""Reimport the actual battle GLBs; audit 9 clips (seam, slip, ground, tris), bake icons, plates & MP4s."""
import bpy, sys, json
import numpy as np
from pathlib import Path
from mathutils import Vector as V
from math import radians, sin, cos

base = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(base / 'ArtSource/Motion'),
    str(base / 'ArtSource/Court'),
    str(base / 'ArtSource/NineTail/Battle'),
]

from retarget import FPS, CLIP_FRAMES, LOOP_CLIPS, VELOCITY, ease, rot
from choreography import P as CENJI_P, SOLE as CENJI_SOLE, TOE_OUT as CENJI_TOE, WALK_FLAT as C_WF, WALK_OFF as C_WO, RUN_CONTACT as C_RC
from movement import R as RED_P, SOLE as RED_SOLE, TOE_OUT as RED_TOE, WALK_FLAT as R_WF, WALK_OFF as R_WO, RUN_CONTACT as R_RC
from rig import N as NINE_P, SOLE as NINE_SOLE, TOE_OUT as NINE_TOE, WALK_FLAT as N_WF, WALK_OFF as N_WO, RUN_CONTACT as N_RC

out_court = base / 'Review/Court'
out_motion = base / 'Review/Motion'
out_nine = base / 'Review/NineTail/Battle'
for d in (out_court, out_motion, out_nine):
    d.mkdir(parents=True, exist_ok=True)
assets = base / 'Game/Assets'

HERO_META = {
    'CenJi': (CENJI_P, CENJI_SOLE, CENJI_TOE, C_WF, C_WO, C_RC, 1.707, 0.425, '岑霁 · 朱伞'),
    'Redwing': (RED_P, RED_SOLE, RED_TOE, R_WF, R_WO, R_RC, 1.665, 0.395, '赤蝶刀使 · 长刀'),
    'NineTail': (NINE_P, NINE_SOLE, NINE_TOE, N_WF, N_WO, N_RC, 1.745, 0.505, '九尾狐仙 · 灵袖'),
}


def support(name, rig, clip, i, n, contacts):
    """Remove designed travel from exported foot support contact markers."""
    pts, sole_map, toe_out_map, wflat, woff, rcontact, *_ = HERO_META[name]
    drift = 0.0
    for side, offset in [('L', 0), ('R', n // 2)]:
        tick = (i + offset) % n
        phase = tick / n
        key = 'Foot' + side
        bone = rig.pose.bones[key]
        world = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
        ankle = pts[key]
        if clip == 'Run':
            if phase > rcontact * 0.62:
                continue
            markers = [('ankle', ankle)]
        else:
            if phase > woff:
                continue
            heel, toe = sole_map[side]
            undo = toe_out_map[side]
            markers = [
                (y, ankle + rot(z=undo) @ V((0, y, -ankle.z)))
                for y, active in [(heel, phase <= wflat[1]), (toe, phase >= wflat[0])]
                if active
            ]
        for mkey, p in markers:
            point = world @ p
            point.y -= VELOCITY[clip] * tick / FPS
            origin = contacts.setdefault((side, mkey), point)
            drift = max(drift, (origin - point).length)
    return drift


def _load_clean_scene():
    bpy.ops.wm.open_mainfile(filepath=str(base / 'ArtSource/Motion/CenJi.Motion.blend'))
    scene = bpy.context.scene
    for o in list(scene.objects):
        if o.type in ('MESH', 'ARMATURE') and o.name != 'Studio floor':
            bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    scene.render.fps = FPS
    return scene


def _map_clips(actions):
    clips = {}
    for k in CLIP_FRAMES:
        # Match exact name first, then substring (handling Slash1 vs Slash).
        exact = [a for a in actions if a.name == k]
        if exact:
            clips[k] = exact[0]
        else:
            cands = [a for a in actions if a.name.lower().endswith(k.lower()) or k.lower() in a.name.lower()]
            if cands:
                clips[k] = sorted(cands, key=lambda a: len(a.name))[0]
    return clips


def _build_floor_marks(scene):
    verts, faces = [], []

    def quad(pts):
        j = len(verts)
        verts.extend((x, y, -0.0007) for x, y in pts)
        faces.append(tuple(range(j, len(verts))))

    for s in (-1, 1):
        for x in (0.915, 0.935):
            x *= s
            quad([(x, -18), (x + 0.006, -18), (x + 0.006, 5), (x, 5)])
        for i in range(-16, 5):
            x = 0.925 * s
            quad([(x - 0.045, i), (x, i - 0.11), (x + 0.045, i), (x, i + 0.11)])
            for j in range(1, 5):
                y = i + j / 5.0
                quad([(x - 0.022, y - 0.004), (x + 0.022, y - 0.004), (x + 0.022, y + 0.004), (x - 0.022, y + 0.004)])
    mesh = bpy.data.meshes.new('Footwork marks')
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new('Footwork marks', mesh)
    scene.collection.objects.link(obj)
    mat = bpy.data.materials.new('Inlay')
    mat.diffuse_color = (0.81, 0.57, 0.31, 1.0)
    mesh.materials.append(mat)
    return obj


def _look(cam, p, q):
    cam.location = p
    cam.rotation_euler = (V(q) - V(p)).to_track_quat('-Z', 'Y').to_euler()


def _make_label(scene, cam, text, pos, size, color):
    mat = bpy.data.materials.new('Lbl_' + text[:12])
    mat.use_nodes = True
    tree = mat.node_tree
    em = tree.nodes.new('ShaderNodeEmission')
    em.inputs[0].default_value = (*color, 1.0)
    em.inputs[1].default_value = 2.4
    tree.links.new(em.outputs[0], tree.nodes['Material Output'].inputs[0])
    cu = bpy.data.curves.new('Lbl_' + text[:12], 'FONT')
    cu.body = text
    cu.size = size
    cu.align_x = 'LEFT'
    cu.materials.append(mat)
    obj = bpy.data.objects.new('Lbl_' + text[:12], cu)
    scene.collection.objects.link(obj)
    obj.parent = cam
    obj.location = (*pos, -1.0)
    obj.visible_shadow = False
    obj.visible_diffuse = False
    obj.visible_glossy = False
    return obj


def render_demo_mp4(name):
    """Render continuous 9-action showcase MP4 (Idle->Walk->Run->Dodge->Guard->Slash1~4)."""
    scene = _load_clean_scene()
    bpy.ops.import_scene.gltf(filepath=str(assets / (name + 'Battle.glb')))
    rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    for tr in rig.animation_data.nla_tracks:
        tr.mute = True
    clips = _map_clips(list(bpy.data.actions))
    ground = _build_floor_marks(scene)
    cam = scene.camera
    cam.data.type = 'ORTHO'
    scene.render.resolution_x = 768
    scene.render.resolution_y = 432
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 3
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False
    if scene.world and scene.world.node_tree:
        bg = scene.world.node_tree.nodes.get('Background')
        if bg:
            bg.inputs[0].default_value = (0.24, 0.21, 0.29, 1.0)

    rig.animation_data.action = None
    track = rig.animation_data.nla_tracks.new()

    # Compact, readable multi-angle sequence covering all 9 clips (~272 frames / ~9.1s at 30fps)
    shots = [
        ('Idle',   1, 36, (-14, 14),  3.25),
        ('Walk',   2, 56, (52, -52),  3.45),
        ('Run',    2, 40, (-36, -68), 3.60),
        ('Dodge',  1, 22, (-18, 12),  3.75),
        ('Guard',  1, 32, (24, -18),  3.35),
        ('Slash1', 1, 18, (-28, -16), 3.55),
        ('Slash2', 1, 18, (-16, 18),  3.55),
        ('Slash3', 1, 20, (18, -24),  3.65),
        ('Slash4', 1, 24, (-30, 26),  3.75),
    ]
    cur = 1
    for clip_name, repeat, count, angles, span in shots:
        act = clips[clip_name]
        # Give each shot its own clean NLA track with exact frame bounds so strips never collide!
        tr = rig.animation_data.nla_tracks.new()
        tr.name = f'Shot_{clip_name}'
        strip = tr.strips.new(clip_name, cur, act)
        strip.repeat = repeat
        strip.frame_end = cur + count - 0.01
        strip.extrapolation = 'NOTHING'
        lbl = _make_label(scene, cam, f'{name.upper()} / {clip_name.upper()}',
                          (-0.45 * span, 0.22 * span), 0.028 * span, (1.0, 0.85, 0.55))
        for frame, sz in [(0, 0.0), (cur, 1.0), (cur + count, 0.0)]:
            lbl.scale = (sz, sz, sz)
            lbl.keyframe_insert('scale', frame=frame)
        for fc in lbl.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

        for tick in range(count):
            f = cur + tick
            u = tick / max(1, count - 1)
            a = radians(angles[0] + (angles[1] - angles[0]) * ease(u))
            ground.location = (0.0, VELOCITY.get(clip_name, 0.0) * tick / FPS, 0.0)
            ground.keyframe_insert('location', frame=f)
            cam.data.ortho_scale = span
            cam.data.keyframe_insert('ortho_scale', frame=f)
            _look(cam, (8.0 * sin(a), -8.0 * cos(a), 2.25), (0.0, 0.0, 0.92))
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_euler', frame=f)
        cur += count

    scene.frame_start = 1
    scene.frame_end = cur - 1
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.ffmpeg.audio_codec = 'NONE'
    dest = out_nine / 'NineTail-Demo.mp4' if name == 'NineTail' else out_court / f'{name}-Demo.mp4'
    scene.render.filepath = str(dest)
    scene.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
    print('RENDERED MP4', dest, flush=True)


def render_compare_mp4(name):
    """Side-by-side before/after comparison MP4 when Dist/prev_baseline/{name}Battle.glb exists."""
    prev_glb = base / 'Dist/prev_baseline' / f'{name}Battle.glb'
    if not prev_glb.is_file():
        return
    scene = _load_clean_scene()
    bpy.ops.import_scene.gltf(filepath=str(prev_glb))
    old_rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    old_acts = {a.name: a for a in bpy.data.actions}

    before_objs = set(scene.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.gltf(filepath=str(assets / f'{name}Battle.glb'))
    new_rig = next(o for o in scene.objects if o.type == 'ARMATURE' and o not in before_objs)
    new_acts = {a.name: a for a in bpy.data.actions if a not in before_acts}

    def pick(amap, key):
        for k, a in amap.items():
            if k == key or key.lower() in k.lower():
                return a
        return next(iter(amap.values()))

    cam = scene.camera
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 3.85
    _look(cam, (0.0, -9.0, 2.2), (0.0, 0.0, 0.96))
    scene.render.resolution_x = 800
    scene.render.resolution_y = 450
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 3
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False

    _make_label(scene, cam, 'OLD / LINEAR', (-1.52, 0.88), 0.095, (0.85, 0.78, 0.82))
    _make_label(scene, cam, 'NEW / CC0 + 4-COMBO', (0.18, 0.88), 0.095, (1.0, 0.72, 0.32))

    # Synchronized comparison: Walk (56f) -> Run (40f) -> Slash 4-hit combo (80f) = 176f
    for actor, amap, side, is_new in [(old_rig, old_acts, -1, False), (new_rig, new_acts, 1, True)]:
        actor.animation_data_clear()
        ad = actor.animation_data_create()
        actor.location.x = side * 0.92
        actor.rotation_mode = 'XYZ'

        def add_seg(seg_name, act, start_f, length_f, rep=1.0):
            tr = ad.nla_tracks.new()
            tr.name = seg_name
            st = tr.strips.new(seg_name, start_f, act)
            st.repeat = rep
            st.frame_end = start_f + length_f - 0.01
            st.extrapolation = 'NOTHING'

        add_seg('Walk', pick(amap, 'Walk'), 1, 56, 3.0)
        add_seg('Run', pick(amap, 'Run'), 57, 40, 3.0)
        if is_new:
            add_seg('S1', pick(amap, 'Slash1'), 97, 18)
            add_seg('S2', pick(amap, 'Slash2'), 115, 18)
            add_seg('S3', pick(amap, 'Slash3'), 133, 20)
            add_seg('S4', pick(amap, 'Slash4'), 153, 24)
        else:
            add_seg('Slash', pick(amap, 'Slash'), 97, 80, 8.0)
        # Show side-3/4 during Walk/Run and front-3/4 during Combo
        for frame, yaw in [(1, -58), (57, 46), (97, -24)]:
            actor.rotation_euler.z = radians(yaw)
            actor.keyframe_insert('rotation_euler', frame=frame)
        for fc in actor.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

    scene.frame_start = 1
    scene.frame_end = 176
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.ffmpeg.audio_codec = 'NONE'
    dest = (out_motion / f'{name}-BeforeAfter.mp4') if name == 'CenJi' else (out_court / f'{name}-BeforeAfter.mp4')
    scene.render.filepath = str(dest)
    scene.render.use_file_extension = True
    bpy.ops.render.render(animation=True)
    print('RENDERED COMPARE', dest, flush=True)


def check(name, do_render=True, do_video=True):
    scene = _load_clean_scene()
    bpy.ops.import_scene.gltf(filepath=str(assets / (name + 'Battle.glb')))
    rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    body = next(o for o in scene.objects if o.type == 'MESH' and o.name != 'Studio floor')
    for track in rig.animation_data.nla_tracks:
        track.mute = True

    clips = _map_clips(list(bpy.data.actions))
    assert set(clips.keys()) == set(CLIP_FRAMES.keys()), (name, set(clips.keys()))

    def sample(clip, i):
        rig.animation_data.action = clips[clip]
        scene.frame_set(int(clips[clip].frame_range[0]) + i)

    body.data.calc_loop_triangles()
    tri_count = len(body.data.loop_triangles)
    joint_count = len(rig.data.bones)
    if name == 'NineTail':
        assert tri_count <= 220000, f'NineTail triangle budget exceeded: {tri_count}'

    report = {
        'hero': name,
        'triangles': tri_count,
        'joints': joint_count,
        'clips': {},
    }
    coords = np.empty((len(body.data.vertices), 3), dtype=np.float32)

    for k, action in clips.items():
        n = round(action.frame_range[1] - action.frame_range[0])
        assert n == CLIP_FRAMES[k], (name, k, n, CLIP_FRAMES[k])
        lowest = 1.0
        drift = 0.0
        contacts = {}
        for i in range(n + 1):
            sample(k, i)
            if k in VELOCITY:
                drift = max(drift, support(name, rig, k, i, n, contacts))
            mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            mesh.vertices.foreach_get('co', coords.ravel())
            assert np.isfinite(coords).all(), (name, k, i)
            lowest = min(lowest, float(coords[:, 2].min()))
            if i == 0:
                first = coords.copy()
        delta = float(abs(first - coords).max())
        if k in LOOP_CLIPS:
            assert delta < 0.0005, (name, k, 'loop seam', delta)
        entry = {'intervals': n, 'min_z': round(lowest, 5), 'seam_max': round(delta, 7)}
        if k in VELOCITY:
            entry['support_mm'] = round(drift * 1000.0, 4)
            limit = 0.025 if k == 'Walk' else 0.045
            assert len(contacts) == (2 if k == 'Run' else 4), (name, k, contacts.keys())
            assert drift <= limit, (name, k, 'foot slip m', drift)
        assert lowest > -0.015, (name, k, 'floor penetration m', lowest)
        report['clips'][k] = entry

    print('REVIEW', name, f'tris={tri_count} joints={joint_count}',
          {k: (v.get('support_mm', '-'), v['min_z'], v['seam_max']) for k, v in report['clips'].items()},
          flush=True)
    (out_court / (name + '.json')).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if name == 'NineTail':
        (out_nine / 'audit.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')

    if not do_render:
        return

    _, _, _, _, _, _, icon_z, icon_scale, _ = HERO_META[name]
    cam = scene.camera

    def shot(path, w, h, scale, z, samples, cam_pos=None, aim=None):
        scene.render.resolution_x = w
        scene.render.resolution_y = h
        scene.render.resolution_percentage = 100
        cam.data.type = 'ORTHO'
        cam.data.ortho_scale = scale
        _look(cam, cam_pos or (0, -6, z + 0.1), aim or (0, 0, z))
        scene.cycles.samples = samples
        scene.cycles.max_bounces = 3
        scene.cycles.use_denoising = True
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    # 1) Portrait Icon (24 samples eliminates Cycles denoiser face mottling)
    sample('Idle', 0)
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    shot(assets / (name + 'Icon.png'), 288, 288, icon_scale, icon_z, 24)

    # 2) Multi-angle core pose plate (Front Idle, Rear Idle, Walk Side, Run Side, Guard, Slash4)
    scene.render.film_transparent = False
    floor = bpy.data.objects.get('Studio floor')

    def render_plate(dest_path, poses, span=8.4, w=2048, h=580, overhead=False):
        clones = []
        n_p = len(poses)
        step = span / n_p
        for j, (clip, i, yaw) in enumerate(poses):
            sample(clip, i)
            mesh = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            o = bpy.data.objects.new(f'{clip}_{j}', mesh)
            scene.collection.objects.link(o)
            o.location.x = (j - (n_p - 1) * 0.5) * step
            o.rotation_euler.z = radians(yaw)
            clones.append(o)
        body.hide_render = True
        if overhead:
            shot(dest_path, w, h, span + 0.8, 0.95, 6, cam_pos=(0, -8.5, 11.6), aim=(0, 0, 0.72))
        else:
            shot(dest_path, w, h, span + 0.3, 0.96, 6)
        body.hide_render = False
        for o in clones:
            m = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(m)

    render_plate(
        out_court / f'{name}.png',
        [('Idle', 0, 0), ('Idle', 0, 172), ('Walk', 7, -65), ('Run', 5, 58), ('Guard', 8, 22), ('Slash4', 11, -26)],
        span=10.4, w=2200, h=580,
    )
    # 3) 4-hit Combo Plate (Slash1, Slash2, Slash3, Slash4 at peak strike frames)
    combo_dest = out_nine / 'Combo.png' if name == 'NineTail' else out_court / f'{name}-Combo.png'
    render_plate(
        combo_dest,
        [('Slash1', 7, -28), ('Slash2', 7, 22), ('Slash3', 8, -18), ('Slash4', 11, -30)],
        span=8.4, w=1960, h=580,
    )
    # 4) Combat overhead view
    over_dest = out_nine / 'Overhead.png' if name == 'NineTail' else out_court / f'{name}-Overhead.png'
    render_plate(
        over_dest,
        [('Idle', 0, 16), ('Run', 5, 48), ('Dodge', 7, -16), ('Slash4', 11, -24)],
        span=7.8, w=1680, h=640, overhead=True,
    )

    if do_video:
        render_demo_mp4(name)
        render_compare_mp4(name)


raw_args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
do_render = '--check' not in raw_args
do_video = '--no-video' not in raw_args and do_render
names = [a for a in raw_args if not a.startswith('--')] or ['CenJi', 'Redwing', 'NineTail']
for hero_name in names:
    assert hero_name in HERO_META, f'Unknown hero: {hero_name}'
    check(hero_name, do_render=do_render, do_video=do_video)
