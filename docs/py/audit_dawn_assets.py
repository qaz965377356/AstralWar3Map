"""Read the existing local study reports. Never imports assets into the map."""
import argparse
import csv
import hashlib
import html
import os
from pathlib import Path
import re
import sys
from collections import Counter
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "vfx_studio"))
from mdx_parser import parse_mdx_file
from vfx_audit import BlpCache, audit_parsed_model


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, data):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def local(base, name):
    path = (base / name.replace("\\", "/")).resolve()
    path.relative_to(base.resolve())
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model_name(path):
    return re.sub(r"_[0-9a-f]{16}$", "", path.stem)


USES = {
    "ice_crystal": "优先试样 · dR18 结晶节点。仅作外观，受击与破碎需另做",
    "ether_shard": "试样 · 能量碎片，需另配拾取判定",
    "ether_cluster": "试样 · 能量簇，区分可交互目标与路边装饰",
    "ether_beacon": "试样 · 青色门楣，作路径标记",
    "white_portal": "试样 · 石门框，需另配激活效果",
    "ice_pillar": "试样 · 冰柱，先测近景遮挡",
    "sakura": "试样 · 休整区景物，核对生长和消失动作",
    "dawn_petals_r177": "待观察 · 纯 PRE2，离屏图未见花瓣，休整区单点试放",
    "sand_obelisk": "暂缓 · 修正模型范围",
    "sea_pillar": "暂缓 · 修正模型范围",
    "tide": "暂缓 · 补 GEOA 常量颜色并复核亮度",
}

# Tokens below are search hints only. Object data alone cannot establish runtime binding.
HINTS = {
    "HYS1": "ys43_leaf_normal", "HYS2": "ys43_leaf_white", "HBRS": "BRS_202c",
    "HSHM": "Saitohimea", "HTSU": "tsubaki", "HNIM": "Nimue_Standard",
    "HMKY": "DawnMiyako", "HCHI": "R48_chii", "HEPH": "eph46_actor",
    "HKDB": "DawnChtholly", "HSKA": "hero_base", "HKSI": "hero_morph",
    "HRST": "DawnRestia", "HMOM": "momiji", "HSNB": "shinobu",
    "HSW9": "sw_", "HABG": "abigail", "HABU": "abigail",
}


def inspect(report, out):
    lab = report / "AstralSpire-Lab"
    base = lab / "Assets"
    assets = rows(lab / "Assets.csv")
    files = {x["原图路径"]: x for x in assets}
    for key, row in files.items():
        if digest(local(base, key)) != row["SHA256"]:
            raise ValueError(f"Asset hash mismatch: {key}")
    duplicates = Counter(x["SHA256"] for x in assets)
    current = {digest(p) for p in (ROOT / "map/resource").rglob("*") if p.is_file()}
    print(f"assets={len(assets)} unique={len(duplicates)} byte_matches={len(current & duplicates.keys())}")
    mdx = [x for x in rows(report / "全部文件.csv") if x["后缀"].lower() == "mdx"]
    headers = Counter(x["文件头或类型"] for x in mdx)
    units = [x for x in rows(report / "物编索引.csv") if x["类别"] == "单位"
             and x["ID"].startswith("H") and x["模型或技能图标"].lower().startswith("units\\")]
    for unit in units:
        hint = HINTS.get(unit["ID"])
        hits = [m for m in mdx if hint and hint.lower() in m["包内路径"].lower()]
        unit["关联检索词"] = hint or ""
        unit["名称相符条数"] = len(hits)
        unit["同名线索文件头"] = " / ".join(sorted({m["文件头或类型"] for m in hits}))
        unit["判断"] = "原生单位路径，未确认自定义本体绑定"
    write_csv(out / "英雄物编.csv", units)
    for entry in mdx:
        in_lab = entry["包内路径"] in files
        entry["复核层级"] = "本地样本" if in_lab else "仅索引，未验证内容"
    write_csv(out / "模型索引.csv", mdx)

    cache = BlpCache(base)
    models, dependencies = [], set()
    for row in rows(lab / "Models.csv"):
        key = row["模型路径"]
        path = local(base, key)
        parsed = parse_mdx_file(path, base)
        audit = audit_parsed_model(parsed, cache, strict_vfx=True, resource_root=base)
        issues = [i["code"] for i in audit["issues"] if i["severity"] != "info"]
        deps = {t["path"] for t in parsed["textures"] if t["path"]}
        if deps != set(filter(None, row["贴图依赖"].split(" | "))) or not deps.issubset(files):
            raise ValueError(f"Texture closure mismatch: {key}")
        dependencies.update(deps)
        name = model_name(path)
        seq = [s["name"] for s in parsed["seqs"]]
        missing = [s for s in ("stand", "walk", "attack", "spell", "death")
                   if not any(a.lower().startswith(s) for a in seq)]
        use = USES.get(name, "场景备选 · 仅作环境对照，未验证交互")
        models.append(dict(名称=name, 用途=use, 结构问题=" ".join(issues), 版本=parsed["version"],
                           三角面=parsed["stats"]["triangles"], 动作=" / ".join(seq),
                           缺少英雄动作=" / ".join(missing), 挂点=len(parsed["attachments"]),
                           碰撞体=len(parsed["collisions"]), 贴图数=len(deps), **row))
    models.sort(key=lambda x: (list(USES).index(x["名称"]) if x["名称"] in USES else len(USES), x["名称"]))
    print(headers, "hero rows", len(units), "models", len(models), "dependencies", len(dependencies),
          "warnings/errors", sum(bool(x["结构问题"]) for x in models))
    write_csv(out / "模型复核.csv", models)
    audio = rows(lab / "Audio.csv")
    uses = {m["模型路径"]: m["用途"] for m in models}
    for a in audio:
        uses[a["路径"]] = f'{a["标识"]} · {a["时长ms"]} ms，起音 {a["起音ms"]} ms'
    for row in assets:
        row["同哈希条数"] = duplicates[row["SHA256"]]
        row["用途"] = uses.get(row["原图路径"], row["类型"])
        row["许可与回退"] = "仅本地研究，未确认发布许可。保留本图原件"
    write_csv(out / "素材核验.csv", assets)
    page(out, lab, units, models, audio, headers)


def page(out, lab, units, models, audio, headers):
    escape = html.escape

    def link(path):
        if not path.is_file():
            raise FileNotFoundError(path)
        return quote(Path(os.path.relpath(path, out)).as_posix())

    cards = []
    for m in models:
        png = m["模型路径"].replace("\\", "__")[:-4] + ".png"
        src = link(local(lab / "Models", png))
        cards.append(f'''<article><a href="{src}"><img loading="lazy" src="{src}" alt="{escape(m['名称'])}"></a>
<h3>{escape(m['名称'])}</h3><p>{escape(m['用途'])}</p>
<small>{m['三角面']} 面　{m['贴图数']} 贴图　{m['粒子器']} 粒子器　{m['碰撞体']} 碰撞体</small>
<details><summary>动作与依赖</summary>{escape(m['动作'])}<br>{escape(m['结构问题'])}
<br>{escape(m['模型路径'])}<br>{escape(m['贴图依赖'])}</details></article>''')
    hero_rows = "".join(
        f'<tr><td>{escape(u["ID"])}<td>{escape(u["名称"])}<td>{escape(u["模型或技能图标"])}'
        f'<td>{escape(u["关联检索词"] or "—")}<td>{u["名称相符条数"]}　{escape(u["同名线索文件头"])}'
        for u in units)
    buttons = "".join(
        f'<button data-src="{link(local(lab / "Assets", a["路径"]))}">▶　{escape(a["标识"])}'
        f'<small>{a["时长ms"]} ms　起音 {a["起音ms"]} ms　{a["峰值dBFS"]} dBFS</small></button>'
        for a in audio)
    (out / "复用清单.html").write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>破晓研究 · 素材核验</title>
<style>
body{{background:#101823;color:#e9eef6;font:15px/1.65 system-ui;margin:0 auto;padding:3vw;max-width:1240px}}
h1,h2,h3{{color:#f0cf90}} h3,p{{margin:.45em 0}} a,summary{{color:#7bdccd}} small{{display:block;color:#aabfd2}}
section,aside{{display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(min(345px,100%),1fr))}}
article,button,input{{overflow-wrap:anywhere;background:#192737;color:inherit;padding:14px;border:1px solid #32465d;border-radius:9px}}
button,input{{font:inherit;text-align:left}}button,summary{{cursor:pointer}}button:hover,button:focus{{border-color:#7bdccd}}
img{{width:100%}} table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;border-bottom:1px solid #34465e;padding:6px}}
nav{{display:flex;gap:14px;align-items:center;flex-wrap:wrap;position:sticky;top:0;background:#101823;padding:12px 0}}
h2{{scroll-margin-top:100px}}[hidden]{{display:none}}audio{{height:38px}}details{{margin-top:8px;font-size:13px}}
</style><h1>破晓研究　/　素材核验</h1>
<p>本地研究库 · {sum(headers.values())} 个 MDX 条目，{headers["MDLX"]} 个 MDLX，{headers["D7RSC001"]} 个 D7RSC001，{headers["MHEC"]} 个 MHEC。
只审计了下列 {len(models)} 个本地样本。没有符合英雄动作和碰撞要求的本体。第三方发布许可未确认。</p>
<nav><a href="#model">模型 {len(models)}</a><a href="#hero">英雄线索 {len(units)}</a><a href="#sound">音效 {len(audio)}</a>
<input type="search" aria-label="检索" placeholder="搜 ice、英雄或音效"><audio controls></audio><span></span></nav>
<h2 id="model">场景模型与粒子</h2><p>点击缩略图查看暗石板与草地。优先检查冰晶在亮地的轮廓。没有碰撞体的场景模型需另配可选中的交互单位。</p>
<section>{"".join(cards)}</section>
<h2 id="hero">英雄与形态物编</h2><p>按原生单位路径筛选，形态单列。检索词只用于在模型索引中找线索。数量含同名效果和附件，无法证明谁在使用这些模型。</p>
<div style="overflow:auto"><table><thead><tr><th>ID<th>名称<th>物编路径<th>检索词<th>匹配与文件头<tbody>{hero_rows}</table></div>
<h2 id="sound">音效试听</h2><p>先对照 g21_leaf_metal、himea_spell_hit 与 r6_tsubaki_contact。时长、起音与峰值来自原试听索引。</p>
<aside>{buttons}</aside><script>
const input=document.querySelector("input"), player=document.querySelector("audio");
input.oninput=()=>{{for(const row of document.querySelectorAll('article,tbody tr,button'))
 row.hidden=!row.textContent.toLowerCase().includes(input.value.trim().toLowerCase())}};
for(const b of document.querySelectorAll('button')) b.onclick=()=>{{
 player.src=b.dataset.src;document.querySelector('nav span').textContent=b.firstChild.textContent;player.play()}};
</script></html>''', encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path, help="目录内含全部文件.csv、物编索引.csv 和 AstralSpire-Lab")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    inspect(args.report.resolve(), args.out.resolve())
