"""BLP1 texture resolver, RGBA/PNG cache, and pixel diagnostics for War3 VFX Studio."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
import struct
import sys
import threading
import time
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_PY = REPO_ROOT / "docs" / "py"
if str(DOCS_PY) not in sys.path:
    sys.path.insert(0, str(DOCS_PY))

import war3_art_lib as war3_art  # noqa: E402


def normalize_rel_path(raw: str) -> str:
    s = (raw or "").strip().replace("\\", "/")
    while s.startswith("/"):
        s = s[1:]
    return s


@dataclass(frozen=True)
class _Texture:
    stamp: Tuple[int, int]
    result: Tuple[Image.Image, bytes, np.ndarray, bool, bool]
    status: str
    detail: str
    digest: str
    levels: tuple


class BlpCache:
    """Case-insensitive BLP1 decoder with mtime cache, optional MPQ dir, and pixel analytics."""

    def __init__(
        self,
        resource_dir: Optional[Path] = None,
        mpq_dir: Optional[Path] = None,
        *,
        external_refs: Optional[set[str]] = None,
        max_images: Optional[int] = None,
    ) -> None:
        self.resource_dir = Path(resource_dir).resolve() if resource_dir else (REPO_ROOT / "map" / "resource")
        self.mpq_dir = Path(mpq_dir).resolve() if mpq_dir else None
        self._index: Dict[str, Path] = {}
        self._external_refs = {normalize_rel_path(p).lower() for p in external_refs or ()}
        self._max_images = max_images
        self._cache_lock = threading.Lock()
        self._img_cache: Dict[str, _Texture] = {}
        self._stats_cache: Dict[str, Tuple[Tuple[int, int], Dict[str, Any]]] = {}
        self.refresh_index()

    def refresh_index(self) -> None:
        idx: Dict[str, Path] = {}
        roots = []
        if self.mpq_dir and self.mpq_dir.is_dir():
            roots.append(self.mpq_dir)
        if self.resource_dir.is_dir():
            roots.append(self.resource_dir)
        for root in roots:
            for p in root.rglob("*"):
                if p.is_file() and not p.is_symlink():
                    rel = p.relative_to(root).as_posix().lower()
                    idx[rel] = p
        self._index = idx
        self._last_scan = time.monotonic()

    def lookup(self, tex_path: str) -> Optional[Path]:
        norm = normalize_rel_path(tex_path).lower()
        if not norm or ".." in Path(norm).parts or ":" in norm:
            return None
        hit = self._index.get(norm)
        if hit and hit.is_file():
            return hit
        if norm.endswith(".tga"):
            alt = self._index.get(norm[:-4] + ".blp")
            if alt and alt.is_file():
                return alt
        # A single unresolved native dependency used to trigger a full library
        # traversal on every frame poll. Detect new files directly on Windows.
        for root in (self.resource_dir, self.mpq_dir):
            if root and (root / norm).is_file() and (root / norm).resolve().is_relative_to(root):
                self._index[norm] = root / norm
                return root / norm
        if time.monotonic() - self._last_scan > 3:
            self.refresh_index()
            return self._index.get(norm)
        return None

    @staticmethod
    def _stamp(path: Optional[Path]) -> Tuple[int, int]:
        if not path:
            return (-1, 0)
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size

    def dependency_stamp(self, tex_path: str) -> Tuple[int, int]:
        return self._stamp(self.lookup(tex_path))

    def verify_digest(self, tex_path: str, expected: str) -> bool:
        """Detect same-size replacements with preserved mtime on an active model."""
        if not tex_path:
            return True
        path = self.lookup(tex_path)
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path else ""
        if actual == expected:
            return True
        suffix = ":" + normalize_rel_path(tex_path).lower()
        with self._cache_lock:
            for mapping in (self._img_cache, self._stats_cache):
                for key in list(mapping):
                    if key.endswith(suffix):
                        mapping.pop(key, None)
        return False

    def _make_placeholder(self, tex_path: str, replaceable_id: int = 0) -> Image.Image:
        if replaceable_id == 1:
            # Team Color (Player 1 red/royal blue stylized swatch)
            return Image.new("RGBA", (64, 64), (42, 132, 238, 255))
        if replaceable_id == 2:
            # Soft radial team glow
            y, x = np.mgrid[0:64, 0:64]
            dx = (x - 31.5) / 31.5
            dy = (y - 31.5) / 31.5
            r = np.clip(1.0 - np.hypot(dx, dy), 0.0, 1.0) ** 2
            arr = np.zeros((64, 64, 4), dtype=np.uint8)
            arr[..., 0] = (r * 90).astype(np.uint8)
            arr[..., 1] = (r * 175).astype(np.uint8)
            arr[..., 2] = (r * 255).astype(np.uint8)
            arr[..., 3] = (r * 255).astype(np.uint8)
            return Image.fromarray(arr)

        digest = hashlib.md5(normalize_rel_path(tex_path).lower().encode("utf-8")).digest()
        c1 = (50 + digest[0] % 80, 50 + digest[1] % 80, 60 + digest[2] % 90, 255)
        img = Image.new("RGBA", (64, 64), c1)
        draw = ImageDraw.Draw(img)
        for yy in range(0, 64, 16):
            for xx in range(0, 64, 16):
                if ((xx // 16) + (yy // 16)) % 2 == 0:
                    draw.rectangle([xx, yy, xx + 15, yy + 15], fill=(28, 32, 42, 255))
        draw.rectangle([0, 0, 63, 63], outline=(230, 180, 80, 255), width=2)
        return img

    def resolve(
        self,
        tex_path: str,
        replaceable_id: int = 0,
    ) -> Tuple[Image.Image, bytes, np.ndarray, bool, bool]:
        """Return (PIL RGBA Image, PNG bytes, float32 [H,W,4] 0..1 array, is_real, valid_blp1)."""
        return self._load(tex_path, replaceable_id).result

    def mipmaps(self, tex_path: str, replaceable_id: int = 0):
        """Decoded straight RGBA levels, largest first. Stop at the first absent level."""
        return self._load(tex_path, replaceable_id).levels

    def texture_bytes(self, tex_path: str, replaceable_id: int = 0):
        # Wire format: u32 width, height, count (little-endian), tightly packed RGBA8.
        levels = self.mipmaps(tex_path, replaceable_id)
        h, w = levels[0].shape[:2]
        return struct.pack("<3I", w, h, len(levels)) + b"".join(
            np.rint(level * 255).astype(np.uint8).tobytes() for level in levels)

    def _load(self, tex_path: str, replaceable_id: int) -> _Texture:
        key = f"{replaceable_id}:{normalize_rel_path(tex_path).lower()}"
        path = self.lookup(tex_path) if tex_path else None
        stamp = self._stamp(path)

        cached = self._img_cache.get(key)
        if cached and cached.stamp == stamp:
            return cached

        is_real = False
        valid_blp1 = False
        img: Optional[Image.Image] = None
        status, detail, digest = "missing", "未找到贴图文件", ""

        if path is not None:
            raw = path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            try:
                if path.suffix.lower() == ".blp":
                    if raw[:4] in (b"BLP0", b"BLP2"):
                        raise war3_art.UnsupportedBlpError(f"暂不支持 {raw[:4].decode()}")
                    img = war3_art.decode_blp1_to_rgba(raw).convert("RGBA")
                    valid_blp1 = True
                else:
                    img = Image.open(io.BytesIO(raw)).convert("RGBA")
                is_real = True
                status = "native" if self.mpq_dir and path.is_relative_to(self.mpq_dir) else "local"
                detail = "" if valid_blp1 else "可预览，尚未转为 BLP1"
            except war3_art.UnsupportedBlpError as exc:
                status, detail = "unsupported", str(exc)
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
                status, detail = "corrupt", str(exc)
        elif not tex_path and replaceable_id:
            status, detail = "replaceable", f"引擎替换纹理 #{replaceable_id}"
        elif normalize_rel_path(tex_path).lower() in self._external_refs:
            status, detail = "external", "索引标为原生或外部依赖，当前资源目录未提供"

        if img is None:
            img = self._make_placeholder(tex_path, replaceable_id=replaceable_id)

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        arr = np.asarray(img, dtype=np.float32) / 255.0

        levels = [arr]
        if valid_blp1:
            for level in range(1, min(16, max(img.size).bit_length())):
                if not struct.unpack_from("<I", raw, 92 + 4*level)[0]:
                    break
                try:
                    mip = war3_art.decode_blp1_to_rgba(raw, level=level)
                except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
                    break
                levels.append(np.asarray(mip, dtype=np.float32) / 255.0)
        entry = _Texture(stamp, (img, png_bytes, arr, is_real, valid_blp1), status, detail, digest, tuple(levels))
        with self._cache_lock:
            self._img_cache[key] = entry
            if self._max_images and len(self._img_cache) > self._max_images:
                self._img_cache.pop(next(iter(self._img_cache)))
        return entry

    def analyze_texture(self, tex_path: str, replaceable_id: int = 0) -> Dict[str, Any]:
        """Compute brightness, saturation, whiteout score, and U-axis seam/fade diagnostics."""
        key = f"{replaceable_id}:{normalize_rel_path(tex_path).lower()}"
        stamp = self.dependency_stamp(tex_path)

        cached = self._stats_cache.get(key)
        if cached and cached[0] == stamp:
            return cached[1]

        entry = self._load(tex_path, replaceable_id)
        img, _png, arr, is_real, valid_blp1 = entry.result
        h, w, _ = arr.shape
        rgb = arr[..., :3] * 255.0
        alpha = arr[..., 3]
        vis_mask = alpha > 0.08

        if np.any(vis_mask):
            vis_rgb = rgb[vis_mask]
            mean_rgb = vis_rgb.mean(axis=0)
            chroma = (vis_rgb.max(axis=1) - vis_rgb.min(axis=1)).mean()
            luma = (0.299 * vis_rgb[:, 0] + 0.587 * vis_rgb[:, 1] + 0.114 * vis_rgb[:, 2]).mean()
        else:
            mean_rgb = np.array([0.0, 0.0, 0.0], dtype=np.float32)
            chroma = 0.0
            luma = 0.0

        # U-axis seamlessness & head/tail fade detection (for TXAN scrolling textures)
        edge_cols = max(1, w // 20)
        left_col = arr[:, 0, :]
        right_col = arr[:, w - 1, :]
        seam_diff = float(np.abs(left_col - right_col).mean())

        # Effective intensity = RGB luma * alpha
        eff = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]) * alpha
        u_profile = eff.mean(axis=0)  # shape (W,)
        mid_start, mid_end = int(w * 0.25), max(int(w * 0.25) + 1, int(w * 0.75))
        u_mid_mean = float(u_profile[mid_start:mid_end].mean())
        u_left_mean = float(u_profile[:edge_cols].mean())
        u_right_mean = float(u_profile[w - edge_cols :].mean())
        u_edge_ratio = min(u_left_mean, u_right_mean) / max(u_mid_mean, 1e-4)

        # Detect premultiplied RGB on soft edges (0.06 < A < 0.48): causes alpha^2 darkening in AddAlpha
        fringe = (alpha > 0.06) & (alpha < 0.48)
        if int(fringe.sum()) >= 16:
            f_max = arr[fringe, :3].max(axis=1)
            f_a = alpha[fringe]
            fringe_rgb_ratio = float((f_max / np.maximum(f_a, 1e-4)).mean())
            is_premult_alpha = bool(float(f_max.mean()) < 0.55 and fringe_rgb_ratio < 1.35)
        else:
            fringe_rgb_ratio = 2.0
            is_premult_alpha = False

        stats: Dict[str, Any] = {
            "width": int(w),
            "height": int(h),
            "isReal": bool(is_real),
            "validBlp1": bool(valid_blp1),
            "status": entry.status,
            "detail": entry.detail,
            "sha256": entry.digest,
            "meanRgb": [round(float(mean_rgb[0]), 1), round(float(mean_rgb[1]), 1), round(float(mean_rgb[2]), 1)],
            "meanLuma": round(float(luma), 1),
            "meanChroma": round(float(chroma), 1),
            "isNearWhite": bool(luma >= 232.0 and chroma <= 14.0),
            "isPremultAlpha": is_premult_alpha,
            "fringeRgbRatio": round(fringe_rgb_ratio, 3),
            "uSeamDiff": round(seam_diff, 4),
            "uMidMean": round(u_mid_mean, 4),
            "uLeftMean": round(u_left_mean, 4),
            "uRightMean": round(u_right_mean, 4),
            "uEdgeRatio": round(float(u_edge_ratio), 4),
        }
        self._stats_cache[key] = (entry.stamp, stats)
        return stats
