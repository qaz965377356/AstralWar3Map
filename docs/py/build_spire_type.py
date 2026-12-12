"""Regenerate the static title face only. Requires fonttools and a local source
from https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf
Run python docs/py/build_spire_type.py path/to/NotoSerifSC.ttf
"""
import hashlib
from pathlib import Path
import re
import sys

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "map/resource/ui"


def build(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != "050080d9255a86808f2945bffac582b31ef32bc36411ce29563b4961670c66f9":
        raise ValueError("Expected Noto Serif SC from google/fonts (see module docstring)")
    cfg = (ROOT / "scripts/config/ui_layout_cfg.lua").read_text(encoding="utf-8")
    chars = re.search(r'displayGlyphs = \[\[(.*?)\]\]', cfg, re.S)[1]
    points = set(range(32, 127)) | {ord(c) for c in chars if not c.isspace()}
    font = TTFont(source, recalcTimestamp=False)
    opts = subset.Options()
    opts.layout_features = []
    opts.name_IDs = ["*"]
    opts.hinting = False
    sub = subset.Subsetter(options=opts)
    sub.populate(unicodes=points)
    sub.subset(font)
    instantiateVariableFont(font, {"wght": 650}, inplace=True)
    # Give the modified face its own name and retain upstream notices in the font and MPQ.
    names = font["name"]
    labels = {1: "Spire Serif", 2: "Regular", 3: "Spire Serif 1.0",
              4: "Spire Serif", 6: "SpireSerif", 13: (DEST / "OFL.txt").read_text(encoding="utf-8")}
    for idx in [*labels, 16, 17, 25]:
        names.removeNames(nameID=idx)
    for idx, label in labels.items():
        names.setName(label, idx, 3, 1, 1033)
    # Single-line title frames use the same vertical metrics at all resolutions.
    font["hhea"].ascent, font["hhea"].descent, font["hhea"].lineGap = 940, -160, 0
    assert points <= font.getBestCmap().keys() and "fvar" not in font and "glyf" in font
    path = DEST / "spire_serif.ttf"
    font.save(path)
    print(path.name, len(points), 'characters,', path.stat().st_size, 'bytes')


if __name__ == "__main__":
    build(Path(sys.argv[1]))
