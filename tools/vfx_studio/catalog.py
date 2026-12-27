"""Lightweight, source-qualified catalog for local MDX inspection.

The map, workspace vault and optional study library can contain the same relative
paths. Never use an alias as a file location. The checked-in alias ledger was
matched on all chunks except MODL/TEXS and is only shown for that vault digest.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import threading
from typing import Any, Dict, Optional, Tuple

from blp_cache import normalize_rel_path
from mdx_parser import FILTER_MODE_NAMES, summarize_mdx


# Unresolved references confirmed in the study library's texture_closure.csv.
# These are *candidates* for the native MPQ, not proof that the MPQ contains them.
VAULT_EXTERNAL = {
    "textures/blue_star2.blp", "textures/zap1.blp", "textures/genericglow5.blp",
    "textures/dust3.blp", "textures/shockwave1white.blp", "textures/dust6.blp",
    "textures/ringofire.blp", "textures/snowflake.blp",
    "ui/feedback/targetpreselected/selectioncircleunit.blp",
    "ui/feedback/resources/resourcemanastone.blp",
}
CATEGORY = {"unit": "boss_unit", "boss": "boss_unit", "vfx": "effect", "weapon": "prop"}
TYPES = {"hero": "hero", "boss_unit": "hero", "effect": "vfx", "prop": "prop"}
LABEL = {"hero": "英雄", "boss_unit": "Boss / 单位", "prop": "道具 / 场景", "effect": "特效"}
PROJECT_ALIASES = {
    "windkestrel": "H007 逐风游侠",
    "nocturne": "H013 鸦翎",
    "lamplighter": "H014 弥萝",
    "tenko": "H017 绯契天狐·铃绡",
    "tinglan": "H020 渡雨使·听澜",
    "serea": "H019 苍穹圣剑·瑟蕾娅",
    "kotori": "H016 第五精灵·五河琴里",
    "sesshomaru": "H015 杀生丸",
    "windcrease": "wind_crease 风环",
}
FANG_LABELS = {
    "VenomClaw":"Q 毒华爪", "VenomFan":"Q 毒华爪 · 腐毒", "VenomBite":"Q 毒华爪 · 侵蚀",
    "LightWhip":"W 光鞭", "WindScar":"E 风之伤 · 主刃", "WindWing":"E 风之伤 · 侧翼",
    "WindHit":"E 风之伤 · 命中", "FangCut":"R 爆碎牙 · 斜斩", "FangPath":"R 爆碎牙 · 地裂",
    "FangCrack":"R 爆碎牙 · 崩坏", "FangBreak":"R 爆碎牙 · 终爆",
    "Aim_q":"Q 毒华爪 · 预瞄", "Aim_qWide":"Q 腐毒 · 预瞄", "Aim_w":"W 光鞭 · 预瞄",
    "Aim_e":"E 风之伤 · 预瞄", "Aim_r":"R 爆碎牙 · 预瞄",
}
PROJECT_ALIASES.update({"h015_"+name.lower(): "杀生丸 · "+label+" · 重制" for name,label in FANG_LABELS.items()})
USES = {
    "飞行": ("arrow", "lance", "bolt", "missile", "projectile", "spear", "beam", "飞矢", "投射"),
    "斩击": ("cut", "slash", "slice", "sweep", "crescent", "斩", "剑气"),
    "命中": ("impact", "hit", "burst", "break", "spark", "爆", "冲击"),
    "蓄力": ("gather", "charge", "cast", "蓄力"),
    "范围": ("ring", "circle", "aura", "crease", "zone", "wave", "ground", "seal", "阵", "环"),
}


def read_index(root: Optional[Path], name: str):
    if root is None or not (root / name).is_file():
        return []
    with (root / name).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _uses(asset_type: str, name: str):
    if asset_type != "vfx":
        return [{"hero": "本体", "portrait": "头像", "prop": "场景 / 配件"}.get(asset_type, "其他")]
    return [tag for tag, words in USES.items() if any(w in name.lower() for w in words)] or ["其他"]


def project_summary(rel: str, model: dict, audit: dict, stamp: Tuple[int, int]) -> dict:
    p, st = Path(rel), model["stats"]
    alias = PROJECT_ALIASES.get(p.stem.lower().removesuffix("_portrait"))
    modes = [FILTER_MODE_NAMES.get(int(i), i) for i in st["filterModes"]]
    return {
        "path": rel, "name": p.stem, "folder": p.parts[0] if p.parent.name else "root",
        "source": "project", "assetType": model["assetType"], "format": "MDX",
        "aliases": [alias] if alias else [],
        "triangles": st["triangles"], "emitters": st["emitters"], "ribbons": st["ribbons"],
        "fileSize": st["fileSize"], "errors": audit["errors"], "warnings": audit["warnings"],
        "hasFilterMode3": "Additive" in modes, "mtime": stamp[0] / 1e9, "sha256": model["sha256"],
        "sequences": [s["name"] for s in model["seqs"]], "materials": modes,
        "dependencies": [t["path"] for t in model["textures"] if t["path"]],
        "uses": _uses(model["assetType"], p.stem),
    }


class LibraryCatalog:
    def __init__(self, study: Optional[Path], indexes: Optional[Path], vault: Path):
        self.study, self.indexes, self.vault = study, indexes, vault
        self._lock = threading.Lock()
        self._summaries: Dict[str, Tuple[Tuple[int, int], Dict[str, Any]]] = {}
        self._aliases = {row["path"]: row for row in read_index(Path(__file__).parent, "vault_aliases.csv")}
        self._curated = {}
        self._vault_names = {}
        self._vault_external = set(VAULT_EXTERNAL)
        self._study_types = {
            normalize_rel_path(row["path"]).lower():
                {"character_unit": "hero", "prop_scene": "prop"}.get(row.get("subcategory"), "effect")
            for name in ("models_index.csv", "effects_index.csv")
            for row in read_index(indexes, name) if row.get("path")
        }
        self._refresh_labels()

    def _refresh_labels(self):
        self._curated = {
            normalize_rel_path(row["path"]).lower(): row
            for row in read_index(self.indexes, "curated_index.csv") if row.get("path")
        }
        names = self.vault / "catalog.json"
        if names.is_file():
            payload = json.loads(names.read_text(encoding="utf-8-sig"))
            rows = payload.get("assets", [])
            self._vault_names = {normalize_rel_path(row["path"]).lower(): row for row in rows}
            extra_ext = payload.get("external_textures", [])
            self._vault_external = set(VAULT_EXTERNAL) | {
                normalize_rel_path(p).lower() for p in extra_ext if p
            }

    def vault_external_refs(self):
        return set(self._vault_external)

    def _label(self, source: str, rel: str):
        return (self._vault_names if source == "vault" else self._curated).get(rel.lower(), {})

    @staticmethod
    def _category(label: dict, meta: dict):
        cat = label.get("category")
        if cat:
            return CATEGORY.get(cat, cat)
        if any(s.lower().startswith(("walk", "attack")) for s in meta["sequences"]):
            return "hero"
        if meta["emitters"] or meta["ribbons"] or any(m in meta["materials"] for m in ("Additive", "AddAlpha")):
            return "effect"
        return "prop"

    def category(self, key: str, raw: bytes):
        source, rel = key.split("/", 1)
        label = self._label(source, rel)
        if label.get("category"):
            return self._category(label, {})
        if source == "d7rsc" and rel.lower() in self._study_types:
            return self._study_types[rel.lower()]
        return self._category(label, summarize_mdx(raw))

    def origin(self, key: str, digest: str):
        if not key.startswith(("vault/", "d7rsc/")):
            return Path(key).stem, key
        source, rel = key.split("/", 1)
        label = self._label(source, rel)
        alias = self._aliases.get(rel) if source == "vault" else None
        original = alias["original"] if alias and alias["sha256"] == digest else rel
        return label.get("display_name") or label.get("name") or Path(rel).stem, original

    def _summary(self, key: str, p: Path, rel: str):
        stat = p.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        hit = self._summaries.get(key)
        if hit and hit[0] == stamp:
            return hit[1].copy()
        raw = p.read_bytes()
        result = {"path": key, "sha256": hashlib.sha256(raw).hexdigest(),
                  "mtime": stat.st_mtime, "fileSize": len(raw), "errors": None, "warnings": None}
        try:
            meta = summarize_mdx(raw)
            detected = self._category({}, meta)
            if key.startswith("d7rsc/"):
                detected = self._study_types.get(rel.lower(), detected)
            result.update(**meta, format="MDX", detectedCategory=detected)
        except (ValueError, IndexError) as exc:
            result.update(parseError=str(exc), errors=1, warnings=0, format="MDX", detectedCategory="effect")
        self._summaries[key] = (stamp, result.copy())
        return result

    def _entries(self, source: str, root: Path, full: bool):
        for p in sorted(root.rglob("*.mdx")):
            rel = p.relative_to(root).as_posix()
            label = self._label(source, rel)
            if source == "d7rsc" and self._curated and not full and not label:
                continue
            if not p.is_file() or not p.resolve().is_relative_to(root):
                continue
            item = self._summary(f"{source}/{rel}", p, rel)
            cat = self._category(label, {}) if label.get("category") else item["detectedCategory"]
            name = label.get("display_name") or label.get("name") or p.stem
            alias = self._aliases.get(rel) if source == "vault" else None
            if alias and alias["sha256"] != item["sha256"]:
                alias = None
            original = alias["original"] if alias else rel
            aliases = [alias["label"]] if alias else []
            if "sesshomaru" in original.lower():
                aliases.append("杀生丸 Sesshomaru")
            for prefix, tag in (("body_7faecae6", "T14-B"), ("body_bd512026", "T14-C")):
                if prefix in original:
                    aliases.append(tag)
            atype = TYPES.get(cat, "prop")
            item.update(
                source=source, name=name, d7Category=cat, assetType=atype, aliases=aliases,
                originalPath=original, folder=LABEL.get(cat, cat), curated=bool(label),
                uses=_uses(atype, " ".join([name, original, *aliases])),
            )
            yield item

    def entries(self, full: bool):
        items, counts = [], {"d7rsc": 0, "vault": 0, "cvfx": 0}
        with self._lock:
            self._refresh_labels()
            if self.vault.is_dir():
                items.extend(self._entries("vault", self.vault, full))
            if self.study and self.study.is_dir():
                items.extend(self._entries("d7rsc", self.study, full))
            for item in items:
                src = item["source"]
                counts[src] += 1
                key = f"{src}_{item['d7Category']}"
                counts[key] = counts.get(key, 0) + 1
                if item.get("hasFilterMode3"):
                    counts[src + "_fm3"] = counts.get(src + "_fm3", 0) + 1
            # CVFX is a different container. Keep it out of all MDX selection and export paths.
            for row in read_index(self.indexes, "cvfx_index.csv"):
                rel = normalize_rel_path(row.get("path", ""))
                if not rel.lower().endswith(".cvfx"):
                    continue
                counts["cvfx"] += 1
                if full:
                    items.append({"path": f"d7rsc/{rel}", "name": Path(rel).stem, "source": "d7rsc",
                                  "format": "CVFX", "folder": "CVFX · 仅索引", "assetType": "cvfx",
                                  "d7Category": "cvfx", "dependencies": row.get("textures", "").split("|")})
        return items, counts
