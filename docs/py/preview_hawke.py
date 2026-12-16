"""Compare H004 native/AI replay semantics across two builds, with the same shot list."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/vfx_studio'))
from skill_replay import SkillReplayClient
from render_preview import BlpCache, render_skill_storyboard


def turn_sheet(root, out):
    from PIL import Image
    from preview_founders import frame, studio
    cache = BlpCache(root)
    model = studio.parse_mdx_file(root/'aegis/models/SunBastion.mdx', root)
    grid = Image.new("RGB", (1200, 900))
    shots = [
        ('Stand',0,0), ('Stand',0,40), ('Stand',0,-72), ('Stand',0,160),
        ('Walk',120,40), ('Walk',390,-70), ('Attack - 1',110,40), ('Attack - 1',220,40),
        ('Spell Slam',220,40), ('Spell',220,10), ('Spell Channel',220,20), ('Spell Channel',780,50)]
    for i, (clip, t, yaw) in enumerate(shots):
        tile = frame(model,cache,clip,t,yaw,7,300,1.43 if i<6 else 1.61)
        grid.paste(tile,(300*(i%4),300*(i//4)))
    grid.save(out)


def review(out, before):
    out.mkdir(parents=True, exist_ok=True)
    root = ROOT/'map/resource'
    turn_sheet(root, out/'Turn.png')
    cache = BlpCache(root)
    hashes = {}
    with closing(SkillReplayClient(root)) as client:
        for slot in ("q","w","e","r","eq"):
            for ai in (False, True):
                for dummy, terrain, x, y in (("pack","slope",240,90),("single","flat",-190,30),
                                              ("none","slope",0,-450)):
                    name = f'{slot}-{"ai" if ai else "native"}-{dummy}'
                    rec = client.record_skill("H004", slot, target_x=x, target_y=y, terrain_mode=terrain,
                                              dummy_mode=dummy, direct_ai=ai, duration=8)
                    tel = rec['telemetry']
                    if (not rec['castOk'] or rec['errors'] or rec['audit']['errors']
                            or tel['leakedEffects'] or tel['setUnitPosSwallows']):
                        raise RuntimeError((name,rec['audit']['issues']))
                    state = [tel['hitEvents'], tel['castAreas'], tel['animEvents'],
                             [frame['units'] for frame in rec['frames']]]
                    hashes[name] = hashlib.sha256(json.dumps(state,sort_keys=True).encode()).hexdigest()
                    if not ai and dummy=='pack':
                        render_skill_storyboard(rec, root, cache, cell=256, guides=False).save(out/(slot+'.png'))
                    if not ai and dummy=='single' and slot in ('q','r'):
                        render_skill_storyboard(rec,root,cache,cell=224,ground='grass',guides=False,
                                                arena_camera=True).save(out/(slot+'-grass.png'))
    (out/'casts.json').write_text(json.dumps(hashes,indent=2)+'\n')
    if before:
        old = json.loads((before/'casts.json').read_text())
        if old != hashes:
            raise RuntimeError([k for k in old.keys() | hashes.keys() if old.get(k)!=hashes.get(k)])
    print(len(hashes),'casts checked', 'and matched baseline' if before else '')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--before', type=Path)
    args = p.parse_args()
    review(args.out,args.before)
