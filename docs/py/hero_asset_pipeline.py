"""Declarative MDX800 assembly. Build and validate in memory before publishing."""

import re
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from hero_mdx_finalize import (
    finalize_mdx,
    inject_standard_parts,
    portrait_icons,
    portrait_motion,
    sync_imports,
)
from hero_mesh_optimizer import nondegenerate, optimize_part_mesh, summarize_budget
from hero_motion_bake import bake_motion
from hero_rig_retarget import matrix_groups


@dataclass(frozen=True)
class Part:
    name: str
    base: str
    alternate: str | None
    form: bool | None  # shared, base-only (False) or Alternate-only (True)
    pieces: dict  # source Geoset ID -> soft triangle target
    mode: str = "Transparent"
    portrait: bool = True
    full_detail: bool = False
    portrait_only: bool = False  # camera backdrop, excluded from unit and echoes
    attack_flash: bool = False  # hide outside native contact on the two attack clips


@dataclass(frozen=True)
class HeroPlan:
    name: str
    folder: str
    parts: list[Part]
    textures: dict  # logical key -> BLP1 path
    prefix: str = ""
    max_triangles: int = 6500
    max_kib: int | None = None
    sockets: dict | None = None
    collision: tuple | None = None
    portrait_cut: float | None = None  # source bind-space Z
    camera: dict | None = None
    portrait_kib: int | None = None


def _local_name(value):
    if not re.fullmatch(r"[\w-]+", value) or "war3mapimported" in value.lower():
        raise ValueError(f"Invalid local asset name: {value!r}")
    return value


def plan_layers(parts, sequences, folder, prefix=""):
    """Plan KMTF for UV-compatible swaps and GEOA for exclusive geometry."""
    _local_name(folder)
    dual = any("Alternate" in s[0].split() for s in sequences)
    if not parts or not sequences or len({p.name for p in parts}) != len(parts):
        raise ValueError("Missing sequences or missing/duplicate parts")
    textures, layers, animations = {}, [], []

    def texture(key):
        filename = _local_name(prefix + key)
        path = f"{folder}\\textures\\{filename}.blp"
        if len(path.encode("utf-8")) >= 260 or any(
            old != path and old.casefold() == path.casefold() for old in textures
        ):
            raise ValueError(f"Ambiguous or oversized MDX texture path: {path}")
        return textures.setdefault(path, len(textures))

    for i, p in enumerate(parts):
        if p.mode not in ("None", "Transparent", "Blend", "AddAlpha"):
            raise ValueError(f"Invalid hero filter mode {p.mode}")
        if (p.alternate and p.form is not None) or (
            not dual and (p.form is True or p.alternate)
        ):
            raise ValueError(f"Inconsistent form configuration: {p.name}")
        layer = {
            "tex_id": texture(p.base),
            "filter_mode": p.mode,
            "unshaded": True,
            "two_sided": True,
            "unfogged": True,
            "no_depth_set": p.mode in ("Blend", "AddAlpha"),
        }
        alpha, swaps = [], []
        for name, a, b, *_ in sequences:
            alt = "Alternate" in name.split()
            visible = p.form is None or alt == p.form
            for t in (a, b):
                if p.alternate:
                    swaps.append((t, texture(p.alternate if alt else p.base)))
                faded = name.startswith(("Decay", "Dissipate")) and t == b
                alpha.append((t, int(visible and not faded)))
            if p.attack_flash:
                if p.form is not None or p.portrait:
                    raise ValueError("Attack flash must be an independent unit-only layer")
                alpha[-2:] = [(a, 0), (b, 0)]
                if name.startswith("Attack"):
                    if b-a <= 380:
                        raise ValueError("Attack too short for contact flash")
                    alpha[-1:-1] = [(a+170, 0), (a+220, .48), (a+285, 1), (a+380, 0)]
        if swaps:
            layer["texture_keys"] = swaps
        layers.append(layer)
        animations.append({"geoset_id": i, "alpha": alpha})
    return {"textures": list(textures), "materials": layers, "geoset_anims": animations}


def part_mesh(rig, model, part, *, portrait=False, cut=None):
    verts, faces, corners, weights, rows = [], [], [], [], []
    for gid, target in part.pieces.items():
        if not 0 <= gid < len(model["geosets"]):
            raise ValueError(f"{part.name}: missing Geoset {gid}")
        g = model["geosets"][gid]
        pos = rig.prepare(
            model, g, np.frombuffer(g["_vertsBytes"], "<f4").reshape(-1, 3)
        )
        uv = np.frombuffer(g["_uvsBytes"], "<f4").reshape(-1, 2)
        groups = np.frombuffer(g["_vgroupsBytes"], np.uint8)
        tri = np.frombuffer(g["_indicesBytes"], "<u2").reshape(-1, 3)
        if (groups >= len(g["matrixGroups"])).any() or (tri >= len(pos)).any():
            raise ValueError(f"Invalid source indices: {part.name}:{gid}")
        if portrait:
            target = len(tri) if part.full_detail else target * 2
            if cut is not None:
                tri = tri[pos[tri, 2].max(1) > cut]
                if not len(tri):
                    continue
        p, uv, groups, tri, stats = optimize_part_mesh(pos, uv, groups, tri, target)
        p, w = rig.skin(model, part.name, gid, g, p, groups)
        if len(w) != len(p) or not np.isfinite(p).all():
            raise ValueError(f"Invalid skin for {part.name}")
        tri = nondegenerate(p, tri)
        if not len(tri):
            raise ValueError(f"Collapsed piece {part.name}:{gid}")
        rows.append(
            replace(stats, triangles_after=len(tri), vertices_after=len(np.unique(tri)))
        )
        faces.extend((tri + len(verts)).tolist())
        verts.extend(p.tolist())
        corners.extend(uv[tri].tolist())
        weights.extend(w)
    if not faces:
        raise ValueError(
            f"Empty part {part.name}, check portrait cut or exclude the part"
        )
    if len(verts) > 65535:
        raise ValueError(f"Split {part.name} into separate 16-bit Geosets")
    ids, table = matrix_groups(weights, len(rig.bones))
    return {
        "geo": (verts, faces, corners),
        "vert_groups": ids,
        "matrix_groups": table,
    }, summarize_budget(rows)


class HeroPipeline:
    """One master plus optional alternate topology. No filesystem writes until export."""

    def __init__(self, plan, models, rig, sequences, **bake_options):
        self.plan, self.models, self.rig = plan, models, rig
        self.bones = deepcopy(rig.bones)
        self.sequences = bake_motion(self.bones, sequences, **bake_options)
        self.files, self.stats, self.budgets = {}, {}, {}

    def _compile(
        self, name, bones, sequences, *, portrait=False, fade=None, max_kib=None
    ):
        plan = self.plan
        hero = not portrait and fade is None
        parts = [
            p
            for p in plan.parts
            if (portrait or not p.portrait_only)
            and (hero or (not p.form and (not portrait or p.portrait)))
        ]
        if not hero:
            parts = [
                replace(
                    p, alternate=None, form=None, mode=p.mode if portrait else "Blend"
                )
                for p in parts
            ]
        spec = plan_layers(parts, sequences, plan.folder, plan.prefix)
        spec.update(
            name=_local_name(name), bones=bones, sequences=sequences, geosets=[]
        )
        budgets = {}
        for i, part in enumerate(parts):
            model = self.models[1 if part.form and len(self.models) > 1 else 0]
            geo, budgets[part.name] = part_mesh(
                self.rig, model, part, portrait=portrait, cut=plan.portrait_cut
            )
            spec["geosets"].append(dict(geo, material_id=i))
        if hero:
            inject_standard_parts(spec, sockets=plan.sockets, collision=plan.collision)
        elif portrait:
            spec.update(cameras=[plan.camera], geoset_anims=[])
        else:
            for anim in spec["geoset_anims"]:
                anim["alpha"] = fade
        data, stats = finalize_mdx(
            spec, max_triangles=plan.max_triangles if hero else None, max_kib=max_kib
        )
        for tex in spec["textures"]:
            path = Path(tex.replace("\\", "/"))
            if path not in self.files:
                key = path.stem.removeprefix(plan.prefix)
                if key not in plan.textures:
                    raise ValueError(f"No source for {tex}")
                blob = Path(plan.textures[key]).read_bytes()
                if not blob.startswith(b"BLP1"):
                    raise ValueError(f"Invalid BLP1 texture: {tex}")
                self.files[path] = blob
        self.files[Path(plan.folder) / "models" / f"{name}.mdx"] = data
        self.budgets[name], self.stats[name] = budgets, stats

    def build(self):
        plan = self.plan
        self._compile(plan.name, self.bones, self.sequences, max_kib=plan.max_kib)
        if plan.camera:
            bones, seqs = portrait_motion(self.bones)
            self._compile(
                plan.name + "_Portrait",
                bones,
                seqs,
                portrait=True,
                max_kib=plan.portrait_kib,
            )
            with TemporaryDirectory() as tmp:
                self._write(Path(tmp))
                self.files.update(portrait_icons(Path(tmp), plan.folder, plan.name))
        return self

    def add_echo(self, name, bones, sequences, fade, *, max_kib=None):
        if name in self.stats or not fade:
            raise ValueError("Duplicate model or missing echo opacity")
        self._compile(name, bones, sequences, fade=fade, max_kib=max_kib)

    def _write(self, root):
        for rel, data in self.files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def export(self, map_dir):
        if self.plan.name not in self.stats or (
            self.plan.camera and self.plan.name + "_Portrait" not in self.stats
        ):
            raise ValueError("Build the hero before exporting")
        root = Path(map_dir) / "resource"
        self._write(root)
        return sync_imports(root)
