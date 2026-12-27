"""Compile the original Tinglan command atlas to Classic 1.27 BLP1 pairs.

The source atlas is development art. Only individual command tiles and
their native disabled states are imported into the Warcraft archive.
"""
import argparse
from pathlib import Path
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
from build_astral_maiden import draw_icon_frame
from war3_art_lib import make_disabled_icon, write_and_verify_blp

CELLS = ("Hero", "Q", "W", "E", "R", "Passive")


def build(dest):
    with Image.open(HERE / "commands.png") as atlas:
        w, h = atlas.size
        assert w == 1536 and h == 1024, "expect 3 x 2 squares of 512 texels"
        for idx, slot in enumerate(CELLS):
            col, row = idx % 3, idx // 3
            box = (512*col, 512*row, 512*(col+1), 512*(row+1))
            passive = slot == "Passive"
            stem = "PASBTNH020" if passive else "BTNH020" + slot
            icon = draw_icon_frame(atlas.crop(box), passive=passive)
            for name, tile in (
                ("common/icons/" + stem, icon),
                ("ReplaceableTextures/CommandButtonsDisabled/DIS" + stem,
                 make_disabled_icon(icon, quantize=False))
            ):
                write_and_verify_blp(dest / (name + ".blp"), tile, fmt="jpeg",
                                     quality=95, has_alpha=False)
    print("Tinglan · 6 command icons • 6 disabled • BLP1 verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "map/resource")
    build(parser.parse_args().out)
