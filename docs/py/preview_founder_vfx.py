"""Run from each checkout, importing its own Lua sandbox and assets."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))
from blp_cache import BlpCache
from render_preview import render_skill_storyboard
from skill_replay import SkillReplayClient

# Same target, time grid and camera in both runs. H006 is the transformed H005.
SHOTS = {
    "H001:q": [1, 3, 5, 9], "H001:w": [1, 3, 6, 10],
    "H004:q": [1, 2, 4, 8], "H004:r": [2, 17, 32, 38],
    "H005:q": [1, 2, 4, 7], "H006:q": [1, 3, 5, 9],
    "H006:w": [1, 4, 7, 10], "H005:d": [1, 3, 7, 12],
    "H007:wq": [2, 10, 13, 16], "H007:r": [1, 4, 10, 18],
    "H008:w": [1, 4, 8, 15], "H008:r": [1, 8, 16, 26],
}


def compare_casts(client, output, before):
    """Hash unit frames independently of model/handle changes, plus all gameplay events."""
    rows = {}
    for hero in "H001 H004 H005 H006 H007 H008".split():
        for ai in (True, False):
            for slot in ("qwerd" if hero in ("H005", "H006") else "qwer"):
                for dummy, terrain, x, y in (("pack", "slope", 220, 0),
                                              ("single", "flat", -350, 40),
                                              ("none", "slope", 0, -750)):
                    key = f"{hero}:{slot}:{'ai' if ai else 'native'}:{dummy}"
                    rec = client.record_skill("H005" if hero == "H006" else hero, slot,
                        target_x=x, target_y=y, terrain_mode=terrain, dummy_mode=dummy,
                        duration=8, dt=.05, dragon_start=hero == "H006", direct_ai=ai)
                    t = rec["telemetry"]
                    assert rec["castOk"] and not rec["errors"] and not rec["audit"]["errors"], key
                    assert not t["leakedEffects"] and not t["setUnitPosSwallows"], key
                    state = [t["animEvents"], t["hitEvents"], t["castAreas"],
                             [frame["units"] for frame in rec["frames"]]]
                    digest = hashlib.sha256(json.dumps(state, sort_keys=True).encode()).hexdigest()
                    rows[key] = digest
    if before:
        old = json.loads((before / "casts.json").read_text())
        assert rows.keys() == old.keys()
        changed = [k for k in rows if rows[k] != old[k]]
        assert not changed, changed
    (output / "casts.json").write_text(json.dumps(rows, indent=2, sort_keys=True) + "\n")
    print(len(rows), "cast snapshots")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--matrix", action="store_true", help="Only compare native/AI unit frames")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    resource = ROOT / "map/resource"
    cache = BlpCache(resource)
    client = SkillReplayClient()
    runs = {}
    try:
        if args.matrix:
            return compare_casts(client, args.output, args.before)
        for hero in "H001 H004 H005 H006 H007 H008 H009 H010".split():
            for slot in list("qwer") + {"H005": ["d"], "H007": ["ea", "wq"]}.get(hero, []):
                key = hero + ":" + slot
                rec = client.record_skill("H005" if hero == "H006" else hero, slot,
                    target_x=220, target_y=0, terrain_mode="slope", dummy_mode="pack",
                    duration=8, dt=.05, dragon_start=hero == "H006")
                t = rec["telemetry"]
                assert rec["castOk"] and not rec["errors"] and not rec["audit"]["errors"], key
                assert not t["leakedEffects"] and all(e["modelPath"].startswith("elements/") for e in rec["frames"][-1]["effects"]), key
                runs[key] = dict(hits=t["hitEvents"], areas=t["castAreas"],
                    created=t["totalEffectsCreated"], peak=max(len(f["effects"]) for f in rec["frames"]),
                    leaks=t["leakedEffects"], warnings=rec["audit"]["warnings"])
                if key not in SHOTS:
                    continue
                path = args.output / (hero + "-" + slot + ".png")
                shot = render_skill_storyboard(rec, resource, cache, cell=300,
                    frame_indices=SHOTS[key], guides=False, arena_camera=True,
                    ground="grass" if slot in ("w", "wq", "d") else "court")
                if args.before:
                    with Image.open(args.before / path.name) as old:
                        sheet = Image.new("RGB", (shot.width, shot.height * 2))
                        sheet.paste(old)
                        sheet.paste(shot, (0, shot.height))
                        shot = sheet
                shot.save(path)
    finally:
        client.close()
    if args.before:
        old = json.loads((args.before / "runs.json").read_text())
        assert old.keys() == runs.keys()
        for key, row in runs.items():
            for field in ("hits", "areas", "warnings", "leaks"):
                assert row[field] == old[key][field], (key, field)
            print(key, *[f"{field}: {old[key][field]} -> {row[field]}" for field in ("created", "peak")])
    (args.output / "runs.json").write_text(json.dumps(runs, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
