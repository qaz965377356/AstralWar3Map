"""Reimport the actual battle GLBs; audit 9 clips (seam, slip, ground, tris), bake icons, plates & MP4s."""
import bpy, sys, json
import numpy as np
from pathlib import Path
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from math import radians, sin, cos

base = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(base / 'ArtSource/Motion'),
    str(base / 'ArtSource/Court'),
    str(base / 'ArtSource/NineTail/Battle'),
]

from retarget import FPS, CLIP_FRAMES, LOOP_CLIPS, VELOCITY, ease, rot
from choreography import P as CENJI_P, SOLE as CENJI_SOLE, TOE_OUT as CENJI_TOE, WALK_FLAT as C_WF, WALK_OFF as C_WO, RUN_CONTACT as C_RC
from movement import BLADE_TIP_REST, R as RED_P, SOLE as RED_SOLE, TOE_OUT as RED_TOE, WALK_FLAT as R_WF, WALK_OFF as R_WO, RUN_CONTACT as R_RC
from rig import N as NINE_P, SOLE as NINE_SOLE, TOE_OUT as NINE_TOE, WALK_FLAT as N_WF, WALK_OFF as N_WO, RUN_CONTACT as N_RC

def folder(key, default):
    path = next((s.split('=',1)[1] for s in sys.argv if s.startswith('--'+key+'=')), None)
    return Path(path).resolve() if path else default

review_root = folder('review-root', base/'Review')
out_court = review_root / 'Court'
out_motion = review_root / 'Motion'
out_nine = review_root / 'NineTail/Battle'
for d in (out_court, out_motion, out_nine):
    d.mkdir(parents=True, exist_ok=True)
assets = folder('assets', base / 'Game/Assets')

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
        heel, toe = sole_map[side]
        undo = toe_out_map[side]
        if clip == 'Run':
            if phase > rcontact:
                continue
            if name == 'CenJi':
                undo -= 3 if side == 'L' else -4
            # Follow the actual skinned forefoot through heel lift and toe-off.
            bone = rig.pose.bones['Toe' + side]
            world = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
            markers = [('ball', ankle + rot(z=undo) @ V((0, toe, -ankle.z)))]
        else:
            if phase > woff:
                continue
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


def _import_hero(name, field):
    """Keep one skinned sibling for Blender inspection, matching Arena.ShowDetail."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(assets / (name + 'Battle.glb')))
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o not in before]
    target = name + ('Field' if field else 'Battle')
    body = next(o for o in meshes if o.name.split('.')[0] == target)
    for obj in meshes:
        if obj != body:
            bpy.data.objects.remove(obj, do_unlink=True)
    return body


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


def _build_floor_marks(scene, width=.925):
    verts, faces = [], []

    def quad(pts):
        j = len(verts)
        verts.extend((x, y, -0.0007) for x, y in pts)
        faces.append(tuple(range(j, len(verts))))

    for s in (-1, 1):
        for x in (width - .01, width + .01):
            x *= s
            quad([(x, -18), (x + 0.006, -18), (x + 0.006, 5), (x, 5)])
        for i in range(-16, 5):
            x = width * s
            quad([(x - 0.045, i), (x, i - 0.11), (x + 0.045, i), (x, i + 0.11)])
            for j in range(1, 5):
                y = i + j / 5.0
                quad([(x - 0.022, y - 0.004), (x + 0.022, y - 0.004), (x + 0.022, y + 0.004), (x - 0.022, y + 0.004)])
    mesh = bpy.data.meshes.new('Footwork marks')
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new('Footwork marks', mesh)
    scene.collection.objects.link(obj)
    mat = bpy.data.materials.new('Inlay')
    mat.use_nodes = True
    gold = mat.node_tree.nodes.get('Principled BSDF')
    gold.inputs['Base Color'].default_value = (.72, .38, .08, 1)
    gold.inputs['Emission'].default_value = (.6, .28, .035, 1)
    gold.inputs['Emission Strength'].default_value = .9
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


def _video_sampling(scene):
    scene.cycles.samples = 8
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    if '--cycles-device' in sys.argv and 'OPTIX' in sys.argv:
        scene.cycles.device = 'GPU'
        scene.cycles.denoiser = 'OPTIX'


def render_demo_mp4(name):
    """Render continuous 9-action showcase MP4 (Idle->Walk->Run->Dodge->Guard->Slash1~4)."""
    scene = _load_clean_scene()
    _import_hero(name, True)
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
    _video_sampling(scene)
    scene.render.film_transparent = False
    if scene.world and scene.world.node_tree:
        bg = scene.world.node_tree.nodes.get('Background')
        if bg:
            bg.inputs[0].default_value = (0.24, 0.21, 0.29, 1.0)

    rig.animation_data.action = None
    # End yaw/width is the next segment's starting value. Ease in both
    # directions, with a continuous ruler underneath the two locomotion takes.
    shots = [
        ('Idle',   1,  12, 4.24),
        ('Walk',   2,  58, 4.34),
        ('Run',    2,  34, 4.55),
        ('Dodge',  1,  15, 4.62),
        ('Guard',  1, -10, 4.50),
        ('Slash1', 1, -22, 4.52),
        ('Slash2', 1,  -6, 4.57),
        ('Slash3', 1,  24, 4.80),
        ('Slash4', 1,  10, 4.83),
    ]
    cur, distance, yaw, width = 1, 0, -18, 4.24
    for clip_name, repeat, end_yaw, end_width in shots:
        count = CLIP_FRAMES[clip_name] * repeat
        act = clips[clip_name]
        tr = rig.animation_data.nla_tracks.new()
        tr.name = f'Shot_{clip_name}'
        strip = tr.strips.new(clip_name, cur, act)
        strip.repeat = repeat
        strip.extrapolation = 'HOLD_FORWARD'
        if cur > 1 and clip_name not in ('Slash2', 'Slash3', 'Slash4'):
            strip.blend_in = 3
        lbl = _make_label(scene, cam, f'{name.upper()} / {clip_name.upper()}',
                          (-0.456 * width, 0.224 * width), 0.026 * width, (1.0, 0.85, 0.55))
        for frame, sz in [(0, 0.0), (cur, 1.0), (cur + count, 0.0)]:
            lbl.scale = (sz, sz, sz)
            lbl.keyframe_insert('scale', frame=frame)
        for fc in lbl.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT'

        for tick in range(count):
            f = cur + tick
            u = tick / max(1, count - 1)
            a = radians(yaw + (end_yaw - yaw) * ease(u))
            ground.location = (0, distance, 0)
            distance += VELOCITY.get(clip_name, 0) / FPS
            ground.keyframe_insert('location', frame=f)
            cam.data.ortho_scale = width + (end_width - width) * ease(u)
            cam.data.keyframe_insert('ortho_scale', frame=f)
            _look(cam, (8.0 * sin(a), -8.0 * cos(a), 2.35), (0.0, 0.0, 1.02))
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_euler', frame=f)
        yaw, width = end_yaw, end_width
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
    _import_hero(name, True)
    new_rig = next(o for o in scene.objects if o.type == 'ARMATURE' and o not in before_objs)
    new_acts = {a.name: a for a in bpy.data.actions if a not in before_acts}

    def pick(amap, key):
        for k, a in amap.items():
            if k == key or key.lower() in k.lower():
                return a
        raise KeyError(f'Missing {key} in {list(amap)}')

    cam = scene.camera
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 4.90
    _look(cam, (0.0, -9.0, 2.8), (0.0, 0.0, 1.07))
    scene.render.resolution_x = 800
    scene.render.resolution_y = 450
    scene.render.resolution_percentage = 100
    _video_sampling(scene)
    scene.render.film_transparent = False

    _make_label(scene, cam, 'OLD / LINEAR', (-1.97, 1.12), 0.119, (0.85, 0.78, 0.82))
    _make_label(scene, cam, 'NEW / CC0 + 4-COMBO', (0.34, 1.12), 0.119, (1.0, 0.72, 0.32))

    # Synchronized comparison: Walk (56f) -> Run (40f) -> Slash 4-hit combo (80f) = 176f
    for actor, amap, side, is_new in [(old_rig, old_acts, -1, False), (new_rig, new_acts, 1, True)]:
        actor.animation_data_clear()
        ad = actor.animation_data_create()
        actor.location.x = side * 1.135
        actor.rotation_mode = 'XYZ'

        # Each lane follows the actor's facing. Major marks are one metre
        # apart, minor marks 20 cm. Both sides run at identical travel speeds.
        marks = _build_floor_marks(scene, .355)
        distance = 0
        for frame in range(1, 177):
            angle = radians(-50 if frame < 57 else 48 if frame < 97 else -24)
            marks.rotation_euler.z = angle
            marks.location = actor.location + V((-sin(angle), cos(angle), 0)) * distance
            marks.keyframe_insert('location', frame=frame)
            marks.keyframe_insert('rotation_euler', frame=frame)
            if frame < 97:
                distance += VELOCITY['Walk' if frame < 57 else 'Run'] / FPS

        def add_seg(seg_name, act, start_f, length_f):
            tr = ad.nla_tracks.new()
            tr.name = seg_name
            st = tr.strips.new(seg_name, start_f, act)
            # Preserve each source's native FPS, including the 26/18-frame baseline.
            st.repeat = length_f / (act.frame_range[1] - act.frame_range[0])
            st.extrapolation = 'NOTHING'

        add_seg('Walk', pick(amap, 'Walk'), 1, 56)
        add_seg('Run', pick(amap, 'Run'), 57, 40)
        if is_new:
            add_seg('S1', pick(amap, 'Slash1'), 97, 18)
            add_seg('S2', pick(amap, 'Slash2'), 115, 18)
            add_seg('S3', pick(amap, 'Slash3'), 133, 20)
            add_seg('S4', pick(amap, 'Slash4'), 153, 24)
        else:
            add_seg('Slash', pick(amap, 'Slash'), 97, 80)
        # Show side-3/4 during Walk/Run and front-3/4 during Combo
        for frame, yaw in [(1, -50), (57, 48), (97, -24)]:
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


def contact_surfaces(name, body):
    """Select disjoint triangle sets in bind space, excluding intentional grip/cuff contact."""
    mesh = body.data
    groups = [g.name for g in body.vertex_groups]
    labels = np.array([groups[max(v.groups, key=lambda g: g.weight).group] for v in mesh.vertices])
    _, y, z = np.array([v.co[:] for v in mesh.vertices]).T
    if name == 'CenJi':
        subject = (labels == 'Parasol') & (z < .925)
        obstacles = np.isin(labels, ['SkirtR', 'SkirtL', 'TrainR', 'TrainL', 'HemR', 'HemL',
                                    'ForeR', 'ArmR', 'Chest', 'Spine', 'Hair', 'Ends', 'Braid',
                                    'Tassel', 'Sleeve', 'ArmL', 'ForeL'])
    elif name == 'Redwing':
        subject = ((labels == 'Saya') if 'Saya' in groups else
                   (labels == 'HandL') & ((z < .92) | (y > .055)))
        obstacles = np.isin(labels, ['ThighL', 'ShinL', 'ThighR', 'ShinR', 'Spine', 'Hips',
                                    'Chest', 'SkirtF', 'SkirtB', 'SkirtR', 'SkirtL'])
    else:
        subject = np.isin(labels, ['SleeveL', 'SleeveEndL', 'SleeveR', 'SleeveEndR'])
        fingers = np.isin(labels, ['HandL', 'HandR']) & (z < .966)
        obstacles = fingers | np.isin(labels, ['Spine', 'Hips', 'Chest'])

    triangles = np.array([f.vertices[:] for f in mesh.loop_triangles])

    def surface(mask):
        faces = triangles[mask[triangles].all(axis=1)]
        assert len(faces), (name, 'empty contact surface')
        indices, dense = np.unique(faces, return_inverse=True)
        polygons = dense.reshape(-1, 3).tolist()
        return lambda coords: BVHTree.FromPolygons(coords[indices].tolist(), polygons, all_triangles=True)

    def contact(coords, strike=False):
        hits = subject_mesh(coords).overlap(obstacle_mesh(coords))
        if hits:
            return 'accessory', len(hits)
        if name == 'Redwing' and hair is not None:
            hits = subject_mesh(coords).overlap(hair(coords))
            if hits:
                return 'sheath and hair', len(hits)
        if strike and name == 'Redwing':
            torso = clothed_body(coords)
            for part, build in (('steel', steel), ('pommel', pommel)):
                hits = build(coords).overlap(torso)
                if hits:
                    return part, len(hits)
        return None

    subject_mesh, obstacle_mesh = surface(subject), surface(obstacles)
    if name == 'Redwing':
        # Skip the joint's grip region and the left-hand sheath around the blade.
        hair = surface(np.isin(labels,['Hair','Ends'])) if 'Saya' in groups else None
        steel = surface((labels == 'Blade') & (z < .91))
        pommel = surface((labels == 'Blade') & (z > 1.02))
        clothed_body = surface(~np.isin(labels, ['Blade', 'HandR', 'HandL', 'FistR', 'Saya']))
    return contact


def check_maps(name, body):
    """Validate image data after import, including the old all-white MR regression."""
    if name == 'CenJi':
        for source in ('HairNormal', 'BrocadeNormal'):
            im = bpy.data.images[source]
            assert im.colorspace_settings.name == 'Non-Color', source
            pixels = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(pixels)
            assert np.ptp(pixels[::4]) > .01 and pixels[2::4].min() > .9, source
        return
    fabric = 'nylon' if name == 'Redwing' else 'white_stocking'
    mat = body.data.materials[fabric]
    shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    split = shader.inputs['Roughness'].links[0]
    assert split.from_socket.name in ('G', 'Green'), (name, split.from_socket.name)
    im = split.from_node.inputs[0].links[0].from_node.image
    pixels = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(pixels)
    assert np.ptp(pixels[1::4]) > .01 and pixels[2::4].max() == 0, im.name


def check(name, field, do_render=True, do_video=True):
    scene = _load_clean_scene()
    body = _import_hero(name, field)
    check_maps(name, body)
    rig = next(o for o in scene.objects if o.type == 'ARMATURE')
    for track in rig.animation_data.nla_tracks:
        track.mute = True

    clips = _map_clips(list(bpy.data.actions))
    assert set(clips.keys()) == set(CLIP_FRAMES.keys()), (name, set(clips.keys()))

    def sample(clip, i):
        rig.animation_data.action = clips[clip]
        scene.frame_set(int(clips[clip].frame_range[0]) + i)

    body.data.calc_loop_triangles()
    contact = contact_surfaces(name, body)
    tri_count = len(body.data.loop_triangles)
    joint_count = len(rig.data.bones)
    if name == 'NineTail':
        assert tri_count <= 220000, f'NineTail triangle budget exceeded: {tri_count}'

    report = {
        'hero': name,
        'mesh': body.name,
        'triangles': tri_count,
        'joints': joint_count,
        'clips': {},
    }
    coords = np.empty((len(body.data.vertices), 3), dtype=np.float32)

    previous_cut = None
    ready = None
    for k, action in clips.items():
        n = round(action.frame_range[1] - action.frame_range[0])
        assert n == CLIP_FRAMES[k], (name, k, n, CLIP_FRAMES[k])
        lowest = 1.0
        drift = 0.0
        contacts = {}
        steps = {'L': [], 'R': []}
        max_offset = 0
        blade_path = []
        hips = []
        stance = []
        lean = []
        for i in range(n + 1):
            sample(k, i)
            for bone in rig.pose.bones:
                if bone.name == 'Hips' or bone.name.startswith(('Skirt', 'Sleeve')):
                    continue
                max_offset = max(max_offset, bone.location.length)
            if name == 'Redwing' and (k == 'Idle' or k.startswith('Slash')):
                # Measure on the imported skeleton, independently of the choreography.
                bones = rig.pose.bones
                pelvis = rig.matrix_world @ bones['Hips'].head
                spine = (rig.matrix_world @ bones['Neck'].head) - pelvis
                hips.append(tuple(pelvis))
                lean.append(float(np.degrees(np.arctan2(spine.xy.length, spine.z))))
                ankles = [rig.matrix_world @ bones['Foot' + s].head for s in ('L', 'R')]
                stance.append((ankles[0] - ankles[1]).xy.length)
            if name == 'Redwing' and k.startswith('Slash'):
                blade = rig.pose.bones['Blade']
                blade_path.append(rig.matrix_world @ blade.matrix @ blade.bone.matrix_local.inverted() @ BLADE_TIP_REST)
            if k.startswith('Slash'):
                for side in steps:
                    foot = rig.pose.bones['Foot' + side]
                    steps[side].append((rig.matrix_world @ foot.head) - HERO_META[name][0][foot.name])
            if k in VELOCITY:
                drift = max(drift, support(name, rig, k, i, n, contacts))
            mesh = body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            mesh.vertices.foreach_get('co', coords.ravel())
            assert np.isfinite(coords).all(), (name, k, i)
            hits = contact(coords, strike=bool(blade_path))
            assert hits is None, (name, k, i, 'intersecting triangle pairs', hits)
            lowest = min(lowest, float(coords[:, 2].min()))
            if i == 0:
                first = coords.copy()
        delta = float(abs(first - coords).max())
        if k in LOOP_CLIPS:
            assert delta < 0.0005, (name, k, 'loop seam', delta)
        entry = {'intervals': n, 'min_z': round(lowest, 5), 'seam_max': round(delta, 7)}
        entry['max_local_offset_mm'] = round(max_offset * 1000, 4)
        entry['contact_frames_checked'] = n + 1
        if hips:
            entry['hip_range_mm'] = dict(zip(('lateral', 'forward', 'vertical'),
                                             (round(1000*x, 2) for x in np.ptp(hips, axis=0).tolist())))
            entry['max_stance_mm'] = round(1000 * max(stance), 2)
            entry['max_torso_tilt_deg'] = round(max(lean), 2)
        if name == 'Redwing' and k == 'Idle':
            ready = first
        if blade_path or (name == 'CenJi' and k == 'Walk'):
            # Check the interpolated poses too. Keep the full-frame endpoints in
            # coords for the existing seam and foot-contact tests.
            half = np.empty_like(coords)
            for tick in range(n):
                scene.frame_set(int(action.frame_range[0]) + tick, subframe=.5)
                evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
                evaluated.data.vertices.foreach_get('co', half.ravel())
                hits = contact(half, strike=bool(blade_path))
                assert hits is None, (name, k, tick + .5, 'intersecting triangle pairs', hits)
            entry['half_frame_samples'] = n
        if blade_path:
            entry['strike_contact_samples'] = 2 * n + 1
            peak = max((b - a).length for a, b in zip(blade_path, blade_path[1:]))
            entry['tip_peak_step_mm'] = round(1000 * peak, 2)
            assert peak < .60, (name, k, 'blade jump', peak)
            if k in ('Slash1', 'Slash4'):
                pose = first if k == 'Slash1' else coords
                error = float(abs(ready - pose).max())
                assert error < .0005, (name, k, 'ready seam', error)
                entry['ready_seam_mm'] = round(1000 * error, 4)
        assert max_offset <= .01, (name, k, 'joint displacement m', max_offset)
        if k.startswith('Slash'):
            # At least one sole stays planted. A grounded foot must not slide.
            lift = max(p.z for track in steps.values() for p in track)
            slip = max((a - b).xy.length for track in steps.values()
                       for a, b in zip(track, track[1:]) if max(a.z, b.z) < .005)
            assert lift >= .045 and slip < .01, (name, k, 'step arc', lift, slip)
            assert all(min(a.z, b.z) < .005 for a, b in zip(*steps.values())), (name, k, 'lost support')
            entry['step_lift_mm'] = round(lift * 1000, 3)
            entry['planted_slip_mm'] = round(slip * 1000, 3)
            if previous_cut is not None:
                splice = float(abs(previous_cut - first).max())
                assert splice < .0005, (name, k, 'combo seam', splice)
                entry['combo_splice_mm'] = round(splice * 1000, 4)
            previous_cut = coords.copy()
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
    suffix = '.json' if field else '-Detail.json'
    (out_court / (name + suffix)).write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    if field and name == 'NineTail':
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
        scene.cycles.use_denoising = samples < 64
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)

    # 1) Portrait Icon (24 samples eliminates Cycles denoiser face mottling)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    if not field:
        sample('Idle', 0)
        scene.render.film_transparent = True
        if name == 'Redwing':
            # Follow the actual guard. A fixed camera cropped the shifted face.
            head = rig.matrix_world @ rig.pose.bones['Head'].head
            x, z = head.x + .013, head.z + .088
            shot(assets / 'RedwingIcon.png', 576, 576, icon_scale, z, 96,
                 cam_pos=(x, -6, z + .10), aim=(x, head.y, z))
        else:
            shot(assets / (name + 'Icon.png'), 288, 288, icon_scale, icon_z, 24)
        return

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
        [('Idle', 0, 0), ('Idle', 0, 172), ('Walk', 7, -52), ('Run', 5, 38), ('Guard', 8, 22), ('Slash4', 11, -26)],
        span=13.5 if name == 'Redwing' else 11.5, w=2680 if name == 'Redwing' else 2400, h=580,
    )
    # 3) 4-hit Combo Plate (Slash1, Slash2, Slash3, Slash4 at peak strike frames)
    combo_dest = out_nine / 'Combo.png' if name == 'NineTail' else out_court / f'{name}-Combo.png'
    if name == 'Redwing':
        # The former impact frames pointed the blade straight at the camera.
        render_plate(combo_dest,
                     [('Slash1', 12, 14), ('Slash2', 9, 18), ('Slash3', 8, 14), ('Slash4', 12, -34)],
                     span=11.8, w=2320, h=600)
        # Hold the view fixed while the leading foot and the shoulders change sides.
        render_plate(out_court / 'Redwing-Pivot.png',
                     [('Slash3', frame, 12) for frame in (1, 5, 8, 11, 14, 18)],
                     span=17.8, w=2880, h=544)
    else:
        render_plate(combo_dest,
                     [('Slash1', 7, -28), ('Slash2', 7, 22), ('Slash3', 9, 42 if name == 'NineTail' else -18), ('Slash4', 11, -30)],
                     span=8.4, w=1960, h=580)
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
if '--cycles-device' in raw_args:
    raw_args = raw_args[:raw_args.index('--cycles-device')]
do_render = '--check' not in raw_args
do_video = '--no-video' not in raw_args and do_render
names = [a for a in raw_args if not a.startswith('--')] or ['CenJi', 'Redwing', 'NineTail']
for hero_name in names:
    assert hero_name in HERO_META, f'Unknown hero: {hero_name}'
    check(hero_name, False, do_render=do_render, do_video=False)
    check(hero_name, True, do_render=do_render, do_video=do_video)
