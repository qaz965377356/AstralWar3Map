"""Per-piece MDX reduction. Native meshoptimizer is only needed above budget."""

import ctypes
from dataclasses import dataclass
from numbers import Integral

import numpy as np


@dataclass(frozen=True)
class Budget:
    vertices_before: int
    vertices_after: int
    triangles_before: int
    triangles_after: int
    target: int


def summarize_budget(rows):
    """Aggregate actual counts, including pieces that could not meet a soft target."""
    rows = list(rows)
    return Budget(
        *(sum(getattr(row, field) for row in rows) for field in Budget.__annotations__)
    )


def allocate_budget(total, weights, minimum=1):
    """Largest-remainder allocation, stable in declaration order for tied parts."""
    if (
        not weights
        or not isinstance(total, Integral)
        or not isinstance(minimum, Integral)
    ):
        raise ValueError("Expected integer budget and nonempty part weights")
    remaining = total - minimum * len(weights)
    values = np.asarray(list(weights.values()), dtype=float)
    if (
        minimum < 1
        or remaining < 0
        or not np.isfinite(values).all()
        or (values <= 0).any()
    ):
        raise ValueError("Insufficient budget or invalid weight")
    quota = values / values.sum() * remaining
    counts = np.floor(quota).astype(int)
    for i in np.argsort(counts - quota, kind="stable")[: remaining - counts.sum()]:
        counts[i] += 1
    return dict(zip(weights, (counts + minimum).tolist()))


def nondegenerate(pos, triangles, epsilon=1e-5):
    """Test after deformation, since rest-pose triangles can collapse at a joint."""
    a, b, c = pos[triangles].transpose(1, 0, 2)
    return triangles[np.linalg.norm(np.cross(b - a, c - a), axis=1) > epsilon]


def _reduce(indices, pos, uv, budget, weights, error):
    try:
        import meshoptimizer
    except ImportError as exc:
        raise RuntimeError(
            "Reduction needs meshoptimizer. Run python -m pip install meshoptimizer==0.2.30a0 "
            "or use an already in-budget mesh."
        ) from exc
    out = np.empty_like(indices)
    n = meshoptimizer.simplify_with_attributes(
        out,
        indices,
        pos,
        uv,
        weights,
        target_index_count=budget * 3,
        # The 0.2.30a0 Windows wrapper needs an explicit float.
        target_error=ctypes.c_float(error),
    )
    if not 0 < n <= indices.size or n % 3:
        raise ValueError("Invalid meshoptimizer result")
    return out[:n]


def optimize_part_mesh(
    pos, uv, groups, triangles, budget, *, uv_weights=(0.32, 0.32), error=1.0
):
    """Return compact xyz, UV, original skin IDs, faces and measured budget.

    Merge coincident vertices only within the same UV island and skin group.
    The attribute error limit can keep more triangles than requested.
    """
    pos, uv, groups = (
        np.asarray(pos, np.float32),
        np.asarray(uv, np.float32),
        np.asarray(groups),
    )
    tri, weights = np.asarray(triangles), np.asarray(uv_weights, np.float32)
    if (
        not isinstance(budget, Integral)
        or budget <= 0
        or weights.shape != (2,)
        or not np.isfinite(weights).all()
        or (weights < 0).any()
        or not 0 <= error <= 1
    ):
        raise ValueError("Invalid piece budget or attribute weights")
    if (
        pos.ndim != 2
        or pos.shape[1] != 3
        or uv.shape != (len(pos), 2)
        or groups.shape != (len(pos),)
        or groups.dtype.kind not in "ui"
        or (groups < 0).any()
        or not np.isfinite(pos).all()
        or not np.isfinite(uv).all()
        or tri.ndim != 2
        or tri.shape[1] != 3
        or tri.dtype.kind not in "ui"
        or not tri.size
        or tri.min() < 0
        or tri.max() >= len(pos)
    ):
        raise ValueError("Invalid vertex attributes or triangle indices")
    key = np.column_stack((pos.round(4), uv.round(5), groups))
    _, pick, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    indices = inverse.ravel()[tri].astype(np.uint32).ravel()
    if len(indices) > budget * 3:
        indices = _reduce(indices, pos[pick].round(4), uv[pick], budget, weights, error)
    faces = nondegenerate(pos[pick], indices.reshape(-1, 3))
    if not len(faces):
        raise ValueError("No nondegenerate faces remaining")
    kept, remap = np.unique(faces, return_inverse=True)
    ids = pick[kept]
    stats = Budget(len(pos), len(ids), len(tri), len(faces), budget)
    return pos[ids], uv[ids], groups[ids], remap.reshape(-1, 3), stats
