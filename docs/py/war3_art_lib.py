#!/usr/bin/env python3
"""War3 1.27a / KKWE 美术资源通用基础库。

提供：
1. 跨平台工具发现（Blender 3.4.1 / war3mdlx 1.1.0）；
2. BLP1 无损调色板编码（compression=1）与紧凑 JPEG 编码（compression=0, 4 通道 raw BGRA）、
   反解校验、RGB 独立量化（保留完整 8-bit Alpha）与 Additive 黑底预乘；
3. 4× 超采样图标绘制辅助（256×256 -> 64×64 / 32×32）、四类边框合成、War3 经典 DISBTN/DISPASBTN 生成与外部 PNG 转制；
4. MDL 后处理（Layer Alpha 淡入淡出、GeosetAnim ConstantColor 染色）、MDL 解析与 MDX 往返校验；
5. 幂等且自动清理失效项的 map/table/imp.ini 同步。
"""

from __future__ import annotations

import io
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
except ImportError:  # Blender 内嵌 Python 无 Pillow 时仍可复用 hex_to_unit_rgb / patch_mdl 等函数
    Image = ImageDraw = ImageEnhance = ImageFilter = None  # type: ignore


PROJECT_ROOT = Path(__file__).resolve().parents[2]

ICON_MASTER_SIZE = 256
ICON_GAME_SIZE = 64
ICON_HUD_SIZE = 32
ICON_JPEG_QUALITY_ACTIVE = 65
ICON_JPEG_QUALITY_DISABLED = 50
BLP1_MAX_JPEG_HEADER = 624
DISABLED_DIR_REL = r"ReplaceableTextures\CommandButtonsDisabled"

ColorRGB = Tuple[int, int, int]


def hex_to_rgb(hex_str: str) -> ColorRGB:
    s = hex_str.lstrip("#")
    if len(s) != 6:
        raise ValueError(f"无效颜色值: {hex_str}")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def hex_to_unit_rgb(hex_str: str) -> Tuple[float, float, float]:
    r, g, b = hex_to_rgb(hex_str)
    return (r / 255.0, g / 255.0, b / 255.0)


def find_blender() -> str:
    candidates = [
        os.environ.get("BLENDER"),
        r"E:\war3_tools\blender-3.4.1\blender.exe",
        str(Path.home() / "Applications" / "Blender-3.4.1.app" / "Contents" / "MacOS" / "Blender"),
        r"C:\Program Files\Blender Foundation\Blender 3.4\blender.exe",
        shutil.which("blender"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise FileNotFoundError(
        "未找到 Blender 3.4.1 可执行文件；请设置环境变量 BLENDER 或按 "
        ".agents/skills/building-war3-models/references/cross-platform.md 安装"
    )


def find_war3mdlx() -> str:
    candidates = [
        os.environ.get("WAR3MDLX"),
        str(PROJECT_ROOT / "tools" / "vfx_toolkit" / "war3mdlx.cmd"),
        str(Path.home() / ".cargo" / "bin" / "war3mdlx"),
        str(Path.home() / ".cargo" / "bin" / "war3mdlx.exe"),
        shutil.which("war3mdlx"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise FileNotFoundError(
        "未找到 war3mdlx 可执行文件；请设置环境变量 WAR3MDLX 或运行 "
        "cargo install War3Mdlx --version 1.1.0 --locked"
    )


def is_pow2(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def quantize_rgb_keep_alpha(
    img: Image.Image,
    *,
    zero_transparent_rgb: bool = True,
) -> Image.Image:
    """仅对 RGB 通道使用 FASTOCTREE 量化（<=256 色），完整保留原始 8-bit Alpha。

    BLP1 (compression=1, flags=8) 中 Alpha 独立保存在 alphaList，不占 256 色调色板。
    若把 RGBA 一同送入 FASTOCTREE，会让 alpha=0 像素偏移成非零底雾并损耗 Alpha 精度。
    """
    rgba = img.convert("RGBA")
    r, g, b, a = rgba.split()

    if zero_transparent_rgb:
        vis_mask = a.point(lambda v: 255 if v > 0 else 0)
        black = Image.new("L", rgba.size, 0)
        r = Image.composite(r, black, vis_mask)
        g = Image.composite(g, black, vis_mask)
        b = Image.composite(b, black, vis_mask)

    rgb = Image.merge("RGB", (r, g, b))
    unique_count = len(set(rgb.getdata()))
    if unique_count <= 256:
        q_rgb = rgb
    else:
        # 若需严格保证 alpha==0 处 RGB 为 (0,0,0)，为黑色预留 1 个调色板槽位
        max_colors = 255 if zero_transparent_rgb else 256
        q_rgb = rgb.quantize(colors=max_colors, method=Image.Quantize.FASTOCTREE).convert("RGB")

    qr, qg, qb = q_rgb.split()
    if zero_transparent_rgb:
        vis_mask = a.point(lambda v: 255 if v > 0 else 0)
        black = Image.new("L", rgba.size, 0)
        qr = Image.composite(qr, black, vis_mask)
        qg = Image.composite(qg, black, vis_mask)
        qb = Image.composite(qb, black, vis_mask)

    return Image.merge("RGBA", (qr, qg, qb, a))


def premultiply_additive(img: Image.Image) -> Image.Image:
    """将 RGBA 按 Alpha 预乘到纯黑底 (0,0,0)，保证 War3 FilterMode Additive / AddAlpha 均无亮块。"""
    rgba = img.convert("RGBA")
    out = Image.new("RGBA", rgba.size)
    out.putdata(
        [
            ((r * a) // 255, (g * a) // 255, (b * a) // 255, a)
            for r, g, b, a in rgba.getdata()
        ]
    )
    return out


def build_mipmap_chain(img: Image.Image) -> List[Image.Image]:
    """生成从 level 0 到 1x1 的完整 mipmap 链。"""
    chain = [img]
    w, h = img.size
    while w > 1 or h > 1:
        nw = max(1, w // 2)
        nh = max(1, h // 2)
        chain.append(img.resize((nw, nh), Image.Resampling.BILINEAR))
        w, h = nw, nh
    return chain


def encode_blp1_paletted(img: Image.Image, *, include_alpha: bool = True) -> bytes:
    """将 RGBA Image 编码为 War3 1.27a BLP1 (compression=1)。

    include_alpha=True -> flags=8, pictureType=4（含独立 alphaList）
    include_alpha=False -> flags=0, pictureType=5（纯 256 色索引，无 alphaList）
    """
    w, h = img.size
    if not (is_pow2(w) and is_pow2(h)):
        raise ValueError(f"BLP 尺寸必须为 2 的幂: {w}x{h}")
    if w > 512 or h > 512:
        raise ValueError(f"BLP 尺寸过大: {w}x{h}")

    mips = build_mipmap_chain(img.convert("RGBA"))
    if len(mips) > 16:
        raise ValueError(f"Mipmap 层数超过 16: {len(mips)}")

    unique_rgb: List[ColorRGB] = []
    rgb_to_idx: Dict[ColorRGB, int] = {}
    for m in mips:
        for r, g, b, _ in m.getdata():
            rgb = (r, g, b)
            if rgb not in rgb_to_idx:
                if len(unique_rgb) < 256:
                    rgb_to_idx[rgb] = len(unique_rgb)
                    unique_rgb.append(rgb)
                else:
                    best_i = 0
                    best_d = 1 << 30
                    for idx, pr in enumerate(unique_rgb):
                        d = (r - pr[0]) ** 2 + (g - pr[1]) ** 2 + (b - pr[2]) ** 2
                        if d < best_d:
                            best_d = d
                            best_i = idx
                    rgb_to_idx[rgb] = best_i

    palette_bytes = bytearray(256 * 4)
    for i, (r, g, b) in enumerate(unique_rgb):
        palette_bytes[i * 4 : i * 4 + 4] = struct.pack("<4B", b, g, r, 255)

    header_size = 28 + 64 + 64  # 156
    data_start = header_size + len(palette_bytes)  # 1180
    offsets = [0] * 16
    sizes = [0] * 16
    chunks: List[bytes] = []
    cursor = data_start

    for level, m in enumerate(mips):
        mw, mh = m.size
        indices = bytearray(mw * mh)
        if include_alpha:
            alphas = bytearray(mw * mh)
            for pos, (r, g, b, a) in enumerate(m.getdata()):
                indices[pos] = rgb_to_idx[(r, g, b)]
                alphas[pos] = a
            chunk = bytes(indices) + bytes(alphas)
        else:
            for pos, (r, g, b, _) in enumerate(m.getdata()):
                indices[pos] = rgb_to_idx[(r, g, b)]
            chunk = bytes(indices)
        offsets[level] = cursor
        sizes[level] = len(chunk)
        chunks.append(chunk)
        cursor += len(chunk)

    flags = 8 if include_alpha else 0
    ptype = 4 if include_alpha else 5
    header = struct.pack(
        "<4s6I",
        b"BLP1",
        1,      # compression: 1 = paletted / uncompressed
        flags,  # flags: 8 = 8-bit alpha channel, 0 = no alpha
        w,
        h,
        ptype,  # pictureType: 4 = indexList + alphaList, 5 = indexList only
        1,      # pictureSubType: 1 = mipmap enabled
    )
    offset_table = struct.pack("<16I", *offsets)
    size_table = struct.pack("<16I", *sizes)
    return header + offset_table + size_table + bytes(palette_bytes) + b"".join(chunks)


def _split_jpeg_header_and_scan(jpg_bytes: bytes) -> Tuple[bytes, bytes]:
    """拆分 Pillow 4 通道 CMYK JPEG，去 APP14、将组件 ID 改为 1..4 并返回 (shared_hdr, sof0..eoi)。"""
    i = 0
    hdr = bytearray(b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")
    sof0_patched: Optional[bytes] = None
    while i < len(jpg_bytes) - 1:
        if jpg_bytes[i] != 0xFF:
            raise ValueError(f"非法 JPEG 标记偏移 {i}: 0x{jpg_bytes[i]:02x}")
        marker = jpg_bytes[i + 1]
        if marker == 0xD8:  # SOI
            i += 2
        elif marker == 0xDA:  # SOS
            if sof0_patched is None:
                raise ValueError("JPEG 数据流中 SOS 前缺少 SOF0 标记")
            seg_len = struct.unpack_from(">H", jpg_bytes, i + 2)[0]
            sos = bytearray(jpg_bytes[i : i + 2 + seg_len])
            if sos[4] != 4:
                raise ValueError(f"BLP1 JPEG SOS 通道数必须为 4，实际为 {sos[4]}")
            for k in range(4):
                sos[5 + k * 2] = k + 1
            return bytes(hdr), sof0_patched + bytes(sos) + jpg_bytes[i + 2 + seg_len :]
        else:
            seg_len = struct.unpack_from(">H", jpg_bytes, i + 2)[0]
            seg = jpg_bytes[i : i + 2 + seg_len]
            if marker in (0xE0, 0xEE):  # 忽略 Pillow 自带 APP0 / APP14 (Adobe)
                pass
            elif marker in (0xDB, 0xC4):  # DQT / DHT 放进共享头
                hdr.extend(seg)
            elif marker == 0xC0:  # SOF0 保留在每层 mipmap 并改成组件 ID 1..4
                sof = bytearray(seg)
                if sof[9] != 4:
                    raise ValueError(f"BLP1 JPEG SOF0 通道数必须为 4，实际为 {sof[9]}")
                for k in range(4):
                    sof[10 + k * 3] = k + 1
                sof0_patched = bytes(sof)
            else:
                hdr.extend(seg)
            i += 2 + seg_len
    raise ValueError("JPEG 数据流中缺少 SOS 标记")


def encode_blp1_jpeg(
    img: Image.Image,
    *,
    quality: int = ICON_JPEG_QUALITY_ACTIVE,
    has_alpha: bool = False,
) -> bytes:
    """将 RGBA Image 编码为 War3 1.27a 原生 BLP1 JPEG (compression=0, raw BGRA DCT)。"""
    w, h = img.size
    if not (is_pow2(w) and is_pow2(h)):
        raise ValueError(f"BLP 尺寸必须为 2 的幂: {w}x{h}")
    if w > 512 or h > 512:
        raise ValueError(f"BLP 尺寸过大: {w}x{h}")
    if not (1 <= quality <= 95):
        raise ValueError(f"JPEG quality 必须在 1..95 之间: {quality}")

    mips = build_mipmap_chain(img.convert("RGBA"))
    if len(mips) > 16:
        raise ValueError(f"Mipmap 层数超过 16: {len(mips)}")

    shared_hdr: Optional[bytes] = None
    mip_chunks: List[bytes] = []
    inv = lambda ch: ch.point(lambda v: 255 - v)
    for m in mips:
        r, g, b, a = m.split()
        # Pillow 写 CMYK JPEG 时会对每个通道做 255-v 反相，提前反相才能让 DCT 存原始 BGRA
        alpha_ch = inv(a) if has_alpha else Image.new("L", m.size, 0)
        cmyk = Image.merge("CMYK", (inv(b), inv(g), inv(r), alpha_ch))
        buf = io.BytesIO()
        cmyk.save(buf, format="JPEG", quality=quality, subsampling=0, optimize=False)
        hdr, scan = _split_jpeg_header_and_scan(buf.getvalue())
        if shared_hdr is None:
            shared_hdr = hdr
        elif hdr != shared_hdr:
            raise AssertionError("BLP1 JPEG 各级 mipmap 共享 JPEG 头不一致")
        mip_chunks.append(scan)

    assert shared_hdr is not None
    if len(shared_hdr) > BLP1_MAX_JPEG_HEADER:
        raise ValueError(f"BLP1 共享 JPEG 头超限 ({len(shared_hdr)} > {BLP1_MAX_JPEG_HEADER})")

    header_size = 28 + 64 + 64  # 156
    cursor = header_size + 4 + len(shared_hdr)
    offsets = [0] * 16
    sizes = [0] * 16
    for level, chunk in enumerate(mip_chunks):
        offsets[level] = cursor
        sizes[level] = len(chunk)
        cursor += len(chunk)

    flags = 8 if has_alpha else 0
    ptype = 4 if has_alpha else 5
    blp_header = struct.pack(
        "<4s6I",
        b"BLP1",
        0,      # compression: 0 = JPEG
        flags,  # flags: 8 = has alpha, 0 = opaque
        w,
        h,
        ptype,  # pictureType: 4 = BGRA with alpha, 5 = opaque
        1,      # pictureSubType: 1 = mipmap enabled
    )
    return (
        blp_header
        + struct.pack("<16I", *offsets)
        + struct.pack("<16I", *sizes)
        + struct.pack("<I", len(shared_hdr))
        + shared_hdr
        + b"".join(mip_chunks)
    )


class UnsupportedBlpError(ValueError):
    """Recognised texture encoding that this BLP1 reader does not implement."""


def decode_blp1_to_rgba(source: Path | str | bytes, *, level: int = 0) -> Image.Image:
    """将 BLP1 (compression=0 JPEG 或 compression=1 调色板) 指定 mip 反解为 RGBA Image。"""
    raw = source if isinstance(source, (bytes, bytearray)) else Path(source).read_bytes()
    if len(raw) < 160:
        raise ValueError(f"BLP1 文件过小 ({len(raw)} bytes)")

    magic, comp, flags, w, h, ptype, _ = struct.unpack_from("<4s6I", raw, 0)
    if magic != b"BLP1":
        raise ValueError(f"非 BLP1 文件: {magic!r}")
    offsets = struct.unpack_from("<16I", raw, 28)
    sizes = struct.unpack_from("<16I", raw, 92)
    if not w or not h or not 0 <= level < 16 or level >= max(w, h).bit_length():
        raise ValueError("Invalid BLP1 mip level")
    w, h = max(1, w >> level), max(1, h >> level)
    offset, size = offsets[level], sizes[level]
    if not size or offset + size > len(raw):
        raise ValueError("BLP1 mip 尺寸异常或数据不完整")

    if comp == 1:
        # Some exporters keep pictureType=5 even with a separate 8-bit alpha
        # plane. Validate mip itself, never read alpha from the next mip.
        has_alpha = flags == 8 and ptype in (3, 4, 5)
        if not has_alpha and not (flags == 0 and ptype == 5):
            raise UnsupportedBlpError(f"不支持的调色板 BLP1 参数: flags={flags} ptype={ptype}")
        off0 = offset
        npx = w * h
        if off0 < 1180 or size < npx * (2 if has_alpha else 1):
            raise ValueError("BLP1 调色板、索引或透明通道不完整")
        indexed = Image.frombytes("P", (w, h), raw[off0 : off0 + npx])
        indexed.putpalette(raw[156:1180], rawmode="BGRX")
        out = indexed.convert("RGBA")
        if has_alpha:
            out.putalpha(Image.frombytes("L", (w, h), raw[off0 + npx : off0 + npx * 2]))
        return out

    if comp == 0:
        (hdr_size,) = struct.unpack_from("<I", raw, 156)
        if 160 + hdr_size > offset:
            raise ValueError("BLP1 JPEG 文件头与 mip 重叠")
        hdr = raw[160 : 160 + hdr_size]
        mip = raw[offset : offset + size]
        with Image.open(io.BytesIO(hdr + mip)) as jpeg_img:
            if jpeg_img.size != (w, h):
                raise ValueError("BLP1 JPEG mip 尺寸与文件头不符")
            jpeg_img.load()
            if jpeg_img.mode != "CMYK":
                raise ValueError(f"BLP1 JPEG 模式异常: {jpeg_img.mode}")
            # Pillow 将无 APP14 的 4 通道 JPEG 视为 CMYK;I 解码，255-v 还原原始 DCT (B,G,R,A)
            b, g, r, a = [ch.point(lambda v: 255 - v) for ch in jpeg_img.split()]
        if flags == 0:
            a = Image.new("L", (w, h), 255)
        return Image.merge("RGBA", (r, g, b, a))

    raise UnsupportedBlpError(f"不支持的 BLP1 compression={comp}")


def decode_and_verify_blp1(
    path: Path | str,
    expected_img: Image.Image,
    *,
    max_mae: float = 12.0,
    min_psnr: float = 26.0,
) -> Tuple[int, int, int]:
    """严格按 War3 1.27a BLP1 规格反解并比对像素、Alpha、Mipmap 链与 JPEG 头规范。"""
    p = Path(path)
    raw = p.read_bytes()
    if len(raw) < 160:
        raise AssertionError(f"{p.name}: 文件过小 ({len(raw)} bytes)")

    magic, comp, flags, w, h, ptype, psub = struct.unpack("<4s6I", raw[:28])
    if magic != b"BLP1":
        raise AssertionError(f"{p.name}: 魔数异常 {magic!r}")
    if (w, h) != expected_img.size:
        raise AssertionError(f"{p.name}: 尺寸不匹配 {w}x{h} != {expected_img.size}")

    offsets = struct.unpack("<16I", raw[28:92])
    sizes = struct.unpack("<16I", raw[92:156])

    if comp == 1:
        if len(raw) < 1180:
            raise AssertionError(f"{p.name}: 调色板 BLP1 文件过小 ({len(raw)} bytes)")
        if (flags, ptype, psub) not in ((8, 4, 1), (0, 5, 1)):
            raise AssertionError(
                f"{p.name}: 调色板头字段异常 flags={flags} ptype={ptype} psub={psub}"
            )
        has_alpha = flags == 8
        palette = [
            struct.unpack("<4B", raw[156 + i * 4 : 156 + (i + 1) * 4]) for i in range(256)
        ]

        mw, mh = w, h
        mip_count = 0
        for level in range(16):
            if offsets[level] == 0:
                break
            expected_size = mw * mh * (2 if has_alpha else 1)
            if sizes[level] != expected_size:
                raise AssertionError(
                    f"{p.name}: mip {level} 长度异常 {sizes[level]} != {expected_size}"
                )
            end = offsets[level] + sizes[level]
            if end > len(raw):
                raise AssertionError(f"{p.name}: mip {level} 越界 {end} > {len(raw)}")
            mip_count += 1
            if mw == 1 and mh == 1:
                break
            mw = max(1, mw // 2)
            mh = max(1, mh // 2)

        if mw != 1 or mh != 1:
            raise AssertionError(f"{p.name}: mipmap 链未收敛至 1x1 (停在 {mw}x{mh})")

        off0 = offsets[0]
        npx = w * h
        idx_bytes = raw[off0 : off0 + npx]
        alp_bytes = raw[off0 + npx : off0 + npx * 2] if has_alpha else None
        exp_pixels = list(expected_img.convert("RGBA").getdata())
        for i in range(npx):
            b, g, r, _ = palette[idx_bytes[i]]
            a = alp_bytes[i] if alp_bytes is not None else 255
            er, eg, eb, ea = exp_pixels[i]
            if abs(r - er) > 1 or abs(g - eg) > 1 or abs(b - eb) > 1 or a != ea:
                raise AssertionError(
                    f"{p.name}: 像素 {i} 失配 got={(r, g, b, a)} expected={(er, eg, eb, ea)}"
                )

        return len(raw), mip_count, len(set(idx_bytes))

    if comp == 0:
        if (flags, ptype) not in ((0, 5), (8, 4)) or psub != 1:
            raise AssertionError(
                f"{p.name}: JPEG 头字段异常 flags={flags} ptype={ptype} psub={psub}"
            )
        (hdr_size,) = struct.unpack_from("<I", raw, 156)
        if not (0 < hdr_size <= BLP1_MAX_JPEG_HEADER):
            raise AssertionError(
                f"{p.name}: jpegHeaderSize 超限或为 0 ({hdr_size} > {BLP1_MAX_JPEG_HEADER})"
            )
        if 160 + hdr_size > len(raw):
            raise AssertionError(f"{p.name}: jpegHeader 越界")
        jpeg_header = raw[160 : 160 + hdr_size]
        if not jpeg_header.startswith(b"\xff\xd8"):
            raise AssertionError(f"{p.name}: jpegHeader 缺少 SOI")
        for req_marker, mname in ((b"\xff\xe0", "JFIF"), (b"\xff\xdb", "DQT"), (b"\xff\xc4", "DHT")):
            if req_marker not in jpeg_header:
                raise AssertionError(f"{p.name}: jpegHeader 缺少 {mname}")
        if b"\xff\xee" in jpeg_header:
            raise AssertionError(f"{p.name}: jpegHeader 不得包含 Adobe APP14 标记")

        mw, mh = w, h
        mip_count = 0
        for level in range(16):
            if offsets[level] == 0:
                break
            if sizes[level] <= 0:
                raise AssertionError(f"{p.name}: mip {level} 长度无效 {sizes[level]}")
            end = offsets[level] + sizes[level]
            if end > len(raw):
                raise AssertionError(f"{p.name}: mip {level} 越界 {end} > {len(raw)}")
            mip_chunk = raw[offsets[level] : end]
            with Image.open(io.BytesIO(jpeg_header + mip_chunk)) as j_img:
                j_img.load()
                if j_img.mode != "CMYK" or j_img.size != (mw, mh):
                    raise AssertionError(
                        f"{p.name}: mip {level} 解码异常 mode={j_img.mode} size={j_img.size} expected={(mw, mh)}"
                    )
            mip_count += 1
            if mw == 1 and mh == 1:
                break
            mw = max(1, mw // 2)
            mh = max(1, mh // 2)

        if mw != 1 or mh != 1:
            raise AssertionError(f"{p.name}: mipmap 链未收敛至 1x1 (停在 {mw}x{mh})")

        exp_rgba = expected_img.convert("RGBA")
        if flags == 0:
            min_alpha = min(a for _, _, _, a in exp_rgba.getdata())
            if min_alpha != 255:
                raise AssertionError(f"{p.name}: flags=0 不透明图标期望图存在透明像素 min_alpha={min_alpha}")
            with Image.open(io.BytesIO(raw)) as pil_blp:
                pil_blp.load()

        dec_rgba = decode_blp1_to_rgba(raw)
        channels = 4 if flags == 8 else 3
        p1 = list(exp_rgba.getdata())
        p2 = list(dec_rgba.getdata())
        mae = sum(abs(x[c] - y[c]) for x, y in zip(p1, p2) for c in range(channels)) / (len(p1) * channels)
        mse = sum((x[c] - y[c]) ** 2 for x, y in zip(p1, p2) for c in range(channels)) / (len(p1) * channels)
        psnr_val = 99.0 if mse == 0 else 10.0 * math.log10((255.0 * 255.0) / mse)
        if mae > max_mae or psnr_val < min_psnr:
            raise AssertionError(
                f"{p.name}: BLP1 JPEG 失真超限 (MAE={mae:.2f} > {max_mae} 或 PSNR={psnr_val:.2f}dB < {min_psnr}dB)"
            )

        return len(raw), mip_count, 0

    raise AssertionError(f"{p.name}: 不支持的 BLP1 compression={comp}")


def disabled_icon_game_path(btn_filename: str) -> str:
    """按 War3 1.27a 引擎规则返回禁用图标必须存放的 MPQ 相对路径。"""
    if btn_filename.startswith("BTN"):
        return f"{DISABLED_DIR_REL}\\DISBTN{btn_filename[3:]}"
    if btn_filename.startswith("PASBTN"):
        return f"{DISABLED_DIR_REL}\\DISPASBTN{btn_filename[6:]}"
    raise ValueError(f"禁用图标文件名必须以 BTN 或 PASBTN 开头: {btn_filename}")


def _force_opaque(img: Image.Image, bg: ColorRGB = (10, 14, 22)) -> Image.Image:
    base = Image.new("RGBA", img.size, (*bg, 255))
    base.alpha_composite(img.convert("RGBA"))
    r, g, b, _ = base.split()
    return Image.merge("RGBA", (r, g, b, Image.new("L", img.size, 255)))


def _crop_square(img: Image.Image) -> Image.Image:
    w, h = img.size
    if w == h:
        return img
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return img.crop((left, top, left + side, top + side))


def make_obsidian_bg(accent_hex: str, size: int = ICON_MASTER_SIZE) -> Image.Image:
    """生成全不透明的黑曜石径向渐变底（适用于 256×256 图标底图）。"""
    img = Image.new("RGBA", (size, size))
    px = img.load()
    ar, ag, ab = hex_to_rgb(accent_hex)
    center = (size - 1) / 2.0
    max_dist = size * 0.72
    for y in range(size):
        for x in range(size):
            dist = min(1.0, (((x - center) ** 2 + (y - center) ** 2) ** 0.5) / max_dist)
            glow = ((1.0 - dist) ** 1.35) * 0.25
            px[x, y] = (
                int(14 + (ar - 14) * glow),
                int(19 + (ag - 19) * glow),
                int(31 + (ab - 31) * glow),
                255,
            )
    return img


def draw_soft_glow(
    canvas: Image.Image,
    draw_fn: Callable[[ImageDraw.ImageDraw], None],
    blur_radius: float = 10.0,
) -> None:
    """在临时透明层绘制并高斯模糊后叠加到画布，用于给程序化图标增加柔光层次。"""
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(glow))
    if blur_radius > 0:
        glow = glow.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    canvas.alpha_composite(glow)


def apply_icon_frame(img: Image.Image, style: str = "obsidian") -> Image.Image:
    """为图标套用指定边框风格；命令栏风格保证全幅不透明（alpha=255）且四角无黑缝。"""
    rgba = _crop_square(img.convert("RGBA"))
    if style == "hud":
        return rgba

    s = rgba.size[0]
    out = _force_opaque(rgba)
    draw = ImageDraw.Draw(out)

    if style == "obsidian":
        # 满幅直角双层黑曜金边框：贴边 0..s-1，命令栏四角无暗缝
        b1 = max(2, s // 32)  # 256px -> 8px (64px 下约 2px)
        b2 = max(1, s // 64)  # 256px -> 4px (64px 下约 1px)
        draw.rectangle((0, 0, s - 1, s - 1), outline="#B5924D", width=b1)
        draw.rectangle((b1, b1, s - 1 - b1, s - 1 - b1), outline="#0A0E16", width=b2)
        inset = b1 + b2
        draw.rectangle(
            (inset, inset, s - 1 - inset, s - 1 - inset),
            outline="#2E3950",
            width=b2,
        )
        # 四角小金钉点缀（增强曜金质感）
        mark = max(3, s // 24)
        for cx0, cy0, cx1, cy1 in (
            (b1, b1, b1 + mark, b1 + mark),
            (s - 1 - b1 - mark, b1, s - 1 - b1, b1 + mark),
            (b1, s - 1 - b1 - mark, b1 + mark, s - 1 - b1),
            (s - 1 - b1 - mark, s - 1 - b1 - mark, s - 1 - b1, s - 1 - b1),
        ):
            draw.rectangle((cx0, cy0, cx1, cy1), fill="#E7BD63")
    elif style == "classic":
        # War3 经典金属斜切立体边框
        b = max(4, s // 16)
        light_outer = "#C8D0DC"
        light_inner = "#8590A3"
        dark_outer = "#1B202C"
        dark_inner = "#3B4354"
        draw.polygon([(0, 0), (s - 1, 0), (s - 1 - b, b), (b, b), (b, s - 1 - b), (0, s - 1)], fill=light_outer)
        draw.polygon(
            [(s - 1, 0), (s - 1, s - 1), (0, s - 1), (b, s - 1 - b), (s - 1 - b, s - 1 - b), (s - 1 - b, b)],
            fill=dark_outer,
        )
        b_half = max(2, b // 2)
        draw.line((b_half, b_half, s - 1 - b_half, b_half), fill=light_inner, width=b_half)
        draw.line((b_half, b_half, b_half, s - 1 - b_half), fill=light_inner, width=b_half)
        draw.line((b_half, s - 1 - b_half, s - 1 - b_half, s - 1 - b_half), fill=dark_inner, width=b_half)
        draw.line((s - 1 - b_half, b_half, s - 1 - b_half, s - 1 - b_half), fill=dark_inner, width=b_half)
        draw.rectangle((b, b, s - 1 - b, s - 1 - b), outline="#090C14", width=max(1, s // 64))
    elif style == "pasbtn":
        # 被动技能：无立体边框，边缘柔和暗角渐隐
        vignette = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        vpx = vignette.load()
        edge = max(6, int(s * 0.14))
        for y in range(s):
            dy = min(y, s - 1 - y)
            for x in range(s):
                dx = min(x, s - 1 - x)
                d = min(dx, dy)
                if d < edge:
                    alpha = int(((edge - d) / edge) ** 1.4 * 225)
                    vpx[x, y] = (7, 10, 16, alpha)
        out.alpha_composite(vignette)
    elif style == "atcbtn":
        # 自动施法：经典斜面框 + 四角金色自动施法指示角标
        out = apply_icon_frame(rgba, style="classic")
        draw = ImageDraw.Draw(out)
        corner = max(10, s // 7)
        pts_list = [
            [(0, 0), (corner, 0), (0, corner)],
            [(s - 1, 0), (s - 1 - corner, 0), (s - 1, corner)],
            [(0, s - 1), (corner, s - 1), (0, s - 1 - corner)],
            [(s - 1, s - 1), (s - 1 - corner, s - 1), (s - 1, s - 1 - corner)],
        ]
        for pts in pts_list:
            draw.polygon(pts, fill="#FFD166")
    else:
        raise ValueError(f"未知边框风格: {style}")

    return _force_opaque(out)


def finalize_icon(
    master_img: Image.Image,
    *,
    opaque: bool,
    size: int = ICON_GAME_SIZE,
    quantize: bool = True,
) -> Image.Image:
    """将高分源图（如 256×256）降采样至目标 2 的幂尺寸（默认 64×64），按需量化或保持平滑。"""
    if not is_pow2(size):
        raise ValueError(f"图标尺寸必须为 2 的幂: {size}")
    sq = _crop_square(master_img.convert("RGBA"))
    resized = sq.resize((size, size), Image.Resampling.LANCZOS)
    if opaque:
        resized = _force_opaque(resized)
        return quantize_rgb_keep_alpha(resized, zero_transparent_rgb=False) if quantize else resized
    if quantize:
        return quantize_rgb_keep_alpha(resized, zero_transparent_rgb=True)
    r, g, b, a = resized.split()
    vis_mask = a.point(lambda v: 255 if v > 0 else 0)
    black = Image.new("L", resized.size, 0)
    return Image.merge(
        "RGBA",
        (
            Image.composite(r, black, vis_mask),
            Image.composite(g, black, vis_mask),
            Image.composite(b, black, vis_mask),
            a,
        ),
    )


def make_disabled_icon(btn_img: Image.Image, *, quantize: bool = True) -> Image.Image:
    """由亮态图标生成 War3 经典暗角灰化 DISBTN/DISPASBTN（全不透明 alpha=255）。"""
    gray = ImageEnhance.Color(btn_img.convert("RGBA")).enhance(0.16)
    dark = ImageEnhance.Brightness(gray).enhance(0.48)
    s = dark.size[0]
    vignette = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    vpx = vignette.load()
    edge = max(4, s // 7)
    for y in range(s):
        dy = min(y, s - 1 - y)
        for x in range(s):
            dx = min(x, s - 1 - x)
            d = min(dx, dy)
            if d < edge:
                alpha = int(((edge - d) / edge) ** 1.3 * 185)
                vpx[x, y] = (6, 8, 12, alpha)
    dark.alpha_composite(vignette)
    opaque = _force_opaque(dark, bg=(6, 8, 12))
    return quantize_rgb_keep_alpha(opaque, zero_transparent_rgb=False) if quantize else opaque


def write_and_verify_blp(
    blp_path: Path,
    final_rgba: Image.Image,
    *,
    fmt: str = "paletted",
    quality: int = ICON_JPEG_QUALITY_ACTIVE,
    has_alpha: bool = True,
) -> Tuple[int, int, int]:
    """将最终 RGBA 编码为 BLP1（paletted 或 jpeg）写盘并立即执行严格校验。"""
    blp_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "paletted":
        blob = encode_blp1_paletted(final_rgba, include_alpha=has_alpha)
    elif fmt == "jpeg":
        blob = encode_blp1_jpeg(final_rgba, quality=quality, has_alpha=has_alpha)
    else:
        raise ValueError(f"不支持的 BLP1 编码格式 fmt={fmt}")
    blp_path.write_bytes(blob)
    return decode_and_verify_blp1(blp_path, final_rgba)


def convert_external_icon(
    src_png: Path,
    *,
    name: str,
    kind: str,
    frame: str,
    group: str,
    art_dir: Path,
    resource_root: Path,
    fmt: str = "auto",
    quality: int = ICON_JPEG_QUALITY_ACTIVE,
    disabled_quality: int = ICON_JPEG_QUALITY_DISABLED,
    size: Optional[int] = None,
) -> List[str]:
    """将外部/AI 生成的高清 PNG 转为 War3 BLP1（命令栏图标自动生成 DIS* 到标准禁用目录）。"""
    clean_name = name[:-4] if name.lower().endswith((".png", ".blp")) else name
    master_raw = _crop_square(Image.open(src_png).convert("RGBA")).resize(
        (ICON_MASTER_SIZE, ICON_MASTER_SIZE),
        Image.Resampling.LANCZOS,
    )
    framed = apply_icon_frame(master_raw, style=frame)

    (art_dir / "icons" / "final").mkdir(parents=True, exist_ok=True)
    if kind == "hud":
        active_file = f"{clean_name}.blp"
        opaque = False
        target_size = size or ICON_HUD_SIZE
        eff_fmt = "paletted" if fmt == "auto" else fmt
    elif kind in ("btn", "atcbtn"):
        stem = clean_name if clean_name.startswith("BTN") else f"BTN{clean_name}"
        active_file = f"{stem}.blp"
        opaque = True
        target_size = size or ICON_GAME_SIZE
        eff_fmt = "jpeg" if fmt == "auto" else fmt
    elif kind == "pasbtn":
        stem = clean_name if clean_name.startswith("PASBTN") else f"PASBTN{clean_name}"
        active_file = f"{stem}.blp"
        opaque = True
        target_size = size or ICON_GAME_SIZE
        eff_fmt = "jpeg" if fmt == "auto" else fmt
    else:
        raise ValueError(f"不支持的图标类型 kind={kind}")

    use_quant = eff_fmt == "paletted"
    active_stem = active_file[:-4]
    framed.save(art_dir / "icons" / f"{active_stem}.png")
    final_img = finalize_icon(framed, opaque=opaque, size=target_size, quantize=use_quant)
    final_img.save(art_dir / "icons" / "final" / f"{active_stem}.png")

    active_rel = f"{group}\\icons\\{active_file}"
    active_out = resource_root / group / "icons" / active_file
    write_and_verify_blp(
        active_out,
        final_img,
        fmt=eff_fmt,
        quality=quality,
        has_alpha=not opaque,
    )
    created = [active_rel]

    if kind != "hud":
        dis_rel = disabled_icon_game_path(active_file)
        dis_stem = Path(dis_rel.replace("\\", "/")).stem
        dis_img = make_disabled_icon(final_img, quantize=use_quant)
        dis_img.save(art_dir / "icons" / "final" / f"{dis_stem}.png")
        dis_out = resource_root / dis_rel.replace("\\", "/")
        write_and_verify_blp(
            dis_out,
            dis_img,
            fmt=eff_fmt,
            quality=disabled_quality,
            has_alpha=False,
        )
        created.append(dis_rel)

    return created


def patch_mdl(
    mdl_path: Path,
    *,
    alpha_keys: Optional[Sequence[Tuple[int, float]]] = None,
    geoset_color_rgb: Optional[Tuple[float, float, float]] = None,
) -> None:
    """对 export_mdl 导出的 MDL 800 注入 Layer Alpha 淡入淡出与/或 GeosetAnim 染色。"""
    text = mdl_path.read_text(encoding="utf-8")

    if alpha_keys:
        lines = [f"\t\t\tAlpha {len(alpha_keys)} {{", "\t\t\t\tLinear,"]
        for ms, val in alpha_keys:
            lines.append(f"\t\t\t\t{int(ms)}: {val:g},")
        lines.append("\t\t\t}")
        alpha_block = "\n".join(lines)

        def _replace_layer_alpha(match: re.Match[str]) -> str:
            block = match.group(0)
            if "static Alpha " not in block:
                return block
            return re.sub(r"[ \t]*static Alpha [^,\n]+,", alpha_block, block, count=1)

        text, count = re.subn(r"Layer\s*\{[^}]*\}", _replace_layer_alpha, text, count=1)
        if count != 1 or f"Alpha {len(alpha_keys)} {{" not in text:
            raise ValueError(f"{mdl_path.name}: 注入 Layer Alpha 失败")

    if geoset_color_rgb is not None:
        r, g, b = geoset_color_rgb
        if "\t\tConstantColor," not in text:
            text, mat_count = re.subn(
                r"(Material\s*\{)",
                r"\1\n\t\tConstantColor,",
                text,
                count=1,
            )
            if mat_count != 1:
                raise ValueError(f"{mdl_path.name}: 注入 ConstantColor 失败")

        if "GeosetAnim {" not in text:
            ga_block = (
                "GeosetAnim {\n"
                "\tstatic Alpha 1,\n"
                f"\tstatic Color {{ {b:.4f}, {g:.4f}, {r:.4f} }},\n"
                "\tGeosetId 0,\n"
                "}\n"
            )
            text, bone_count = re.subn(r'(?=Bone\s+"[^"]+"\s*\{)', ga_block, text, count=1)
            if bone_count != 1:
                raise ValueError(f"{mdl_path.name}: 注入 GeosetAnim 失败")

        text = text.replace("GeosetAnimId None,", "GeosetAnimId 0,")

    mdl_path.write_text(text, encoding="utf-8")


def _extract_brace_block(text: str, open_brace_idx: int) -> Tuple[str, int]:
    depth = 0
    for idx in range(open_brace_idx, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[open_brace_idx + 1 : idx], idx + 1
    raise ValueError("MDL 花括号未闭合")


def parse_mdl(mdl_text: str) -> Dict[str, object]:
    """解析 MDL 800（兼容 export_mdl 原输出及 war3mdlx --mdx2l 往返输出）。"""
    fv_match = re.search(r"FormatVersion\s+(\d+)", mdl_text)
    format_version = int(fv_match.group(1)) if fv_match else 0

    bounds_match = re.search(r"\bBoundsRadius\s+([-+]?\d*\.?\d+)", mdl_text)
    bounds_radius = float(bounds_match.group(1)) if bounds_match else 0.0

    sequences: List[Tuple[str, int, int, bool]] = []
    seq_header = re.search(r"Sequences\s+\d+\s*\{", mdl_text)
    if seq_header:
        seq_body, _ = _extract_brace_block(mdl_text, seq_header.end() - 1)
        for anim_m in re.finditer(r'Anim\s+"([^"]+)"\s*\{', seq_body):
            anim_body, _ = _extract_brace_block(seq_body, anim_m.end() - 1)
            iv_m = re.search(r"Interval\s*\{\s*(\d+)\s*,\s*(\d+)\s*\}", anim_body)
            if iv_m:
                sequences.append(
                    (
                        anim_m.group(1),
                        int(iv_m.group(1)),
                        int(iv_m.group(2)),
                        "NonLooping" in anim_body,
                    )
                )

    textures = re.findall(r'Image\s+"([^"]+)"', mdl_text)
    filter_modes = re.findall(r"FilterMode\s+([A-Za-z0-9_]+)\s*,", mdl_text)

    alpha_times: List[int] = []
    mat_header = re.search(r"Materials\s+\d+\s*\{", mdl_text)
    has_constant_color = False
    if mat_header:
        mat_body, _ = _extract_brace_block(mdl_text, mat_header.end() - 1)
        has_constant_color = "ConstantColor" in mat_body
        for layer_m in re.finditer(r"Layer\s*\{", mat_body):
            layer_body, _ = _extract_brace_block(mat_body, layer_m.end() - 1)
            for alpha_m in re.finditer(r"Alpha\s+\d+\s*\{", layer_body):
                alpha_body, _ = _extract_brace_block(layer_body, alpha_m.end() - 1)
                alpha_times.extend(int(t) for t in re.findall(r"(?m)^\s*(\d+)\s*:", alpha_body))

    max_xy_radius = 0.0
    min_z = float("inf")
    max_z = float("-inf")
    triangles = 0
    geosets = 0
    for geo_m in re.finditer(r"(?m)^\s*Geoset\s*\{", mdl_text):
        geosets += 1
        geo_body, _ = _extract_brace_block(mdl_text, geo_m.end() - 1)
        verts_m = re.search(r"Vertices\s+\d+\s*\{", geo_body)
        if verts_m:
            verts_body, _ = _extract_brace_block(geo_body, verts_m.end() - 1)
            for vm in re.finditer(
                r"\{\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*,\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*,\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*\}",
                verts_body,
            ):
                x, y, z = float(vm.group(1)), float(vm.group(2)), float(vm.group(3))
                r = (x * x + y * y) ** 0.5
                if r > max_xy_radius:
                    max_xy_radius = r
                if z < min_z:
                    min_z = z
                if z > max_z:
                    max_z = z
        for tri_m in re.finditer(r"Triangles\s*\{", geo_body):
            tri_body, _ = _extract_brace_block(geo_body, tri_m.end() - 1)
            triangles += len(re.findall(r"\b\d+\b", tri_body)) // 3

    if min_z == float("inf"):
        min_z = 0.0
    if max_z == float("-inf"):
        max_z = 0.0

    has_geoset_anim = False
    geoset_anim_colors: List[Tuple[float, float, float]] = []
    for ga_m in re.finditer(r"(?m)^\s*GeosetAnim\s*\{", mdl_text):
        has_geoset_anim = True
        ga_body, _ = _extract_brace_block(mdl_text, ga_m.end() - 1)
        col_m = re.search(
            r"static Color\s*\{\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*,\s*([-+]?\d*\.?\d+)\s*\}",
            ga_body,
        )
        if col_m:
            geoset_anim_colors.append(
                (float(col_m.group(1)), float(col_m.group(2)), float(col_m.group(3)))
            )

    bones: Dict[str, Dict[str, List[int]]] = {}
    for bone_m in re.finditer(r'(?m)^\s*Bone\s+"([^"]+)"\s*\{', mdl_text):
        bone_name = bone_m.group(1)
        bone_body, _ = _extract_brace_block(mdl_text, bone_m.end() - 1)
        tracks: Dict[str, List[int]] = {"Rotation": [], "Scaling": [], "Translation": []}
        for track in ("Rotation", "Scaling", "Translation"):
            tr_m = re.search(rf"\b{track}\s+\d+\s*\{{", bone_body)
            if tr_m:
                tr_body, _ = _extract_brace_block(bone_body, tr_m.end() - 1)
                tracks[track] = [int(t) for t in re.findall(r"(?m)^\s*(\d+)\s*:", tr_body)]
        bones[bone_name] = tracks

    return {
        "format_version": format_version,
        "sequences": sequences,
        "textures": textures,
        "filter_modes": filter_modes,
        "bones": bones,
        "alpha_times": alpha_times,
        "has_geoset_anim": has_geoset_anim,
        "geoset_anim_colors": geoset_anim_colors,
        "has_constant_color": has_constant_color,
        "max_xy_radius": max_xy_radius,
        "min_z": min_z,
        "max_z": max_z,
        "bounds_radius": bounds_radius,
        "triangles": triangles,
        "geosets": geosets,
    }


def validate_mdx_roundtrip(mdx_path: Path, war3mdlx: Optional[str] = None) -> Dict[str, object]:
    """校验 MDX 800 二进制头、禁止绝对路径，并用 war3mdlx --mdx2l 做完整往返解析。"""
    raw = mdx_path.read_bytes()
    if raw[:4] != b"MDLX":
        raise AssertionError(f"{mdx_path.name}: 文件头不是 MDLX")
    if raw[4:8] != b"VERS":
        raise AssertionError(f"{mdx_path.name}: 缺少 VERS 块")
    if int.from_bytes(raw[8:12], "little") != 4:
        raise AssertionError(f"{mdx_path.name}: VERS 长度异常")
    if int.from_bytes(raw[12:16], "little") != 800:
        raise AssertionError(f"{mdx_path.name}: MDX 版本不是 800")
    if b"/Users/" in raw or b"C:\\" in raw:
        raise AssertionError(f"{mdx_path.name}: 包含本机绝对路径")

    exe = war3mdlx or find_war3mdlx()
    with tempfile.TemporaryDirectory() as tmpdir:
        rt_mdl = Path(tmpdir) / f"{mdx_path.stem}-roundtrip.mdl"
        subprocess.run(
            [exe, "--mdx2l", "-f", str(mdx_path), str(rt_mdl)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        return parse_mdl(rt_mdl.read_text(encoding="utf-8"))


def _normalize_imp_line(line: str) -> Optional[str]:
    stripped = line.strip()
    if not stripped.startswith('"'):
        return None
    val = stripped.rstrip(",").strip('"')
    return val.replace("\\\\", "\\")


def sync_imp_ini(
    imp_path: Path,
    resource_root: Path,
    game_paths: Sequence[str],
    *,
    remove_predicate: Callable[[str], bool],
) -> None:
    """幂等同步 map/table/imp.ini：先清理旧管辖条目并验证目标文件存在，再无重复写回。"""
    for game_path in game_paths:
        res_file = resource_root / game_path.replace("\\", "/")
        if not res_file.is_file():
            raise AssertionError(f"缺少游戏资源: {res_file}")

    lines = imp_path.read_text(encoding="utf-8").splitlines()
    kept_lines: List[str] = []
    for line in lines:
        norm = _normalize_imp_line(line)
        if norm is not None and remove_predicate(norm):
            continue
        kept_lines.append(line)

    close_idx = max(i for i, line in enumerate(kept_lines) if line.strip() == "}")
    for game_path in game_paths:
        ini_escaped = game_path.replace("\\", "\\\\")
        kept_lines.insert(close_idx, f'"{ini_escaped}",')
        close_idx += 1

    imp_path.write_text("\n".join(kept_lines) + "\n", encoding="utf-8")

    # 仅针对实际带引号的导入条目检查重复，忽略空行与大括号结构行
    entries = [n for n in (_normalize_imp_line(line) for line in kept_lines) if n is not None]
    lowered = [e.lower() for e in entries]
    if len(lowered) != len(set(lowered)):
        seen = set()
        dups = []
        for e in entries:
            k = e.lower()
            if k in seen:
                dups.append(e)
            seen.add(k)
        raise AssertionError(f"imp.ini 存在重复路径: {dups}")
