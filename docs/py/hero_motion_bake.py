"""Bake sorted, clip-local motion into the Euler XYZ tracks expected by mdx800_codec."""

from copy import deepcopy
from math import cos, pi

import numpy as np
from scipy.spatial.transform import Rotation

ALIASES = {
    "idle": "Stand",
    "ready": "Stand Ready",
    "run": "Walk",
    "walk": "Walk",
    "attack": "Attack",
    "cast": "Spell",
    "spell": "Spell",
    "channel": "Spell Channel",
    "die": "Death",
    "death": "Death",
    "decay": "Decay",
}


def sequence_name(name, alternate=False):
    name = ALIASES.get(name.strip().lower(), name.strip())
    if not name:
        raise ValueError("Empty animation name")
    if alternate and "Alternate" not in name.split():
        base, sep, suffix = name.partition(" - ")
        name = base + " Alternate" + sep + suffix
    return name


def continuous_quaternions(values):
    """Normalize xyzw samples and put consecutive rotations in the same hemisphere."""
    q = np.array(values, dtype=float, copy=True)
    if q.ndim != 2 or q.shape[1] != 4 or not len(q) or not np.isfinite(q).all():
        raise ValueError("Expected finite xyzw samples")
    norms = np.linalg.norm(q, axis=1)
    if (norms < 1e-12).any():
        raise ValueError("Zero quaternion")
    q /= norms[:, None]
    for i in range(1, len(q)):
        if q[i - 1] @ q[i] < 0:
            q[i] *= -1
    return q


def strip_root_motion(keys, *, keep_z=True):
    """World XY belongs to Lua. Preserve authored vertical motion such as death."""
    return [(t, 0, 0, z if keep_z else 0) for t, x, y, z in keys]


def extract_clip(bones, sequences, name, offset, duration):
    """Rebase authored local keys for a short-lived copy, leaving the hero untouched."""
    _, a, b, *_ = next(s for s in sequences if s[0] == name)
    if offset < 0 or duration <= 0 or a + offset + duration > b:
        raise ValueError("Echo is outside its source clip")
    start = a + offset
    result = deepcopy(bones)
    for bone in result:
        for key in ("trn", "rot", "scl"):
            if key in bone:
                bone[key] = [
                    (t - start, *v)
                    for t, *v in bone[key]
                    if start <= t <= start + duration
                ]
    return result


def _samples(keys, rotation):
    data = np.asarray(keys, dtype=float)
    if (
        data.ndim != 2
        or data.shape[1] != 4
        or not np.isfinite(data).all()
        or (np.diff(data[:, 0]) <= 0).any()
    ):
        raise ValueError("Expected strictly increasing (ms, x, y, z) keys")
    v = data[:, 1:]
    return (
        continuous_quaternions(Rotation.from_euler("xyz", v, degrees=True).as_quat())
        if rotation
        else v
    )


def validate_loop(keys, *, rotation=True, tolerance=1e-4):
    """Compare end poses in degrees or model units, allowing equivalent rotations."""
    first, last = _samples(keys, rotation)[[0, -1]]
    delta = (
        np.degrees(2 * np.arccos(min(1, abs(first @ last))))
        if rotation
        else np.linalg.norm(first - last)
    )
    if delta > tolerance:
        raise ValueError(f"Loop seam at {keys[0][0]}–{keys[-1][0]} ms: {delta:g}")


def compress_keys(
    keys, tolerance, *, rotation=True, protected=(), interpolation="slerp"
):
    """Split at the worst error, checking both subintervals around pinned samples."""
    if not np.isfinite(tolerance) or tolerance < 0 or (rotation and tolerance > 180):
        raise ValueError("Invalid key tolerance")
    if interpolation not in ("slerp", "nlerp"):
        raise ValueError("Expected slerp or nlerp")
    samples = _samples(keys, rotation)
    times = np.array([k[0] for k in keys])
    pins = set(protected)
    if not pins.issubset(times):
        raise ValueError(f"Missing contact sample: {pins.difference(times)}")
    keep = {0, len(keys) - 1}
    stack = [(0, len(keys) - 1)]
    while stack:
        i, j = stack.pop()
        if j - i < 2:
            continue
        u = ((times[i + 1 : j] - times[i]) / (times[j] - times[i]))[:, None]
        a, b = samples[i], samples[j]
        if rotation and a @ b < 0:
            b = -b
        # Match VFX Studio's shortest-arc sampler. Near parallel, use normalized
        # linear interpolation to avoid division by sin(0).
        if rotation and interpolation == "slerp" and a @ b <= 0.9995:
            theta = np.arccos(a @ b)
            predicted = (np.sin((1 - u) * theta) * a + np.sin(u * theta) * b) / np.sin(
                theta
            )
        else:
            predicted = (1 - u) * a + u * b
        actual = samples[i + 1 : j]
        if rotation:
            predicted /= np.linalg.norm(predicted, axis=1)[:, None]
            errors = 1 - abs(np.sum(predicted * actual, axis=1))
            limit = 1 - cos(tolerance * pi / 360)
        else:
            errors = np.linalg.norm(predicted - actual, axis=1)
            limit = tolerance
        if errors.max() > limit:
            mid = i + 1 + int(np.argmax(errors))
        else:
            mid = next((k for k in range(i + 1, j) if times[k] in pins), None)
            if mid is None:
                continue
        keep.add(mid)
        stack.extend(((i, mid), (mid, j)))
    return [keys[i] for i in sorted(keep)]


def bake_motion(
    bones,
    sequences,
    *,
    alternate_offset=None,
    rotation_tolerance=None,
    udp1=None,
    ucpt=None,
    contact_bones=None,
    contacts=None,
    keep_root_z=True,
    interpolation="slerp",
):
    """Bake in place. udp1/ucpt are seconds, per-clip overrides are local milliseconds.

    A tolerance callback (bone index, clip name) returns degrees or None to keep all keys.
    Partial tracks with no keys in a clip remain absent. Only named contact bones are pinned
    when contact_bones is supplied, so secondary chains may use a different sampling rate.
    """
    clips = [(sequence_name(n), a, z, *extra) for n, a, z, *extra in sequences]
    if not clips or any(
        a >= z or a < 0 or (i and a <= clips[i - 1][2])
        for i, (_, a, z, *_) in enumerate(clips)
    ):
        raise ValueError("Expected ordered disjoint clips")
    if alternate_offset is not None and clips[0][1] + alternate_offset <= clips[-1][2]:
        raise ValueError("Overlapping Alternate clips")
    for i, bone in enumerate(bones):
        for track in ("rot", "trn"):
            if not bone.get(track):
                continue
            full = sorted(bone[track])
            if i == 0 and track == "trn":
                full = strip_root_motion(full, keep_z=keep_root_z)
            compact = []
            for name, a, z, *extra in clips:
                keys = [k for k in full if a <= k[0] <= z]
                if not keys:
                    continue
                if not extra or not extra[0]:
                    validate_loop(keys, rotation=track == "rot")
                if track == "rot" and rotation_tolerance is not None:
                    tol = rotation_tolerance(i, name)
                    seconds = (
                        udp1
                        if name.startswith("Attack")
                        else ucpt
                        if name.startswith("Spell")
                        else None
                    )
                    times = (contacts or {}).get(
                        name, () if seconds is None else (round(seconds * 1000),)
                    )
                    pinned = (
                        [a + t for t in times]
                        if contact_bones is None or i in contact_bones
                        else []
                    )
                    if tol is not None:
                        keys = compress_keys(
                            keys, tol, protected=pinned, interpolation=interpolation
                        )
                compact.extend(keys)
            if alternate_offset is not None:
                compact += [(t + alternate_offset, *v) for t, *v in compact]
            bone[track] = compact
    if alternate_offset is not None:
        clips += [
            (
                sequence_name(name, True),
                a + alternate_offset,
                z + alternate_offset,
                *args,
            )
            for name, a, z, *args in clips
        ]
    return clips
