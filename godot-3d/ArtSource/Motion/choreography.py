"""Upgraded 34-bone skeleton and hybrid CC0-retargeted 9-clip choreography for Cen Ji (朱伞).
Metres, Blender Z up, faces -Y, 30 fps.
"""
from math import pi, tau, sin, cos, sqrt, radians
from mathutils import Vector as V, Matrix as M
from retarget import (
    FPS, CLIP_FRAMES, VELOCITY, rot, at, align, clamp, ease, mix_rot,
    spline, roll_weight, strike_body, solve_arm, aim_grip, sample_mocap, solve_leg_toe, foot_locomotion,
)

DURATION = dict(CLIP_FRAMES)
WALK_FLAT = (0.09, 0.38)
WALK_OFF = 0.57
RUN_CONTACT = 0.30
SOLE = {'L': (0.043, -0.152), 'R': (0.042, -0.151)}
TOE_OUT = {'L': 6.0, 'R': -13.0}

BONES = {}


def joint(name, parent, xyz, end):
    BONES[name] = (parent, V(xyz), V(end))


# Core spine + new Neck bone
joint('Root', None, (0, 0, 0), (0, 0, 0.2))
joint('Hips', 'Root', (0.04, 0.008, 1.055), (0.035, 0, 1.205))
joint('Spine', 'Hips', (0.035, 0, 1.205), (0.008, -0.008, 1.386))
joint('Chest', 'Spine', (0.008, -0.008, 1.386), (-0.01, -0.01, 1.576))
joint('Neck', 'Chest', (-0.01, -0.01, 1.576), (-0.01, -0.01, 1.636))
joint('Head', 'Neck', (-0.01, -0.01, 1.636), (-0.01, 0, 1.833))

# Hair & braid secondary chains
joint('Hair', 'Head', (0, 0.11, 1.698), (0, 0.19, 1.372))
joint('Ends', 'Hair', (0, 0.19, 1.372), (0.05, 0.25, 1.08))
joint('Braid', 'Head', (0.104, -0.043, 1.68), (0.109, -0.165, 1.409))
joint('Tassel', 'Braid', (0.109, -0.165, 1.409), (0.123, -0.145, 1.278))

# Limbs with new ShoulderL/R (clavicles) and ToeL/R (forefoot hinges)
for side, h, k, a, toe_h, toe_t, clav, shoulder, elbow, wrist, hand in (
    (
        'L',
        (0.142, -0.003, 1.055), (0.091, -0.066, 0.561), (0.058, -0.094, 0.15),
        (0.058, -0.185, 0.025), (0.058, -0.255, 0.020),
        (0.055, -0.012, 1.522), (0.164, -0.018, 1.494),
        (0.323, -0.009, 1.271), (0.17, -0.128, 1.224), (0.095, -0.124, 1.204),
    ),
    (
        'R',
        (-0.056, 0.013, 1.055), (-0.082, 0.025, 0.561), (-0.132, 0.149, 0.15),
        (-0.132, 0.055, 0.025), (-0.132, -0.018, 0.020),
        (-0.055, 0.002, 1.542), (-0.161, 0.013, 1.53),
        (-0.255, -0.013, 1.274), (-0.325, -0.119, 1.061), (-0.362, -0.156, 0.992),
    ),
):
    joint('Thigh' + side, 'Hips', h, k)
    joint('Shin' + side, 'Thigh' + side, k, a)
    joint('Foot' + side, 'Shin' + side, a, toe_h)
    joint('Toe' + side, 'Foot' + side, toe_h, toe_t)
    joint('Shoulder' + side, 'Chest', clav, shoulder)
    joint('Arm' + side, 'Shoulder' + side, shoulder, elbow)
    joint('Fore' + side, 'Arm' + side, elbow, wrist)
    joint('Hand' + side, 'Fore' + side, wrist, hand)
    s = 1 if side == 'L' else -1
    joint('Skirt' + side, 'Hips', h, (h[0], -0.13, 0.91))
    joint('Train' + side, 'Hips', (s * 0.136, 0.068, 1.076), (s * 0.218, 0.191, 0.71))
    joint('Hem' + side, 'Train' + side, (s * 0.218, 0.191, 0.71), (s * 0.286, 0.276, 0.38))

joint('Sleeve', 'ArmL', (0.208, -0.015, 1.386), (0.402, 0, 1.142))
joint('Parasol', 'HandR', (-0.362, -0.158, 0.98), (-0.455, -0.291, 0.004))

P = {k: b[1] for k, b in BONES.items()}
FERRULE_REST = V((-0.454608, -0.29044, 0.004))
SHAFT_REST = FERRULE_REST - P['Parasol']


def walk_foot(side, u):
    heel, toe = SOLE[side]
    stance_x = 0.035 + (0.057 if side == 'L' else -0.057)
    return foot_locomotion(
        side, u, 'Walk', DURATION['Walk'], heel, toe, 0.15, stance_x,
        toe_out_deg=TOE_OUT[side], walk_flat=WALK_FLAT, walk_off=WALK_OFF,
        step_lift_scale=0.95, toe_flex_scale=0.88,
    )


def run_foot(side, u):
    heel, toe = SOLE[side]
    stance_x = 0.034 + (0.084 if side == 'L' else -0.084)
    return foot_locomotion(
        side, u, 'Run', DURATION['Run'], heel, toe, 0.15, stance_x,
        toe_out_deg=TOE_OUT[side] - (3.0 if side == 'L' else -4.0),
        run_contact=RUN_CONTACT, step_lift_scale=1.0, toe_flex_scale=0.92,
        toe_hinge=P['Toe' + side] - P['Foot' + side],
    )


def _solve_hips_drop(hips, pelvis, shift, base_drop, feet):
    drop = base_drop
    for side in ('L', 'R'):
        ankle = feet[side][0]
        h, k, a = P['Thigh' + side], P['Shin' + side], P['Foot' + side]
        reach = (k - h).length + (a - k).length - 0.003
        v = hips + V((shift, 0, 0)) + pelvis @ (h - hips) - ankle
        horiz2 = v.x * v.x + v.y * v.y
        if horiz2 < reach * reach:
            minimum = v.z - sqrt(reach * reach - horiz2)
            drop = 0.5 * (drop + minimum + sqrt((drop - minimum) ** 2 + 0.004 ** 2))
    return drop


def _apply_parasol(d, orient):
    """Constrain the ferrule by pitching around the palm. Never move the wrist."""
    grip = P['Parasol']
    pivot = d['HandR'] @ grip
    shaft = orient @ SHAFT_REST
    if pivot.z + shaft.z < .002:
        z = .002 - pivot.z
        horizontal = V((shaft.x, shaft.y, 0)).normalized()
        safe = horizontal * sqrt(max(0, shaft.length_squared - z * z)) + V((0, 0, z))
        orient = align(shaft, safe) @ orient
    d['Parasol'] = at(grip, orient, pivot)


def _locomotion_and_base(clip, t):
    d = {'Root': M.Identity(4)}
    phase = t * tau
    walking = clip == 'Walk'
    running = clip == 'Run'
    moving = walking or running
    dodge = clip == 'Dodge'
    guard = clip == 'Guard'

    if walking:
        mc = sample_mocap('Walk_Formal_Loop_Rig', t)
    elif running:
        mc = sample_mocap('Jog_Fwd_Loop_Rig', t)
    elif dodge:
        mc = sample_mocap('Roll_Rig', t)
    elif guard:
        mc = sample_mocap('Sword_Idle_Rig', t)
    else:
        mc = sample_mocap('Idle_Loop_Rig', t)

    hip_osc = mc['hip_osc']
    bm = mc['bones']
    breath = sin(phase)
    sway = sin(phase - 0.68)

    if walking:
        # Blend CC0 Walk_Formal biomechanics with graceful parasol-bearer poise.
        lean = 2.4 + 0.35 * bm['Chest'][0] + 0.6 * cos(2 * phase - 0.45)
        twist = clamp(-bm['Hips'][2] * 0.85, -9.0, 9.0) - 5.2 * cos(phase + 0.10)
        turn = clamp(bm['Chest'][2] * 0.95, -10.0, 10.0) + 5.8 * cos(phase - 0.08)
        tilt = clamp(bm['Hips'][1] * 0.55, -3.5, 3.5) - 1.2 * sin(phase)
        roll = 4.6 - 2.4 * sin(phase) + 0.30 * bm['Hips'][1]
        shift = clamp(hip_osc[0] * 0.72, -0.032, 0.032) + 0.018 * sin(phase - 0.06)
        drop = 0.016 - clamp(hip_osc[2] * 0.65, -0.024, 0.024) + 0.008 * cos(2 * phase - 0.1)
        strength = 0.66
        flare = 0.52 * sin(2 * phase - 1.05)
    elif running:
        lean = 16.5 + 0.25 * bm['Chest'][0] + 1.4 * cos(2 * phase)
        twist = clamp(bm['Hips'][2] * 0.42, -12.0, 12.0) + 6.5 * cos(phase)
        turn = clamp(bm['Chest'][2] * 0.42, -16.0, 16.0) - 9.5 * cos(phase - 0.24)
        tilt = clamp(bm['Hips'][1] * 0.40, -4.5, 4.5) + 2.8 * sin(phase - 0.60)
        roll = tilt * 0.38
        shift = clamp(hip_osc[0] * 0.80, -0.030, 0.030) + 0.016 * sin(phase + 0.08)
        drop = 0.098 - clamp(hip_osc[2] * 0.48, -0.055, 0.055) + 0.022 * cos(2 * phase - 1.45)
        strength = 1.0
        flare = sin(2 * phase - 1.08)
    elif dodge:
        shift, drop, lean, turn, tilt, strength, flare = spline(t, [
            (0.00, 0.000, 0.000,  0.0,   0.0,  0.0, 0.00,  0.00),
            (0.14, -0.048, 0.118, 15.0, -12.0, -7.0, 0.50, -0.20),
            (0.32,  0.116, 0.228, 30.0,  24.0, 18.0, 1.00,  1.00),
            (0.50,  0.142, 0.130, 24.0,  32.0, 14.0, 1.00,  0.80),
            (0.68,  0.064, 0.165, 16.0,  14.0, -5.0, 0.76,  0.55),
            (0.85,  0.015, 0.050,  5.0,  -3.0, -3.0, 0.26,  0.18),
            (1.00,  0.000, 0.000,  0.0,   0.0,  0.0, 0.00,  0.00),
        ])
        shift, drop, lean, turn = roll_weight(mc, t, shift, drop, lean, turn)
        twist = 0.36 * turn
        roll = tilt * 0.35
    elif guard:
        # Poised defensive breath: grounded stance, slight torso turn presenting parasol shield.
        shift = 0.008 * breath + hip_osc[0] * 0.35
        drop = 0.055 + 0.009 * (1.0 - cos(phase))
        lean = 5.5 + 1.1 * breath
        twist = -14.0 + 1.5 * sway
        turn = 22.0 + 1.8 * breath
        tilt = -2.0 + 0.7 * breath
        roll = -1.5
        strength = 0.45
        flare = 0.12 * breath
    else:
        # Idle: organic CC0 breathing + subtle weight shift & gentle head glance.
        shift = clamp(hip_osc[0] * 0.85, -0.014, 0.014) + 0.009 * breath + 0.004 * sin(2 * phase - 0.5)
        drop = 0.005 * (1.0 - cos(phase)) - clamp(hip_osc[2] * 0.55, -0.006, 0.006)
        lean = 1.15 * breath + 0.25 * bm['Chest'][0]
        twist = 1.6 * sway + 0.25 * bm['Hips'][2]
        turn = 3.2 * sway + 0.35 * bm['Chest'][2]
        tilt = -0.95 * breath + 0.25 * bm['Hips'][1]
        roll = tilt * 0.35
        strength = 0.0
        flare = 0.0

    hips = P['Hips']
    pelvis = rot(0.0, roll, twist)

    feet = {}
    for side, s in [('L', 1), ('R', -1)]:
        if walking:
            feet[side] = walk_foot(side, (t + (0.0 if s > 0 else 0.5)) % 1.0)
        elif running:
            feet[side] = run_foot(side, (t + (0.0 if s > 0 else 0.5)) % 1.0)
        elif dodge:
            lift, spread, sweep, tb = spline(t, [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.14, 0.04, 0.04, 0.00, -4.0),
                (0.32, 0.12, 0.22, -0.06, -12.0),
                (0.50, 0.05, 0.29, -0.09, -6.0),
                (0.64, 0.00, 0.23, -0.07,  0.0),
                (0.84, 0.02, 0.09, -0.02, -3.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ] if s > 0 else [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.17, 0.00, 0.00, 0.00,  0.0),
                (0.36, 0.02, -0.15, 0.08, -10.0),
                (0.52, 0.20, -0.12, 0.15, -14.0),
                (0.68, 0.13, -0.06, 0.10, -8.0),
                (0.88, 0.00, 0.00, 0.00,  0.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ])
            pos = P['Foot' + side] + V((spread, sweep, max(0.0, lift)))
            feet[side] = (pos, rot(0, 0, (-14 if s > 0 else -7) * strength), tb)
        elif guard:
            # Slightly widen guard stance without dragging soles below z=0.
            off = V((0.035, -0.055, 0.0)) if s > 0 else V((-0.035, 0.050, 0.0))
            feet[side] = (P['Foot' + side] + off, rot(0, 0, -6 if s > 0 else 8), 0.0)
        else:
            feet[side] = (P['Foot' + side].copy(), rot(), 0.0)

    drop = _solve_hips_drop(hips, pelvis, shift, drop, feet)
    d['Hips'] = at(hips, pelvis, hips + V((shift, 0.0, -drop)))

    # Multi-joint Spine -> Chest -> Neck -> Head counter-rotation & gaze stabilization.
    spine_tilt = tilt * 0.48 - (roll if walking else 0.0)
    chest_tilt = tilt * 0.52 if walking else tilt * 0.22
    d['Spine'] = d['Hips'] @ at(P['Spine'], rot(lean * 0.58, spine_tilt, (turn - twist) * 0.56))
    d['Chest'] = d['Spine'] @ at(P['Chest'], rot(lean * 0.42, chest_tilt, (turn - twist) * 0.44))
    neck_pitch = -lean * 0.36 + (0.8 * breath if not moving else 0.3 * bm['Neck'][0])
    neck_yaw = -turn * 0.38 + (1.4 * sway if not moving else 0.2 * bm['Neck'][2])
    head_pitch = -lean * 0.34 + (1.3 * sin(phase - 0.4) if not moving else 0.25 * bm['Head'][0])
    head_yaw = -turn * 0.38 + (2.6 * breath if not moving else 0.7 * breath)
    d['Neck'] = d['Chest'] @ at(P['Neck'], rot(neck_pitch, -tilt * 0.22, neck_yaw))
    d['Head'] = d['Neck'] @ at(P['Head'], rot(head_pitch, -tilt * 0.22 + 0.6 * sway, head_yaw))

    # Legs + articulated Toes + Skirt/Train clearance
    for side, s in [('L', 1), ('R', -1)]:
        pos, ang, tb = feet[side]
        knee = solve_leg_toe(d, P, side, pos, ang, tb, pole=V((0.07 if s > 0 else -0.115, -1.0, 0.0)))
        forward = max(0.0, -knee.y - 0.04)
        back = max(0.0, knee.y - 0.025)
        lift = ease((forward - 0.08) / 0.35)
        room = V((s * (0.068 * lift + 0.055 * strength * dodge), -0.067 * lift, 0.036 * lift))
        drape = rot(-63.0 * forward - 3.0 * strength, -s * (6.0 * strength + abs(tilt) * 0.7), 0.0)
        d['Skirt' + side] = d['Hips'] @ M.Translation(room) @ at(P['Skirt' + side], drape)
        trail = (22.0 if running else 9.0) * strength + 46.0 * back + flare * 3.8 + 2.2 * s * sway
        d['Train' + side] = d['Hips'] @ at(P['Train' + side], rot(trail, -s * (4.0 + strength * 6.5) + tilt * 1.1, -twist * 0.48))
        d['Hem' + side] = d['Train' + side] @ at(P['Hem' + side], rot(3.8 * breath + 6.0 * strength - 4.5 * flare, -tilt * 0.7, s * 3.2 * breath))

    # Hair & braid overlap lag (subtle inertial wave, enhanced at runtime by SpringBoneSimulator3D)
    wind = (26.0 if running else 9.0) * strength
    d['Hair'] = d['Head'] @ at(P['Hair'], rot(wind + 3.0 * sway + 2.6 * flare, tilt * 1.4 + 2.2 * breath, turn * 0.42))
    d['Ends'] = d['Hair'] @ at(P['Ends'], rot(5.5 * sin(phase - 1.85) + wind * 0.32 + 4.5 * flare, tilt + 4.2 * sway, 2.2 * sway))
    d['Braid'] = d['Head'] @ at(P['Braid'], rot(-strength * 6.5 - 2.2 * breath, 2.4 * sway, 0.0))
    d['Tassel'] = d['Braid'] @ at(P['Tassel'], rot(-3.8 * strength + 3.8 * sway, 3.2 * breath + 3.0 * tilt, 0.0))

    # Clavicle-driven arms!
    chest = d['Chest']
    basis = chest.to_3x3().to_4x4()

    if walking:
        swing_l = cos(phase + 0.09) + 0.015 * bm['ArmL'][0]
        # Left clavicle glides forward/back with arm swing (overlapping action)
        d['ShoulderL'] = chest @ at(P['ShoulderL'], rot(1.5 * swing_l, -1.8 * sin(phase), 4.5 * swing_l))
        d['ShoulderR'] = chest @ at(P['ShoulderR'], rot(-1.0 * swing_l, 1.5 * sin(phase), -3.2 * swing_l))
        sh_l, el_l, wr_l = P['ArmL'], P['ForeL'], P['HandL']
        upper_l = rot(4.0 + 25.0 * swing_l) @ align(el_l - sh_l, V((0.102, 0, -0.259)))
        lower_l = rot(-14.0 + 29.0 * cos(phase - 0.26)) @ align(wr_l - el_l, V((0.053, 0, -0.2)))
        d['ArmL'] = d['ShoulderL'] @ at(sh_l, upper_l)
        d['ForeL'] = at(el_l, basis @ lower_l, d['ArmL'] @ el_l)
        palm = rot(-13.0 + 26.0 * cos(phase - 0.52), 3.0, 81.0) @ align(V((0.089, -0.139, 1.193)) - wr_l, V((0, 0, -1)))
        d['HandL'] = at(wr_l, basis @ palm, d['ForeL'] @ wr_l)
        d['Sleeve'] = d['ArmL'] @ M.Translation(V((0.028, 0.017, 0.075))) @ at(el_l, rot(17.0 + 7.0 * sin(phase - 0.4), -3.0, 2.5 * swing_l))

        sh_r, el_r, wr_r = P['ArmR'], P['ForeR'], P['HandR']
        upper_r = rot(4.0 - 15.0 * swing_l) @ align(el_r - sh_r, V((-0.097, 0, -0.26)))
        lower_r = rot(-13.0 - 16.0 * cos(phase - 0.22)) @ align(wr_r - el_r, V((-0.078, 0, -0.22)))
        d['ArmR'] = d['ShoulderR'] @ at(sh_r, upper_r)
        d['ForeR'] = at(el_r, basis @ lower_r, d['ArmR'] @ el_r)
        d['HandR'] = at(wr_r, basis @ rot(23.0 - 8.5 * cos(phase - 0.42)), d['ForeR'] @ wr_r)
        _apply_parasol(d, rot(40.0 - 8.0 * cos(phase - 0.62), 38.0, 3.5 * sin(phase)))
        return d

    if guard:
        # Guard: diagonal shield in front of the chest.
        d['ShoulderL'] = chest @ at(P['ShoulderL'], rot(-4.0, 4.0, 8.0))
        d['ShoulderR'] = chest @ at(P['ShoulderR'], rot(-6.0, -6.0, -10.0))
        d['ArmL'] = d['ShoulderL'] @ at(P['ArmL'], rot(-18.0 - 1.5 * breath, -14.0, 14.0))
        d['ForeL'] = d['ArmL'] @ at(P['ForeL'], rot(-28.0 - 1.5 * breath, 0.0, 10.0))
        d['HandL'] = d['ForeL'] @ at(P['HandL'], rot(8.0, 10.0, 12.0))
        d['Sleeve'] = d['ArmL'] @ M.Translation(V((0.02, 0.01, 0.04))) @ at(P['ForeL'], rot(14.0 + 3.0 * breath, 2.0 * sway, 0.0))

        # Guard in front of the chest. Reach with the elbow before tilting the shaft.
        centre = chest @ P['Chest']
        solve_arm(d, P, 'R', centre + V((-.245, -.436, -.094 + .012 * breath)))
        aim_grip(d, P, 'Parasol', SHAFT_REST, 39, 21 + 2 * breath)
        return d

    # Idle, Run, Dodge arms with clavicle lead
    arm_wave = cos(phase - 0.24) if running else (-0.64 * strength if dodge else 0.0)
    d['ShoulderL'] = chest @ at(P['ShoulderL'], rot(3.0 * arm_wave - 3.0 * strength, -2.5 * strength, 6.0 * arm_wave + 4.0 * strength * dodge))
    d['ShoulderR'] = chest @ at(P['ShoulderR'], rot(-3.0 * arm_wave - 2.0 * strength, 2.5 * strength, -5.0 * arm_wave))

    sh_l, el_l, wr_l = P['ArmL'], P['ForeL'], P['HandL']
    amount = (0.68 if running else 0.48) * arm_wave
    tgt_l = V((0.21, -0.097, -0.144)) if dodge else V((0.152, 0.035 + amount * 0.28, -0.25))
    ua = align(el_l - sh_l, tgt_l)
    fa = align(wr_l - el_l, V((0.132, -0.178, -0.02)) if dodge else V((0.049, -0.198 + amount * 0.18, -0.073 if running else -0.145)))
    d['ArmL'] = d['ShoulderL'] @ at(sh_l, mix_rot(M.Identity(4), ua, strength))
    d['ForeL'] = at(el_l, basis @ mix_rot(M.Identity(4), fa, strength), d['ArmL'] @ el_l)
    d['HandL'] = d['ForeL'] @ at(wr_l, rot(0.0, 8.0 * strength, 8.0 * strength + 2.0 * breath))
    d['Sleeve'] = d['ArmL'] @ M.Translation(V((0.033, 0.01, 0.078)) * strength) @ at(
        el_l, rot(20.0 * strength + 3.2 * breath + 4.5 * flare, 2.2 * sway, 3.2 * flare))

    if running or dodge:
        # Carry the closed canopy outside the right train even during torso counter-rotation.
        shoulder = d['ShoulderR'] @ P['ArmR']
        spread = -.46 - .036 * flare
        target = V((min(shoulder.x - .19, spread), shoulder.y + .055 * arm_wave, shoulder.z - .35))
        solve_arm(d, P, 'R', P['HandR'].lerp(target, strength), rot(12 * strength))
        _apply_parasol(d, rot((66 + 5 * flare) * strength, 35 * strength, 0))
    else:
        # Keep the same resting wrist and grip while the shoulder breathes.
        solve_arm(d, P, 'R', P['HandR'])
        d['HandR'] = at(P['HandR'], rot(), d['ForeR'] @ P['HandR'])
        _apply_parasol(d, rot(1.0, -0.6))
    return d


# Hand positions relative to the moving chest, followed by shaft yaw and elevation.
# Each release becomes the next wind-up, including the low return before the final sweep.
_CARRY = ((-.34, -.25, -.21, -40, -34), (.12, -.43, -.08, 43, -8),
          (-.40, -.24, .04, -49, 16), (-.22, -.38, -.14, -18, -9),
          (-.08, -.34, -.18, 21, -33))
_CUTS = (
    ('Sword_Attack_Rig', (.21, .41, .53), -28, 39, .043,
     (-.51, -.17, -.03, -74, 6), (.19, -.45, -.04, 57, -5)),
    ('Punch_Cross_Rig', (.19, .40, .51), 36, -27, .048,
     (.18, -.41, -.16, 58, -24), (-.51, -.32, .06, -62, 21)),
    ('Sword_Attack_Rig', (.22, .42, .54), -14, 32, .070,
     (-.38, -.15, -.18, -20, -30), (-.04, -.61, -.03, 5, -6)),
    ('Sword_Attack_Rig', (.25, .46, .61), -43, 56, .084,
     (-.54, -.10, .05, -82, 20), (.24, -.43, -.06, 61, -9)),
)


def _slash(clip, t):
    i = int(clip[-1]) - 1
    ref, timing, coil, hit, depth, start, end = _CUTS[i]
    d, knees, arc, load, lag, *_ = strike_body(P, TOE_OUT, clip, t, ref, timing, coil, hit, depth)
    for side, s in [('L', 1), ('R', -1)]:
        knee = knees[side]
        fwd = max(0.0, -knee.y - 0.04)
        lift = ease((fwd - 0.05) / 0.35)
        d['Skirt' + side] = d['Hips'] @ M.Translation(V((s * 0.05 * lift, -0.05 * lift, 0.03 * lift))) @ at(
            P['Skirt' + side], rot(-55.0 * fwd - 8.0 * load, -s * 8.0 * load, -14.0 * lag))
        d['Train' + side] = d['Hips'] @ at(P['Train' + side], rot(18.0 * load + 16.0 * abs(lag), -s * 12.0 * load - 14.0 * lag, -24.0 * lag))
        d['Hem' + side] = d['Train' + side] @ at(P['Hem' + side], rot(14.0 * abs(lag), -18.0 * lag, -16.0 * lag))

    # Overlapping action on Hair & Braid trailing torso torque
    d['Hair'] = d['Head'] @ at(P['Hair'], rot(18.0 * load + 12.0 * abs(lag), -18.0 * lag, -22.0 * lag))
    d['Ends'] = d['Hair'] @ at(P['Ends'], rot(14.0 * abs(lag), -22.0 * lag, -16.0 * lag))
    d['Braid'] = d['Head'] @ at(P['Braid'], rot(-8.0 * load, -14.0 * lag, -12.0 * lag))
    d['Tassel'] = d['Braid'] @ at(P['Tassel'], rot(10.0 * abs(lag), -18.0 * lag, -14.0 * lag))

    centre = d['Chest'] @ P['Chest']
    # The free sleeve counterbalances behind the sweep, outside the face and canopy.
    d['ArmL'] = d['ShoulderL'] @ at(P['ArmL'], rot(6 + 18 * load, -14 * load, -6 * lag))
    d['ForeL'] = d['ArmL'] @ at(P['ForeL'], rot(-14 * load, 0, 9 * load))
    d['HandL'] = d['ForeL'] @ at(P['HandL'], rot(6 * load, 7 * load, 6 * lag))
    d['Sleeve'] = d['ArmL'] @ at(P['Sleeve'], rot(15 * load + 12 * abs(lag), -9 * lag, 6 * lag))
    x, y, z, yaw, pitch = arc(_CARRY[i], start, end, _CARRY[i + 1])
    solve_arm(d, P, 'R', centre + V((x, y, z)))
    aim_grip(d, P, 'Parasol', SHAFT_REST, yaw, pitch)
    return d


def pose(clip, t):
    if clip.startswith('Slash'):
        return _slash(clip, t)
    return _locomotion_and_base(clip, t)
