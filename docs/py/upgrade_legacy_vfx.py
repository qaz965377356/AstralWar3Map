#!/usr/bin/env python3
"""Idempotent MDX800 & BLP1 upgrader for legacy FilterMode=3, excessive PRE2 rates, and TXAN U-seam gaps."""
from __future__ import annotations

import math
from pathlib import Path
import struct
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
RES_DIR = ROOT / "map" / "resource"
STUDIO_DIR = ROOT / "tools" / "vfx_studio"
DOCS_PY = ROOT / "docs" / "py"

for p in (str(STUDIO_DIR), str(DOCS_PY)):
    if p not in sys.path:
        sys.path.insert(0, p)

from blp_cache import BlpCache  # noqa: E402
from mdx_parser import MdxParseError, parse_mdx_bytes  # noqa: E402
from vfx_audit import audit_parsed_model  # noqa: E402
import war3_art_lib as art  # noqa: E402


# ---------------------------------------------------------------------------
# 1. MDX800 chunk-level binary upgrader (MTLS FM3->FM4 & PRE2 rate budget)
# ---------------------------------------------------------------------------
def _skip_track(buf: bytearray, pos: int, end: int, val_fmt: str) -> int:
    if pos + 12 > end:
        raise MdxParseError(f"Track header truncated at {pos}")
    count, line_type, _ = struct.unpack_from("<iii", buf, pos)
    val_size = struct.calcsize(val_fmt)
    step = 4 + val_size * (3 if line_type >= 2 else 1)
    nxt = pos + 12 + max(0, count) * step
    if nxt > end:
        raise MdxParseError(f"Track body truncated at {pos}")
    return nxt


def _parse_node_end(buf: bytearray, pos: int, limit: int) -> int:
    if pos + 96 > limit:
        raise MdxParseError(f"Node header truncated at {pos}")
    inclusive_size = struct.unpack_from("<I", buf, pos)[0]
    node_end = pos + inclusive_size
    if inclusive_size < 96 or node_end > limit:
        raise MdxParseError(f"Node size invalid: {inclusive_size} at {pos}")
    return node_end


def _upgrade_mtls_payload(payload: bytes) -> Tuple[bytes, int]:
    buf = bytearray(payload)
    mpos = 0
    upgraded = 0
    while mpos < len(buf):
        msz = struct.unpack_from("<I", buf, mpos)[0]
        mend = mpos + msz
        if msz < 16 or mend > len(buf):
            raise MdxParseError(f"MTLS entry size invalid: {msz}")
        lays_idx = mpos + 12
        if bytes(buf[lays_idx : lays_idx + 4]) != b"LAYS":
            lays_idx = buf.find(b"LAYS", mpos + 4, mend)
            if lays_idx < 0:
                raise MdxParseError("Material missing LAYS subchunk")
        lcnt = struct.unpack_from("<I", buf, lays_idx + 4)[0]
        lpos = lays_idx + 8
        for _ in range(lcnt):
            lsz = struct.unpack_from("<I", buf, lpos)[0]
            lend = lpos + lsz
            if lsz < 28 or lend > mend:
                raise MdxParseError(f"MTLS layer truncated at {lpos}")
            fmode = struct.unpack_from("<I", buf, lpos + 4)[0]
            if fmode == 3:
                struct.pack_into("<I", buf, lpos + 4, 4)
                upgraded += 1
            lpos = lend
        mpos = mend
    return bytes(buf), upgraded


def _scale_rate(val: float, rate_scale: float) -> float:
    if val <= 0.0:
        return 0.0
    return max(2.0, val * rate_scale)


def _upgrade_pre2_payload(payload: bytes) -> Tuple[bytes, bool, float, float]:
    buf = bytearray(payload)
    entries: List[Dict[str, Any]] = []
    ppos = 0
    while ppos < len(buf):
        psz = struct.unpack_from("<I", buf, ppos)[0]
        pend = ppos + psz
        if psz < 180 or pend > len(buf):
            raise MdxParseError(f"PRE2 entry invalid at {ppos}")
        nend = _parse_node_end(buf, ppos + 4, pend)
        p = nend
        lifespan, static_rate = struct.unpack_from("<2f", buf, p + 16)
        seg_scale_off = p + 95
        seg_alpha_off = p + 92
        squirt = bool(struct.unpack_from("<I", buf, p + 159)[0])
        tpos = p + 171

        kp2e_off: Optional[int] = None
        peak_rate = float(static_rate)
        while tpos + 4 <= pend:
            ttag = bytes(buf[tpos : tpos + 4])
            tpos += 4
            if ttag in (b"KP2S", b"KP2R", b"KP2L", b"KP2G", b"KP2E", b"KP2N", b"KP2W", b"KP2V"):
                if ttag == b"KP2E":
                    kp2e_off = tpos
                    cnt, lt, _ = struct.unpack_from("<iii", buf, tpos)
                    kpos = tpos + 12
                    stride = 4 + (12 if lt >= 2 else 4)
                    for ki in range(max(0, cnt)):
                        kv = struct.unpack_from("<f", buf, kpos + ki * stride + 4)[0]
                        if kv > peak_rate:
                            peak_rate = float(kv)
                tpos = _skip_track(buf, tpos, pend, "<f")
            else:
                break

        entries.append(
            {
                "static_rate_off": p + 20,
                "static_rate": float(static_rate),
                "lifespan": float(lifespan),
                "squirt": squirt,
                "peak_rate": peak_rate,
                "kp2e_off": kp2e_off,
                "seg_alpha_off": seg_alpha_off,
                "seg_scale_off": seg_scale_off,
            }
        )
        ppos = pend

    est_peak = 0.0
    for em in entries:
        if em["squirt"]:
            est_peak += em["peak_rate"]
        else:
            est_peak += em["peak_rate"] * max(0.0, em["lifespan"])

    if est_peak <= 155.0 or not entries:
        return payload, False, est_peak, est_peak

    rate_scale = 148.0 / est_peak
    size_comp = min(1.22, 1.0 / math.sqrt(rate_scale))

    for em in entries:
        new_static = _scale_rate(em["static_rate"], rate_scale)
        struct.pack_into("<f", buf, em["static_rate_off"], new_static)

        if em["kp2e_off"] is not None:
            koff = em["kp2e_off"]
            cnt, lt, _ = struct.unpack_from("<iii", buf, koff)
            kpos = koff + 12
            stride = 4 + (12 if lt >= 2 else 4)
            for ki in range(max(0, cnt)):
                voff = kpos + ki * stride + 4
                kv = struct.unpack_from("<f", buf, voff)[0]
                struct.pack_into("<f", buf, voff, _scale_rate(kv, rate_scale))
                if lt >= 2:
                    in_t, out_t = struct.unpack_from("<2f", buf, voff + 4)
                    struct.pack_into("<2f", buf, voff + 4, in_t * rate_scale, out_t * rate_scale)

        a1, a2, a3 = struct.unpack_from("<3B", buf, em["seg_alpha_off"])
        a1 = min(255, a1 + 15) if a1 > 0 else 0
        a2 = min(255, a2 + 15) if a2 > 0 else 0
        struct.pack_into("<3B", buf, em["seg_alpha_off"], a1, a2, a3)

        s1, s2, s3 = struct.unpack_from("<3f", buf, em["seg_scale_off"])
        struct.pack_into(
            "<3f",
            buf,
            em["seg_scale_off"],
            s1 * size_comp,
            s2 * size_comp,
            s3 * size_comp,
        )

    new_est = est_peak * rate_scale
    return bytes(buf), True, est_peak, new_est


def upgrade_mdx_bytes(raw: bytes) -> Tuple[bytes, Dict[str, Any]]:
    if len(raw) < 12 or raw[:4] != b"MDLX":
        raise MdxParseError("Missing MDLX header magic")
    off = 4
    chunks: List[Tuple[bytes, bytes]] = []
    while off < len(raw):
        if off + 8 > len(raw):
            raise MdxParseError(f"Chunk header truncated at {off}")
        tag = raw[off : off + 4]
        sz = struct.unpack_from("<I", raw, off + 4)[0]
        end = off + 8 + sz
        if end > len(raw):
            raise MdxParseError(f"Chunk {tag!r} out of bounds")
        chunks.append((tag, raw[off + 8 : end]))
        off = end

    fm3_upgraded = 0
    pre2_scaled = False
    est_before = 0.0
    est_after = 0.0
    out_parts: List[bytes] = [b"MDLX"]

    for tag, payload in chunks:
        new_payload = payload
        if tag == b"MTLS":
            new_payload, cnt = _upgrade_mtls_payload(payload)
            fm3_upgraded += cnt
        elif tag == b"PRE2":
            new_payload, scaled, est_before, est_after = _upgrade_pre2_payload(payload)
            pre2_scaled = scaled
        out_parts.append(tag + struct.pack("<I", len(new_payload)) + new_payload)

    new_bytes = b"".join(out_parts)
    changed = (fm3_upgraded > 0) or pre2_scaled
    return new_bytes, {
        "changed": changed,
        "fm3Upgraded": fm3_upgraded,
        "pre2Scaled": pre2_scaled,
        "estBefore": round(est_before, 1),
        "estAfter": round(est_after, 1),
    }


# ---------------------------------------------------------------------------
# 2. Seamless U-axis scrolling streak textures (zero u_fade, straight RGB)
# ---------------------------------------------------------------------------
def _wrap_gaussian(arr: np.ndarray, sigma: float) -> np.ndarray:
    h, w = arr.shape
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.rfftfreq(w)[None, :]
    kernel = np.exp(-2.0 * (math.pi ** 2) * (sigma ** 2) * (fx * fx + fy * fy)).astype(np.float32)
    return np.fft.irfft2(np.fft.rfft2(arr) * kernel, s=(h, w)).astype(np.float32)


def _tileable_fbm(size: int, seed: int, octaves: int = 4, base_sigma: float = 10.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    amp = 1.0
    total = 0.0
    for oi in range(octaves):
        sigma = max(1.2, base_sigma / (2.0 ** oi))
        layer = _wrap_gaussian(rng.standard_normal((size, size)).astype(np.float32), sigma)
        std = float(layer.std()) or 1.0
        layer = (layer - float(layer.mean())) / std
        acc += layer * amp
        total += amp
        amp *= 0.55
    acc /= max(1e-6, total)
    mn, mx = float(acc.min()), float(acc.max())
    return np.clip((acc - mn) / max(1e-6, mx - mn), 0.0, 1.0)


def _paint_seamless_streak(
    size: int,
    core_rgb: Tuple[float, float, float],
    mid_rgb: Tuple[float, float, float],
    edge_rgb: Tuple[float, float, float],
    seed: int,
) -> Image.Image:
    """100% U-periodic scrolling stream/ribbon texture: zero u_fade, straight non-premultiplied RGB."""
    u = np.linspace(0.0, 1.0, size, endpoint=False, dtype=np.float32)
    v = np.linspace(0.0, 1.0, size, dtype=np.float32)
    U, V = np.meshgrid(u, v)
    dv = np.abs(V - 0.5) * 2.0

    fbm = _tileable_fbm(size, seed=seed, octaves=4, base_sigma=10.0)
    core = np.exp(-((dv / 0.24) ** 2.2))
    mid_band = np.exp(-((dv / 0.58) ** 2.0))
    outer = np.exp(-((dv / 0.86) ** 1.8))

    streak1 = (0.5 + 0.5 * np.sin(U * math.tau * 3.0 + V * math.tau * 2.0 + fbm * 2.6)) ** 1.8
    streak2 = (0.5 + 0.5 * np.sin(U * math.tau * 5.0 - V * math.tau * 3.0 - fbm * 1.8)) ** 2.2
    pulse = 0.88 + 0.12 * np.sin(U * math.tau * 4.0)
    v_fade = np.clip((1.0 - dv) / 0.22, 0.0, 1.0) ** 1.3

    alpha = np.clip(
        (core * 0.98 + mid_band * (0.64 + 0.36 * fbm) * (0.72 + 0.28 * streak1) + outer * 0.42 * streak2)
        * pulse
        * v_fade,
        0.0,
        1.0,
    )

    w_core = np.clip(core * 1.15, 0.0, 1.0)
    w_edge = np.clip((dv - 0.20) / 0.60, 0.0, 1.0)
    rr = np.clip(
        w_core * core_rgb[0] + (1.0 - w_core) * (mid_rgb[0] * (1.0 - w_edge) + edge_rgb[0] * w_edge) + streak2 * 0.14,
        0.0,
        1.0,
    )
    gg = np.clip(
        w_core * core_rgb[1] + (1.0 - w_core) * (mid_rgb[1] * (1.0 - w_edge) + edge_rgb[1] * w_edge) + streak1 * 0.14,
        0.0,
        1.0,
    )
    bb = np.clip(
        w_core * core_rgb[2] + (1.0 - w_core) * (mid_rgb[2] * (1.0 - w_edge) + edge_rgb[2] * w_edge) + streak2 * 0.14,
        0.0,
        1.0,
    )
    arr = np.stack(
        [
            np.clip(rr * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(gg * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(bb * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8),
        ],
        axis=-1,
    )
    return Image.fromarray(arr, mode="RGBA")


def _save_straight_blp1(img: Image.Image, rel_path: str) -> Path:
    out = RES_DIR / rel_path
    out.parent.mkdir(parents=True, exist_ok=True)
    quantized = art.quantize_rgb_keep_alpha(img.convert("RGBA"), zero_transparent_rgb=True)
    data = art.encode_blp1_paletted(quantized, include_alpha=True)
    check = art.decode_blp1_to_rgba(data)
    assert check.size == img.size, f"BLP roundtrip size mismatch: {rel_path}"
    out.write_bytes(data)
    return out


def upgrade_seamless_textures() -> List[Path]:
    specs = [
        ("dragonknight/textures/DragonFlameSlash.blp", (1.00, 0.98, 0.88), (1.00, 0.58, 0.16), (0.96, 0.18, 0.04), 4101),
        ("ranger/textures/RangerArrowStreak.blp", (0.96, 1.00, 0.98), (0.36, 0.96, 0.82), (0.14, 0.68, 1.00), 4202),
        ("swordimmortal/textures/SwordImmortalTrail.blp", (0.96, 1.00, 0.96), (0.38, 0.98, 0.78), (0.98, 0.84, 0.32), 4303),
        ("warlord/textures/WarlordSlash.blp", (1.00, 0.96, 0.82), (1.00, 0.44, 0.12), (0.92, 0.14, 0.05), 4404),
    ]
    written: List[Path] = []
    for rel, core_c, mid_c, edge_c, seed in specs:
        img = _paint_seamless_streak(256, core_c, mid_c, edge_c, seed)
        written.append(_save_straight_blp1(img, rel))
    return written


def main() -> int:
    tex_written = upgrade_seamless_textures()
    print(f"[OK] Rebuilt {len(tex_written)} seamless straight-RGB scrolling BLP1 textures.")

    cache = BlpCache(RES_DIR)
    mdx_files = sorted(RES_DIR.rglob("*.mdx"))
    fm3_total = 0
    pre2_scaled_cnt = 0
    changed_files: List[str] = []

    for p in mdx_files:
        raw = p.read_bytes()
        rel = p.relative_to(RES_DIR).as_posix()
        new_raw, info = upgrade_mdx_bytes(raw)
        if info["changed"]:
            parsed = parse_mdx_bytes(new_raw, rel)
            if parsed["version"] != 800 or parsed["boundsErrors"]:
                raise RuntimeError(f"Upgraded MDX validation failed for {rel}: {parsed['boundsErrors']}")
            rep = audit_parsed_model(parsed, cache, strict_vfx=True, resource_root=RES_DIR)
            if rep["errors"] > 0:
                raise RuntimeError(f"Strict audit failed after upgrading {rel}: {rep['issues']}")
            p.write_bytes(new_raw)
            fm3_total += info["fm3Upgraded"]
            if info["pre2Scaled"]:
                pre2_scaled_cnt += 1
            changed_files.append(rel)
            print(
                f"  [UPGRADED] {rel:50s} FM3->4={info['fm3Upgraded']} "
                + (f"PRE2={info['estBefore']}->{info['estAfter']}" if info["pre2Scaled"] else "")
            )

    print(
        f"[OK] upgrade_legacy_vfx: updated {len(changed_files)}/{len(mdx_files)} MDX800 files "
        f"(FM3->FM4 layers={fm3_total}, PRE2 scaled={pre2_scaled_cnt})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
