"""Bind-space calibration and deterministic MDX800 equal-weight skinning."""

from dataclasses import dataclass
from numbers import Integral

import numpy as np


@dataclass(frozen=True)
class Calibration:
    floor: float
    scale: float
    forward: tuple

    def world(self, points):
        x, y = self.forward
        p = np.asarray(points) - [0, 0, self.floor]
        return (p @ np.array([[x, -y, 0], [y, x, 0], [0, 0, 1]])) * self.scale


def calibrate(sole_points, pivot, forward, *, target_height=None, scale=None):
    """Measure bind shoes, not trailing cloth. Height is to the reference joint."""
    shoes = np.asarray(sole_points)
    heading = np.asarray(forward, dtype=float)[:2]
    if (
        shoes.ndim != 2
        or shoes.shape[1] != 3
        or not len(shoes)
        or not np.isfinite(shoes).all()
        or heading.shape != (2,)
        or not np.isfinite(heading).all()
        or not np.linalg.norm(heading)
    ):
        raise ValueError("Missing shoes or horizontal facing")
    floor = float(shoes[:, 2].min())
    height = float(pivot[2]) - floor
    if (
        not np.isfinite(height)
        or height <= 0
        or (scale is None) == (target_height is None)
    ):
        raise ValueError(
            "Supply a joint above the sole and one of scale or target_height"
        )
    if scale is None:
        scale = target_height / height
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid skeleton scale")
    return Calibration(floor, scale, tuple(heading / np.linalg.norm(heading)))


def build_skeleton(joints, pivots, calibration, adjust=None):
    """Resolve ordered parent IDs. A pivot is a source ID or explicit xyz."""
    bones = []
    for i, (name, parent, ref) in enumerate(joints):
        if (
            not name
            or any(b["name"] == name for b in bones)
            or (i == 0 and parent is not None)
            or (i and (not isinstance(parent, Integral) or not 0 <= parent < i))
        ):
            raise ValueError(f"Invalid bone or parent: {name}")
        if isinstance(ref, Integral) and not 0 <= ref < len(pivots):
            raise ValueError(f"Missing source pivot for {name}")
        point = np.asarray(pivots[ref] if isinstance(ref, Integral) else ref)
        if adjust:
            point = adjust(name, point)
        if point.shape != (3,) or not np.isfinite(point).all():
            raise ValueError(f"Invalid pivot for {name}")
        bones.append(
            {
                "name": name,
                "parent": parent,
                "pivot": tuple(calibration.world(point)),
                "rot": [],
            }
        )
    if not 1 <= len(bones) <= 40:
        raise ValueError("Expected 1–40 runtime bones")
    return bones


class BoneMap:
    """Collapse helpers to the nearest declared ancestor, including named chain overrides."""

    def __init__(self, nodes, anchors, bone_count, rules=()):
        self.nodes = nodes
        self.anchors = dict(anchors)
        self.bone_count = bone_count
        self.rules = rules

    def joint(self, source):
        chain = set()
        i = source
        while i not in self.anchors:
            if i in chain or i not in self.nodes:
                raise ValueError(f"Cyclic or unmapped skeleton at {i} from {source}")
            chain.add(i)
            node = self.nodes[i]
            for match, target in self.rules:
                if match(node["name"]):
                    self.anchors[i] = target
                    break
            else:
                i = node["parentId"]
        target = self.anchors[i]
        if not isinstance(target, Integral) or not 0 <= target < self.bone_count:
            raise ValueError(f"Unknown runtime joint {target}")
        for j in chain:
            self.anchors[j] = target
        return target

    def fold(self, group):
        return _equal_group((self.joint(i) for i in group), self.bone_count)


def _equal_group(group, count):
    group = tuple(sorted(set(group)))
    if not 1 <= len(group) <= 4 or any(
        not isinstance(i, Integral) or not 0 <= i < count for i in group
    ):
        raise ValueError(f"Invalid MDX800 equal-weight group {group}")
    return group


def matrix_groups(weights, bone_count):
    """Return GNDX and ordered MATS. Never silently truncate influences or wrap uint8."""
    normalized = [_equal_group(w, bone_count) for w in weights]
    table = sorted(set(normalized))
    if not 1 <= len(table) <= 255:
        raise ValueError("Expected 1–255 matrix groups per Geoset, split the part")
    ids = {w: i for i, w in enumerate(table)}
    return [ids[w] for w in normalized], table


class Rig:
    """Default adapter for a parsed master. Override only character-specific corrections."""

    def __init__(self, model, joints, calibration, anchors, *, rules=(), adjust=None):
        self.src = np.asarray(model["pivots"])
        self.scale = calibration.scale
        self.world = calibration.world
        self.bones = build_skeleton(joints, self.src, calibration, adjust)
        self.mapping = BoneMap(model["nodesById"], anchors, len(self.bones), rules)

    def prepare(self, model, geoset, positions):
        return positions

    def skin(self, model, kind, gid, g, positions, groups):
        table = [self.mapping.fold(group) for group in g["matrixGroups"]]
        return self.world(positions), [table[i] for i in groups]
