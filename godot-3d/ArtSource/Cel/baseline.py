"""Retrieve only the four unmodified inputs from the previous release, never the index."""
import hashlib
import json
from pathlib import Path
import subprocess

from streams import ROOT, filename, NAMES

REVISION = '96ee678f791ee778d706ae3c6f7772dea910a741'


def main():
    folder = ROOT/'Dist/CelCut/Base'
    folder.mkdir(exist_ok=True,parents=True)
    table = json.loads((ROOT/'Review/CelCut/transfer.json').read_text(encoding='utf8'))
    for name in NAMES:
        out = folder/filename(name)
        if out.exists():
            raw = out.read_bytes()
        else:
            ref = f'{REVISION}:godot-3d/Game/Assets/{out.name}'
            raw = subprocess.check_output(['git','cat-file','blob',ref],cwd=ROOT)
        if hashlib.sha256(raw).hexdigest()!=table[name]['input_sha256']:
            raise ValueError(f'Input mismatch, leaving {out} unchanged')
        if not out.exists():
            with out.open('xb') as f:
                f.write(raw)
        print('SOURCE',out.name,len(raw))


if __name__=='__main__':
    main()
