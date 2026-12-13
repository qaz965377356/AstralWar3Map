"""Recompute MDX800 extents from exported skinning, including individual GEOS clips."""

import struct
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/vfx_studio"))
from mdx_parser import parse_mdx_bytes
from software_eval import eval_node_matrices, skin_geoset


def _extent(lo, hi):
    if not (np.isfinite([lo, hi]).all() and (lo <= hi).all()):
        raise ValueError("Non-finite or inverted model extent")
    # Conservative origin-centred sphere encloses all eight corners.
    radius = np.linalg.norm(np.maximum(abs(lo), abs(hi)))
    return struct.pack("<7f", radius + 0.01, *lo, *hi)


def animated_bounds(raw):
    """For compile_model output (one UV set), preserve every non-extent field."""
    m = parse_mdx_bytes(raw)
    if m["boundsErrors"] or m["version"] != 800:
        raise ValueError(m["boundsErrors"])
    out = bytearray(raw)
    chunks = {}
    pos = 4
    while pos < len(out):
        tag, size = struct.unpack_from("<4sI", raw, pos)
        chunks[tag] = pos + 8
        pos += 8 + size
    geos, seqs = m["geosets"], m["seqs"]
    # Retain bind pose even for a mesh hidden by GEOA in some clips.
    bind = [np.frombuffer(g["_vertsBytes"], "<f4").reshape(-1, 3) for g in geos]
    lo = np.array([p.min(0) for p in bind])
    hi = np.array([p.max(0) for p in bind])
    keys = {
        k["t"]
        for n in m["nodesById"].values()
        for track in ("trn", "rot", "scl")
        if n.get(track)
        for k in n[track]["keys"]
    }
    clips = []
    for i, seq in enumerate(seqs):
        a, b = seq["start"], seq["end"]
        low, high = np.full_like(lo, np.inf), np.full_like(hi, -np.inf)
        times = sorted({a, b, *(t for t in keys if a < t < b)})
        # Sample between keys too. A fast wrist turn can peak mid-slerp.
        for t in [*times, *(t for left, right in pairwise(times) for t in range(left + 16, right, 16))]:
            mats = eval_node_matrices(m, t, (a, b))
            for j, gs in enumerate(geos):
                p = skin_geoset(gs, mats)[0]
                low[j] = np.minimum(low[j], p.min(0))
                high[j] = np.maximum(high[j], p.max(0))
        low -= 3
        high += 3
        clips.append((low, high))
        lo, hi = np.minimum(lo, low), np.maximum(hi, high)
        pos = chunks[b"SEQS"] + 132 * i + 104
        out[pos : pos + 28] = _extent(low.min(0), high.max(0))
    pos = chunks[b"MODL"] + 340
    out[pos : pos + 28] = _extent(lo.min(0), hi.max(0))
    pos = chunks[b"GEOS"]
    for j, gs in enumerate(geos):
        pos += struct.unpack_from("<I", raw, pos)[0]
        uv = pos - 16 - 8 * gs["vertexCount"]
        first = uv - 28 * len(seqs)
        if raw[uv : uv + 4] != b"UVAS" or struct.unpack_from("<I", raw, first - 4)[0] != len(seqs):
            raise ValueError("Unexpected GEOS extent/UV layout")
        out[first - 32 : first - 4] = _extent(lo[j], hi[j])
        for i, (low, high) in enumerate(clips):
            p = first + 28 * i
            out[p : p + 28] = _extent(low[j], high[j])
    return bytes(out)
