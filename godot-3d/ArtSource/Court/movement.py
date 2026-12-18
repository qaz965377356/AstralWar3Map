"""Redwing (赤蝶刀使) upgraded 29-bone skeleton and independent katana 9-clip choreography.
Metres, Blender Z up, faces -Y, 30 fps.
"""
from math import cos, sin, pi, tau, sqrt
from mathutils import Vector as V, Matrix as M
from retarget import (
    FPS, CLIP_FRAMES, VELOCITY, rot, at, align, clamp, ease, mix_rot,
    spline, roll_weight, solve_arm, aim_grip, sample_mocap, solve_leg_toe, foot_locomotion,
)

RED = {}


def _j(name, parent, head, tail):
    RED[name] = (parent, V(head), V(tail))


# Core spine + Neck + Hair
_j('Root', None, (0, 0, 0), (0, 0, 0.20))
_j('Hips', 'Root', (0, 0, 1.057), (0, 0, 1.18))
_j('Spine', 'Hips', (0, 0, 1.18), (0, 0, 1.375))
_j('Chest', 'Spine', (0, 0, 1.375), (0, 0, 1.555))
_j('Neck', 'Chest', (0, 0, 1.555), (0, 0, 1.610))
_j('Head', 'Neck', (0, 0, 1.610), (0, 0, 1.820))
_j('Hair', 'Head', (0, 0.10, 1.678), (0, 0.16, 1.40))
_j('Ends', 'Hair', (0, 0.16, 1.40), (0, 0.19, 1.10))

# Skirt panels (front, back, left, right) for clean sprint/combat knee clearance
_j('SkirtF', 'Hips', (0, -0.085, 1.175), (0, -0.145, 0.910))
_j('SkirtB', 'Hips', (0, 0.085, 1.175), (0, 0.145, 0.910))

for side, s in [('R', -1), ('L', 1)]:
    foot_h = (0.131 * s, 0.027 * s, 0.112)
    toe_h = (0.155, -0.068, 0.025) if s > 0 else (-0.135, -0.118, 0.025)
    toe_t = (0.175, -0.140, 0.020) if s > 0 else (-0.140, -0.195, 0.020)
    clav_h = (0.052 * s, 0.0, 1.535)
    arm_h = (0.135 * s, 0.0, 1.526)
    fore_h = (0.226 * s, -0.016, 1.288)
    hand_h = (0.329 if s > 0 else -0.293, -0.047 if s > 0 else -0.065, 1.044)
    hand_t = (0.340 if s > 0 else -0.310, -0.065 if s > 0 else -0.085, 0.955)

    _j('Thigh' + side, 'Hips', (0.095 * s, 0, 1.057), (0.101 * s, 0.014 * s - 0.017, 0.549))
    _j('Shin' + side, 'Thigh' + side, (0.101 * s, 0.014 * s - 0.017, 0.549), foot_h)
    _j('Foot' + side, 'Shin' + side, foot_h, toe_h)
    _j('Toe' + side, 'Foot' + side, toe_h, toe_t)
    _j('Skirt' + side, 'Hips', (0.109 * s, 0, 1.171), (0.165 * s, 0, 0.910))
    _j('Shoulder' + side, 'Chest', clav_h, arm_h)
    _j('Arm' + side, 'Shoulder' + side, arm_h, fore_h)
    _j('Fore' + side, 'Arm' + side, fore_h, hand_h)
    _j('Hand' + side, 'Fore' + side, hand_h, hand_t)

# Independent katana blade bone parented to HandR at palm grip center
_j('Blade', 'HandR', (-0.305, -0.075, 0.990), (-0.665, -0.245, 0.215))

R = {k: b[1] for k, b in RED.items()}
BLADE_TIP_REST = V((-0.677, -0.255, 0.204))
BLADE_VEC_REST = BLADE_TIP_REST - R['Blade']

# Measured V4 loafer contact offsets (after taking out toe-out).
SOLE = {'L': (0.0546, -0.175), 'R': (0.050, -0.180)}
TOE_OUT = {'L': 20.6, 'R': -3.44}
WALK_FLAT = (0.09, 0.38)
WALK_OFF = 0.57
RUN_CONTACT = 0.30


def weights(i, p):
    x, y, z = p

    def between(a, b, u):
        k = round(ease(u) * 48) / 48
        return {a: 1.0 - k, b: k}

    if i in (1, 2, 3, 5, 7, 17, 18):
        return {'Head': 1.0}
    if i in (4, 6):
        if z > 1.52:
            return between('Hair', 'Head', (z - 1.52) / 0.18)
        return between('Ends', 'Hair', (z - 1.23) / 0.24)
    if i in (8, 9, 10, 19, 20):
        # Smooth Chest -> Neck -> Head neck articulation, plus clavicle blend near shoulders
        if z > 1.595:
            return between('Neck', 'Head', (z - 1.595) / 0.045)
        if z > 1.535:
            if abs(x) > 0.068 and z < 1.568:
                side = 'L' if x > 0 else 'R'
                return between('Chest', 'Shoulder' + side, (abs(x) - 0.068) / 0.065)
            return between('Chest', 'Neck', (z - 1.535) / 0.060)
        if z < 1.27:
            return between('Hips', 'Spine', (z - 1.15) / 0.12)
        return between('Spine', 'Chest', (z - 1.27) / 0.13)
    if i == 11:
        return {'Hips': 1.0}
    if i in (12, 13, 16):
        w = ease((1.17 - z) / 0.205)
        # Distribute across SkirtL / SkirtR / SkirtF / SkirtB smoothly (max 4 bones with Hips)
        if abs(x) >= abs(y) * 0.72:
            side_b = 'SkirtL' if x >= 0 else 'SkirtR'
            fb_b = 'SkirtF' if y < 0 else 'SkirtB'
            fb_w = ease((abs(y) - 0.03) / 0.14) * 0.45
            return {'Hips': 1.0 - w, side_b: w * (1.0 - fb_w), fb_b: w * fb_w}
        fb_b = 'SkirtF' if y < 0 else 'SkirtB'
        side_b = 'SkirtL' if x >= 0 else 'SkirtR'
        side_w = ease((abs(x) - 0.02) / 0.12) * 0.42
        return {'Hips': 1.0 - w, fb_b: w * (1.0 - side_w), side_b: w * side_w}
    if i in (14, 15):
        side = 'R' if i == 14 else 'L'
        if z > 0.30:
            return between('Shin' + side, 'Thigh' + side, (z - 0.47) / 0.16)
        return between('Foot' + side, 'Shin' + side, (z - 0.112) / 0.096)
    if i in (28, 29):
        side = 'R' if i == 28 else 'L'
        # Split loafer forefoot cleanly onto ToeL/R forward of ball hinge!
        ball_y = -0.118 if side == 'R' else -0.068
        toe_w = ease((ball_y - y) / 0.036) * ease((0.065 - z) / 0.032)
        if toe_w > 0.01:
            return {'Foot' + side: 1.0 - toe_w, 'Toe' + side: toe_w}
        return {'Foot' + side: 1.0}
    if i in (21, 22):
        side = 'R' if i == 21 else 'L'
        if z > 1.445 and abs(x) < 0.165:
            return between('Shoulder' + side, 'Chest', (0.150 - abs(x)) / 0.055)
        if z > 1.405:
            return between('Arm' + side, 'Shoulder' + side, (0.175 - abs(x)) / 0.055)
        if z < 1.093:
            return between('Hand' + side, 'Fore' + side, (z - 1.03) / 0.063)
        return between('Fore' + side, 'Arm' + side, (z - 1.211) / 0.136)
    if i in (23, 30):
        return {'HandR': 1.0}
    if i in (25, 26):
        return {'Blade': 1.0}
    if i in (24, 27, 31):
        return {'HandL': 1.0}
    raise ValueError(i)


def _solve_hips_drop(pelvis, shift, base_drop, feet):
    drop = base_drop
    hips = R['Hips']
    for side in ('L', 'R'):
        ankle = feet[side][0]
        h, k, a = R['Thigh' + side], R['Shin' + side], R['Foot' + side]
        reach = (k - h).length + (a - k).length - 0.002
        delta = pelvis @ (h - hips) + hips + V((shift, 0, 0)) - ankle
        horiz2 = delta.x * delta.x + delta.y * delta.y
        if horiz2 < reach * reach:
            low = delta.z - sqrt(reach * reach - horiz2)
            drop = 0.5 * (drop + low + sqrt((drop - low) ** 2 + 0.004 ** 2))
    return drop


def _scabbard(d, sway, effort):
    # The sheath shares the left palm weights. Keep its full length outboard:
    # elbow absorbs torso yaw, mouth above and outside the skirt.
    shoulder = d['ShoulderL'] @ R['ArmL']
    x = max(.355, shoulder.x + .202) + .049 * effort
    wrist = V((x, shoulder.y - .106 + .064 * sway, shoulder.z - .382 + .048 * effort))
    solve_arm(d, R, 'L', wrist)
    d['HandL'] = at(R['HandL'], rot(6 + 13 * effort + 5 * sway, -6, -7),
                    d['ForeL'] @ R['HandL'])


def _locomotion_and_base(clip, t):
    phase = t * tau
    running = clip == 'Run'
    walking = clip == 'Walk'
    moving = running or walking
    dodge = clip == 'Dodge'
    guard = clip == 'Guard'

    if walking:
        mc = sample_mocap('Walk_Loop_Rig', t)
    elif running:
        mc = sample_mocap('Sprint_Loop_Rig', t)
    elif dodge:
        mc = sample_mocap('Roll_Rig', t)
    else:
        mc = sample_mocap('Sword_Idle_Rig', t)

    hip_osc = mc['hip_osc']
    bm = mc['bones']
    breath = sin(phase)
    sway = sin(phase - 0.58)
    swing = cos(phase) if moving else 0.0

    if walking:
        # Purposeful martial stride (distinct from CenJi's upright parasol walk)
        effort = 0.55
        lean = 6.5 + 0.35 * bm['Chest'][0] + 0.8 * cos(2 * phase)
        twist = clamp(bm['Hips'][2] * 0.75, -10.0, 10.0) - 6.0 * swing
        turn = clamp(bm['Chest'][2] * 0.85, -12.0, 12.0) + 9.0 * swing + 6.0
        tilt = clamp(bm['Hips'][1] * 0.45, -3.5, 3.5)
        shift = clamp(hip_osc[0] * 0.72, -0.028, 0.028) + 0.012 * breath
        drop = 0.032 - clamp(hip_osc[2] * 0.60, -0.024, 0.024)
        flare = 0.45 * sin(2 * phase - 1.0)
    elif running:
        # Low-gravity athletic katana sprint!
        effort = 1.0
        lean = 21.0 + 0.25 * bm['Chest'][0] + 1.6 * cos(2 * phase)
        twist = clamp(bm['Hips'][2] * 0.45, -13.0, 13.0) - 7.5 * swing
        turn = clamp(bm['Chest'][2] * 0.48, -18.0, 18.0) + 12.5 * swing + 12.0
        tilt = clamp(bm['Hips'][1] * 0.42, -5.0, 5.0) + 2.5 * sin(phase - 0.5)
        shift = clamp(hip_osc[0] * 0.80, -0.028, 0.028) + 0.012 * breath
        drop = 0.108 - clamp(hip_osc[2] * 0.50, -0.048, 0.048) + 0.020 * sin(2 * phase)
        flare = sin(2 * phase - 1.1)
    elif dodge:
        # Explosive low-profile dash-sidestep with blade tucked tight along waist
        shift, drop, lean, turn, tilt, effort, flare = spline(t, [
            (0.00, 0.000, 0.020,  6.0,   6.0,  0.0, 0.00, 0.00),
            (0.14, -0.055, 0.155, 22.0, -16.0, -9.0, 0.58, -0.25),
            (0.32,  0.125, 0.245, 32.0,  28.0, 20.0, 1.00,  1.00),
            (0.52,  0.148, 0.165, 26.0,  34.0, 14.0, 0.96,  0.76),
            (0.72,  0.062, 0.140, 18.0,  16.0, -5.0, 0.64,  0.42),
            (0.88,  0.016, 0.055,  9.0,   4.0, -2.0, 0.22,  0.14),
            (1.00,  0.000, 0.020,  6.0,   6.0,  0.0, 0.00,  0.00),
        ])
        shift, drop, lean, turn = roll_weight(mc, t, shift, drop, lean, turn)
        twist = 0.40 * turn
    elif guard:
        # Crisp katana parry guard: deep coiled footing, blade diagonally across chest
        effort = 0.72
        lean = 9.0 + 1.2 * breath
        twist = -18.0 + 1.6 * sway
        turn = 24.0 + 2.0 * breath
        tilt = -3.0 + 0.8 * breath
        shift = 0.008 * breath
        drop = 0.088 + 0.010 * (1.0 - cos(phase))
        flare = 0.15 * breath
    else:
        # Martial sword-ready Idle (poised lower center than CenJi, subtle blade-tip vigilance)
        effort = 0.15
        lean = 4.2 + 1.15 * breath + 0.22 * bm['Chest'][0]
        twist = -8.0 + 1.6 * sway + 0.22 * bm['Hips'][2]
        turn = 10.0 + 2.4 * sway + 0.28 * bm['Chest'][2]
        tilt = -1.2 * breath
        shift = .037 + clamp(hip_osc[0] * 0.65, -0.012, 0.012) + 0.008 * breath
        drop = 0.026 + 0.006 * (1.0 - cos(phase)) - clamp(hip_osc[2] * 0.45, -0.006, 0.006)
        flare = 0.0

    pelvis = rot(3.0 * effort, tilt * 0.35, twist)
    feet = {}
    for side, s in [('L', 1), ('R', -1)]:
        if moving:
            u = (t + (0.0 if s > 0 else 0.5)) % 1.0
            heel, toe = SOLE[side]
            stance_x = (0.105 if s > 0 else -0.105) + (0.008 * s if running else 0.0)
            feet[side] = foot_locomotion(
                side, u, clip, CLIP_FRAMES[clip], heel, toe, 0.112, stance_x,
                toe_out_deg=TOE_OUT[side], walk_flat=WALK_FLAT, walk_off=WALK_OFF,
                run_contact=RUN_CONTACT, step_lift_scale=1.02 if running else 0.96,
                toe_hinge=R['Toe' + side] - R['Foot' + side],
                toe_flex_scale=0.92,
            )
        elif dodge:
            lift, spread, sweep, tb = spline(t, [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.16, 0.03, 0.04, -0.02, -4.0),
                (0.34, 0.13, 0.22, -0.07, -14.0),
                (0.52, 0.05, 0.26, -0.08, -6.0),
                (0.70, 0.00, 0.16, -0.04,  0.0),
                (0.88, 0.01, 0.05, -0.01, -2.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ] if s > 0 else [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.18, 0.00, 0.00, 0.00,  0.0),
                (0.38, 0.03, -0.14, 0.08, -10.0),
                (0.54, 0.18, -0.11, 0.14, -14.0),
                (0.74, 0.09, -0.05, 0.08, -6.0),
                (0.90, 0.00, 0.00, 0.00,  0.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ])
            feet[side] = (R['Foot' + side] + V((spread, sweep, max(0.0, lift))),
                          rot(0, 0, (-12 if s > 0 else -6) * effort), tb)
        elif guard:
            off = V((0.032, -0.070, 0.0)) if s > 0 else V((-0.038, 0.068, 0.0))
            feet[side] = (R['Foot' + side] + off, rot(0, 0, -8 if s > 0 else 12), 0.0)
        else:
            # Grounded martial idle foot placement
            feet[side] = (R['Foot' + side] + V((.027 * s, .07 * s, 0)), rot(), 0.0)

    drop = _solve_hips_drop(pelvis, shift, drop, feet)
    d = {'Root': M.Identity(4)}
    d['Hips'] = M.Translation((shift, 0.0, -drop)) @ at(R['Hips'], pelvis)
    d['Spine'] = d['Hips'] @ at(R['Spine'], rot(lean * 0.56, 1.8 * breath + tilt * 0.35, (turn - twist) * 0.55))
    d['Chest'] = d['Spine'] @ at(R['Chest'], rot(lean * 0.44, -breath + tilt * 0.25, (turn - twist) * 0.45))
    d['Neck'] = d['Chest'] @ at(R['Neck'], rot(-lean * 0.36, 0.8 * breath, -turn * 0.34))
    d['Head'] = d['Neck'] @ at(R['Head'], rot(-lean * 0.34, 1.1 * breath, -turn * 0.36 + 1.8 * sway))
    d['Hair'] = d['Head'] @ at(R['Hair'], rot(28.0 * effort + 2.2 * breath + 4.0 * flare, 3.6 * breath - tilt, -4.0 * swing))
    d['Ends'] = d['Hair'] @ at(R['Ends'], rot(12.0 * effort + 4.5 * sin(phase - 0.85) + 5.0 * flare, 3.8 * sway, -3.0 * swing))

    knees = {}
    for side, s in [('L', 1), ('R', -1)]:
        pos, ang, tb = feet[side]
        knee = solve_leg_toe(d, R, side, pos, ang, tb, pole=V((0.12 if s > 0 else -0.12, -1.0, 0.0)))
        knees[side] = knee
        forward = max(0.0, -knee.y)
        lift = ease(forward / 0.34)
        d['Skirt' + side] = d['Hips'] @ M.Translation((0.016 * s * effort, -0.024 * lift, 0.036 * lift)) @ at(
            R['Skirt' + side], rot(-74.0 * forward + 36.0 * max(0.0, knee.y), -s * 9.0 * effort, 0.0))

    max_fwd = max(0.0, -knees['L'].y, -knees['R'].y)
    max_back = max(0.0, knees['L'].y, knees['R'].y)
    d['SkirtF'] = d['Hips'] @ M.Translation((0.0, -0.032 * ease(max_fwd / 0.32), 0.026 * ease(max_fwd / 0.32))) @ at(
        R['SkirtF'], rot(-64.0 * max_fwd - 4.0 * effort, 0.0, 0.0))
    d['SkirtB'] = d['Hips'] @ at(R['SkirtB'], rot(52.0 * max_back + 14.0 * effort + 5.0 * flare, 0.0, 0.0))

    d['ShoulderL'] = d['Chest'] @ at(R['ShoulderL'], rot(2 * effort, 2, -4 * effort))
    d['ShoulderR'] = d['Chest'] @ at(R['ShoulderR'], rot(-6 * effort, -5 * effort, -5 * swing))
    _scabbard(d, swing if moving else .32 * sway, effort)
    centre = d['Chest'] @ R['Chest']
    if guard:
        target = (-.218, -.43, -.086 + .014 * breath)
        yaw, pitch = 34, 48 + 2 * sway
    elif running:
        target = (-.435, .116 - .105 * swing, -.248 + .038 * swing)
        yaw, pitch = -136 + 7 * swing, -32 + 4 * sway
    elif walking:
        target = (-.348, -.114 - .112 * swing, -.304 + .018 * breath)
        yaw, pitch = -49 - 8 * swing, -48 + 5 * sway
    elif dodge:
        target = (-.197 - .266 * effort, -.344 + .369 * effort, -.124 - .08 * effort)
        yaw, pitch = -42 - 80 * effort, -16 - 5 * effort
    else:
        # Sword in front, sheath relaxed behind the weight-bearing hip.
        target = (-.197 + .014 * sway, -.344 - .022 * breath, -.124 + .018 * breath)
        yaw, pitch = -42 + 4 * sway, -16 + 3 * breath
    solve_arm(d, R, 'R', centre + V(target))
    aim_grip(d, R, 'Blade', BLADE_VEC_REST, yaw, pitch)
    return d


# The four clips share a continuous 30 Hz timeline, including the carry
# between the early repeat cue and the next wind-up. Coordinates in metres.
_BEATS = (0, 18, 36, 56, 80)


def _track(keys):
    return [(f / _BEATS[-1], *pose) for f, *pose in keys]


# Frame, hip position, pelvis yaw, forward bend, side bend, shoulder yaw.
# The poses are in a turning frame. Feet below are in stage coordinates.
# A tight draw opens into a low cut, a tall return, a travelling turn,
# and a braced finish. Pause the body before seating the blade.
_GUARD = (.032, -.014, 1.012, 18, 3, 2, 26)
_WEIGHT = _track([
    (0, *_GUARD),
    (2, .067, .005, .930, 31, 14, 7, 44),
    (4, .048, -.042, .790, 19, 35, 6, 48),
    (6, -.058, -.147, .725, -22, 37, -9, 4),
    (9, -.168, -.285, .765, -39, 25, -23, -55),
    (11, -.189, -.303, .793, -38, 14, -17, -68),
    (13, -.185, -.290, .810, -36, 11, -13, -67),
    (17, -.148, -.214, .958, -21, -3, -4, -47),
    (19, -.158, -.225, .979, -10, -7, -9, -40),
    (21, -.089, -.271, .957, 15, 5, -11, -19),
    (24, .099, -.321, .835, 37, 25, 12, 44),
    (26, .165, -.342, .779, 45, 33, 19, 68),
    (28, .161, -.329, .789, 43, 30, 18, 71),
    (32, .115, -.165, .914, 14, 14, 5, 38),
    (36, .086, -.167, .935, 5, 8, 4, 32),
    (38, .084, -.164, .915, 1, 9, 6, 33),
    (40, .028, -.198, .878, -10, 20, 2, 19),
    (42, -.110, -.211, .738, -37, 35, -10, -22),
    (44, -.231, -.204, .701, -49, 38, -19, -53),
    (46, -.284, -.149, .806, -50, 24, -13, -68),
    (48, -.279, -.157, .930, -49, 9, -3, -66),
    (50, -.257, -.215, .975, -40, 1, 6, -58),
    (52, -.152, -.170, .943, -26, 9, 7, -40),
    (54, -.051, -.101, .945, -22, 7, 1, -34),
    (56, -.015, -.061, .939, -21, 4, -5, -30),
    (58, .048, -.059, .981, -19, -4, -4, -31),
    (60, .034, -.060, .980, -10, -13, 2, -22),
    (62, .055, -.115, .889, 11, 2, 7, -5),
    (65, .130, -.200, .616, 33, 42, 10, 34),
    (67, .114, -.155, .554, 38, 49, 15, 52),
    (69, .103, -.135, .558, 36, 46, 15, 54),
    (71, .064, -.085, .778, 25, 33, 9, 36),
    (74, .060, -.053, .953, 8, 6, -5, 12),
    (76, .044, -.064, .991, 8, 1, -4, 13),
    (78, .022, -.032, 1.009, 15, 2, 0, 24),
    (80, *_GUARD),
])

# Unwrapped yaw keeps the body going through the back view in one direction.
_TURN = _track([
    (0, 0), (37, 0), (40, -12), (42, -28), (44, -55), (46, -98),
    (48, -161), (50, -245), (52, -327), (54, -355), (56, -360), (80, -360),
])


def _turn(frame):
    return spline(frame / _BEATS[-1], _TURN)[0]


# Each footfall has a takeoff, landing, clearance and a fixed landing pose.
# Offsets bend the flight path around the support leg during the turn.
_RIGHT = (-.092, .104, -12)
_LEFT = (.157, -.279, 18)
_STEPS = {
    'R': [(2, 8, .092, (-.284, -.395, -28), (-.067, -.018)),
          (26, 31, .113, (-.171, .030, -35), (-.064, .009)),
          (37, 41, .124, (-.140, -.083, -105), (-.067, .052)),
          (45, 49, .184, (-.272, -.324, -310), (.103, -.114)),
          (51.6, 57, .173, (-.258, .296, -373), (-.100, .017)),
          (68, 73, .098, (*_RIGHT[:2], _RIGHT[2]-360), (-.044, .025))],
    'L': [(11, 16, .078, (-.018, .029, 14), (.064, .021)),
          (18, 24, .169, (.278, -.407, 25), (.065, -.025)),
          (41, 45, .185, (-.388, -.090, -188), (-.063, -.179)),
          (49, 51.4, .141, (.112, -.058, -342), (-.020, .167)),
          (60, 64, .161, (*_LEFT[:2], _LEFT[2]-360), (.055, -.124))],
}


def _step(side, frame):
    x, y, yaw = _LEFT if side == 'L' else _RIGHT
    lift = roll = 0.
    for start, end, height, mark, bow in _STEPS[side]:
        if frame <= start:
            break
        if frame >= end:
            x, y, yaw = mark
            continue
        u = (frame - start) / (end - start)
        arc = sin(pi * u) ** 2
        lift = height * arc
        roll = (24 - 38*u) * arc
        s = u*u*(3 - 2*u)
        x, y, yaw = V((x, y, yaw)).lerp(V(mark), s)
        x += bow[0] * arc
        y += bow[1] * arc
        break
    ankle = V((x, y, R['Foot' + side].z + lift))
    # Drive the back heel from the toe joint during the deep final cut.
    # Hold the forefoot in place until its recovery step starts.
    heel = 0.
    if side == 'R':
        heel = 39 * ease((frame - 64) / 3) * ease((71 - frame) / 3)
        toe = R['ToeR'] - R['FootR']
        ankle += rot(z=yaw - TOE_OUT[side]) @ (toe - rot(heel) @ toe)
        ankle.z += .003 * ease(heel / 28)  # rounded front of the sole
    return ankle, yaw, roll, heel


def _stance(d, frame, centre, pelvis, facing):
    feet = {side: _step(side, frame) for side in ('L', 'R')}
    for side, (ankle, *_) in feet.items():
        a, b, c = (R[key + side] for key in ('Thigh', 'Shin', 'Foot'))
        reach = (b - a).length + (c - b).length - .012
        offset = pelvis @ (a - R['Hips'])
        span = centre + offset - ankle
        limit = ankle.z - offset.z + sqrt(max(0., reach**2 - span.xy.length_squared))
        centre.z = .5 * (centre.z + limit - sqrt((centre.z - limit)**2 + .018**2))
    d['Hips'] = at(R['Hips'], pelvis, centre)
    knees = {}
    for side, (ankle, yaw, roll, heel) in feet.items():
        # Share twist between the toe direction and the turning pelvis. A
        # shortest-arc swing alone would leave the stocking facing the camera.
        pivot = ease((frame - 34) / 5) * ease((55 - frame) / 5)
        direction = .58*yaw + .42*facing
        steering = facing + clamp(.25*(yaw - facing), -12, 12) + (17 if side == 'L' else -17)
        direction += pivot * (steering - direction)
        toe = rot(roll + heel, 0, yaw - TOE_OUT[side])
        pole = rot(z=direction) @ V((0, -1, 0))
        knee = solve_leg_toe(d, R, side, ankle, toe, -.6*roll - heel, pole)
        hip = d['Hips'] @ R['Thigh' + side]
        for name, child, origin, dest, angle in (
                ('Thigh', 'Shin', hip, knee, .66*facing + .34*yaw),
                ('Shin', 'Foot', knee, ankle, .24*facing + .76*yaw)):
            key = name + side
            turn = rot(z=angle)
            swing = align(R[child + side] - R[key], turn.inverted() @ (dest - origin))
            d[key] = at(R[key], turn @ swing, origin)
        knees[side] = knee
    return knees


# Wrist target relative to the upper chest, yaw from -Y, pitch above the horizon.
_HIGH = (-.289, -.274, .205, -45, 51)
_LOW = (.067, -.424, -.123, 31, -14)
_OPEN = (-.266, -.269, .271, -29, 67)
_ARCS = (
    [(.22, -.408, -.210, .014, 96, -14),
     (.34, -.356, -.363, -.045, 44, -9),
     (.46, -.28, -.492, .005, -8, 6),
     (.605, -.395, -.316, .126, -59, 29),
     (.722, -.413, -.268, .144, -65, 31),
     (.89, -.334, -.283, .170, -50, 39), (1, *_HIGH)],
    [(0, *_HIGH), (.115, -.298, -.242, .223, -42, 51),
     (.28, -.184, -.443, .058, -19, 26),
     (.416, -.026, -.509, -.116, 14, -8),
     (.555, .125, -.399, -.196, 52, -32),
     (.66, .142, -.363, -.182, 58, -29),
     (.85, .106, -.385, -.113, 42, -16), (1, *_LOW)],
    [(0, *_LOW), (.135, .086, -.366, -.081, 35, -16),
     (.255, .060, -.407, -.062, 24, -9),
     (.40, -.120, -.339, -.068, -6, 18),
     (.50, -.221, -.251, -.036, -14, 41),
     (.60, -.231, -.222, .062, -13, 68),
     (.72, -.167, -.165, .231, -16, 92),
     (.82, -.198, -.218, .255, -19, 82),
     (.94, -.265, -.263, .272, -28, 66), (1, *_OPEN)],
    [(0, *_OPEN), (.114, -.267, -.257, .318, -32, 77),
     (.194, -.216, -.266, .351, -21, 76),
     (.256, -.151, -.431, .242, -8, 52),
     (.434, -.124, -.541, -.071, 5, -11),
     (.54, -.107, -.447, -.208, 14, -37),
     (.595, -.118, -.438, -.202, 17, -36),
     (.702, -.305, -.385, -.045, 53, -12),
     (.81, -.409, -.210, .015, 96, -14)],
)

_MOUTH = V((.282, -.095, 1.016))
_SAYA = V((.556, .337, .395)) - _MOUTH
_FORTE = V((-.333, -.102, .89))
_STEEL = BLADE_TIP_REST - _FORTE
_GRIP = R['Blade']
_EXIT = rot(12, 0, 101)
_SAYA_REST = _EXIT.inverted() @ align(_SAYA, _EXIT @ V((0, -1, 0)))
# Match the curvature to the scabbard with the edge up, independent of the wrist.
_EDGE = _SAYA_REST @ align(_STEEL, _SAYA)
_SAG = V((-.525, -.179, .553)) - _FORTE
_BOW = V((.434, .121, .715)) - _MOUTH


def _flat(v):
    v = v.copy()
    v.y = 0
    return v.normalized()


_EDGE = align(_flat(_EDGE @ _SAG), _flat(_SAYA_REST @ _BOW)) @ _EDGE


def _reach(d, side, wrist, pole=None):
    # Ease the last 65 mm of extension so the elbow does not lock then spring back.
    a, b, c = (R[k + side] for k in ('Arm', 'Fore', 'Hand'))
    shoulder = d['Shoulder' + side] @ a
    arm = wrist - shoulder
    soft = (a - b).length + (b - c).length - .071
    if arm.length > soft:
        u = (arm.length - soft) / .065
        wrist = shoulder + arm.normalized() * (soft + .065 * u / sqrt(1 + u*u))
    solve_arm(d, R, side, wrist, pole=pole)


# Palm roll and flex (degrees) keep the long counterweight clear of the cuffs.
_PALM = (
    [(0, 51, 29), (.115, 38, 23), (.215, 12, 16), (.326, 35, -10),
     (.44, 12, -29), (.56, 0, -8), (.73, 0, 0), (1, 0, 0)],
    [(0, 0, 0), (.24, 0, -14), (.44, 0, -32), (.59, -5, -41),
     (.76, 0, -32), (1, 0, -32)],
    [(0, 0, -32), (.17, 5, -38), (.31, 5, -33), (.47, 0, -12),
     (.61, 0, 0), (1, 0, 0)],
    [(0, 0, 0), (.26, 0, -11), (.44, 2, -26), (.565, 8, -33),
     (.677, 46, -13), (.75, 22, 9), (.825, 12, 23), (.93, 45, 26), (1, 51, 29)],
)


# Rotate the cutting plane through each crossing so the pommel clears the
# flared cuff. Keep the steel coaxial with the scabbard during entry and exit.
_EDGE_ROLL = (
    [(0, 0, 0, 0), (.235, 0, 0, 0), (.32, -8, 1, 6), (.39, -12, 12, 10),
     (.495, -3, 8, 1), (.65, 0, 0, 0), (1, 0, 0, 0)],
    [(0, 0, 0, 0), (.23, 0, 0, 0), (.395, 4, 9, -5),
     (.56, 13, 14, -15), (.79, 6, 14, -8), (1, 6, 14, -8)],
    [(0, 6, 14, -8), (.17, 9, 10, -10), (.31, 6, 11, -7),
     (.48, 1, 3, -2), (.65, 0, 0, 0), (1, 0, 0, 0)],
    [(0, 0, 0, 0), (.255, 0, 0, 0), (.41, 4, 10, -6), (.525, 8, 15, -10),
     (.63, -5, 29, 6), (.692, -13, 5, 10), (.808, 0, 0, 0), (1, 0, 0, 0)],
)


def _katana(d, i, t, lag, load):
    # During the first and last 4 frames solve the right hand from the mouth.
    # In between, let the two wrists follow separate arcs.
    x, y, z, yaw, pitch = spline(t, _ARCS[i])
    if i == 0:
        u = .58 * ease(t / .225) + .42 * clamp(t / .225)
        free = ease((t - .215) / .165)
    elif i == 3:
        u = .58 * ease((1 - t) / .188) + .42 * clamp((1 - t) / .188)
        free = ease((.818 - t) / .177)
    else:
        u = free = 1.0
    _scabbard(d, .75 * lag, load)
    mouth = V((.262, -.215, 1.115)).lerp(V((.488, -.214, 1.082)), u)
    draw_rot = rot(21 - 7*u, 0, 111 - 15*u)
    sheath = draw_rot @ _SAYA_REST
    left = (mouth + sheath.to_3x3() @ (R['HandL'] - _MOUTH)).lerp(d['HandL'] @ R['HandL'], free)
    sheath = mix_rot(sheath, d['HandL'], free)
    _reach(d, 'L', left)
    d['HandL'] = at(R['HandL'], sheath, d['ForeL'] @ R['HandL'])
    angle = draw_rot if free == 0 else rot(-pitch, 0, yaw)
    # The spine and the scabbard both bow. Lead the point along the measured
    # centreline and align the blade at the throat as the insertion depth changes.
    depth = .717 - .757*u
    side = _flat(_SAYA_REST @ _BOW)
    tangent = V((0, -1, 0))
    tilt = (.18 - .235*max(0., depth)) * (1-free)
    curve = align(tangent, tangent + side * tilt)
    angle = angle @ curve
    edge = angle @ rot(y=-26*free) @ _EDGE
    # Rotate the cuff and hand continuously with the hilt instead of computing
    # a shortest-arc rotation from a nearly antiparallel forearm every frame.
    guard = angle @ rot(y=9) @ align(_STEEL, V((0, -1, 0)))
    tip = d['HandL'] @ _MOUTH + draw_rot @ (tangent * depth + side * (.108*depth*(.806-depth) - .004))
    grip = tip + (draw_rot @ curve @ _EDGE).to_3x3() @ (_GRIP - BLADE_TIP_REST)
    # Keep the elbow outboard while unsheathing. Share the roll between the
    # forearm and wrist so that the palm stays on the same point of the handle.
    palm = rot(*spline(t, _PALM[i]))
    hand = guard @ palm
    pole = V((-.97, .64, -.69)).lerp(V((-.6, .6, -1)), free)
    target = d['Chest'] @ R['Chest'] + V((x, y, z))
    for _ in range(4):
        wrist = grip + hand.to_3x3() @ (R['HandR'] - _GRIP)
        _reach(d, 'R', wrist.lerp(target, free), pole)
        fore = d['ForeR'].to_3x3().to_4x4()
        hand = mix_rot(guard, fore, .36 - .135 * free) @ palm
    axis = (R['HandR'] - R['ForeR']).normalized()
    _, roll = (fore.inverted() @ hand).to_quaternion().to_swing_twist('Z')
    d['ForeR'] = d['ForeR'] @ at(R['ForeR'], M.Rotation(-.55 * roll, 4, axis))
    d['HandR'] = at(R['HandR'], hand, d['ForeR'] @ R['HandR'])
    edge = edge @ rot(*spline(t, _EDGE_ROLL[i]))
    d['Blade'] = at(_GRIP, edge, d['HandR'] @ _GRIP)


# Tilt, bank, sweep and the independent counter-swing of the scabbard.
_PLANE = _track([
    (0, 0, 0, 7, 0), (3, 8, 6, 15, 0), (5, 11, 2, 4, 0),
    (8, 4, 2, 2, 12), (12, -3, 5, -11, 41), (16, -4, 1, -10, 12),
    (19, -5, -4, -5, 4), (23, 0, 2, -3, 0), (27, 3, 6, 10, -14),
    (30, 2, 8, 12, -8), (35, -2, 2, 9, 4), (39, 4, -4, 10, 3),
    (43, 8, 0, 8, 19), (46, 4, -3, 1, 34), (49, -1, 0, 4, 13),
    (52, 0, -3, 7, 4), (55, 0, -2, -7, 14), (59, -4, 1, -4, 11),
    (62, -5, 0, 2, 2), (65, -6, 0, 3, 6), (68, -5, 4, 6, 16),
    (70, -3, 4, 9, 12), (73, -13, -9, 0, 0), (75, -5, -3, -7, 0),
    (78, 0, 0, 4, 0), (80, 0, 0, 7, 0),
])


def _arms(d, i, t, plane, effort, lag):
    pitch, bank, turn, counter = plane
    swing = rot(pitch, bank, turn)
    anchor = V((0, -.048, 1.275))
    guide = at(R['Chest'], swing.inverted() @ d['Chest'].to_3x3().to_4x4(), anchor)
    arms = {'Chest': guide}
    for side, sign in [('L', 1), ('R', -1)]:
        arms['Shoulder' + side] = guide @ at(
            R['Shoulder' + side], rot(4 * effort, -5 * sign * effort, 7 * lag))
    _katana(arms, i, t, lag, effort)
    follow = d['Chest'] @ guide.inverted()
    for key in arms:
        if key != 'Chest':
            d[key] = follow @ arms[key]
    # The sword arm drives across the body. Swing the left elbow back on
    # the opening stroke and carry the entire scabbard through the reversal.
    draw_back = at(d['ShoulderL'] @ R['ArmL'], rot(counter, -.32 * abs(counter), 0))
    for key in ('ArmL', 'ForeL', 'HandL'):
        d[key] = draw_back @ d[key]


def _panels(d, knees, effort, lag):
    local = d['Hips'].inverted()
    front = back = 0.
    for side, sign in [('L', 1), ('R', -1)]:
        knee = local @ knees[side]
        fwd = max(0., -knee.y)
        front = max(front, fwd)
        back = max(back, knee.y)
        lift = ease(fwd / .34)
        flare = max(0., sign*knee.x - .15)
        d['Skirt' + side] = d['Hips'] @ M.Translation((.018*sign*effort, -.025*lift, .036*lift)) @ at(
            R['Skirt' + side], rot(-73*fwd - 6*effort, -sign*(9*effort + 78*flare) - 10*lag, -14*lag))
    lift = ease(front / .32)
    d['SkirtF'] = d['Hips'] @ M.Translation((0, -.030*lift, .028*lift)) @ at(
        R['SkirtF'], rot(-76*front - 8*effort, -8*lag, 0))
    d['SkirtB'] = d['Hips'] @ at(R['SkirtB'], rot(53*back + 21*effort + 14*abs(lag), -12*lag, 0))


def _form(i, t, idle=0.):
    if i == 2:
        # Start the sweep promptly and leave space to tuck the elbow through
        # the fastest part of the pivot without a one-frame spike at the tip.
        (t,) = spline(t, [(0, 0), (.10, .118), (.19, .224), (.30, .329), (.40, .414),
                        (.5, .496), (.60, .586), (.65, .639), (.71, .713), (.80, .841), (.94, .956), (1, 1)])
    frame = _BEATS[i] + CLIP_FRAMES['Slash' + str(i + 1)] * t
    u = frame / _BEATS[-1]
    x, y, z, belt, lean, bank, turn = spline(u, _WEIGHT)
    breath = .5 - .5*cos(tau*idle)
    shift = sin(tau*idle)
    centre = V((x - .036*breath, y + .014*shift, z - .022*breath))
    lean += 4*breath
    bank -= 3*breath
    turn += 5*shift
    belt -= 3*shift
    effort = .25 + .75*ease((.97 - z) / .19)

    yaw = _turn(frame)
    follow = ease(frame / 3) * ease((80 - frame) / 4)
    upcoming = turn + follow * (spline(u + 2/_BEATS[-1], _WEIGHT)[-1] - turn)

    def trail(delay):
        value = spline((frame - delay)/_BEATS[-1], _WEIGHT)[-1] + _turn(frame - delay)
        return follow * clamp((turn + yaw - value) / (40 + 12*delay), -1, 1)

    lag, ends = trail(3), trail(6)
    d = {'Root': M.Identity(4)}
    pelvis = rot(.35*lean, .31*bank, belt)
    knees = _stance(d, frame, centre, rot(z=yaw) @ pelvis, belt + yaw)
    _panels(d, knees, effort, lag)

    # Spot the target just before the shoulders complete the turn.
    spot = .48 * (_turn(frame + 1.5) - yaw)
    upper = {}
    base = at(R['Hips'], pelvis, centre)
    upper['Spine'] = at(R['Spine'], rot(.81*lean, .79*bank, .52*belt + .48*turn), base @ R['Spine'])
    upper['Chest'] = at(R['Chest'], rot(lean, bank, turn), upper['Spine'] @ R['Chest'])
    upper['Neck'] = at(R['Neck'], rot(.56*lean, .66*bank, .56*turn + .54*spot), upper['Chest'] @ R['Neck'])
    upper['Head'] = at(R['Head'], rot(2 + .21*lean, .45*bank, .31*upcoming + spot - 3*shift),
                       upper['Neck'] @ R['Head'])
    upper['Hair'] = upper['Head'] @ at(R['Hair'], rot(20*effort + 11*abs(lag) + 3*breath, -23*lag, -32*lag))
    upper['Ends'] = upper['Hair'] @ at(R['Ends'], rot(15*abs(ends) + 2*shift, -25*ends, -24*ends))

    plane = spline(u, _PLANE)
    if i == 3:
        # Brake, lift the wrist clear, then let the point wait at the mouth.
        t += .038 * ease((frame - 68) / 3.5) * ease((75 - frame) / 3.5)
    _arms(upper, i, t, plane, effort, lag)
    pivot = at(centre, rot(z=yaw))
    for key, pose in upper.items():
        d[key] = pivot @ pose
    return d


def redwing(clip, t):
    if clip.startswith('Slash'):
        return _form(int(clip[-1]) - 1, t)
    if clip == 'Idle':
        return _form(0, 0., t)
    return _locomotion_and_base(clip, t)
