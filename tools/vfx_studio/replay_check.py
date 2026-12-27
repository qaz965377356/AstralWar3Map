"""Record Lua casts and compare gameplay with an earlier, same-setup run.

The list of changed visuals is a review queue, not a rendering quality score.
No servers, previous checkouts or browser automation are needed to record a run.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import sys

from mdx_parser import parse_mdx_file
from server import ARENA_SLOTS, VfxStudioBackend


def catalog(heroes):
    cases = {}
    for hero in heroes:
        unit = hero["heroId"]
        for action in hero["slots"]:
            slot = action["slot"]
            key = f"{unit}:{slot}"
            cases[key] = (unit, slot, False)
            if unit == "H005" and len(slot) == 1:
                cases[key + "-d"] = (unit, slot, True)
    for slot in ARENA_SLOTS:
        cases["ARENA:" + slot] = ("ARENA", slot, False)
    return cases


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf8")).hexdigest()


class Assets:
    """Only fingerprint local resources. Built-in Warcraft paths stay external."""

    def __init__(self, root):
        self.root = root
        self.paths = {p.relative_to(root).as_posix().lower(): p for p in root.rglob("*") if p.is_file()}
        self.cache = {}

    def fingerprint(self, name):
        key = name.replace("\\", "/").lower()
        if key not in self.cache:
            path = self.paths.get(key)
            self.cache[key] = hashlib.sha256(path.read_bytes()).hexdigest() if path else None
        return self.cache[key]

    def model(self, name):
        key = name.replace("\\", "/").lower()
        if key not in self.paths:
            return None
        if ("mdx", key) not in self.cache:
            model = parse_mdx_file(self.paths[key], self.root)
            textures = [self.fingerprint(t["path"]) for t in model["textures"] if t["path"]]
            self.cache["mdx", key] = digest([self.fingerprint(key), textures])
        return self.cache["mdx", key]


def summarize(rec, assets):
    tel = rec["telemetry"]
    frames = rec["frames"]
    audit = rec["audit"]
    if not rec["castOk"] or rec["errors"] or audit["errors"]:
        raise ValueError(f"cast failed or audit errors: {rec['errors']} {audit['issues'][:2]}")
    created, destroyed = tel["totalEffectsCreated"], tel["totalEffectsDestroyed"]
    if created != destroyed or tel["leakedEffects"]:
        raise ValueError(f"unreleased effects: {created} created, {destroyed} destroyed, {tel['leakedEffects']}")
    dt = rec["dt"]
    if (dt <= 0 or not frames or abs(frames[-1]["t"] - rec["duration"]) > dt / 2 + 0.001
            or any(abs(frame["t"] - i * dt) > 0.001 for i, frame in enumerate(frames))):
        raise ValueError("incomplete or out-of-order Lua timeline")

    models = {name: assets.model(name) for name in sorted(rec["modelsUsed"])}
    sounds = tel["sfxEvents"]
    samples = [assets.fingerprint(e["path"].replace("\\", "/").removeprefix("resource/")) for e in sounds]
    return {
        "target": rec["target"], "hits": tel["hitEvents"], "areas": tel["castAreas"],
        "animations": tel["animEvents"], "sounds": sounds, "samples": samples,
        "models": models, "created": created, "destroyed": destroyed,
        "frames": len(frames), "dt": dt, "camera": rec["cameraDistance"],
        "motion": digest(frames), "warnings": audit["warnings"],
    }


def record(backend, setup):
    heroes = backend.list_replay_skills()["heroes"]
    if not heroes:
        raise ValueError("empty hero roster")
    choices = catalog(heroes)
    selected = setup["skills"] or list(choices)
    missing = set(selected) - choices.keys()
    if missing:
        raise ValueError("unknown skills: " + ", ".join(sorted(missing)))
    assets = Assets(backend.resource_dir)
    x, y = setup["target"]
    cases = {}
    for key in selected:
        unit, slot, dragon = choices[key]
        try:
            rec = backend.run_skill_replay(unit, slot, target_x=x, target_y=y,
                                           terrain_mode=setup["terrain"], dummy_mode=setup["dummy"],
                                           dragon_start=dragon)
            cases[key] = summarize(rec, assets)
        except (KeyError, ValueError, OSError, RuntimeError) as exc:
            raise ValueError(f"{key}: {exc}") from exc
    return {"version": 1, "setup": setup, "cases": cases}


def difference(before, after):
    if isinstance(before, list) and isinstance(after, list):
        for i, (a, b) in enumerate(zip(before, after)):
            if a != b:
                return f"[{i}] {a} -> {b}"
        return f"count {len(before)} -> {len(after)}"
    return f"{before} -> {after}"


def compare(before, after, lock_cues=False):
    if before["setup"] != after["setup"]:
        raise ValueError("incompatible replay settings; repeat the original input or take a new baseline")
    old, new = before["cases"], after["cases"]
    errors, review = [], {}
    for key in sorted(old.keys() ^ new.keys()):
        errors.append(f"{key}: {'added' if key in new else 'removed'} scenario")
    for key in sorted(old.keys() & new.keys()):
        a, b = old[key], new[key]
        for field in ("target", "hits", "areas"):
            if a[field] != b[field]:
                errors.append(f"{key} {field} {difference(a[field], b[field])}")
        for field in ("sounds", "samples", "animations", "models", "camera", "motion", "dt", "frames", "created"):
            if a[field] == b[field]:
                continue
            review.setdefault(key, []).append(field)
            if lock_cues and field in ("sounds", "samples", "animations"):
                errors.append(f"{key} {field} {difference(a[field], b[field])}")
    return errors, review


def target(value):
    xy = [float(t) for t in value.split(",")]
    if len(xy) != 2 or not all(map(math.isfinite, xy)):
        raise argparse.ArgumentTypeError("expected two finite coordinates X,Y")
    return xy


def selection(value):
    result = set()
    for item in value.split(","):
        hero, sep, slot = item.strip().partition(":")
        if not hero or not sep or not slot:
            raise argparse.ArgumentTypeError("expected hero:slot, e.g. H009:r,H020:rw")
        result.add(f"{hero.upper()}:{slot.lower()}")
    return sorted(result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", type=selection, help="comma-separated H009:r,H020:rw,H005:r-d,ARENA:stars; default all")
    parser.add_argument("--target", type=target, help="default 396,90")
    parser.add_argument("--terrain", choices=("slope", "flat"))
    parser.add_argument("--dummy", choices=("pack", "single", "none"))
    parser.add_argument("--out", type=Path, help="write the current snapshot as JSON")
    parser.add_argument("--baseline", type=Path, help="compare to a prior run and inherit its input settings")
    parser.add_argument("--lock-cues", action="store_true", help="also fail on animation, sound event or WAV changes")
    args = parser.parse_args(argv)
    if args.lock_cues and not args.baseline:
        parser.error("--lock-cues requires --baseline")
    before = None
    setup = {"target": [396, 90], "terrain": "slope", "dummy": "pack", "skills": []}
    if args.baseline:
        if args.out and (args.out.resolve() == args.baseline.resolve()
                         or (args.out.exists() and args.out.samefile(args.baseline))):
            parser.error("keep --baseline and --out separate")
        before = json.loads(args.baseline.read_text("utf-8-sig"))
        if (not isinstance(before, dict) or before.get("version") != 1
                or not isinstance(before.get("setup"), dict) or set(before["setup"]) != set(setup)
                or not isinstance(before.get("cases"), dict) or not before["cases"]):
            parser.error("invalid replay baseline")
        setup = before["setup"].copy()
    for key, value in (("target", args.target), ("dummy", args.dummy),
                       ("terrain", args.terrain), ("skills", args.skill)):
        if value is not None:
            setup[key] = value
    if before and before["setup"] != setup:
        parser.error("settings differ from --baseline; omit the input options to reuse its settings")
    with closing(VfxStudioBackend()) as backend:
        snapshot = record(backend, setup)
    errors, review = compare(before, snapshot, args.lock_cues) if before else ([], {})
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False) + "\n", "utf8")
    rows = snapshot["cases"]
    for key, row in rows.items():
        if row["warnings"]:
            print(f"WARN {key} audit={row['warnings']}")
    for key, fields in review.items():
        print(f"REVIEW {key} {', '.join(fields)}")
    for problem in errors:
        print("FAIL", problem, file=sys.stderr)
    summary = (f"{len(rows)} cases, {sum(len(r['hits']) for r in rows.values())} hits, "
               f"{sum(len(r['sounds']) for r in rows.values())} sound events, "
               f"{sum(r['destroyed'] for r in rows.values())} effects released")
    if before:
        summary += f", {len(review)} to review, {len(errors)} differences requiring attention"
    print(summary)
    return int(bool(errors))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        sys.exit(f"replay_check: {exc}")
