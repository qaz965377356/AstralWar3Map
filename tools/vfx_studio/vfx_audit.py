"""Automated War3 1.27a MDX800 VFX, Hero Model, and 3D Portrait Audit Engine."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional

STUDIO_DIR = Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_cache import BlpCache  # noqa: E402
from mdx_parser import MdxParseError, parse_mdx_file  # noqa: E402

REQUIRED_HERO_SEQ_PREFIXES = ("stand", "walk", "attack", "spell", "death")
RECOMMENDED_HERO_SEQ_PREFIXES = ("spell channel", "decay|dissipate")
REQUIRED_HERO_ATCH = ("origin", "chest", "overhead", "head", "weapon")


def _is_non_white(rgb: List[float], eps: float = 0.03) -> bool:
    if not rgb or len(rgb) < 3:
        return False
    return (
        abs(float(rgb[0]) - 1.0) > eps
        or abs(float(rgb[1]) - 1.0) > eps
        or abs(float(rgb[2]) - 1.0) > eps
    )


def _issue(
    code: str,
    severity: str,
    category: str,
    target: str,
    message: str,
    suggestion: str = "",
) -> Dict[str, Any]:
    return {
        "code": code,
        "severity": severity,
        "category": category,
        "target": target,
        "message": message,
        "suggestion": suggestion,
    }


def _txan_scrolls_u(txan: Dict[str, Any]) -> bool:
    ktat = txan.get("ktat")
    if not ktat or not ktat.get("keys"):
        return False
    us = [float(k["v"][0]) for k in ktat["keys"] if isinstance(k.get("v"), list) and len(k["v"]) >= 1]
    if len(us) < 2:
        return False
    return (max(us) - min(us)) > 0.15


def _emitter_peak_rate(em: Dict[str, Any]) -> float:
    best = float(em.get("emissionRate", 0.0))
    kp2e = em.get("tracks", {}).get("KP2E")
    if kp2e and kp2e.get("keys"):
        for k in kp2e["keys"]:
            val = float(k.get("v", 0.0))
            if val > best:
                best = val
    return best


def audit_parsed_model(
    parsed: Dict[str, Any],
    blp_cache: BlpCache,
    *,
    strict_vfx: bool = False,
    resource_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run all MDX800 integrity, DX9 VFX, Hero, and 3D Portrait audit rules on one parsed model."""
    issues: List[Dict[str, Any]] = []
    source = parsed.get("sourcePath", "")
    asset_type = parsed.get("assetType", "vfx")
    stats = parsed.get("stats", {})

    # 1. Common integrity checks
    ver = int(parsed.get("version", 0))
    if ver != 800:
        issues.append(
            _issue(
                "MDX_VERSION_INVALID",
                "error",
                "integrity",
                "VERS",
                f"MDX 版本为 {ver}，War3 1.27a 仅支持 800",
                "重新以 MDX800 导出模型",
            )
        )

    for berr in parsed.get("boundsErrors", []):
        issues.append(
            _issue(
                "GEOS_INDEX_OUT_OF_BOUNDS",
                "error",
                "integrity",
                "GEOS",
                berr,
                "修正几何体索引/矩阵组/材质引用，避免 War3 1.27a 闪退",
            )
        )

    seqs = parsed.get("seqs", [])
    if not seqs:
        issues.append(
            _issue(
                "SEQ_EMPTY_OR_INVALID",
                "error",
                "integrity",
                "SEQS",
                "模型缺少任何动画序列 (SEQS)",
                "至少添加 Stand 或 Birth 序列",
            )
        )
    else:
        for sq in seqs:
            if int(sq.get("end", 0)) <= int(sq.get("start", 0)):
                issues.append(
                    _issue(
                        "SEQ_EMPTY_OR_INVALID",
                        "error",
                        "integrity",
                        f"SEQ:{sq.get('name', '?')}",
                        f"序列 {sq.get('name')} 区间非法 [{sq.get('start')}, {sq.get('end')}]",
                        "确保 end > start",
                    )
                )

    bounds_rad = float(parsed.get("model", {}).get("boundsRadius", 0.0))
    if bounds_rad <= 1.0:
        issues.append(
            _issue(
                "BOUNDS_EXTENT_INVALID",
                "warning",
                "integrity",
                "MODL",
                f"模型 boundsRadius={bounds_rad:.2f} 过小，屏幕边缘容易提前剔除闪隐",
                "建议设置 boundsRadius >= 120（或按几何包围球自动计算）",
            )
        )

    # Textures check + cache pixel analytics
    tex_stats_by_id: Dict[int, Dict[str, Any]] = {}
    textures = parsed.get("textures", [])
    for tex in textures:
        tid = int(tex["id"])
        tpath = tex.get("path", "")
        repl_id = int(tex.get("replaceableId", 0))
        if not tpath and repl_id in (1, 2):
            tex_stats_by_id[tid] = blp_cache.analyze_texture("", replaceable_id=repl_id)
            continue
        tstat = blp_cache.analyze_texture(tpath, replaceable_id=repl_id)
        tex_stats_by_id[tid] = tstat
        if not tstat["isReal"] or not tstat["validBlp1"]:
            code, hint = {
                "external": ("TEX_EXTERNAL", "用 --mpq-dir 挂载原生贴图，核实外部依赖后再导入"),
                "unsupported": ("TEX_UNSUPPORTED", "转换为兼容 1.27a 的 BLP1 编码并复核透明通道"),
                "missing": ("TEX_MISSING", "核对模型内相对路径和所选来源的贴图目录"),
                "corrupt": ("TEX_CORRUPT", "重新导出贴图，检查 BLP1 文件头和 mip0 数据"),
            }.get(tstat.get("status"), ("TEX_NOT_BLP1", "导入地图前将图片转换为 BLP1"))
            issues.append(
                _issue(
                    code,
                    "error",
                    "integrity",
                    f"TEX[{tid}]",
                    f"{tpath or '(empty)'} · {tstat.get('detail') or '贴图不是有效的 BLP1'}",
                    hint,
                )
            )

    # Map geosetId -> geoa, materialId -> material
    geoa_by_gid: Dict[int, Dict[str, Any]] = {
        int(ga["geosetId"]): ga for ga in parsed.get("geosetAnims", [])
    }
    materials = parsed.get("materials", [])
    tex_anims = parsed.get("texAnims", [])

    # 2. Material / DX9 VFX checks
    checked_txan_tex: set = set()
    checked_premult_tex: set = set()
    for mat in materials:
        mid = int(mat["id"])
        for lyr in mat.get("layers", []):
            lidx = int(lyr["index"])
            fm = int(lyr["filterMode"])
            tid = int(lyr["textureId"])
            tva_id = int(lyr["tvertexAnimId"])

            if fm == 3:
                issues.append(
                    _issue(
                        "MTLS_ADDITIVE_DARKENING",
                        "error" if strict_vfx else "warning",
                        "dx9_vfx",
                        f"MTLS[{mid}].L{lidx}",
                        "MTLS 使用 FilterMode=3 (Additive)，War3 1.27a DX9 执行 SRC_COLOR*SRC_COLOR 会压暗 70%～85% 并忽略 Alpha 淡出",
                        "将发光材质层改为 FilterMode=4 (AddAlpha / SRC_ALPHA, ONE)",
                    )
                )

            # Straight-alpha check on AddAlpha (4): premultiplied soft fringes square falloff (alpha^2)
            if fm == 4 and tid in tex_stats_by_id and tid not in checked_premult_tex:
                tst = tex_stats_by_id[tid]
                if tst.get("isReal") and tst.get("isPremultAlpha"):
                    checked_premult_tex.add(tid)
                    tpath = textures[tid]["path"] if 0 <= tid < len(textures) else f"TEX[{tid}]"
                    issues.append(
                        _issue(
                            "ADDALPHA_PREMULT_FALLOFF",
                            "info",
                            "dx9_vfx",
                            f"MTLS[{mid}].L{lidx} ({Path(tpath).name})",
                            "AddAlpha (4) 贴图半透明边缘呈预乘衰减，DX9 SRC_ALPHA, ONE 下会产生 alpha^2 压暗并削弱柔光外圈",
                            "发光/泛光/星芒贴图建议改为直通白/高饱和 RGB + 独立 Alpha 通道（避免 premultiply_additive）",
                        )
                    )

            # TXAN U-axis seamless check
            if 0 <= tva_id < len(tex_anims) and _txan_scrolls_u(tex_anims[tva_id]):
                if tid in tex_stats_by_id and (tid, tva_id) not in checked_txan_tex:
                    checked_txan_tex.add((tid, tva_id))
                    tst = tex_stats_by_id[tid]
                    tpath = textures[tid]["path"] if 0 <= tid < len(textures) else f"TEX[{tid}]"
                    if tst["isReal"] and (
                        tst["uSeamDiff"] > 0.22
                        or (tst["uMidMean"] > 0.08 and tst["uEdgeRatio"] < 0.28)
                    ):
                        issues.append(
                            _issue(
                                "TXAN_U_SEAM_GAP",
                                "warning",
                                "dx9_vfx",
                                f"MTLS[{mid}].L{lidx} ({Path(tpath).name})",
                                f"滚动贴图 U 轴存在首尾暗带/接缝 (uSeamDiff={tst['uSeamDiff']:.2f}, uEdgeRatio={tst['uEdgeRatio']:.2f})",
                                "移除 U 轴首尾渐隐 u_fade 并保持 U=0 与 U=1 周期无缝",
                            )
                        )

    # Geoset tint & white blowout checks
    untinted_white_glow_geos = 0
    total_glow_geos = 0
    for gs in parsed.get("geosets", []):
        gid = int(gs["id"])
        mid = int(gs["materialId"])
        if not (0 <= mid < len(materials)):
            continue
        mat = materials[mid]
        ga = geoa_by_gid.get(gid)
        has_tint = bool(ga and (ga.get("kgac") or _is_non_white(ga.get("color", [1, 1, 1]))))
        if has_tint and not mat.get("constantColor"):
            issues.append(
                _issue(
                    "GEOA_MISSING_CONSTANT_COLOR",
                    "warning",
                    "dx9_vfx",
                    f"GEOS[{gid}]/MTLS[{mid}]",
                    "GEOA 设置了颜色染色但关联材质未开启 ConstantColor (0x1)，War3 1.27a 会忽略染色",
                    "在材质标志中开启 ConstantColor",
                )
            )
        for lyr in mat.get("layers", []):
            if int(lyr["filterMode"]) in (3, 4):
                total_glow_geos += 1
                tst = tex_stats_by_id.get(int(lyr["textureId"]))
                if tst and tst.get("isNearWhite") and not has_tint:
                    untinted_white_glow_geos += 1

    if total_glow_geos > 0 and untinted_white_glow_geos == total_glow_geos and asset_type == "vfx":
        issues.append(
            _issue(
                "WHITE_BLOWOUT_RISK",
                "warning",
                "dx9_vfx",
                "GEOS/GEOA",
                f"全部 {total_glow_geos} 个发光几何层均使用近纯白贴图且无 GEOA 染色，实机易过曝成纯白",
                "在 GEOA 写入高饱和颜色或在 BLP 贴图内烤入色彩梯度",
            )
        )

    # Ribbon white blowout check
    for ridx, rb in enumerate(parsed.get("ribbons", [])):
        mid = int(rb.get("materialId", -1))
        if not (0 <= mid < len(materials)):
            continue
        has_rib_tint = bool(rb.get("tracks", {}).get("KRCO") or _is_non_white(rb.get("color", [1, 1, 1])))
        for lyr in materials[mid].get("layers", []):
            if int(lyr["filterMode"]) in (3, 4):
                tst = tex_stats_by_id.get(int(lyr["textureId"]))
                if tst and tst.get("isNearWhite") and not has_rib_tint:
                    issues.append(
                        _issue(
                            "WHITE_BLOWOUT_RISK",
                            "warning",
                            "dx9_vfx",
                            f"RIBB[{ridx}]:{rb.get('name', '')}",
                            "丝带使用纯白贴图且 RIBB Color 为 (1,1,1)，实机易发白过曝",
                            "给 RIBB 写入主题色或使用带色贴图",
                        )
                    )

    # Particle budget & Tail length check
    est_peak_particles = 0.0
    for eidx, em in enumerate(parsed.get("emitters", [])):
        rate = _emitter_peak_rate(em)
        life = max(0.0, float(em.get("lifespan", 0.0)))
        if em.get("squirt"):
            est_peak_particles += rate
        else:
            est_peak_particles += rate * life
        if int(em.get("headOrTail", 0)) in (1, 2) and 0.0 < float(em.get("tailLength", 0.0)) < 0.15:
            issues.append(
                _issue(
                    "PRE2_SHORT_TAIL",
                    "info",
                    "dx9_vfx",
                    f"PRE2[{eidx}]:{em.get('name', '')}",
                    f"Tail 粒子 tailLength={float(em.get('tailLength', 0.0)):.3f}s 偏短，实机 War3 易缩成小圆点",
                    "建议将 Tail 拖尾时长设为 0.20～0.45s（高速火花可到 0.6～1.0s）",
                )
            )
    if est_peak_particles > 180.0:
        issues.append(
            _issue(
                "PRE2_EXCESSIVE_RATE",
                "warning",
                "dx9_vfx",
                "PRE2",
                f"估算同屏峰值粒子数约 {int(round(est_peak_particles))} (>180)，多人混战可能掉帧",
                "适当降低 EmissionRate 或缩短 Lifespan",
            )
        )

    # 3. Hero / Prop / Portrait structural checks
    tris = int(stats.get("triangles", 0))
    fsize = int(parsed.get("fileSize", 0))
    seq_names_lower = [str(s["name"]).lower() for s in seqs]
    atch_names_lower = [str(a["name"]).lower() for a in parsed.get("attachments", [])]

    if asset_type == "hero":
        if tris > 12000:
            issues.append(
                _issue(
                    "HERO_TRI_BUDGET",
                    "error",
                    "hero",
                    "GEOS",
                    f"英雄三角面数 {tris} 严重超标 (>12000)",
                    "减面至 4,500～6,500 三角面以保证多人同屏流畅",
                )
            )
        elif tris > 6500:
            issues.append(
                _issue(
                    "HERO_TRI_BUDGET",
                    "warning",
                    "hero",
                    "GEOS",
                    f"英雄三角面数 {tris} 超出推荐预算 (6500)",
                    "建议控制在 4,500～6,500 三角面",
                )
            )
        if fsize > 280 * 1024:
            issues.append(
                _issue(
                    "HERO_SIZE_BUDGET",
                    "warning",
                    "hero",
                    "FILE",
                    f"英雄模型体积 {fsize / 1024:.1f} KB 超出推荐预算 (280 KB)",
                    "优化关键帧采样密度或网格面数",
                )
            )

        missing_req_seqs = [
            p for p in REQUIRED_HERO_SEQ_PREFIXES if not any(sn.startswith(p) for sn in seq_names_lower)
        ]
        if missing_req_seqs:
            issues.append(
                _issue(
                    "HERO_REQUIRED_SEQS",
                    "warning",
                    "hero",
                    "SEQS",
                    f"缺少英雄必备动作序列: {', '.join(missing_req_seqs)}",
                    "补齐 Stand / Walk / Attack / Spell / Death 基础动作",
                )
            )
        for rec in RECOMMENDED_HERO_SEQ_PREFIXES:
            opts = rec.split("|")
            if not any(any(sn.startswith(o) for o in opts) for sn in seq_names_lower):
                issues.append(
                    _issue(
                        "HERO_RECOMMENDED_SEQ",
                        "info",
                        "hero",
                        "SEQS",
                        f"建议补齐英雄扩展动作: {rec}",
                        "持续施法大招建议包含 Spell Channel，死亡回收包含 Decay/Dissipate",
                    )
                )

        missing_atch = [
            a for a in REQUIRED_HERO_ATCH if not any(a in an for an in atch_names_lower)
        ]
        if missing_atch:
            issues.append(
                _issue(
                    "HERO_REQUIRED_ATCH",
                    "warning",
                    "hero",
                    "ATCH",
                    f"缺少英雄必备挂点: {', '.join(missing_atch)}",
                    "补齐 Origin / Chest / Overhead / Head / Weapon Ref 挂点",
                )
            )

        if not parsed.get("collisions"):
            issues.append(
                _issue(
                    "HERO_MISSING_CLID",
                    "error",
                    "hero",
                    "CLID",
                    "英雄缺少 CLID 碰撞体，实机内将无法鼠标点选/框选",
                    "导出至少一个 CLID 碰撞圆柱或碰撞球",
                )
            )

        # Check matching *_Portrait.mdx or embedded CAMS
        has_cams = bool(parsed.get("cameras"))
        has_portrait_file = False
        if resource_root is not None and source:
            src_p = resource_root / source
            cand = src_p.with_name(src_p.stem + "_Portrait.mdx")
            has_portrait_file = cand.is_file()
        if not has_cams and not has_portrait_file:
            issues.append(
                _issue(
                    "HERO_MISSING_PORTRAIT",
                    "warning",
                    "hero",
                    "CAMS",
                    "英雄既无同名 *_Portrait.mdx 也无内嵌 CAMS 头像相机",
                    "生成独立 *_Portrait.mdx 并在其中写入 CAMS 特写相机",
                )
            )

    elif asset_type == "prop":
        if not parsed.get("collisions"):
            issues.append(
                _issue(
                    "HERO_MISSING_CLID",
                    "error",
                    "hero",
                    "CLID",
                    "交互场景模型缺少 CLID 碰撞体，实机可能无法点击交互",
                    "添加 CLID 碰撞体",
                )
            )

    elif asset_type == "portrait":
        cams = parsed.get("cameras", [])
        if not cams:
            issues.append(
                _issue(
                    "PORTRAIT_MISSING_CAMS",
                    "error",
                    "portrait",
                    "CAMS",
                    "3D 头像模型缺少 CAMS 相机块，War3 头像框将显示异常",
                    "在 *_Portrait.mdx 中写入 CAMS 特写相机",
                )
            )
        else:
            gmin = stats.get("geomMin", [0, 0, 0])
            gmax = stats.get("geomMax", [0, 0, 0])
            pad = max(40.0, float(stats.get("zSpan", 0.0)) * 0.6)
            for ci, cam in enumerate(cams):
                if cam["nearClip"] <= 0 or cam["nearClip"] >= cam["farClip"] or cam["fov"] <= 0.05:
                    issues.append(
                        _issue(
                            "PORTRAIT_CAMS_MISALIGNED",
                            "warning",
                            "portrait",
                            f"CAMS[{ci}]",
                            f"相机裁剪面或 FOV 异常 (fov={cam['fovDeg']:.1f}°, near={cam['nearClip']}, far={cam['farClip']})",
                            "设置合理 FOV(25°~60°) 与 0 < near < far",
                        )
                    )
                tx, ty, tz = cam["target"]
                if (
                    tx < gmin[0] - pad
                    or tx > gmax[0] + pad
                    or ty < gmin[1] - pad
                    or ty > gmax[1] + pad
                    or tz < gmin[2] - pad
                    or tz > gmax[2] + pad
                ):
                    issues.append(
                        _issue(
                            "PORTRAIT_CAMS_MISALIGNED",
                            "warning",
                            "portrait",
                            f"CAMS[{ci}]",
                            f"相机目标点 ({tx:.1f},{ty:.1f},{tz:.1f}) 明显偏离模型包围盒",
                            "将 CAMS target 对准角色头部/胸口位置",
                        )
                    )

    err_cnt = sum(1 for x in issues if x["severity"] == "error")
    warn_cnt = sum(1 for x in issues if x["severity"] == "warning")
    info_cnt = sum(1 for x in issues if x["severity"] == "info")

    return {
        "sourcePath": source,
        "assetType": asset_type,
        "errors": err_cnt,
        "warnings": warn_cnt,
        "infos": info_cnt,
        "estPeakParticles": round(est_peak_particles, 1),
        "issues": issues,
        "textureAnalytics": {str(k): v for k, v in tex_stats_by_id.items()},
    }


def audit_directory(
    resource_root: Path,
    *,
    strict_vfx: bool = False,
    subdir: str = "",
    mpq_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    blp_cache = BlpCache(resource_root, mpq_dir=mpq_dir)
    scan_root = (resource_root / subdir) if subdir else resource_root
    mdxs = sorted(scan_root.rglob("*.mdx"))
    reports: List[Dict[str, Any]] = []
    total_errors = 0
    total_warnings = 0
    fm3_files: List[str] = []

    for p in mdxs:
        rel = p.relative_to(resource_root).as_posix()
        try:
            parsed = parse_mdx_file(p, resource_root)
            rep = audit_parsed_model(
                parsed,
                blp_cache,
                strict_vfx=strict_vfx,
                resource_root=resource_root,
            )
        except MdxParseError as exc:
            rep = {
                "sourcePath": rel,
                "assetType": "unknown",
                "errors": 1,
                "warnings": 0,
                "infos": 0,
                "estPeakParticles": 0.0,
                "issues": [
                    _issue("MDX_PARSE_ERROR", "error", "integrity", "FILE", str(exc), "检查 MDX 二进制格式")
                ],
                "textureAnalytics": {},
            }
        total_errors += rep["errors"]
        total_warnings += rep["warnings"]
        if any(i["code"] == "MTLS_ADDITIVE_DARKENING" for i in rep["issues"]):
            fm3_files.append(rel)
        reports.append(rep)

    return {
        "totalModels": len(reports),
        "totalErrors": total_errors,
        "totalWarnings": total_warnings,
        "additiveDarkeningCount": len(fm3_files),
        "additiveDarkeningFiles": fm3_files,
        "reports": reports,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Audit War3 MDX800 VFX & Hero models")
    parser.add_argument("--resource-dir", default=str(Path(__file__).resolve().parents[2] / "map" / "resource"))
    parser.add_argument("--dir", default="", help="Relative subdirectory inside map/resource to audit")
    parser.add_argument("--model", default="", help="Single relative .mdx path inside map/resource")
    parser.add_argument("--strict-vfx", action="store_true", help="Promote FilterMode=3 Additive warnings to errors")
    parser.add_argument("--json", action="store_true", help="Print full JSON report")
    args = parser.parse_args(argv)

    root = Path(args.resource_dir).resolve()
    if args.model:
        blp_cache = BlpCache(root)
        parsed = parse_mdx_file(root / args.model, root)
        rep = audit_parsed_model(parsed, blp_cache, strict_vfx=args.strict_vfx, resource_root=root)
        if args.json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print(f"[audit] {rep['sourcePath']} ({rep['assetType']}) errors={rep['errors']} warnings={rep['warnings']}")
            for it in rep["issues"]:
                print(f"  [{it['severity'].upper()}] {it['code']} @ {it['target']}: {it['message']}")
        return 1 if rep["errors"] > 0 else 0

    summary = audit_directory(root, strict_vfx=args.strict_vfx, subdir=args.dir)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(
            f"[vfx_audit] models={summary['totalModels']} errors={summary['totalErrors']} "
            f"warnings={summary['totalWarnings']} legacyFilterMode3={summary['additiveDarkeningCount']}"
        )
        for rep in summary["reports"]:
            if rep["errors"] > 0 or rep["warnings"] > 0:
                codes = sorted({it["code"] for it in rep["issues"] if it["severity"] != "info"})
                print(f"  {rep['sourcePath']:52s} ({rep['assetType']:8s}) err={rep['errors']} warn={rep['warnings']} {','.join(codes)}")
    return 1 if summary["totalErrors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
