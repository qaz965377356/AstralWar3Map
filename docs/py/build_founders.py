"""Rebuild the five founder forms in isolation or directly into map/resource."""

import argparse
from math import atan2, sin, cos, tau, degrees, acos, hypot
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))
from founders_sculpt import FORMS, SIDES, sculpt, paint
from hero_asset_pipeline import HeroPipeline, HeroPlan, Part
from hero_mdx_finalize import portrait_camera
from hero_rig_retarget import Rig, calibrate


def skeleton(h):
    f = FORMS[h]
    a, w, r = f.shoulder, f.chest, f.waist
    x = 9 if h == 6 else 0
    wrist_z = a - (39 if h == 4 else 34)
    joints, ids = [], {}

    def add(name, parent, pivot):
        ids[name] = len(joints)
        joints.append((name, ids[parent] if parent else None, pivot))

    add("Root", None, (0, 0, 0))
    add("Pelvis", "Root", (0, 0, f.hip))
    add("Spine", "Pelvis", (0, 0, f.hip + 6))
    add("Chest", "Spine", (x * 0.5, 0, a - 11))
    add("Head", "Chest", (f.head[0] - 4, 0, f.head[2] - 8))
    for s, k in SIDES:
        y = s * (w + 3)
        add("Train" + k, "Head", f.head)
        add("Arm" + k, "Chest", (x, y, a))
        add("Pad" + k, "Chest", (x, y, a))
        add("LowerArm" + k, "Arm" + k, (x, y, a - (18 if h == 4 else 16)))
        add("Hand" + k, "LowerArm" + k, (x, y, wrist_z))
        add("Thigh" + k, "Pelvis", (0, s * r * 0.59, f.hip))
        add("Calf" + k, "Thigh" + k, (0, s * f.stride * 0.86, (f.hip + 8) / 2))
        add("Foot" + k, "Calf" + k, (0, s * f.stride, 8))
        add("Hem" + k, "Pelvis", (0, s * r, f.hip + 3))
        if h in (5, 6):
            add("Wing" + k, "Chest", (-6, s * 10, a))
    if h == 6:
        add("Tail", "Pelvis", (-4, 0, 53))
        add("Tip", "Tail", (-44, 0, 34))
        add("Jaw", "Head", (28, 0, 78))
    else:
        add("MainSword", "HandR", (0, -w - 3, wrist_z))
    if h == 4:
        add("Cape","Chest",(-6,0,90))
        for s,k in SIDES:
            add("Tail"+k,"Cape",(-25,s*9,56))
    return joints, ids


def step(f, s, t, period, drop, speed, *, offset=0):
    """Solve the two equal sagittal segments, ankle counter-rotates to hold the sole."""
    q = (
        (t + (period // 2 if s < 0 else 0) + period // 2) % period - period // 2
    ) / 1000
    swing = max(0, (abs(q) - 0.055) / (period / 2000 - 0.055))
    dx = -q * speed + np.sign(q) * period / 2000 * speed * swing * swing * (
        3 - 2 * swing
    )
    dx += offset
    dz = f.hip - 8 - drop - 12 * sin(swing * tau / 4) ** 2
    bend = degrees(acos(min(1, hypot(dx, dz) / (f.hip - 8))))
    hip = -degrees(atan2(dx, dz)) - bend
    return hip, 2 * bend, -hip - 2 * bend


# Base pitch, compression, shoulder windup, torso follow-through, contact reach.
STYLE = {
    1: (8, 4, 39, 29, 68),
    4: (3, 3, -18, -12, 39),
    5: (6, 2, 26, 20, 71),
    6: (14, 5, 13, 9, 44),
    8: (1, 1, 50, 32, 80),
}


def motion(h, rig, ids):
    f = FORMS[h]
    lean, squat, coil, twist, reach = STYLE[h]
    speed = f.speed / (1.22 if h in (1, 4) else 1.15)
    clips = []
    period = {1: 480, 4: 520, 5: 440, 6: 480, 8: 440}[h]
    for name, dur in [
        ("Stand", 2000),
        ("Stand Ready", 1200),
        ("Walk", period),
        ("Attack - 1", 740),
        ("Attack - 2", 740),
        ("Spell", 760),
        ("Spell Slam", 820),
        ("Spell Channel", 1380),
        ("Death", 960),
        ("Decay", 1600),
        ("Dissipate", 1800),
    ]:
        start = clips[-1][2] + 100 if clips else 0
        attack = name.startswith("Attack")
        cast = attack or name.startswith("Spell")
        walk = name == "Walk"
        channel = name == "Spell Channel"
        slam = name == "Spell Slam"
        death = name in ("Death", "Decay", "Dissipate")
        clips.append(
            (
                name,
                start,
                start + dur,
                death or (cast and not channel),
                speed if walk else 0,
            )
        )
        times = (
            range(0, dur + 1, 20) if walk else [round(dur * i / 8) for i in range(9)]
        )
        if cast:
            times = [0, 65, 120, 168, 220, 250, 285, 350, 446, 590, dur]
            if h == 4:
                times = sorted(set(times + [45, 68, 86, 139, 153, 185, 205, 228, 253, 318, 390, 510, dur-110]))
            if channel:
                times = sorted(set(times + [850, 1140]))
        for t in times:
            phase = 0 if death else t * tau / dur
            breath = sin(phase)
            gait = sin(phase) if walk else 0
            back = -1 if name.endswith("2") else 1
            wind = np.interp(t, [0, 120, 168, 220], [0, 1, 0.74, 0]) if cast else 0
            if channel:
                hit = np.interp(
                    t, [0, 120, 220, 360, 850, 1140, dur], [0, 0, 1, 0.87, 0.95, 0.7, 0]
                )
            elif cast:
                hit = np.interp(
                    t,
                    [0, 125, 168, 220, 285, 350, 446, 590, dur],
                    [
                        0,
                        0,
                        0.17,
                        0.86 if attack else 1,
                        1 if attack else 0.94,
                        0.91,
                        0.62,
                        0.18,
                        0,
                    ],
                )
            else:
                hit = 0
            fall = min(1, t / 740) if name == "Death" else int(death)
            drop = (
                squat + (0.55 * breath if not death else 0) + hit * (5 if slam else 2)
            )
            if walk:
                drop = 5.3 + 6 * breath**2
            drive = 0
            stagger = 0
            if h == 4 and not walk and not death:
                # Plant the forward shield foot and solve both legs around the shifting pelvis.
                stagger = 7
                drive = (5.2 if attack else 2.3)*hit - 2.5*wind + .52*breath
                drop += 1.45*wind + .62*hit
            height = -drop + fall * (drop + 13)
            if name == "Decay":
                height -= t / dur * 37
            if name == "Dissipate":
                height += t / dur * 100
            rotation = (
                back * (twist * hit - coil * wind)
                if attack
                else (0.54 * twist * hit - 0.6 * coil * wind)
            )
            pitch = (
                lean
                + (14 if slam else -9 if channel else 6) * hit
                - 7 * wind
                + 4 * walk
            )
            if h == 6:
                pitch -= fall * 30
                height += fall * 10
            angles = {
                "Root": (0, (78 if h == 6 else -87) * fall, 0),
                "Chest": (0, pitch, rotation + gait * 7),
                "Spine": (0, 1.3 * breath if not death else 0, 0),
                "Head": (
                    0,
                    -0.8 * pitch + (-11 * wind + 4 * hit if h == 6 else 0),
                    -0.74 * rotation,
                ),
            }
            for s, k in SIDES:
                shield = h == 4 and s == 1
                lead = s < 0 or shield or channel or h == 6
                move = reach if lead else (53 if h == 8 else 26)
                if channel:
                    move = 112 if not shield else 70
                if shield:
                    move = 60
                if slam:
                    move *= 0.86
                if h == 6:
                    move = 27 if not channel else 76
                lift = (
                    8
                    + (12 if shield else 0)
                    + move * hit
                    + (62 if slam else 20) * wind
                    + 12 * gait * s
                )
                elbow = 24 + 22 * wind - 10 * hit
                spread = 12 + (17 if channel else 6) * hit + 18 * wind
                angles["Arm" + k] = (s * spread, -lift, 0)
                angles["LowerArm" + k] = (0, -elbow, 0)
                # Stabilise the shield plane and keep the blade forward through wrist roll.
                blade = -23 - 55 * wind + (29 if not channel else -37) * hit
                if h == 1 and (attack or slam):
                    blade += np.interp(
                        t, [0, 120, 220, 285, 350, 590, dur], [0, -8, -21, 18, 26, 0, 0]
                    )
                if h == 8:
                    # Rest with the tip low and the off-hand held out in a seal.
                    blade += 42 - 32 * hit - 18 * wind
                    if s > 0:
                        elbow += 42 * (1 - hit)
                        spread += 9
                        angles["ArmL"] = (spread, -lift, -14 * (1 - hit))
                        angles["LowerArmL"] = (0, -elbow, 0)
                if h == 4:
                    blade -= 7
                wrist = lift + elbow - pitch + (blade if s < 0 and h != 6 else 0)
                angles["Hand" + k] = (-s * spread * 0.65, wrist, 0)
                angles["Pad" + k] = (s * spread * 0.42, -lift * 0.21, 0)
                angles["Train" + k] = (
                    s * (2 * breath + 4 * wind),
                    4 * breath + 6 * hit + fall * (67 if h == 1 else -22)
                    if h in (1, 8)
                    else 0,
                    0,
                )
                angles["Hem" + k] = (
                    s * (2 + hit * 6),
                    (
                        18 + gait * s * 6
                        if walk and h == 8
                        else 4 + gait * s * 10 + hit * 9
                    ),
                    0,
                )
                if h in (5, 6):
                    angles["Wing" + k] = (
                        s * (4 * breath + 14 * hit - 9 * wind),
                        (18 + 8 * hit) * (1 - fall),
                        s * (9 - 15 * hit + 14 * wind - 42 * fall),
                    )
                leg = (
                    step(f, s, t, period, drop, speed)
                    if walk
                    else step(f, 1, 0, period, drop, 0, offset=s*stagger-drive)
                )
                for key, angle in zip(("Thigh", "Calf", "Foot"), leg):
                    angles[key + k] = (0, angle, 0)
            if h == 6:
                angles.update(
                    Jaw=(0, 27 * hit, 0),
                    Tail=(0, 4 * breath + 9 * hit, 12 * breath),
                    Tip=(0, 5 * breath, 16 * cos(phase)),
                )
            if h != 6:
                angles["MainSword"] = (back * 12 * hit, 0, 0)
                if h == 8:
                    angles["MainSword"] = (28 + back * 39 * hit, 0, -31 * (1 - hit))
            if h == 4:
                from hawke_sculpt import pose
                pose(angles, name, t, dur)
            for key, value in angles.items():
                rig.bones[ids[key]]["rot"].append((start + t, *value))
            # Keep the root/Origin and selection sphere fixed while the knees flex.
            for joint, dz in (
                ("Root", height if death else 0),
                ("Pelvis", 0 if death else height),
            ):
                rig.bones[ids[joint]].setdefault("trn", []).append(
                    (start + t, drive if joint == "Pelvis" else 0, 0, dz)
                )
    return clips


def build(h, folder):
    f = FORMS[h]
    joints, ids = skeleton(h)
    parts = sculpt(h, ids)
    model = dict(
        pivots=[p for _, _, p in joints],
        nodesById={},
        geosets=[p.data() for p in parts.values()],
    )
    cal = calibrate(parts["Greaves"].vertices, f.head, (1, 0), scale=1)
    rig = Rig(model, joints, cal, {i: i for i in ids.values()})
    clips = motion(h, rig, ids)
    x, _, z = f.head
    weapon = (
        (ids["Head"], (x + 24, 0, z - 4))
        if h == 6
        else (ids["MainSword"], (9, -f.chest - 3, f.shoulder - 34))
    )
    if h == 4:
        weapon = (ids["HandL"], (14, f.chest + 6.5, f.shoulder - 33))
    plan = HeroPlan(
        f.name,
        f.folder,
        [
            Part(
                k,
                p.sheet,
                None,
                None,
                {i: len(p.faces)},
                "AddAlpha" if k in ("Fire", "Flash") else "None",
                portrait=k not in ("Greaves", "Steel", "Mantle", "Flash"),
                portrait_only=k == "Sky",
                attack_flash=k == "Flash",
            )
            for i, (k, p) in enumerate(parts.items())
        ],
        paint(h, folder),
        prefix=f.name,
        max_kib=280,
        portrait_kib=260,
        portrait_cut=z - 25,
        collision=((0, 0, f.hip), 43),
        camera=portrait_camera(
            (x + 62, -67, z + 17) if h == 6 else (x + 80, -28, z + 5) if h == 8 else (x + 83, -9 if h == 4 else -17, z + 6),
            (x + 7, 0, z + (4 if h == 4 else 5 if h in (5, 6) else 3)),
            0.70 if h == 6 else 0.67 if h == 5 else 0.45 if h == 4 else 0.58,
        ),
        sockets={
            "Weapon": weapon,
            "Chest": (ids["Chest"], (9 if h == 6 else 0, 0, f.shoulder - 4)),
            "Head": (ids["Head"], f.head),
            "Overhead": (ids["Head"], (x, 0, z + 30)),
        },
    )
    result = HeroPipeline(
        plan,
        [model],
        rig,
        clips,
        udp1=0.285,
        ucpt=0.22,
        contacts={n: [220, 285] for n in ("Attack - 1", "Attack - 2")},
        rotation_tolerance=lambda i, n: 0.3,
    ).build()
    for path in list(result.files):
        if path.name.endswith(f.name + ".blp"):
            result.files[path.with_name(path.stem + "Hero.blp")] = result.files.pop(
                path
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "map")
    parser.add_argument("--hero", type=int, choices=FORMS)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        for h in [args.hero] if args.hero else FORMS:
            result = build(h, Path(tmp))
            result.export(args.output)
            for path, data in result.files.items():
                if path.suffix == ".mdx":
                    print(path, result.stats[path.stem]["triangles"], len(data))
