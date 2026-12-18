"""Redwing game take. Stage directions are metres in Blender, forward -Y.

The pose-study wrist centres and tsuka are rigid grip references. Solve after
sampling the cut, so the left hand follows the same weapon through the arc.
"""

import math
from itertools import pairwise
from math import cos, pi, radians, sin, sqrt

import movement as mv
from mathutils import Matrix as M
from mathutils import Vector as V
from movement import RED, TOE_OUT, R
from retarget import CLIP_FRAMES, align, at, clamp, mix_rot, rot, solve_leg_toe

# Plan the katana and tsuka first. All target coordinates are in metres.
T = V((-0.324, -0.099, 0.899))  # centre of tsuba
K = V((-0.199, -0.052, 1.097))  # kashira
AX = (T - K).normalized()
EDGE = V((-1, 0, 0))
PR = T - AX * 0.068
PL = V((0.315, -0.050, 0.954))
AL = (PL - mv._MOUTH).normalized()
UP = V((0, 0, 1))
R = R.copy()
# Actual centres of the narrow wrist sections, forward of the cuffs.
R['HandR'] = V((-0.313, -0.066, 1.011))
R['HandL'] = V((0.331, -0.064, 1.011))
WR = (R['HandR'] - PR - (R['HandR'] - PR).dot(AX) * AX).normalized()
PIV = V((-0.310, -0.077, 0.987))
RED = RED.copy()
# Seat the mouth at the left belt. The scabbard then needs rotation only.
R['Saya'] = V((0.219, -0.173, 1.177))
SHIFT = R['Saya'] - mv._MOUTH
RED['Saya'] = ('Hips', R['Saya'], R['Saya'] + mv._SAYA)
for side in 'RL':
    k = 'Hand' + side
    RED[k] = ('Fore' + side, R[k], RED[k][2])
R['FistR'] = PIV
RED['FistR'] = ('HandR', PIV, PR)
R['Blade'] = T
RED['Blade'] = ('FistR', T, mv.BLADE_TIP_REST)


def perp(v, n):
    return (v - v.dot(n) * n).normalized()


def basis(a, b):
    x = a.normalized()
    y = perp(b, x)
    return M((x, y, x.cross(y))).transposed().to_4x4()


def orient(a, b, c, e):
    return basis(c, e) @ basis(a, b).transposed()


def R3(mat):
    return mat.to_3x3()


def forward(yaw):
    return rot(z=yaw) @ V((0, -1, 0))


def blade(yaw, pitch, roll):
    p = radians(pitch)
    z = forward(yaw)
    axis = cos(p) * z + sin(p) * UP
    edge = M.Rotation(radians(roll), 3, axis) @ (sin(p) * z - cos(p) * UP)
    return orient(AX, EDGE, axis, edge)


def radial(mat, a, e, r):
    return M.Rotation(radians(r), 3, R3(mat) @ a) @ (R3(mat) @ perp(-e, a))


# Each row describes a silhouette. Pelvis and feet have their own channels.
# turn, lean, bank, front-hand side / reach / height, yaw, pitch, edge roll,
# rear-hand grip, right and left radial angles, wrist flex, right and left elbow.
KEY = {
    'wait': (21, 6, 1, 0, 0, 0, 149, -13, 179, 0, 107, -63, 20, -5, 0),
    'press': (30, 19, 6, -0.096, 0.35, -0.220, 146, -9, 204, 0, 108, -66, 22, -16, -4),
    'noto': (23, 10, 1, -0.188, 0.407, -0.240, 132, -6, 181, 0, 124, -75, 25, -22, 0),
    'out': (23, 22, 1, -0.225, 0.443, -0.135, 58, -3, 270, 0, 30, -68, 23, -6, -9),
    'arc': (8, 22, -1, -0.171, 0.481, -0.086, 35, 5, 277, 0, 68, -68, 26, -45, -16),
    'cross': (-7, 22, -3, -0.099, 0.519, -0.054, 3, 9, 281, 0, 88, -65, 25, -46, -22),
    'cut': (-34, 24, -10, -0.113, 0.545, -0.065, -65, 3, 288, 0, 101, -71, 20, -35, -30),
    'open': (-35, 18, -9, -0.074, 0.510, -0.026, -80, 13, 302, 0, 87, -69, 19, -26, -22),
    'join': (-26, 12, -4, -0.074, 0.415, 0.072, -46, 55, 323, 1, 59, -57, 15, -18, 0),
    'high': (-23, 6, -5, -0.133, 0.286, 0.228, -36, 107, 332, 1, 56, -54, 12, -5, 2),
    'line': (1, 21, 4, -0.04, 0.54, 0.045, 6, 28, 384, 1, 57, -60, 14, -22, 9),
    'kesa': (33, 30, 10, 0.038, 0.530, -0.117, 41, -26, 396, 1, 71, -66, 15, -27, 24),
    'drag': (45, 18, 5, 0.094, 0.448, -0.201, 66, -18, 405, 1, 58, -71, 19, -26, 19),
    'coil': (37, 18, 5, 0.109, 0.432, 0.022, 64, 34, 395, 1, 57, -62, 15, -14, 16),
    'low': (11, 25, -3, 0.01, 0.496, -0.127, 29, 8, 313, 1, 68, -47, 17, -22, 6),
    'pass': (-15, 31, -6, -0.012, 0.548, -0.103, -20, 3, 296, 1, 69, -49, 18, -16, 1),
    'wheel': (-43, 23, -8, -0.034, 0.539, -0.048, -75, 5, 296, 1, 70, -51, 18, -18, 0),
    'rise': (-34, 10, -7, -0.066, 0.438, 0.097, -73, 46, 321, 1, 58, -56, 16, -11, 3),
    'crown': (-12, -6, 0, -0.012, 0.174, 0.394, -12, 122, 360, 1, 55, -57, 12, 0, 0),
    'fall': (-5, 20, -5, -0.013, 0.483, 0.147, -13, 41, 357, 1, 52, -59, 14, -3, 4),
    'land': (-6, 38, -3, -0.04, 0.545, -0.182, -23, -24, 355, 1, 57, -58, 14, -12, 8),
    'clear': (-17, 19, -5, -0.204, 0.404, -0.228, -60, -34, 357, 0, 53, -62, 14, -12, -16),
    'front': (5, 11, 3, -0.146, 0.433, -0.219, 4, -24, 302, 0, 82, -56, 20, -46, -14),
    'return': (10, 11, 2, -0.157, 0.425, -0.211, 38, -21, 273, 0, 85, -63, 23, -62, -9),
    'back': (14, 10, 2, -0.174, 0.436, -0.224, 72, -18, 230, 0, 85, -66, 21, -19, -4),
}
# Sample numbers at 30 fps, pose, lateral transfer, forward step, height, hair lag.
# The transitions share their end keys, even when the command chain wraps.
START = (0, 'wait', 0.018, 0.00, 1.011, 0.0)
BEATS = (
    [
        START,
        (2, 'press', 0.039, 0.034, 0.913, 0.2),
        (5, 'out', -0.019, 0.062, 0.858, -0.34),
        (6, 'arc', -0.035, 0.078, 0.841, -0.54),
        (7, 'cross', -0.05, 0.095, 0.832, -0.78),
        (9.80, 'cut', -0.082, 0.12, 0.838, -1.0),
        (11, 'open', -0.074, 0.104, 0.857, -0.88),
        (15, 'join', -0.057, 0.069, 0.92, -0.56),
        (18, 'high', -0.028, 0.035, 0.959, -0.2),
    ],
    [
        (0, 'high', -0.028, 0.035, 0.959, -0.2),
        (2, 'high', -0.026, 0.039, 0.974, -0.08),
        (6, 'line', 0.002, 0.089, 0.883, 0.4),
        (9.55, 'kesa', 0.078, 0.131, 0.805, 0.89),
        (11, 'kesa', 0.086, 0.126, 0.817, 1.0),
        (14, 'drag', 0.081, 0.099, 0.867, 0.68),
        (18, 'coil', 0.039, 0.042, 0.92, 0.25),
    ],
    [
        (0, 'coil', 0.039, 0.042, 0.92, 0.25),
        (4, 'low', 0.022, 0.081, 0.841, -0.43),
        (6, 'pass', -0.028, 0.118, 0.790, -0.84),
        (9, 'wheel', -0.077, 0.124, 0.806, -1.0),
        (11, 'wheel', -0.085, 0.096, 0.839, -0.90),
        (14, 'rise', -0.044, 0.048, 0.939, -0.73),
        (20, 'crown', 0.019, 0.006, 0.985, -0.37),
    ],
    [
        (0, 'crown', 0.019, 0.006, 0.985, -0.37),
        (2, 'crown', 0.019, 0.012, 0.99, -0.24),
        (6, 'fall', 0.009, 0.086, 0.878, 0.32),
        (9.4, 'land', -0.038, 0.141, 0.728, 0.81),
        (11, 'land', -0.047, 0.14, 0.736, 0.76),
        (14, 'clear', -0.032, 0.108, 0.871, 0.32),
        (17, 'front', 0, 0.062, 0.943, -0.16),
        (18, 'return', 0.005, 0.052, 0.955, -0.18),
        (19, 'back', 0.01, 0.041, 0.965, -0.16),
        (21, 'noto', 0.016, 0.024, 0.987, -0.12),
        (24, *START[1:]),
    ],
)
# Keep each supporting foot planted. Movement input substitutes the walk/run
# tracks in AnimationTree, leaving this footwork for stationary cuts.
MARKS = (
    ((-0.151, -0.156, -13), (0.183, 0.157, 19)),
    ((-0.224, -0.345, -22), (0.183, 0.157, 19)),
    ((-0.224, -0.345, -22), (0.219, -0.125, 24)),
    ((-0.151, -0.156, -13), (0.219, -0.125, 24)),
    ((-0.151, -0.156, -13), (0.183, 0.157, 19)),
)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def interp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def sample(i, f):
    track = BEATS[i]
    a, b = next((a, b) for a, b in pairwise(track) if f <= b[0] + 1e-6)
    t = clamp((f - a[0]) / (b[0] - a[0]))
    k = t * 0.66 + 0.34 * smooth(t)
    p = interp(KEY[a[1]], KEY[b[1]], k)
    body = interp(a[2:], b[2:], smooth(t))
    insertion = {'wait': 0.020, 'press': 0.167, 'noto': 0.397}
    x, y = insertion.get(a[1]), insertion.get(b[1])
    depth = (
        x + (y - x) * k
        if x is not None and y is not None
        else x
        if t < 1e-5
        else y
        if t > 0.99999
        else None
    )
    return p, body, depth


def posture(i, f, xyz, turn, lean, bank, lag):
    centre = V((xyz[0], -xyz[1], xyz[2]))
    d = {'Root': M.Identity(4)}
    feet = {}
    for j, s in enumerate('RL'):
        a, b = MARKS[i][j], MARKS[i + 1][j]
        u = clamp((f - 1) / (9 if i != 3 else 13))
        x, y, yaw = interp(a, b, smooth(u))
        z = R['Foot' + s].z + (0.089 * sin(pi * u) ** 2 if a != b else 0)
        feet[s] = (V((x, y, z)), rot(z=yaw - TOE_OUT[s]))
        h, k, q = [R[n + s] for n in ('Thigh', 'Shin', 'Foot')]
        reach = (k - h).length + (q - k).length - 0.001
        v = centre + h - R['Hips'] - feet[s][0]
        centre.z = min(centre.z, z + math.sqrt(max(0, reach**2 - v.xy.length_squared)))
    d['Hips'] = at(R['Hips'], rot(), centre)
    knees = {}
    for s, (goal, angle) in feet.items():
        knees[s] = solve_leg_toe(d, R, s, goal, angle, 0, V((0.27 if s == 'L' else -0.27, -1, 0)))

    def joint(key, parent, m):
        d[key] = at(R[key], m, d[parent] @ R[key])

    joint('Spine', 'Hips', rot(0.68 * lean, 0.56 * bank) @ rot(z=0.47 * turn))
    joint('Chest', 'Spine', rot(lean, bank) @ rot(z=turn))
    joint('Neck', 'Chest', rot(0.48 * lean, 0.45 * bank) @ rot(z=0.45 * turn))
    joint('Head', 'Neck', rot(4, 0.2 * bank, 0.17 * turn))
    load = clamp((1.03 - centre.z) * 3.3)
    d['Hair'] = d['Head'] @ at(R['Hair'], rot(12 + 22 * load + 14 * abs(lag), 12 - 21 * lag, -26 * lag))
    d['Ends'] = d['Hair'] @ at(R['Ends'], rot(10 * abs(lag), -14 * lag, -19 * lag))
    mv._panels(d, knees, load, lag)
    return d


def arm(d, s, turn, high, carry, bend):
    a, b, h = 'Arm' + s, 'Fore' + s, 'Hand' + s
    sg = 1 if s == 'L' else -1
    p = d['Shoulder' + s] @ R[a]
    q = d[h] @ R[h]
    br = R[b] - R[a]
    fr = R[h] - R[b]
    delta = q - p
    span = delta.length
    n = delta.normalized()
    assert span < br.length + fr.length, (s, span)
    l = (br.length_squared - fr.length_squared + span * span) / (2 * span)
    rad = sqrt(max(0, br.length_squared - l * l))
    pref = V((sg * 0.59, 0.32 - 0.60 * high, -1))
    pref = rot(z=turn) @ pref.lerp(V((1.2, 0.75, -0.53)), carry)
    pole = perp(pref, n)
    by_hand = R3(d[h]) @ fr.normalized()
    # Pick an elbow on the exact two-link circle. Prefer a relaxed elbow
    # below the shoulder, with a secondary bias to continue the wrist axis.
    bias = 0.84 - 0.62 * carry
    pole = (pole - (by_hand - by_hand.dot(n) * n) * bias).normalized()
    pole = M.Rotation(radians(bend), 3, n) @ pole
    elbow = p + n * l + pole * rad
    upper = elbow - p
    lower = q - elbow
    base = R3(d['Shoulder' + s]).to_4x4()
    bu = align(base @ br, upper) @ base
    palm = R3(d[h]).to_4x4()
    match = align(palm @ fr, lower) @ palm
    d[a] = at(R[a], bu, p)
    d[b] = at(R[b], match, elbow)
    return (round(57.296 * lower.angle(by_hand)), round(57.296 * upper.angle(lower)))


def weapon(d, p, depth):
    turn, _, _, x, y, z, az, el, spin, join, r, l, fold, er, elbow = p
    body = d['Hips']
    mouth = body @ R['Saya']
    native = blade(az, el, spin)
    raised = smooth((z - 0.095) / 0.22)
    for side, sg in [('R', -1), ('L', 1)]:
        sh = 'Shoulder' + side
        d[sh] = d['Chest'] @ at(R[sh], rot(0, -sg * (1 + 18 * raised), -sg * (6 + 6 * join)))
    shoulders = {s: d['Shoulder' + s] @ R['Arm' + s] for s in 'RL'}
    mid = (shoulders['L'] + shoulders['R']) * 0.5
    axis = R3(native) @ AX
    if depth is not None:
        # Fit the exposed portion to the channel tangent at the koiguchi.
        u = depth / mv._STEEL.length
        bulge = R3(native) @ perp(mv._SAG, mv._STEEL.normalized())
        chord = R3(native) @ mv._STEEL.normalized()
        offset = depth * chord + (0.085 * u * (1 - u) + 0.005 * u - 0.0023) * bulge
        tsuba = mouth - offset - R3(native) @ (mv._FORTE - T)
        channel = chord + (0.008 - 0.219 * depth) * bulge
        sheath = orient(mv._SAYA, mv._BOW, channel, bulge)
    else:
        tsuba = mid + rot(z=turn) @ V((x, -y, z)) + axis * 0.068
        sheath = (
            R3(body).to_4x4() @ blade(163 + 14 * join, -12, 176) @ mv._EDGE.inverted() @ mv._SAYA_REST
        )
    d['Saya'] = at(R['Saya'], sheath, mouth)
    qr = orient(AX, R['HandR'] - PR, axis, radial(native, AX, EDGE, r))
    flex = at(PIV, M.Rotation(radians(-fold), 4, AX.cross(WR)))
    # The thumb changes from the mouth of the scabbard to the blade side.
    direction = R3(sheath) @ AL
    pos = d['Saya'] @ (PL + SHIFT - 0.026 * AL)
    away = M.Rotation(radians(l), 3, direction) @ perp(UP, direction)
    ql = mix_rot(
        orient(AL, R['HandL'] - PL, -direction, away),
        orient(AL, R['HandL'] - PL, axis, radial(native, AX, EDGE, l)),
        join,
    )

    def grip():
        d['Blade'] = at(T, native, tsuba)
        d['FistR'] = at(T, qr, tsuba)
        d['HandR'] = d['FistR'] @ flex
        wp = pos.lerp(tsuba - axis * 0.186, join)
        wp.y -= 0.30 * join * (1 - join)
        d['HandL'] = at(PL, ql, wp)

    # Reach-limit the whole sword, never one hand independently on the hilt.
    for step in range(10):
        grip()
        moved = False
        for s in 'RL':
            v = d['Hand' + s] @ R['Hand' + s] - shoulders[s]
            limit = (
                (R['Arm' + s] - R['Fore' + s]).length + (R['Hand' + s] - R['Fore' + s]).length - 0.009
            )
            if v.length > limit + 0.00001:
                diff = v.normalized() * (limit - v.length)
                if s == 'L' and join < 0.99:
                    pos += diff / (1 - join)
                else:
                    tsuba += diff
                moved = True
        if not moved:
            break
    grip()
    for s, bend in [('R', er), ('L', elbow)]:
        arm(d, s, turn, raised, 1 - join if s == 'L' else 0, bend)


def pose(clip, t):
    if clip.startswith('Slash'):
        i = int(clip[-1]) - 1
        f = t * CLIP_FRAMES[clip]
        p, b, depth = sample(i, f)
        d = posture(i, f, b[:3], *p[:3], b[3])
    elif clip == 'Idle':
        breath = sin(2 * pi * t)
        p = list(KEY['wait'])
        p[1] += breath * 1.25
        d = posture(0, 0, (0.018, 0, 1.011 + 0.004 * breath), *p[:3], 0.07 * breath)
        depth = 0.020
    else:
        # Preserve the foot contacts and timing of the source locomotion.
        d = mv.redwing(clip, t)
        p = list(KEY['wait'])
        p[0] = math.degrees(d['Chest'].to_euler().z)
        depth = 0.020
        if clip == 'Guard':
            p = list(KEY['coil'])
            p[3:9] = [0.011, 0.397, 0.025, 19, 48, 362]
            depth = None
    weapon(d, p, depth)
    return d


def sequence(clip):
    """Distribute pronation over adjacent samples, holding both IK endpoints."""
    n = CLIP_FRAMES[clip]
    frames = [pose(clip, i / n) for i in range(n + 1)]
    if not clip.startswith('Slash'):
        return frames
    for s in 'RL':
        bone = 'Fore' + s
        axis = R['Hand' + s] - R[bone]
        raw = [R3(frame[bone]).to_4x4() for frame in frames]
        for i in range(1, n):
            # Parallel transport each neighbour onto the current elbow-wrist
            # axis. Only twist remains, so the palm and sword never move.
            target = raw[i] @ axis
            q = raw[i].to_quaternion()
            total = 0.0
            for offset, w in [(0, 6), (-1, 4), (1, 4), (-2, 1), (2, 1)]:
                other = raw[max(0, min(i + offset, n))]
                moved = align(other @ axis, target) @ other
                q = q.slerp(moved.to_quaternion(), w / (total + w))
                total += w
            frames[i][bone] = at(R[bone], q.to_matrix().to_4x4(), frames[i][bone] @ R[bone])
    return frames
