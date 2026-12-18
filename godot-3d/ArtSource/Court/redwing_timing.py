"""Share the normal attack cadence with Duel and the Blender study."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT / 'Core/Duel.cs').read_text(encoding='utf-8')
match = re.search(r'\bconst\s+int\s+RedwingCutFrames\s*=\s*(\d+)\s*;', source)
if not match:
    raise ValueError('Missing RedwingCutFrames in Core/Duel.cs')
CUT_TICKS = int(match[1])
OLD_TICKS = 13
PRE_ROLL = 10
LENGTH = PRE_ROLL + 4 * CUT_TICKS + 16
