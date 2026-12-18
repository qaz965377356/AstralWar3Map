"""Redwing (赤蝶刀使) upgraded 29-bone skeleton and independent katana 9-clip choreography.
Metres, Blender Z up, faces -Y, 30 fps.
"""
from math import cos, sin, pi, tau, sqrt
from mathutils import Vector as V, Matrix as M
from retarget import (
    FPS, CLIP_FRAMES, VELOCITY, rot, at, align, clamp, ease, mix_rot,
    spline, roll_weight, strike_body, solve_arm, aim_grip, sample_mocap, solve_leg_toe, foot_locomotion,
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


# Tip directions and relative wrist targets for descending cut, rising return,
# cross-cut and overhead finish. The carry pose is shared by adjacent takes.
_CARRY = ((-.29, -.29, -.14, -37, -17), (.11, -.405, -.205, 35, -30),
          (-.37, -.27, .10, -51, 25), (.10, -.398, -.038, 40, 4),
          (-.23, -.29, -.205, -18, -35))
_CUTS = (
    ('Sword_Attack_Rig', (.18, .38, .49), -29, 43, .067,
     (-.43, -.22, .27, -48, 51), (.135, -.459, -.144, 42, -26)),
    ('Punch_Cross_Rig', (.17, .38, .49), 42, -20, .062,
     (.17, -.405, -.186, 46, -38), (-.473, -.31, .16, -49, 36)),
    ('Punch_Jab_Rig', (.21, .405, .53), -42, 51, .076,
     (-.55, -.085, 0, -76, -8), (.226, -.422, .018, 64, 5)),
    ('Sword_Attack_Rig', (.26, .46, .60), -18, 31, .105,
     (-.30, -.39, .355, -17, 57), (-.082, -.546, -.179, 9, -37)),
)


def _slash(clip, t):
    i = int(clip[-1]) - 1
    ref, timing, coil, hit, depth, start, end = _CUTS[i]
    d, knees, arc, load, lag, *_ = strike_body(R, TOE_OUT, clip, t, ref, timing, coil, hit, depth, 1.07)
    d['Hair'] = d['Head'] @ at(R['Hair'], rot(24.0 * load + 18.0 * abs(lag), -22.0 * lag, -24.0 * lag))
    d['Ends'] = d['Hair'] @ at(R['Ends'], rot(18.0 * abs(lag), -26.0 * lag, -18.0 * lag))

    for side, s in [('L', 1), ('R', -1)]:
        knee = knees[side]
        fwd = max(0.0, -knee.y)
        lift = ease(fwd / 0.34)
        d['Skirt' + side] = d['Hips'] @ M.Translation((0.018 * s * load, -0.025 * lift, 0.036 * lift)) @ at(
            R['Skirt' + side], rot(-70.0 * fwd - 6.0 * load, -s * 10.0 * load - 12.0 * lag, -14.0 * lag))
    max_fwd = max(0.0, -knees['L'].y, -knees['R'].y)
    max_back = max(0.0, knees['L'].y, knees['R'].y)
    d['SkirtF'] = d['Hips'] @ M.Translation((0.0, -0.030 * ease(max_fwd / 0.32), 0.028 * ease(max_fwd / 0.32))) @ at(
        R['SkirtF'], rot(-62.0 * max_fwd - 8.0 * load, -8.0 * lag, 0.0))
    d['SkirtB'] = d['Hips'] @ at(R['SkirtB'], rot(46.0 * max_back + 18.0 * load + 14.0 * abs(lag), -12.0 * lag, 0.0))

    _scabbard(d, lag, load)
    x, y, z, yaw, pitch = arc(_CARRY[i], start, end, _CARRY[i + 1])
    solve_arm(d, R, 'R', d['Chest'] @ R['Chest'] + V((x, y, z)))
    aim_grip(d, R, 'Blade', BLADE_VEC_REST, yaw, pitch)
    return d


def redwing(clip, t):
    if clip.startswith('Slash'):
        return _slash(clip, t)
    return _locomotion_and_base(clip, t)
