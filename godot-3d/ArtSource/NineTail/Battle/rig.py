"""NineTail (九尾狐仙) battle rig, weights, decimation ratios & 9-clip ethereal choreography.

Reads NineTail.V2.blend strictly read-only; never modifies V1/V2 masters.
Metres, Blender Z up, faces -Y, 30 fps.
"""
from math import cos, sin, pi, tau, sqrt
from mathutils import Vector as V, Matrix as M
from retarget import (
    FPS, CLIP_FRAMES, VELOCITY, rot, at, align, clamp, ease, mix_rot,
    spline, roll_weight, strike_body, solve_arm, sample_mocap, solve_leg_toe, foot_locomotion,
)

# 42-bone expressive fairy-fox skeleton
NINE = {}


def _j(name, parent, head, tail):
    NINE[name] = (parent, V(head), V(tail))


# Core humanoid spine + Neck + Head + Fox Ears + Twin Sakura Hair Cascades
_j('Root', None, (0, 0, 0), (0, 0, 0.20))
_j('Hips', 'Root', (0, 0.003, 1.055), (0, 0.002, 1.210))
_j('Spine', 'Hips', (0, 0.002, 1.210), (0, 0.002, 1.375))
_j('Chest', 'Spine', (0, 0.002, 1.375), (0, 0.002, 1.545))
_j('Neck', 'Chest', (0, 0.002, 1.545), (0, 0.002, 1.615))
_j('Head', 'Neck', (0, 0.002, 1.615), (0, 0.002, 1.833))

_j('EarL', 'Head', (0.068, 0.006, 1.795), (0.111, 0.018, 1.961))
_j('EarR', 'Head', (-0.068, 0.006, 1.795), (-0.111, 0.018, 1.961))

# Hair root (AssetCheck compat + crown anchor) -> Twin bell-brush cascades
_j('Hair', 'Head', (0, 0.055, 1.720), (0, 0.130, 1.520))
_j('HairL', 'Hair', (0.072, 0.095, 1.620), (0.140, 0.165, 1.310))
_j('HairEndL', 'HairL', (0.140, 0.165, 1.310), (0.244, 0.194, 1.080))
_j('HairR', 'Hair', (-0.072, 0.095, 1.620), (-0.140, 0.165, 1.310))
_j('HairEndR', 'HairR', (-0.140, 0.165, 1.310), (-0.244, 0.194, 1.080))

# Arms + Wide Furisode Sleeve Wings (parented to Fore for zero shoulder seam tearing)
for side, s in [('L', 1), ('R', -1)]:
    _j('Shoulder' + side, 'Chest', (0.055 * s, 0.003, 1.495), (0.158 * s, 0.003, 1.445))
    _j('Arm' + side, 'Shoulder' + side, (0.158 * s, 0.003, 1.445), (0.225 * s, 0.005, 1.290))
    _j('Fore' + side, 'Arm' + side, (0.225 * s, 0.005, 1.290), (0.343 * s, -0.037, 1.050))
    _j('Hand' + side, 'Fore' + side, (0.343 * s, -0.037, 1.050), (0.355 * s, -0.062, 0.945))
    _j('Sleeve' + side, 'Fore' + side, (0.245 * s, 0.035, 1.180), (0.285 * s, 0.070, 0.930))
    _j('SleeveEnd' + side, 'Sleeve' + side, (0.285 * s, 0.070, 0.930), (0.295 * s, 0.115, 0.695))

# Legs + Articulated Stiletto Toes
_j('ThighL', 'Hips', (0.088, 0.003, 1.050), (0.084, 0.000, 0.560))
_j('ShinL', 'ThighL', (0.084, 0.000, 0.560), (0.091, 0.009, 0.135))
_j('FootL', 'ShinL', (0.091, 0.009, 0.135), (0.106, -0.105, 0.025))
_j('ToeL', 'FootL', (0.106, -0.105, 0.025), (0.112, -0.176, 0.015))

_j('ThighR', 'Hips', (-0.088, 0.003, 1.050), (-0.082, -0.008, 0.560))
_j('ShinR', 'ThighR', (-0.082, -0.008, 0.560), (-0.086, -0.004, 0.135))
_j('FootR', 'ShinR', (-0.086, -0.004, 0.135), (-0.090, -0.120, 0.025))
_j('ToeR', 'FootR', (-0.090, -0.120, 0.025), (-0.092, -0.192, 0.015))

# 4-panel Skirt (centered waist pivots keep nested underskirt/overskirt cones strictly concentric!)
_j('SkirtF', 'Hips', (0, 0.0, 1.225), (0, -0.190, 0.935))
_j('SkirtB', 'Hips', (0, 0.0, 1.225), (0, 0.195, 0.935))
_j('SkirtL', 'Hips', (0, 0.0, 1.225), (0.245, 0.015, 0.935))
_j('SkirtR', 'Hips', (0, 0.0, 1.225), (-0.245, 0.015, 0.935))

for side, s in [('L', 1), ('R', -1)]:
    _j('Ribbon' + side, 'Hips', (.115*s, .17, 1.16), (.163*s, .22, .835))
    _j('RibbonMid' + side, 'Ribbon' + side, (.163*s, .22, .835), (.212*s, .28, .49))
    _j('RibbonEnd' + side, 'RibbonMid' + side, (.212*s, .28, .49), (.270*s, .34, .14))
_j('Tail01', 'Hips', (0, 0.115, 1.215), (0, 0.215, 1.075))
_j('Tail02', 'Tail01', (0, 0.215, 1.075), (0, 0.278, 0.895))
_j('Tail03', 'Tail02', (0, 0.278, 0.895), (0, 0.375, 0.725))
_j('Tail04', 'Tail03', (0, 0.375, 0.725), (-0.045, 0.495, 0.658))

N = {k: b[1] for k, b in NINE.items()}

# Measured stiletto sole contact offsets relative to ankle (after removing toe-out).
SOLE = {'L': (0.034, -0.128), 'R': (0.032, -0.130)}
TOE_OUT = {'L': 9.74, 'R': -5.16}
WALK_FLAT = (0.09, 0.38)
WALK_OFF = 0.57
RUN_CONTACT = 0.30

# Per-part decimation budget: 1,337,584 tris -> ~168,000 tris while preserving V2 face & silhouette!
DECIMATE_RATIO = {
    1: 0.28,   # Face (68k -> 19k)
    2: 0.42,   # Eyes & smile (25k -> 10.7k)
    3: 0.18,   # Crown underlayer
    4: 0.22,   # Fox ears (41k -> 9k)
    5: 0.17,   # Side locks & bangs (78k -> 13k)
    6: 0.10,   # Twin sakura hair falls (211k -> 21k)
    7: 0.11,   # Suzu bells & cords (83k -> 9k)
    8: 0.18,   # Torso (36k -> 6.6k)
    9: 0.22,   # Mandarin collar
    10: 0.17,  # Double lotus neckline (42k -> 7.2k)
    11: 0.14,  # Furisode sleeves (90k -> 12.6k)
    12: 0.13,  # Obi & lavender ties (73k -> 9.5k)
    13: 0.11,  # 3-layer skirt (128k -> 14k)
    14: 0.12,  # Rear crimson-gold garlands & veils (104k -> 12.5k)
    15: 0.36,  # Giant plush fox tail (20k -> 7.3k)
    16: 0.16,  # Right stocking leg (45k -> 7.2k)
    17: 0.16,  # Left bare leg (45k -> 7.2k)
    18: 0.16,  # Right cuff & ankle bell
    19: 0.20,  # Left thigh band & sakura
    20: 0.16,  # Right stiletto heel (31k -> 5k)
    21: 0.16,  # Left stiletto heel (31k -> 5k)
    22: 0.32,  # Right arm (5k -> 1.6k)
    23: 0.32,  # Left arm (5k -> 1.6k)
    24: 0.11,  # Right hand (58k -> 6.5k)
    25: 0.11,  # Left hand (58k -> 6.5k)
    26: 0.45,  # Nails (1.3k -> 0.6k)
}


def weights(i, p):
    x, y, z = p

    def between(a, b, u):
        k = round(ease(u) * 48) / 48
        return {a: 1.0 - k, b: k}

    if i in (1, 2, 3):
        return {'Head': 1.0}
    if i == 4:
        ear = 'EarL' if x >= 0 else 'EarR'
        return between('Head', ear, (z - 1.795) / 0.055)
    if i == 5:
        if z < 1.58:
            side = 'L' if x >= 0 else 'R'
            return between('Hair' + side, 'Head', (z - 1.49) / 0.10)
        return {'Head': 1.0}
    if i in (6, 7):
        # Twin sakura hair falls + bells: crown on Head -> upper HairL/R -> lower bell brush HairEndL/R
        side = 'L' if x >= 0 else 'R'
        if z > 1.69:
            return between('Hair', 'Head', (z - 1.69) / 0.10)
        if z > 1.56:
            return between('Hair' + side, 'Hair', (z - 1.56) / 0.13)
        return between('HairEnd' + side, 'Hair' + side, (z - 1.24) / 0.24)
    if i == 8:
        if z > 1.585:
            return between('Neck', 'Head', (z - 1.585) / 0.045)
        if z > 1.525:
            return between('Chest', 'Neck', (z - 1.525) / 0.060)
        if z > 1.42 and abs(x) > 0.105:
            side = 'L' if x >= 0 else 'R'
            return between('Chest', 'Shoulder' + side, (abs(x) - 0.105) / 0.075)
        if z < 1.26:
            return between('Hips', 'Spine', (z - 1.14) / 0.12)
        return between('Spine', 'Chest', (z - 1.26) / 0.14)
    if i == 9:
        return between('Chest', 'Neck', (z - 1.535) / 0.040)
    if i == 10:
        if z < 1.32:
            return between('Spine', 'Chest', (z - 1.28) / 0.06)
        if abs(x) > 0.125 and z > 1.39:
            side = 'L' if x >= 0 else 'R'
            return between('Chest', 'Shoulder' + side, (abs(x) - 0.125) / 0.045)
        return {'Chest': 1.0}
    if i == 11:
        # Wide furisode sleeves: upper cap hugs Arm/Fore, hanging pouch sweeps via Sleeve/SleeveEnd!
        side = 'L' if x >= 0 else 'R'
        ax = abs(x)
        if z > 1.385:
            return between('Arm' + side, 'Shoulder' + side, (0.185 - ax) / 0.055)
        if z > 1.245:
            return between('Fore' + side, 'Arm' + side, (z - 1.245) / 0.135)
        # Below elbow: separate forearm sleeve tube (front/high) vs deep hanging pouch (low/rear)
        # Preserve the cuff around the wrist while freeing the hanging silk.
        pouch = ease((1.205 - z) / .19) * (1 - .88 * ease((.015 - y) / .073) * ease((z - .89) / .13))
        if pouch < 0.02:
            return {'Fore' + side: 1.0}
        if z > 0.93:
            return {'Fore' + side: 1.0 - pouch, 'Sleeve' + side: pouch}
        low = ease((0.96 - z) / 0.16)
        return {'Sleeve' + side: 1.0 - low, 'SleeveEnd' + side: low}
    if i == 12:
        # Wide obi + front hanging lavender ties
        if z < 1.18 and y < -0.10:
            w = ease((1.20 - z) / 0.18)
            return {'Hips': 1.0 - w, 'SkirtF': w}
        return between('Hips', 'Spine', (z - 1.22) / 0.10)
    if i == 13:
        # Smooth radial-independent polar weighting so all 3 skirt layers (lace/pleats/sakura)
        # deform identically at every azimuth — eliminates red underskirt poke-through completely!
        w = ease((1.22 - z) / 0.21)
        r = max(1e-5, sqrt(x * x + y * y))
        nx, ny = x / r, -y / r  # ny > 0 is front (-Y), nx > 0 is left (+X)
        wf = max(0.0, ny) ** 2
        wb = max(0.0, -ny) ** 2
        wl = max(0.0, nx) ** 2
        wr = max(0.0, -nx) ** 2
        res = {'Hips': 1.0 - w}
        for k, v in (('SkirtF', wf), ('SkirtB', wb), ('SkirtL', wl), ('SkirtR', wr)):
            if v > 1e-4:
                res[k] = w * v
        return res
    if i == 14:
        # Rear twin sakura garlands & cloud veils
        side = 'L' if x >= 0 else 'R'
        if z > 1.04:
            return between('Ribbon' + side, 'Hips', (z - 1.04) / 0.18)
        if z > .66:
            return between('RibbonMid' + side, 'Ribbon' + side, (z - .66) / .34)
        return between('RibbonEnd' + side, 'RibbonMid' + side, (z - .32) / .34)
    if i == 15:
        # 4-segment giant plush snow-white fox tail (smooth blend along spine Y/Z)
        # Root at y=0.115,z=1.215 -> tip at y=0.496,z=0.658
        u = clamp(((y - 0.11) / 0.39) * 0.55 + ((1.22 - z) / 0.58) * 0.45)
        if u < 0.26:
            return between('Hips', 'Tail01', u / 0.26)
        if u < 0.52:
            return between('Tail01', 'Tail02', (u - 0.26) / 0.26)
        if u < 0.78:
            return between('Tail02', 'Tail03', (u - 0.52) / 0.26)
        return between('Tail03', 'Tail04', (u - 0.78) / 0.22)
    if i in (16, 17, 18, 19):
        side = 'R' if i in (16, 18) else 'L'
        if z > 0.32:
            return between('Shin' + side, 'Thigh' + side, (z - 0.49) / 0.15)
        return between('Foot' + side, 'Shin' + side, (z - 0.130) / 0.095)
    if i in (20, 21):
        side = 'R' if i == 20 else 'L'
        ball_y = -0.120 if side == 'R' else -0.105
        toe_w = ease((ball_y - y) / 0.032) * ease((0.055 - z) / 0.028)
        if toe_w > 0.01:
            return {'Foot' + side: 1.0 - toe_w, 'Toe' + side: toe_w}
        return {'Foot' + side: 1.0}
    if i in (22, 23):
        side = 'R' if i == 22 else 'L'
        if z > 1.40:
            return between('Arm' + side, 'Shoulder' + side, (0.178 - abs(x)) / 0.045)
        if z < 1.11:
            return between('Hand' + side, 'Fore' + side, (z - 1.045) / 0.065)
        return between('Fore' + side, 'Arm' + side, (z - 1.23) / 0.12)
    if i in (24, 25):
        return {'HandR' if i == 24 else 'HandL': 1.0}
    if i == 26:
        return {'HandL' if x >= 0 else 'HandR': 1.0}
    raise ValueError(i)


def _solve_hips_drop(pelvis, shift, base_drop, feet):
    drop = base_drop
    hips = N['Hips']
    for side in ('L', 'R'):
        ankle = feet[side][0]
        h, k, a = N['Thigh' + side], N['Shin' + side], N['Foot' + side]
        reach = (k - h).length + (a - k).length - 0.002
        delta = pelvis @ (h - hips) + hips + V((shift, 0, 0)) - ankle
        horiz2 = delta.x * delta.x + delta.y * delta.y
        if horiz2 < reach * reach:
            low = delta.z - sqrt(reach * reach - horiz2)
            drop = 0.5 * (drop + low + sqrt((drop - low) ** 2 + 0.004 ** 2))
    return drop


def _apply_secondary(d, phase, effort, lean, twist, turn, tilt, flare, knees,
                     tail_yaw=0.0, tail_pitch=0.0, ribbon_lift=0.0, sleeve_lag=0.0, ear_perk=0.0):
    breath = sin(phase)
    sway = sin(phase - 0.72)

    # Fox ears: delicate independent twitch on Idle, sleek backward fold on Run/Dodge!
    twitch = 5.5 * max(0.0, sin(phase * 2.0 - 0.4)) ** 6 * (1.0 - effort)
    for side, s in [('L', 1), ('R', -1)]:
        d['Ear' + side] = d['Head'] @ at(
            N['Ear' + side],
            rot(14.0 * effort + ear_perk + (twitch if s > 0 else 0.0),
                -s * (4.0 * effort + 2.5 * breath + (twitch * 0.7 if s > 0 else 0.0)),
                s * 3.0 * effort),
        )

    # Twin sakura bell-brush hair falls
    wind = 22.0 * effort + 12.0 * abs(sleeve_lag)
    d['Hair'] = d['Head'] @ at(N['Hair'], rot(wind * 0.45 + 2.5 * sway, tilt * 0.9, -turn * 0.22))
    for side, s in [('L', 1), ('R', -1)]:
        d['Hair' + side] = d['Hair'] @ at(
            N['Hair' + side],
            rot(wind * 0.65 + 4.0 * flare + 2.2 * sin(phase - 0.5 * s),
                -s * (4.0 * effort + 2.5 * breath) - 16.0 * sleeve_lag,
                -14.0 * sleeve_lag),
        )
        d['HairEnd' + side] = d['Hair' + side] @ at(
            N['HairEnd' + side],
            rot(wind * 0.45 + 6.0 * sin(phase - 1.4 - 0.3 * s) + 5.0 * flare,
                -20.0 * sleeve_lag + 3.0 * sway,
                -10.0 * sleeve_lag),
        )

    # The upper seam follows the forearm. Resolve gravity in world space around
    # that moving seam so raising the palm does not raise the whole hanging panel.
    for side, s in [('L', 1), ('R', -1)]:
        seam = N['Sleeve' + side]
        anchor = d['Fore' + side] @ seam
        clear = ease((.32 - s * anchor.x) / .21)
        flare_out = 6 * effort + 21 * clear
        drift = 6 * sin(phase - .85 + .32 * s) - 8 * sleeve_lag
        silk = rot(7 * effort + 4 * sway, -s * flare_out + drift, -turn * .17)
        d['Sleeve' + side] = at(seam, silk, anchor)
        hem = N['SleeveEnd' + side]
        trail = rot(12 * effort + 6 * sin(phase - 1.4), -s * flare_out * .48 + drift * 1.4, -13 * sleeve_lag)
        d['SleeveEnd' + side] = at(hem, trail, d['Sleeve' + side] @ hem)

    # 4-panel unified kimono skirt (concentric waist-center pivots keep all 3 layers cleanly nested!)
    max_fwd = max(0.0, -knees['L'].y, -knees['R'].y)
    max_back = max(0.0, knees['L'].y, knees['R'].y)
    for side, s in [('L', 1), ('R', -1)]:
        knee = knees[side]
        fwd = max(0.0, -knee.y)
        d['Skirt' + side] = d['Hips'] @ at(
            N['Skirt' + side], rot(-30.0 * fwd + 16.0 * max(0.0, knee.y), -s * (6.0 * effort + 10.0 * fwd), 0.0))
    d['SkirtF'] = d['Hips'] @ at(N['SkirtF'], rot(-34.0 * max_fwd - 3.0 * effort, -3.0 * sleeve_lag, 0.0))
    d['SkirtB'] = d['Hips'] @ at(N['SkirtB'], rot(28.0 * max_back + 8.0 * effort + 3.0 * flare, -5.0 * sleeve_lag, 0.0))

    # Three phased bends keep an S-curve in each streamer's silhouette.
    lift = 24 * effort + .55 * ribbon_lift
    for side, s in [('L', 1), ('R', -1)]:
        wave = phase + s * .62
        d['Ribbon' + side] = d['Hips'] @ at(N['Ribbon' + side],
            rot(lift + 7 * sin(wave), -s * (5 + 8 * effort), -twist * .55))
        d['RibbonMid' + side] = d['Ribbon' + side] @ at(N['RibbonMid' + side],
            rot(-16 * effort + 15 * sin(wave - 1.2), 8 * sin(wave - 1) - 12 * sleeve_lag, -7 * sleeve_lag))
        d['RibbonEnd' + side] = d['RibbonMid' + side] @ at(N['RibbonEnd' + side],
            rot(22 * effort + 19 * sin(wave - 2.6), -11 * sin(wave - 2.3), -9 * sleeve_lag))
        # Raise the chain as a whole around the sewn anchor when the pelvis
        # sinks on landing. Keep the three phased bends and all local lengths.
        root = d['Hips'] @ N['Ribbon' + side]
        bottom = d['RibbonEnd' + side] @ V((s * .24, .376, .071))
        if bottom.z < .055:
            correction = at(root, rot(85 * (.055 - bottom.z)))
            for segment in ('Ribbon', 'RibbonMid', 'RibbonEnd'):
                d[segment + side] = correction @ d[segment + side]

    # Rotate the base out of the torso silhouette. The tip follows without
    # folding back on the root when the pelvis turns through a wide sweep.
    sweep = tail_yaw + 7 * sin(phase - .3)
    d['Tail01'] = d['Hips'] @ at(N['Tail01'],
        rot(12 * effort + tail_pitch * .54, sweep * .51, sweep * .64 - twist))
    d['Tail02'] = d['Tail01'] @ at(N['Tail02'],
        rot(tail_pitch * .28 + 6 * sin(phase - .95), sweep * .22, .15 * sweep + 6 * sway))
    d['Tail03'] = d['Tail02'] @ at(N['Tail03'],
        rot(8 * effort + 7 * sin(phase - 1.65), 6 * sway, -8 * sleeve_lag))
    d['Tail04'] = d['Tail03'] @ at(N['Tail04'],
        rot(8 * sin(phase - 2.35), 7 * sin(phase - 2), 10 * sin(phase - 2.45)))


def _locomotion_and_base(clip, t):
    phase = t * tau
    running = clip == 'Run'
    walking = clip == 'Walk'
    moving = running or walking
    dodge = clip == 'Dodge'
    guard = clip == 'Guard'

    if walking:
        mc = sample_mocap('Walk_Formal_Loop_Rig', t)
    elif running:
        mc = sample_mocap('Jog_Fwd_Loop_Rig', t)
    elif dodge:
        mc = sample_mocap('Roll_Rig', t)
    elif guard:
        mc = sample_mocap('Spell_Simple_Idle_Loop_Rig', t)
    else:
        mc = sample_mocap('Spell_Simple_Idle_Loop_Rig', t)

    hip_osc = mc['hip_osc']
    bm = mc['bones']
    breath = sin(phase)
    sway = sin(phase - 0.65)
    swing = cos(phase) if moving else 0.0

    if walking:
        # Graceful lotus high-heel stride with feminine hip sway & airy upper body
        effort = 0.48
        lean = 2.0 + 0.30 * bm['Chest'][0] + 0.6 * cos(2 * phase)
        twist = clamp(bm['Hips'][2] * 0.85, -10.0, 10.0) - 7.5 * swing
        turn = clamp(bm['Chest'][2] * 0.85, -10.0, 10.0) + 7.0 * swing
        tilt = clamp(bm['Hips'][1] * 0.65, -4.5, 4.5) - 2.6 * sin(phase)
        shift = clamp(hip_osc[0] * 0.82, -0.036, 0.036) + 0.022 * sin(phase - 0.08)
        drop = 0.015 - clamp(hip_osc[2] * 0.55, -0.022, 0.022)
        flare = 0.48 * sin(2 * phase - 1.05)
    elif running:
        # Ethereal gliding fox dash: slightly higher, airy posture, sleeves & tail streaming!
        effort = 1.0
        lean = 14.5 + 0.25 * bm['Chest'][0] + 1.3 * cos(2 * phase)
        twist = clamp(bm['Hips'][2] * 0.42, -12.0, 12.0) - 6.5 * swing
        turn = clamp(bm['Chest'][2] * 0.42, -14.0, 14.0) + 10.0 * swing
        tilt = clamp(bm['Hips'][1] * 0.40, -4.5, 4.5) + 2.2 * sin(phase - 0.55)
        shift = -.038 + clamp(hip_osc[0] * 0.78, -0.030, 0.030) + 0.014 * breath
        drop = 0.072 - clamp(hip_osc[2] * 0.46, -0.045, 0.045) + 0.018 * cos(2 * phase - 1.3)
        flare = sin(2 * phase - 1.05)
    elif dodge:
        # Light twirling fairy sidestep glide
        shift, drop, lean, turn, tilt, effort, flare = spline(t, [
            (0.00, 0.000, 0.000,  0.0,   0.0,  0.0, 0.00, 0.00),
            (0.14, -0.045, 0.088, 12.0, -14.0, -8.0, 0.48, -0.20),
            (0.32,  0.120, 0.165, 22.0,  32.0, 18.0, 1.00,  1.00),
            (0.52,  0.145, 0.105, 18.0,  38.0, 14.0, 0.96,  0.80),
            (0.72,  0.058, 0.115, 12.0,  16.0, -5.0, 0.62,  0.46),
            (0.88,  0.012, 0.038,  4.0,  -3.0, -2.0, 0.20,  0.14),
            (1.00,  0.000, 0.000,  0.0,   0.0,  0.0, 0.00,  0.00),
        ])
        shift, drop, lean, turn = roll_weight(mc, t, shift, drop, lean, turn)
        twist = 0.42 * turn
    elif guard:
        # Crossed-sleeve spiritual barrier pose, slight side-turn, fox tail curled up protectively
        effort = 0.52
        lean = 4.0 + 1.0 * breath
        twist = -16.0 + 1.4 * sway
        turn = 24.0 + 1.8 * breath
        tilt = -2.2 + 0.8 * breath
        shift = 0.010 * breath
        drop = 0.044 + 0.008 * (1.0 - cos(phase))
        flare = 0.18 * breath
    else:
        # Serene fairy-fox Idle: airy weight shift, soft breathing, gentle sway
        effort = 0.0
        lean = 1.1 * breath + 0.20 * bm['Chest'][0]
        twist = 2.0 * sway + 0.22 * bm['Hips'][2]
        turn = -10 + 3.2 * sway + 0.30 * bm['Chest'][2]
        tilt = -1.2 * breath
        shift = -.038 + clamp(hip_osc[0] * 0.78, -0.015, 0.015) + 0.010 * breath
        drop = .018 + 0.004 * (1.0 - cos(phase)) - clamp(hip_osc[2] * 0.50, -0.006, 0.006)
        flare = 0.0

    pelvis = rot(1.5 * effort, tilt * 0.42, twist)
    feet = {}
    for side, s in [('L', 1), ('R', -1)]:
        if moving:
            u = (t + (0.0 if s > 0 else 0.5)) % 1.0
            heel, toe = SOLE[side]
            # Narrower catwalk stance for graceful lotus stride
            stance_x = (0.072 if walking else 0.088) * s
            feet[side] = foot_locomotion(
                side, u, clip, CLIP_FRAMES[clip], heel, toe, 0.135, stance_x,
                toe_out_deg=TOE_OUT[side], walk_flat=WALK_FLAT, walk_off=WALK_OFF,
                run_contact=RUN_CONTACT, step_lift_scale=0.98 if running else 0.92,
                toe_hinge=N['Toe' + side] - N['Foot' + side],
                toe_flex_scale=0.82,
            )
        elif dodge:
            lift, spread, sweep, tb = spline(t, [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.15, 0.04, 0.04, -0.02, -4.0),
                (0.32, 0.13, 0.21, -0.06, -12.0),
                (0.50, 0.06, 0.27, -0.08, -6.0),
                (0.68, 0.00, 0.18, -0.05,  0.0),
                (0.86, 0.01, 0.06, -0.01, -2.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ] if s > 0 else [
                (0.00, 0.00, 0.00, 0.00,  0.0),
                (0.18, 0.00, 0.00, 0.00,  0.0),
                (0.36, 0.03, -0.14, 0.07, -10.0),
                (0.52, 0.19, -0.11, 0.14, -14.0),
                (0.70, 0.10, -0.05, 0.08, -6.0),
                (0.88, 0.00, 0.00, 0.00,  0.0),
                (1.00, 0.00, 0.00, 0.00,  0.0),
            ])
            feet[side] = (N['Foot' + side] + V((spread, sweep, max(0.0, lift))),
                          rot(0, 0, (-14 if s > 0 else -7) * effort), tb)
        elif guard:
            off = V((0.028, -0.055, 0.0)) if s > 0 else V((-0.028, 0.052, 0.0))
            feet[side] = (N['Foot' + side] + off, rot(0, 0, -6 if s > 0 else 8), 0.0)
        else:
            feet[side] = (N['Foot' + side] + V((.013 * s, -.069 * s, 0)), rot(), 0.0)

    drop = _solve_hips_drop(pelvis, shift, drop, feet)
    d = {'Root': M.Identity(4)}
    d['Hips'] = M.Translation((shift, 0.0, -drop)) @ at(N['Hips'], pelvis)
    d['Spine'] = d['Hips'] @ at(N['Spine'], rot(lean * 0.56, 1.8 * breath + tilt * 0.35, (turn - twist) * 0.56))
    d['Chest'] = d['Spine'] @ at(N['Chest'], rot(lean * 0.44, -breath + tilt * 0.25, (turn - twist) * 0.44))
    d['Neck'] = d['Chest'] @ at(N['Neck'], rot(-lean * 0.36, 0.8 * breath, -turn * 0.36))
    d['Head'] = d['Neck'] @ at(N['Head'], rot(-lean * 0.32 + 1.0 * sway, 1.4 * breath, -turn * 0.38 + 2.4 * sway))

    knees = {}
    for side, s in [('L', 1), ('R', -1)]:
        pos, ang, tb = feet[side]
        knees[side] = solve_leg_toe(d, N, side, pos, ang, tb, pole=V((0.09 if s > 0 else -0.09, -1.0, 0.0)))

    # Ethereal open-palm arms (no weapon)
    for side, s in [('L', 1), ('R', -1)]:
        if guard:
            # Stagger wrists in depth: one protects the face, one seals the chest.
            d['Shoulder' + side] = d['Chest'] @ at(N['Shoulder' + side], rot(-5, 4 * s, -6 * s))
            target = (.118, -.345, -.014) if s > 0 else (-.082, -.431, .127)
            solve_arm(d, N, side, d['Chest'] @ N['Chest'] + V(target) + V((0, 0, .009 * breath)),
                      rot(-23, 16 * s, -16 * s))
        elif running:
            # Swept airy fairy-glider arms angled slightly outward so wide sleeves clear fox tail cleanly!
            d['Shoulder' + side] = d['Chest'] @ at(N['Shoulder' + side], rot(3.0 + 3.0 * s * swing, -s * 5.0, -s * 4.0))
            d['Arm' + side] = d['Shoulder' + side] @ at(N['Arm' + side], rot(18.0 + 16.0 * s * swing, -s * 24.0, -s * 12.0))
            d['Fore' + side] = d['Arm' + side] @ at(N['Fore' + side], rot(-18.0 + 12.0 * s * cos(phase - 0.35), 0.0, s * 4.0))
            d['Hand' + side] = d['Fore' + side] @ at(N['Hand' + side], rot(16.0 + 8.0 * s * cos(phase - 0.6), s * 10.0, 0.0))
        elif walking:
            d['Shoulder' + side] = d['Chest'] @ at(N['Shoulder' + side], rot(2.0 * s * swing, -s * 1.5, s * 3.5 * swing))
            d['Arm' + side] = d['Shoulder' + side] @ at(N['Arm' + side], rot(2.0 + 17.0 * s * swing, -s * 6.0, s * 2.0))
            d['Fore' + side] = d['Arm' + side] @ at(N['Fore' + side], rot(-14.0 + 14.0 * s * cos(phase - 0.30), 0.0, s * 4.0))
            # Maintain finger clearance at the rear limit of the swing.
            d['Hand' + side] = d['Fore' + side] @ at(N['Hand' + side], rot(-2.0 + 10.0 * s * cos(phase - 0.55), s * 6.0, 0.0))
        elif dodge:
            d['Shoulder' + side] = d['Chest'] @ at(N['Shoulder' + side], rot(-4.0 * effort, -s * 6.0 * effort, s * 10.0 * effort))
            d['Arm' + side] = d['Shoulder' + side] @ at(N['Arm' + side], rot((-18.0 if s > 0 else 28.0) * effort, -s * 24.0 * effort, s * 14.0 * effort))
            d['Fore' + side] = d['Arm' + side] @ at(N['Fore' + side], rot(-28.0 * effort, 0.0, s * 12.0 * effort))
            d['Hand' + side] = d['Fore' + side] @ at(N['Hand' + side], rot(16.0 * effort, s * 14.0 * effort, 0.0))
        else:
            d['Shoulder' + side] = d['Chest'] @ at(N['Shoulder' + side], rot(1.8 * breath, -2 * s, 0))
            target = (.32, -.153, -.285) if s > 0 else (-.207, -.281, -.018)
            solve_arm(d, N, side, d['Chest'] @ N['Chest'] + V(target) + V((.015 * sway, 0, .016 * breath)),
                      rot(-8 * s + 4 * sway, 7 * s, 9 * s))

    tail_p = 28.0 if guard else (22.0 if running else 14.0 * effort)
    ribbon_up = 35.0 * effort if dodge else (18.0 if running else 6.0 * effort)
    _apply_secondary(d, phase, effort, lean, twist, turn, tilt, flare, knees,
                     tail_yaw=72 * effort if dodge else (-44 if guard else 15 * sway),
                     tail_pitch=tail_p, ribbon_lift=ribbon_up,
                     sleeve_lag=0.35 * effort * (1.0 if dodge else 0.0),
                     ear_perk=-12.0 if guard else 0.0)
    return d


# Right and left palm targets, then the signed fox-tail sweep.
_CARRY = ((-.245, -.26, -.06, .31, -.16, -.22, 25),
          (-.18, -.33, .045, .37, -.16, -.13, -36),
          (-.38, -.12, -.12, .17, -.30, .052, 33),
          (-.21, -.31, .02, .235, -.23, -.08, -32),
          (-.24, -.23, -.06, .34, -.11, -.25, 28))
_CASTS = (
    ('Spell_Simple_Shoot_Rig', (.21, .41, .53), -24, 38, .046,
     (-.445, -.08, .08, .28, -.22, -.16, 44), (-.115, -.51, .015, .47, .04, -.17, -71)),
    ('Punch_Jab_Rig', (.20, .39, .52), 31, -43, .042,
     (-.23, -.28, -.08, .47, -.04, .11, -46), (-.49, .04, -.09, .105, -.50, .062, 69)),
    ('Spell_Simple_Shoot_Rig', (.23, .43, .56), -29, 57, .071,
     (-.29, -.226, -.12, .35, -.312, -.074, 39), (-.106, -.56, .127, .214, -.418, .025, -75)),
    ('Punch_Cross_Rig', (.26, .46, .62), -46, 32, .065,
     (-.165, -.28, .092, .20, -.26, -.095, -39), (-.54, -.23, .22, .57, -.115, .15, 76)),
)


def _slash(clip, t):
    i = int(clip[-1]) - 1
    ref, timing, coil, hit, depth, start, end = _CASTS[i]
    d, knees, arc, load, lag, lean, twist, turn = strike_body(
        N, TOE_OUT, clip, t, ref, timing, coil, hit, depth, .94)
    pose = arc(_CARRY[i], start, end, _CARRY[i + 1])
    centre = d['Chest'] @ N['Chest']
    for side, s, p in [('R', -1, pose[:3]), ('L', 1, pose[3:6])]:
        # Third beat turns side-on, then extends the lead palm with fingers up.
        push = (load - .3) / .7 if i == 2 else 0
        wrist = rot(-12 - 31 * push + 9 * lag, s * 9, s * 12 * lag)
        solve_arm(d, N, side, centre + V(p), wrist)
    _apply_secondary(d, t * tau, load, lean, twist, turn, -3 * lag, abs(lag), knees,
                     tail_yaw=pose[-1], tail_pitch=32 * load, ribbon_lift=34 * load,
                     sleeve_lag=lag, ear_perk=-8 * load)
    return d


def ninetail(clip, t):
    if clip.startswith('Slash'):
        return _slash(clip, t)
    return _locomotion_and_base(clip, t)
