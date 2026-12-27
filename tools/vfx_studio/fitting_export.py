"""Package a local, non-publishing VFX Studio fitting. Never write to map/resource."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


MAP_RESOURCE = Path(__file__).resolve().parents[2] / "map/resource"
# Runtime samples must work with neither optional library installed.
# Never accept export permissions, roots or destination filenames from the client.
SAMPLE_DIRS = ("ranger/models/", "common/models/", "elements/models/")
SAMPLE_TEXTURES = ("ranger/textures/", "common/textures/", "elements/textures/", "astral/textures/", "wave/textures/")
WAVE_KITS = {
    "H013": ("Nocturne", ("WingEcho", "WingArc", "WingPath", "WingReturn", "WingLock", "WingSeal", "WingHeart", "SoulWard")),
    "H014": ("Lamplighter", ("SoulLantern", "LampMark", "LampPath", "LampBloom", "LampLock", "LampTransfer")),
    "H015": ("Sesshomaru", tuple("H015_" + name for name in (
        "VenomClaw", "VenomFan", "VenomBite", "LightWhip", "WindScar", "WindWing", "WindHit",
        "FangCut", "FangPath", "FangCrack", "FangBreak",
        "Aim_q", "Aim_qWide", "Aim_w", "Aim_e", "Aim_r"))),
}


def _runtime_files(hero):
    """Resolve only already-built game files. Never copy a high-res master."""
    if hero == "H007":
        return {"wave/vfx/WindCrease.mdx"}
    if hero not in WAVE_KITS:
        return set()
    name, effects = WAVE_KITS[hero]
    return {f"wave/models/{name}.mdx", f"wave/models/{name}_Portrait.mdx",
            *(f"wave/vfx/{fx}.mdx" for fx in effects)}


def _include_cards(hero, source, dst):
    names = [f"BTN{hero}{slot}.blp" for slot in ("Hero", "Q", "W", "E", "R")] + [f"PASBTN{hero}.blp"]
    cards = []
    for name in names:
        for rel in (f"common/icons/{name}", f"ReplaceableTextures/CommandButtonsDisabled/DIS{name}"):
            file = source / rel
            digest = hashlib.sha256(file.read_bytes()).hexdigest()
            _copy_checked(file, source, dst, digest)
            cards.append({"path": rel, "sha256": digest})
    return cards


def _copy_checked(src: Path, root: Path, dst: Path, digest: str):
    rel = src.resolve().relative_to(root)
    if rel.suffix.lower() not in (".mdx", ".blp"):
        raise ValueError("Unexpected sample extension")
    raw = src.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"资源已变化，请刷新后再导出 · {rel}")
    out = dst / rel
    out.parent.mkdir(exist_ok=True, parents=True)
    out.write_bytes(raw)


def build_fit_archive(backend, request: dict) -> bytes:
    if not isinstance(request, dict) or request.get("schema") != "vfx-studio.fit/1":
        raise ValueError("搭配清单版本不正确")
    key = request.get("key")
    if not isinstance(key, str) or not re.fullmatch(r"H[0-9]{3}:[a-z]{1,12}", key):
        raise ValueError("请先选择技能")
    fit = request.get("fit")
    assets = request.get("assets")
    if not isinstance(fit, dict) or not isinstance(assets, list) or not 1 <= len(assets) <= 80:
        raise ValueError("搭配清单的资源数量或参数不正确")
    models = {}
    for asset in assets:
        path = asset.get("path") if isinstance(asset, dict) else None
        if not isinstance(path, str) or not path.lower().endswith(".mdx") or ".." in path:
            raise ValueError("搭配只接受模型相对路径")
        models[path] = asset.get("sha256")
    for name in ("body", "effect", "track"):
        ref = fit.get(name, "")
        if not isinstance(ref, str) or (ref and ref not in models):
            raise ValueError("搭配引用了清单以外的素材")
    hero = key.split(":")[0]
    runtime = _runtime_files(hero)
    sample = bool(runtime) and backend.resource_dir == MAP_RESOURCE.resolve()
    if sample and hero in WAVE_KITS:
        for path in sorted(runtime):
            models.setdefault(path, None)
    elif sample:
        models.setdefault("ranger/models/WindKestrel.mdx", None)
        if key == "H007:e":
            models.setdefault("ranger/models/RangerGaleTrap.mdx", None)
            models.setdefault("wave/vfx/WindCrease.mdx", None)
    result = {k: request.get(k) for k in ("schema", "key", "fit", "notes", "scene", "hits", "castAreas")}
    result["assets"] = []
    with TemporaryDirectory(prefix="spire-fit-") as temp:
        stage = Path(temp)
        root = stage / "resource"
        pending = list(models)
        for path in pending:
            try:
                payload = backend.get_model_payload(path)
            except FileNotFoundError:
                if path.lower().startswith(("abilities/", "units/", "doodads/")) and not models[path]:
                    result["assets"].append({"path": path, "source": "native", "included": False})
                    continue
                raise
            model = payload["model"]
            if models[path] and models[path] != model["sha256"]:
                raise ValueError(f"素材已变化，请刷新后再导出 · {path}")
            source = payload["source"]
            deps = [{k: t.get(k) for k in ("path", "replaceableId", "status", "sha256")} for t in model["textures"]]
            label, original = backend.catalog.origin(model["sourcePath"], model["sha256"])
            entry = {
                "path": model["sourcePath"], "source": source, "original": original,
                "label": label, "sha256": model["sha256"], "dependencies": deps,
                "included": False, "errors": payload["audit"]["errors"], "warnings": payload["audit"]["warnings"],
            }
            result["assets"].append(entry)
            if not sample or source != "project":
                continue
            if model["sourcePath"] not in runtime and not model["sourcePath"].startswith(SAMPLE_DIRS):
                continue
            portrait = payload.get("pairedPortrait")
            if portrait and portrait not in models:
                models[portrait] = None
                pending.append(portrait)
            if entry["errors"]:
                continue
            textures = []
            for dep in deps:
                if dep["status"] == "replaceable":
                    continue
                local = backend.blp_cache.lookup(dep["path"])
                if dep["status"] != "local" or not local:
                    break
                if not local.resolve().relative_to(backend.resource_dir).as_posix().startswith(SAMPLE_TEXTURES):
                    break
                textures.append((local, dep["sha256"]))
            else:
                for local, digest in textures:
                    _copy_checked(local, backend.resource_dir, root, digest)
                _copy_checked(backend.resource_dir / model["sourcePath"], backend.resource_dir, root, model["sha256"])
                entry["included"] = True
        if sample and hero in WAVE_KITS:
            missing = runtime - {a["path"] for a in result["assets"] if a["included"]}
            if missing:
                raise ValueError("运行版依赖未通过检查 · " + ", ".join(sorted(missing)))
            result["cards"] = _include_cards(hero, backend.resource_dir, root)
        if root.is_dir():
            # Same isolated import-table writer used by HeroPipeline.export().
            from hero_mdx_finalize import sync_imports
            (stage / "table").mkdir()
            sync_imports(root)
        result["package"] = "project-sample" if root.is_dir() else "references-only"
        (stage / "fitting.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8",
        )
        buf = io.BytesIO()
        with ZipFile(buf, "w", compression=ZIP_DEFLATED) as archive:
            for file in sorted(stage.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(stage).as_posix())
        return buf.getvalue()
