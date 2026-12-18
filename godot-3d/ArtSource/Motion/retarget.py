"""Headless CC0 mocap curve extractor, retargeting library and 12-principles motion helpers.

Reads Quaternius Universal Animation Library (CC0 1.0) glTF directly inside Blender 3.4.1
and exposes normalized, periodic-safe, C1-smooth biomechanical curves for CenJi, Redwing
and NineTail. Metres, Blender Z-up, -Y forward, 30 fps.
"""
from math import pi, tau, sin, cos, sqrt, radians, degrees, floor
from pathlib import Path
from mathutils import Vector as V, Matrix as M, Euler

FPS = 30
CLIP_FRAMES = {
    'Idle': 96,
    'Walk': 28,
    'Run': 20,
    'Dodge': 22,
    'Guard': 32,
    'Slash1': 18,
    'Slash2': 18,
    'Slash3': 20,
    'Slash4': 24,
}
LOOP_CLIPS = ('Idle', 'Walk', 'Run', 'Guard')
VELOCITY = {'Walk': 1.6, 'Run': 4.6}

REF_GLTF = Path(__file__).resolve().parent / 'Reference' / 'Quaternius' / 'AnimationLibrary_Godot_Standard.gltf'

# Mapping from Quaternius Godot Standard skeleton to our unified humanoid channels.
_BONE_MAP = {
    'Hips': 'DEF-hips',
    'Spine': 'DEF-spine.002',
    'Chest': 'DEF-spine.003',
    'Neck': 'DEF-neck',
    'Head': 'DEF-head',
    'ShoulderL': 'DEF-shoulder.L',
    'ShoulderR': 'DEF-shoulder.R',
    'ArmL': 'DEF-upper_arm.L',
    'ArmR': 'DEF-upper_arm.R',
    'ForeL': 'DEF-forearm.L',
    'ForeR': 'DEF-forearm.R',
    'HandL': 'DEF-hand.L',
    'HandR': 'DEF-hand.R',
    'FootL': 'DEF-foot.L',
    'FootR': 'DEF-foot.R',
    'ToeL': 'DEF-toe.L',
    'ToeR': 'DEF-toe.R',
}

_NEEDED_CLIPS = {
    'Idle_Loop_Rig': (0.0, True),
    'Sword_Idle_Rig': (0.0, True),
    'Spell_Simple_Idle_Loop_Rig': (0.0, True),
    'Walk_Loop_Rig': (0.0, True),
    'Walk_Formal_Loop_Rig': (0.0, True),
    'Jog_Fwd_Loop_Rig': (21.0 / 22.0, True),
    'Sprint_Loop_Rig': (14.0 / 16.0, True),
    'Roll_Rig': (0.0, False),
    'Sword_Attack_Rig': (0.0, False),
    'Punch_Jab_Rig': (0.0, False),
    'Punch_Cross_Rig': (0.0, False),
    'Spell_Simple_Shoot_Rig': (0.0, False),
}

# Pure-Python cache surviving bpy.ops.wm.open_mainfile() calls within a Blender session.
_MOCAP_CACHE = {}


def rot(x=0.0, y=0.0, z=0.0):
    return Euler((radians(x), radians(y), radians(z)), 'XYZ').to_matrix().to_4x4()


def at(p, r, q=None):
    return M.Translation(p if q is None else q) @ r @ M.Translation(-p)


def align(v, w):
    if v.length < 1e-6 or w.length < 1e-6:
        return M.Identity(4)
    return v.rotation_difference(w).to_matrix().to_4x4()


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def ease(x):
    x = clamp(x)
    return x * x * (3.0 - 2.0 * x)


def smoother(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def mix_rot(m_a, m_b, alpha):
    qa = m_a.to_quaternion()
    qb = m_b.to_quaternion()
    if qa.dot(qb) < 0:
        qb.negate()
    return qa.slerp(qb, clamp(alpha)).to_matrix().to_4x4()


def spline(u, controls):
    """Smooth Catmull-Rom / Hermite segment evaluator with non-uniform knot times."""
    u = clamp(u)
    n = len(controls)
    for i in range(n - 1):
        a, b = controls[i], controls[i + 1]
        if u <= b[0] or i == n - 2:
            span = max(1e-6, b[0] - a[0])
            t = clamp((u - a[0]) / span)
            p0 = controls[max(0, i - 1)]
            p3 = controls[min(n - 1, i + 2)]
            dt0 = max(1e-6, b[0] - p0[0])
            dt1 = max(1e-6, p3[0] - a[0])
            t2 = t * t
            t3 = t2 * t
            h00 = 2 * t3 - 3 * t2 + 1
            h10 = t3 - 2 * t2 + t
            h01 = -2 * t3 + 3 * t2
            h11 = t3 - t2
            out = []
            for v0, va, vb, v3 in zip(p0[1:], a[1:], b[1:], p3[1:]):
                m0 = 0.0 if i == 0 else (vb - v0) / dt0 * span
                m1 = 0.0 if i == n - 2 else (v3 - va) / dt1 * span
                # Monotonic-friendly tangent clamping prevents ringing on flat plateaus.
                d = vb - va
                if abs(d) < 1e-6:
                    m0 = m1 = 0.0
                else:
                    lim = 2.6 * abs(d)
                    m0 = clamp(m0, -lim, lim)
                    m1 = clamp(m1, -lim, lim)
                out.append(h00 * va + h10 * m0 + h01 * vb + h11 * m1)
            return tuple(out)
    return controls[-1][1:]


def _unwrap_deg(prev, curr):
    while curr - prev > 180.0:
        curr -= 360.0
    while curr - prev < -180.0:
        curr += 360.0
    return curr


def load_mocap_library(force=False):
    """Extract Quaternius CC0 motion curves into pure-Python cache once per Blender session."""
    global _MOCAP_CACHE
    if _MOCAP_CACHE and not force:
        return _MOCAP_CACHE
    import bpy
    if not REF_GLTF.is_file():
        raise FileNotFoundError(f'Missing CC0 mocap reference: {REF_GLTF}')

    # Import into an isolated empty workspace before any character .blend is opened.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(REF_GLTF))
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    arm.animation_data_create()
    for tr in arm.animation_data.nla_tracks:
        tr.mute = True
    scene = bpy.context.scene
    mw = arm.matrix_world.copy()
    mw_inv = mw.inverted()
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
    rest_hip = (mw @ arm.data.bones['DEF-hips'].head_local).copy()
    leg_len = max(0.5, rest_hip.z)

    cache = {}
    for clip_name, (phase_shift, is_loop) in _NEEDED_CLIPS.items():
        act = bpy.data.actions.get(clip_name)
        if act is None:
            # Blender 5.x imports the glTF clip name without Blender 3.4's rig suffix.
            act = bpy.data.actions.get(clip_name.removesuffix('_Rig'))
        if act is None:
            raise KeyError(f'Action {clip_name} missing in {REF_GLTF}')
        arm.animation_data.action = act
        if hasattr(act, 'slots') and len(act.slots) == 1:
            arm.animation_data.action_slot = act.slots[0]
        f0 = int(round(act.frame_range[0]))
        f1 = int(round(act.frame_range[1]))
        count = max(2, f1 - f0)

        samples = {k: [] for k in _BONE_MAP}
        hip_pos = []
        foot_l = []
        foot_r = []
        prev_e = {}

        for step in range(count + 1):
            scene.frame_set(f0 + step)
            hp = mw @ arm.pose.bones['DEF-hips'].head
            hip_pos.append((
                (hp.x - rest_hip.x) / leg_len,
                (hp.y - rest_hip.y) / leg_len,
                (hp.z - rest_hip.z) / leg_len,
            ))
            fl = mw @ arm.pose.bones['DEF-foot.L'].head
            fr = mw @ arm.pose.bones['DEF-foot.R'].head
            foot_l.append((fl.x / leg_len, fl.y / leg_len, fl.z / leg_len))
            foot_r.append((fr.x / leg_len, fr.y / leg_len, fr.z / leg_len))

            for key, bname in _BONE_MAP.items():
                pb = arm.pose.bones[bname]
                # World-space delta rotation from bind pose -> current pose.
                world_delta = mw @ pb.matrix @ rest[bname].inverted() @ mw_inv
                e = world_delta.to_euler('XYZ')
                deg = [degrees(e.x), degrees(e.y), degrees(e.z)]
                if key in prev_e:
                    deg = [_unwrap_deg(prev_e[key][j], deg[j]) for j in range(3)]
                prev_e[key] = deg
                samples[key].append(tuple(deg))

        # Remove mean DC bias on loop channels where needed while keeping dynamic excursion.
        def _mean3(arr):
            n = len(arr) - (1 if is_loop else 0)
            return tuple(sum(p[j] for p in arr[:n]) / max(1, n) for j in range(3))

        # Enforce exact periodic closure on looping reference clips.
        if is_loop:
            for arr in [hip_pos, foot_l, foot_r, *samples.values()]:
                if len(arr) >= 2:
                    drift = tuple(arr[-1][j] - arr[0][j] for j in range(3))
                    m = len(arr) - 1
                    for idx in range(len(arr)):
                        u = idx / m
                        arr[idx] = tuple(arr[idx][j] - drift[j] * u for j in range(3))
                    arr[-1] = arr[0]

        cache[clip_name] = {
            'loop': is_loop,
            'phase_shift': phase_shift,
            'hip_pos': hip_pos,
            'hip_mean': _mean3(hip_pos),
            'foot_l': foot_l,
            'foot_r': foot_r,
            'bones': samples,
            'bone_means': {k: _mean3(v) for k, v in samples.items()},
        }

    _MOCAP_CACHE = cache
    print(f'MOCAP LOADED {len(cache)} CC0 clips from {REF_GLTF.name}', flush=True)
    return _MOCAP_CACHE


def _sample_vec3(arr, u, is_loop):
    m = len(arr) - 1
    if m <= 0:
        return arr[0]
    if is_loop:
        u = u % 1.0
        pos = u * m
        i1 = int(floor(pos)) % m
        f = pos - floor(pos)
        i0 = (i1 - 1) % m
        i2 = (i1 + 1) % m
        i3 = (i1 + 2) % m
    else:
        u = clamp(u)
        pos = u * m
        i1 = min(m - 1, int(floor(pos)))
        f = pos - i1
        i0 = max(0, i1 - 1)
        i2 = min(m, i1 + 1)
        i3 = min(m, i1 + 2)
    f2 = f * f
    f3 = f2 * f
    p0, p1, p2, p3 = arr[i0], arr[i1], arr[i2], arr[i3]
    # Catmull-Rom cubic interpolation for silky smooth C1 retargeting.
    return tuple(
        0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * f +
               (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * f2 +
               (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * f3)
        for j in range(3)
    )


def sample_mocap(clip_name, u, extra_shift=0.0):
    """Sample retargetable motion signals from a loaded Quaternius CC0 clip.

    Returns dict with:
      hip_osc: (dx, dy, dz) zero-mean oscillation normalized by leg height
      hip_raw:   (dx, dy, dz) raw offset from rest normalized by leg height
      bones:     {bone_key: (rx, ry, rz)} world-space delta Euler degrees (zero-mean)
      bones_raw: {bone_key: (rx, ry, rz)} raw world-space delta Euler degrees
    """
    lib = load_mocap_library()
    rec = lib[clip_name]
    is_loop = rec['loop']
    t = (u + rec['phase_shift'] + extra_shift) % 1.0 if is_loop else clamp(u)

    h_raw = _sample_vec3(rec['hip_pos'], t, is_loop)
    hm = rec['hip_mean']
    h_osc = tuple(h_raw[j] - hm[j] for j in range(3))

    bones_raw = {}
    bones_osc = {}
    for k, arr in rec['bones'].items():
        v = _sample_vec3(arr, t, is_loop)
        bm = rec['bone_means'][k]
        bones_raw[k] = v
        bones_osc[k] = tuple(v[j] - bm[j] for j in range(3))

    return {
        'hip_osc': h_osc,
        'hip_raw': h_raw,
        'bones': bones_osc,
        'bones_raw': bones_raw,
    }


def roll_weight(mc, t, shift, drop, lean, turn):
    """Keep the side-step silhouette, transfer Roll compression and shoulder lead.

    Use the periodic projection of the somersault pitch, not its unwrapped
    360-degree Euler channel, so a lateral evade never flips upside down.
    """
    weight = sin(pi * t) ** 2
    x, _, z = mc['hip_osc']
    pitch, _, yaw = mc['bones']['Chest']
    return (shift + weight * clamp(x, -0.035, 0.035),
            drop - weight * clamp(0.19 * z, -0.045, 0.045),
            lean + weight * 7 * sin(radians(pitch)),
            turn + weight * 9 * sin(radians(yaw)))


def solve_arm(d, pts, side, target, wrist=None, pole=None):
    """Two-link reach in world space, preserving both lengths even at full extension."""
    s = 1 if side == 'L' else -1
    a, b, c = (pts[k + side] for k in ('Arm', 'Fore', 'Hand'))
    shoulder = d['Shoulder' + side] @ a
    upper, lower = (b - a).length, (c - b).length
    axis = (target - shoulder).normalized()
    span = clamp((target - shoulder).length, abs(upper - lower) + .01, upper + lower - .006)
    along = (upper * upper - lower * lower + span * span) / (2 * span)
    if pole is None:
        pole = V((s * .60, .60, -1))
    bend = (pole - axis * pole.dot(axis)).normalized()
    elbow = shoulder + axis * along + bend * sqrt(max(0, upper * upper - along * along))
    end = shoulder + span * axis
    d['Arm' + side] = at(a, align(b - a, elbow - shoulder), shoulder)
    d['Fore' + side] = at(b, align(c - b, end - elbow), elbow)
    d['Hand' + side] = d['Fore' + side] @ at(c, wrist if wrist is not None else rot())


def aim_grip(d, pts, key, axis, yaw, pitch):
    """Direction from forward, positive pitch lifts the tip. Keep the handle in the palm."""
    direction = rot(-pitch, 0, yaw) @ V((0, -1, 0))
    hand = d['HandR']
    follow = align(hand.to_3x3() @ axis, direction)
    # Limit wrist deviation. Let the shaft pivot the rest of the way in the grip.
    angle = follow.to_quaternion().angle
    wrist = mix_rot(rot(), follow, min(.56, radians(21) / max(.001, angle)))
    joint = pts['HandR']
    d['HandR'] = at(joint, wrist @ hand.to_3x3().to_4x4(), hand @ joint)
    d[key] = at(pts[key], align(axis, direction), d['HandR'] @ pts[key])


# Left/right landing marks in metres. A strike starts on the preceding strike's
# final marks, with one foot supporting the body throughout each transfer.
_STANCES = (
    ((.165, .106), (-.158, -.078)),
    ((.165, .106), (-.205, -.268)),
    ((.219, -.182), (-.168, .094)),
    ((.184, .122), (-.198, -.286)),
    ((.227, -.208), (-.185, .116)),
)


def strike_body(pts, toe_out, clip, t, reference, timing, winding, impact,
                depth, stride=1.0, *, ready=(-8, 26, -23, 18, 9), direction=None, stances=_STANCES):
    """Shared foot plants and torso transfer. Return a sampler for the weapon/hand arcs."""
    stage = int(clip[-1])
    antic, hit, hold = timing
    mc = sample_mocap(reference, t)
    bones = mc['bones']
    load = ease(t / antic) * (1 - ease((t - hold) / (1 - hold)))
    strike = ease((t - antic + .07) / (hit - antic + .07))
    lag = sin(pi * t) ** 2 * (2 * ease((t - antic) / (hold - antic)) - 1)
    sign = (-1 if stage == 2 else 1) if direction is None else direction
    lag *= sign

    def arc(start, coil, hit_pose, finish):
        # The hand trails the torso and continues a little way through contact.
        return spline(t, [(0, *start), (antic, *coil), (hit, *hit_pose),
                          (hold, *(v + .045 * (v - c) for v, c in zip(hit_pose, coil))),
                          (1, *finish)])

    # Coil and release around a low guard, with a distinct carry pose at each splice.
    turn = ready[stage - 1] * (1 - ease(t / antic))
    turn += load * (winding + (impact - winding) * strike)
    turn += ready[stage] * ease((t - hold) / (1 - hold))
    turn += sign * 8 * sin(radians(bones['Chest'][2])) * load
    twist = .52 * turn + load * 6 * sin(radians(bones['Hips'][2]))
    lean = 6 + load * (depth * 72 + 5 * strike + 7 * sin(radians(bones['Chest'][0])))
    shift = load * (.050 * (1 - 2 * strike) * (-1 if stage % 2 == 0 else 1)
                    + clamp(mc['hip_osc'][0] * .42, -.024, .024))
    forward = .026 + load * (.058 * strike - .010)
    drop = .062 + load * (depth + .028 * strike - clamp(mc['hip_osc'][2] * .42, -.025, .025))
    pelvis = rot(3, -3 * lag, twist)
    hips = pts['Hips']
    centre = hips + V((shift, -forward, 0))
    feet = {}
    for index, side in enumerate(('L', 'R')):
        s = 1 if side == 'L' else -1
        before = V(stances[stage - 1][index])
        after = V(stances[stage][index])
        # The lead foot lands at impact. The trailing foot follows while the
        # blade decelerates and is down by the earliest repeat cue.
        lead = side == ('R' if stage % 2 else 'L')
        u = clamp((t - .015) / (hit - .02)) if lead else clamp((t - hit) / (.74 - hit))
        lift = (.088 if lead else .064) * sin(pi * u) ** 2 if before != after else 0
        xy = before.lerp(after, smoother(u)) * stride
        ankle = pts['Foot' + side]
        goal = V((xy.x + hips.x, xy.y, ankle.z + lift))
        yaw = s * (9 if lead else 14) - toe_out[side]
        # Only change toe direction in the air.
        if stage > 1 or stances[0] == stances[-1]:
            yaw += (5 if lead else -5) * s * (1 - smoother(u))
        feet[side] = (goal, rot(z=yaw), -45 * lift)
        a, b = pts['Thigh' + side], pts['Shin' + side]
        v = centre + pelvis @ (a - hips) - goal
        reach = (b - a).length + (ankle - b).length - .008
        drop = max(drop, v.z - sqrt(max(0, reach * reach - v.x ** 2 - v.y ** 2)))
    d = {'Root': M.Identity(4), 'Hips': at(hips, pelvis, centre - V((0, 0, drop)))}
    d['Spine'] = d['Hips'] @ at(pts['Spine'], rot(.53 * lean, -3 * lag, .54 * (turn - twist)))
    d['Chest'] = d['Spine'] @ at(pts['Chest'], rot(.47 * lean, -2 * lag, .46 * (turn - twist)))
    d['Neck'] = d['Chest'] @ at(pts['Neck'], rot(-.4 * lean, 0, -.38 * turn))
    d['Head'] = d['Neck'] @ at(pts['Head'], rot(-.38 * lean, 3 * lag, -.42 * turn))
    knees = {}
    for side, s in [('L', 1), ('R', -1)]:
        knees[side] = solve_leg_toe(d, pts, side, *feet[side], pole=V((.32 * s, -1, 0)))
        lift = 9 * sin(radians(bones['Arm' + side][0])) * load
        d['Shoulder' + side] = d['Chest'] @ at(pts['Shoulder' + side], rot(lift, -4 * s * load, 6 * lag))
    return d, knees, arc, .3 + .7 * load, lag, lean, twist, turn


def solve_leg_toe(d, pts, side, ankle_target, foot_rot, toe_bend_deg=0.0, pole=None):
    """Analytic 2-bone leg IK + articulated forefoot Toe bone."""
    h = pts['Thigh' + side]
    k = pts['Shin' + side]
    a = pts['Foot' + side]
    hip = d['Hips'] @ h
    axis = ankle_target - hip
    span = axis.length
    if span < 1e-6:
        axis = V((0, 0, -1))
        span = 1e-6
    else:
        axis = axis / span
    upper = (k - h).length
    lower = (a - k).length
    max_reach = upper + lower - 0.0001
    if span > max_reach:
        span = max_reach
        ankle_target = hip + axis * span
    along = clamp((upper * upper - lower * lower + span * span) / (2.0 * span), -upper, upper)
    if pole is None:
        pole = V((0.10 if side == 'L' else -0.10, -1.0, 0.0))
    bend = pole - axis * pole.dot(axis)
    if bend.length < 1e-6:
        bend = V((0, -1, 0))
    bend.normalize()
    knee = hip + axis * along + bend * sqrt(max(0.0, upper * upper - along * along))
    d['Thigh' + side] = at(h, align(k - h, knee - hip), hip)
    d['Shin' + side] = at(k, align(a - k, ankle_target - knee), knee)
    d['Foot' + side] = at(a, foot_rot, ankle_target)
    toe_key = 'Toe' + side
    if toe_key in pts:
        d[toe_key] = d['Foot' + side] @ at(pts[toe_key], rot(x=toe_bend_deg))
    return knee


def foot_locomotion(side, u, speed_clip, frames, heel_y, toe_y, ankle_z, stance_x,
                    toe_out_deg=0.0, walk_flat=(0.09, 0.38), walk_off=0.57,
                    run_contact=0.30, step_lift_scale=1.0, toe_flex_scale=1.0, toe_hinge=None):
    """Universal zero-slip walk/run foot target + forefoot toe-roll bend.

    Guarantees exact ground velocity cancellation during support phase and smooth
    heel-strike -> flat -> toe-roll push-off -> natural knee-bent swing phase.
    Returns (ankle_pos, foot_rot_matrix, toe_bend_deg).
    """
    left = side == 'L'
    yaw = rot(z=-toe_out_deg)
    dist = VELOCITY[speed_clip] * frames / FPS

    if speed_clip == 'Walk':
        def support(p):
            # Heel strike (-10 deg) -> flat (0 deg) -> toe-roll push-off (+34 deg).
            pitch = (
                34.0 * clamp((p - walk_flat[1]) / max(1e-5, walk_off - walk_flat[1])) ** 1.75
                - 10.5 * ease(1.0 - p / max(1e-5, walk_flat[0]))
            )
            pivot = V((0.0, heel_y if pitch < 0 else toe_y, -ankle_z))
            base = V((stance_x, dist * p - 0.5 * walk_off * dist, ankle_z))
            pos = base + pivot - rot(x=pitch) @ pivot
            # During heel-lift, Toe counter-bends to stay planted flush on the floor!
            toe_bend = -pitch * 0.92 * toe_flex_scale if pitch > 0 else 0.0
            return pos, pitch, toe_bend

        if u <= walk_off:
            pos, pitch, toe_bend = support(u)
        else:
            a_pos, a_pitch, a_toe = support(walk_off)
            b_pos, b_pitch, _ = support(0.0)
            s = (u - walk_off) / (1.0 - walk_off)
            # Velocity-matched cubic Hermite along Y so foot neither snatches nor jabs.
            v_end = dist * (1.0 - walk_off)
            t2 = s * s
            t3 = t2 * s
            y = ((2 * t3 - 3 * t2 + 1) * a_pos.y + (t3 - 2 * t2 + s) * (0.28 * v_end) +
                 (-2 * t3 + 3 * t2) * b_pos.y + (t3 - t2) * (0.95 * v_end))
            lift_peak = ankle_z + 0.128 * step_lift_scale
            z, pitch, toe_bend = spline(s, [
                (0.00, a_pos.z, a_pitch, a_toe),
                (0.20, lift_peak, 42.0, -14.0 * toe_flex_scale),
                (0.42, ankle_z + 0.095 * step_lift_scale, 24.0, -4.0),
                (0.68, ankle_z + 0.042 * step_lift_scale, 3.0, 4.0),
                (0.88, ankle_z + 0.018 * step_lift_scale, -8.0, 2.0),
                (1.00, b_pos.z, b_pitch, 0.0),
            ])
            lat = (0.014 if left else -0.014) * sin(pi * s) ** 1.6
            pos = V((stance_x + lat, y, z))
        return pos, rot(x=pitch) @ yaw, toe_bend

    # Run gait: athletic midfoot strike -> crisp toe push-off -> high trailing knee fold.
    half = run_contact * dist * 0.5
    roll_start = 0.62

    def push_off(roll):
        pivot = V((0, toe_y, -ankle_z))
        pitch = rot(x=roll)
        offset = pivot - pitch @ pivot
        # Toe flex moves the actual ball away from the rigid foot's pivot.
        # Transfer this displacement back to the ankle, easing the vertical
        # correction for rounded, weighted soles.
        flex = rot(x=-roll * .90 * toe_flex_scale)
        pad = yaw.inverted() @ pivot - toe_hinge
        correction = pitch @ yaw @ (pad - flex @ pad)
        correction.z *= .84
        return offset + correction

    if u <= run_contact:
        y = (u - run_contact * 0.5) * dist
        roll = 32.0 * ease((u / run_contact - roll_start) / (1.0 - roll_start))
        pos = V((stance_x, y, ankle_z)) + push_off(roll)
        toe_bend = -roll * 0.90 * toe_flex_scale
        return pos, rot(x=roll) @ yaw, toe_bend

    f = (u - run_contact) / (1.0 - run_contact)
    y_norm, up, roll, toe_bend = spline(f, [
        (0.00,  half, 0.000, 32.0, -28.8 * toe_flex_scale),
        (0.18,  half + 0.145 * dist, 0.195 * step_lift_scale, 56.0, -16.0 * toe_flex_scale),
        (0.40,  0.075 * dist, 0.345 * step_lift_scale, 44.0, -4.0),
        (0.64, -0.065 * dist, 0.285 * step_lift_scale, 18.0,  5.0),
        (0.84, -0.175 * dist, 0.105 * step_lift_scale,  3.0,  2.0),
        (1.00, -half, 0.000,  0.0,  0.0),
    ])
    start_delta = push_off(32) * (1.0 - ease(f / 0.28))
    lat = (0.012 if left else -0.012) * sin(pi * f)
    pos = V((stance_x + lat, y_norm, ankle_z + up)) + start_delta
    return pos, rot(x=roll) @ yaw, toe_bend


def set_smooth_fcurves(action, is_loop=False):
    """Apply smooth Bezier interpolation (replaces rigid LINEAR F-Curves)."""
    for fc in action.fcurves:
        pts = fc.keyframe_points
        for pt in pts:
            pt.interpolation = 'BEZIER'
            pt.handle_left_type = 'AUTO_CLAMPED'
            pt.handle_right_type = 'AUTO_CLAMPED'
        fc.update()
