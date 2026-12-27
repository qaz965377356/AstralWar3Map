"""Rebuild the Starcourt assets from the map's authored inputs, or verify in a temp tree."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LIVE = ROOT / "map/resource"
sys.path.insert(0, str(HERE.parent))
from starcourt import audio, objects
import astral_crown


def render(src: Path, dest: Path, manifests: Path):
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required")
    dest.mkdir(exist_ok=True, parents=True)
    manifests.mkdir(exist_ok=True, parents=True)

    def run(*cmd):
        sp.run([node, *map(str, cmd)], cwd=ROOT, check=True)

    run(HERE / "brush.cjs", dest)
    run("-e", "require('./docs/py/relic_forms.cjs').atlas(process.argv[1])", dest)
    for stage in ("surfaces", "build", "dress", "relief"):
        options = ["--base", src] if stage in ("dress", "relief") else []
        run(HERE/(stage+".cjs"), *options, "--out", dest, "--manifest", manifests/(stage+".json"))
    for path, data, _ in astral_crown.specs():
        _, blob = astral_crown.codec.compile_model(data)
        assert astral_crown.codec.parse_mdx_binary(blob)["format_version"] == 800
        out = dest / path
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(blob)
    old_dir = audio.OUT
    try:
        audio.OUT = dest / "CourtAudio"
        audio.main()
    finally:
        audio.OUT = old_dir


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", type=Path, default=LIVE, help="Input map/resource for additive geometry")
    ap.add_argument("--out", type=Path, help="Build assets to a separate directory, leaving object data alone")
    ap.add_argument("--manifest-dir", type=Path)
    ap.add_argument("--verify", action="store_true", help="Compare a clean rebuild to map/resource")
    args = ap.parse_args()
    if args.verify and args.out:
        ap.error("choose --verify or --out")
    with tempfile.TemporaryDirectory(prefix="spire-art-") as tmp:
        stage = Path(tmp)
        dest = stage / "assets" if args.verify else (args.out or LIVE).resolve()
        reports = args.manifest_dir or (stage / "reports")
        render(args.base.resolve(), dest, reports)
        if args.verify:
            issues = []
            rows = []
            for f in sorted(dest.rglob("*")):
                if not f.is_file():
                    continue
                rel = f.relative_to(dest)
                current = LIVE / rel
                content = f.read_bytes()
                rows.append(dict(path=rel.as_posix(), sha256=hashlib.sha256(content).hexdigest()))
                if not current.is_file() or current.read_bytes() != content:
                    issues.append(rel.as_posix())
            report = {"count":len(rows), "diff":issues, "outputs":rows}
            (reports/"verification.json").write_text(json.dumps(report, indent=2)+"\n", "utf8")
            print(len(rows), "generated assets,", len(issues), "differences", issues[:12])
            if issues:
                raise SystemExit(1)
        elif dest == LIVE:
            objects.build()
            import build_map
            print("Imports", build_map.sync_imp_ini())


if __name__ == "__main__":
    main()
