"""Rebuild and check the native H020 art, audio, unit and five abilities.

Use --effects-only with the shipped hero when the local art vault is absent.
Use --verify for a read-only comparison to the working tree. Shared brush
textures must exist in map/resource. Native object files are staged in a
private copy, then compared. No other hero generator or map packer runs here.
"""
import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MAP = ROOT / "map"
sys.path[:0] = [str(HERE), str(HERE.parent)]


def generate(temp, *, effects_only=False):
    from audio import build as sound
    res = temp / "resource"
    res.mkdir()

    def run(name, *args):
        subprocess.run([sys.executable, HERE / (name + ".py"), *args], cwd=ROOT, check=True)

    # The reflection needs posed gameplay geometry, not a fresh rig export.
    # Keep its input out of both the verification count and the writeback list.
    actor = res / "rain/models/Tinglan.mdx"
    if effects_only:
        live = MAP / actor.relative_to(temp)
        if not live.is_file():
            raise SystemExit(f"Missing gameplay model for the reflection: {live}")
        actor.parent.mkdir(parents=True)
        shutil.copyfile(live, actor)
    else:
        from hero import SOURCE
        if not SOURCE.is_file():
            raise SystemExit(f"Full hero rebuild requires the local master {SOURCE}. "
                             "Use --effects-only to rebuild just the effects and sounds.")
        run("hero", "--out", res)
        run("commands", "--out", res)
    run("mirror", res)
    run("scales", res)
    subprocess.run(["node", HERE / "vfx.cjs", res], cwd=ROOT, check=True)
    sound(res)
    paths = [p.relative_to(temp) for p in res.rglob("*")
             if p.is_file() and not (effects_only and p == actor)]
    expected = {".mdx": 20, ".blp": 3, ".wav": 15} if effects_only else {".mdx": 22, ".blp": 20, ".wav": 15}
    actual = Counter(p.suffix.lower() for p in paths)
    if actual != expected:
        raise ValueError(f"Expected {expected}, got {dict(actual)}")
    if effects_only:
        return sorted(paths)

    import add_wave_obj
    for name in ("W3U_PATH", "W3A_PATH"):
        src = getattr(add_wave_obj, name)
        target = temp / src.relative_to(MAP)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
        setattr(add_wave_obj, name, target)
        paths.append(target.relative_to(temp))
    add_wave_obj.build("H020")
    return sorted(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check reproducibility without writing to map/")
    parser.add_argument("--effects-only", action="store_true",
                        help="use the tracked hero and rebuild only effect models, fish textures and sounds")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    with tempfile.TemporaryDirectory(prefix="tinglan-verify-") as td:
        temp = Path(td)
        generated = generate(temp, effects_only=args.effects_only)
        changed = []
        signature = hashlib.sha256()
        for rel in generated:
            dest = MAP / rel
            blob = (temp / rel).read_bytes()
            signature.update(rel.as_posix().encode())
            signature.update(hashlib.sha256(blob).digest())
            if not dest.is_file() or dest.read_bytes() != blob:
                changed.append(rel)
        if args.verify and changed:
            raise SystemExit("Non-identical result\n" + "\n".join(str(p) for p in changed))
        for rel in changed:
            dest = MAP / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(temp / rel, dest)
        print(f"TINGLAN_OK  {len(generated)} outputs, {len(changed)} rewritten")
        print(signature.hexdigest())


if __name__ == "__main__":
    main()
