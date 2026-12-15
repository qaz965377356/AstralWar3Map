"""Build a filterable inventory from the workshop's assets/ MDX files."""
import csv
from functools import lru_cache
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
VAULT = ROOT / "assets"
sys.path.insert(0, str(ROOT / "tools/vfx_studio"))

from mdx_parser import parse_mdx_file
from vfx_audit import _emitter_peak_rate, _txan_scrolls_u


@lru_cache(None)
def texture_status(ref):
    path = (VAULT / ref.replace("\\", "/")).resolve()
    if not path.is_relative_to(VAULT) or not path.is_file():
        return "external"
    with path.open("rb") as stream:
        return "BLP1" if stream.read(4) == b"BLP1" else "other"


def inspect_model(path):
    rel = path.relative_to(VAULT)
    model = parse_mdx_file(path, VAULT)
    layers = [l for mat in model["materials"] for l in mat["layers"]]
    modes = {layer["filterMode"] for layer in layers}
    emitters = model["emitters"]
    seqs = model["seqs"]
    refs = {tex["path"] for tex in model["textures"] if tex["path"]}
    return {
        "目录": rel.parent.as_posix(), "文件": path.name, "版本": model["version"],
        "三角面": model["stats"]["triangles"], "骨骼": len(model["bones"]),
        "PRE2": len(emitters), "RIBB": len(model["ribbons"]),
        "粒子估算": round(sum(_emitter_peak_rate(e) * (1 if e["squirt"] else max(0, e["lifespan"]))
                              for e in emitters), 2),
        "TXAN": len(model["texAnims"]),
        "U滚动": sum(_txan_scrolls_u(t) for t in model["texAnims"]),
        "材质Alpha轨": sum(bool(layer["kmta"]) for layer in layers),
        "GEOA": len(model["geosetAnims"]), "全局序列": len(model["globalSeqs"]),
        "Blend": int(2 in modes), "Additive": int(3 in modes), "AddAlpha": int(4 in modes),
        "异常混合值": " / ".join(str(i) for i in sorted(modes) if i not in range(7)),
        "本地未找到": sum(texture_status(ref) == "external" for ref in refs),
        "本地非BLP1": sum(texture_status(ref) == "other" for ref in refs),
        "无效时段": sum(seq["duration"] <= 0 for seq in seqs),
        "待机及行走": int({"stand", "walk"} <= {s["name"].lower() for s in seqs if s["duration"] > 0}),
        "动作及毫秒": " | ".join(f'{s["name"]} ({s["duration"]})' for s in seqs),
    }


if __name__ == "__main__":
    paths = sorted(VAULT.rglob("*.mdx"))
    if not paths:
        raise SystemExit("No workshop models found in assets/")
    rows = [inspect_model(p) for p in paths]
    dest = ROOT / "build/workshop.csv"
    dest.parent.mkdir(exist_ok=True)
    with dest.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} models -> {dest}")
