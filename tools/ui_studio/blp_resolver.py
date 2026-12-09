"""Resolve War3 texture paths (.blp) against map/resource/ and decode to RGBA PNG."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path
import re
import sys
from typing import Dict, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCS_PY = REPO_ROOT / "docs" / "py"
if str(DOCS_PY) not in sys.path:
    sys.path.insert(0, str(DOCS_PY))

import war3_art_lib as war3_art  # noqa: E402


FONT_CANDIDATES = (
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
)


def find_cjk_font_path() -> Optional[str]:
    for cand in FONT_CANDIDATES:
        if Path(cand).is_file():
            return cand
    return None


def load_font(px_size: int) -> ImageFont.ImageFont:
    px = max(9, int(round(px_size)))
    font_path = find_cjk_font_path()
    if font_path:
        try:
            return ImageFont.truetype(font_path, px)
        except Exception:
            pass
    return ImageFont.load_default()


def normalize_tex_path(raw: str) -> str:
    s = (raw or "").strip().replace("\\", "/")
    while s.startswith("/"):
        s = s[1:]
    return s


def _short_icon_label(norm_path: str) -> str:
    stem = Path(norm_path).stem
    stem = re.sub(r"^(?:DIS)?(?:PAS)?BTN", "", stem, flags=re.IGNORECASE)
    stem = re.sub(r"^Hero", "", stem, flags=re.IGNORECASE)
    if not stem:
        stem = Path(norm_path).stem or "ICON"
    return stem[:8]


class BlpResolver:
    """Case-insensitive BLP1 texture loader with mtime cache and built-in placeholders."""

    def __init__(self, resource_dir: Optional[Path] = None) -> None:
        self.resource_dir = Path(resource_dir) if resource_dir else (REPO_ROOT / "map" / "resource")
        self._index: Dict[str, Path] = {}
        self._cache: Dict[str, Tuple[float, Image.Image, bytes, bool]] = {}
        self.refresh_index()

    def refresh_index(self) -> None:
        idx: Dict[str, Path] = {}
        if self.resource_dir.is_dir():
            for p in self.resource_dir.rglob("*"):
                if p.is_file():
                    rel = p.relative_to(self.resource_dir).as_posix().lower()
                    idx[rel] = p
        self._index = idx

    def lookup_file(self, tex_path: str) -> Optional[Path]:
        norm = normalize_tex_path(tex_path).lower()
        if not norm:
            return None
        hit = self._index.get(norm)
        if hit and hit.is_file():
            return hit
        # Also try swapping .tga/.blp extension
        if norm.endswith(".tga"):
            alt = self._index.get(norm[:-4] + ".blp")
            if alt and alt.is_file():
                return alt
        return None

    def _make_placeholder(self, tex_path: str) -> Image.Image:
        norm = normalize_tex_path(tex_path)
        digest = hashlib.md5(norm.lower().encode("utf-8")).digest()
        r = 36 + (digest[0] % 70)
        g = 40 + (digest[1] % 70)
        b = 58 + (digest[2] % 80)

        img = Image.new("RGBA", (64, 64), (r, g, b, 255))
        draw = ImageDraw.Draw(img)
        # Subtle diagonal accent + obsidian bevel
        for y in range(64):
            shade = int((y / 64.0) * 28)
            draw.line([(0, y), (63, y)], fill=(max(12, r - shade), max(12, g - shade), max(18, b - shade), 255))
        draw.rectangle([1, 1, 62, 62], outline=(181, 146, 77, 235), width=2)
        draw.rectangle([4, 4, 59, 59], outline=(46, 57, 80, 180), width=1)

        label = _short_icon_label(norm)
        font = load_font(12)
        bbox = draw.textbbox((0, 0), label, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        tx = max(4, (64 - tw) // 2)
        ty = max(4, (64 - th) // 2 - 4)
        draw.text((tx + 1, ty + 1), label, fill=(0, 0, 0, 220), font=font)
        draw.text((tx, ty), label, fill=(245, 242, 235, 255), font=font)

        tag_font = load_font(9)
        draw.text((16, 46), "WC3", fill=(197, 208, 224, 180), font=tag_font)
        return img

    def resolve(self, tex_path: str) -> Tuple[Image.Image, bytes, bool]:
        """Return (PIL RGBA Image, PNG bytes, is_placeholder)."""
        norm = normalize_tex_path(tex_path)
        key = norm.lower()
        real = self.lookup_file(norm)
        if real is not None:
            mtime = real.stat().st_mtime
            cached = self._cache.get(key)
            if cached and cached[0] == mtime and not cached[3]:
                return cached[1], cached[2], False
            if real.suffix.lower() == ".blp":
                img = war3_art.decode_blp1_to_rgba(real)
            else:
                img = Image.open(real).convert("RGBA")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png_bytes = buf.getvalue()
            self._cache[key] = (mtime, img, png_bytes, False)
            return img, png_bytes, False

        cached = self._cache.get(key)
        if cached and cached[3]:
            return cached[1], cached[2], True
        img = self._make_placeholder(norm)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        self._cache[key] = (0.0, img, png_bytes, True)
        return img, png_bytes, True
