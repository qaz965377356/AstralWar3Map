"""Terrain delivery. Count the exact MDX/BLP payload and bound the actual archive."""
from __future__ import annotations

from functools import lru_cache
import io
from pathlib import Path
import struct
import tempfile
import zipfile

from PIL import Image

import war3_art_lib as art


# Only known opaque atlases may be transcoded. Frost is already encoded from
# the procedural source by build_frost.py, including its mirrored inlay UVs.
ATLAS_LIMITS = {
    "Grove/Understory.blp": (128, 56),
    "Districts/StoneAndSilk.blp": (128, 62),
    "Ruins/Patina.blp": (256, 56),
}


def checked_jpeg(image, quality):
    """Check every mip and fall back to more detail when a noisy tile needs it."""
    with tempfile.TemporaryDirectory(prefix="terrain_blp_") as tmp:
        path = Path(tmp)/"atlas.blp"
        for q in sorted({quality, max(quality,75), max(quality,85), 95}):
            data = art.encode_blp1_jpeg(image, quality=q)
            path.write_bytes(data)
            try:
                art.decode_and_verify_blp1(path, image)
            except AssertionError as exc:
                if q == 95 or "失真超限" not in str(exc):
                    raise
                continue
            return data


@lru_cache(maxsize=16)
def compact_texture(name, source):
    """Only compress original static opaque textures. Never strip an alpha plane."""
    if name not in ATLAS_LIMITS:
        return source
    magic, encoding, flags, width, height, picture, mips = struct.unpack_from("<4s6I", source)
    limit, quality = ATLAS_LIMITS[name]
    if (magic, encoding, flags, picture, mips) != (b"BLP1", 0, 0, 5, 1) or max(width,height) <= limit:
        return source
    image = art.decode_blp1_to_rgba(source).convert("RGB")
    image.thumbnail((limit,limit),Image.Resampling.LANCZOS)
    data = checked_jpeg(image, quality)
    return data if len(data) < len(source) else source


def stats(files):
    sizes = {path.removeprefix("resource/"):len(data) for path,data in files.items()
             if path.startswith("resource/") and path.lower().endswith((".blp",".mdx"))}
    models = [size for path,size in sizes.items() if path.lower().endswith(".mdx")]
    textures = [size for path,size in sizes.items() if path.lower().endswith(".blp")]
    return dict(total_bytes=sum(sizes.values()), model_bytes=sum(models), texture_bytes=sum(textures),
                models=len(models), textures=len(textures),
                files=dict(sorted(sizes.items(), key=lambda item:(-item[1],item[0]))))


def limit(bp, key):
    value = bp.get("budget", {}).get(key)
    if key in bp.get("budget", {}) and (type(value) is not int or value < 1):
        raise ValueError(f"budget.{key} 需要正整数，单位 KiB")
    return value


def check_size(bp, key, size):
    maximum = limit(bp, key)
    if maximum and size > maximum * 1024:
        kind = "模型与贴图" if key == "assetsKiB" else "压缩包"
        raise ValueError(f"{kind} {size/1024:.2f} KiB 超过 budget.{key} 上限 {maximum} KiB")


def archive(files, bp):
    """Use only the current manifest, never pick up stale files from the output directory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as bundle:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            bundle.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    raw = buf.getvalue()
    check_size(bp, "zipKiB", len(raw))
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        if bundle.namelist() != sorted(files) or any(bundle.read(k) != v for k,v in files.items()):
            raise ValueError("地形压缩包回读不一致")
    return raw
