"""Python client & 5-rule KKWE engineering auditor for Live-Lua skill choreography replays."""
from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from typing import Any, Dict, List, Optional, Tuple

STUDIO_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDIO_DIR.parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

if str(REPO_ROOT / "docs/py") not in sys.path:
    sys.path.append(str(REPO_ROOT / "docs/py"))

from mdx_parser import parse_mdx_file  # noqa: E402


def find_lua_binary() -> str:
    for cand in ("lua", "lua5.4", "lua5.3", "lua54", "lua53"):
        hit = shutil.which(cand)
        if hit:
            return hit
    w2l_lua = REPO_ROOT / "tools" / "w3x2lni" / "bin" / "w3x2lni-lua.exe"
    if w2l_lua.is_file():
        return str(w2l_lua)
    raise FileNotFoundError("Lua interpreter not found in PATH")


def _issue(code: str, severity: str, target: str, message: str, suggestion: str = "") -> Dict[str, Any]:
    return {
        "code": code,
        "severity": severity,
        "category": "skill_replay",
        "target": target,
        "message": message,
        "suggestion": suggestion,
    }


def _check_transform_op_order(batch: Dict[str, Any]) -> Optional[str]:
    """Validate KKWE left-multiply C33Matrix call order:
    - Initial Effect.create: [Size(1.0) ->] Scale -> RotY -> RotZ
    - Subsequent Effect.setTransform: Reset -> [Size(1.0) ->] Scale -> RotY -> RotZ
    """
    ops: List[str] = batch.get("ops") or []
    if not ops:
        return None
    is_create = bool(batch.get("isCreate"))
    idx_reset = next((i for i, o in enumerate(ops) if o == "Reset"), -1)
    idx_scale = next((i for i, o in enumerate(ops) if o == "Scale"), -1)
    idx_roty = next((i for i, o in enumerate(ops) if o == "RotY"), -1)
    idx_rotz = next((i for i, o in enumerate(ops) if o == "RotZ"), -1)

    if not is_create and (idx_scale >= 0 or idx_roty >= 0) and idx_reset != 0:
        return f"非首次变换未以 EXEffectMatReset 开头: {' -> '.join(ops)}"
    if idx_scale >= 0 and idx_roty >= 0 and idx_scale > idx_roty:
        return f"Scale 晚于 RotateY: {' -> '.join(ops)}"
    if idx_roty >= 0 and idx_rotz >= 0 and idx_roty > idx_rotz:
        return f"RotateY 晚于 RotateZ（360° 俯仰会偏飞）: {' -> '.join(ops)}"
    if idx_scale >= 0 and idx_rotz >= 0 and idx_scale > idx_rotz:
        return f"Scale 晚于 RotateZ: {' -> '.join(ops)}"
    if idx_scale >= 0:
        # When non-uniform MatScale is used, any Size call must be 1.00 before Scale
        for i, o in enumerate(ops):
            if o.startswith("Size:"):
                val = float(o.split(":", 1)[1])
                if abs(val - 1.0) > 1e-2:
                    return f"非等比 MatScale 同时叠加非 1.0 EXSetEffectSize ({o})"
                if i > idx_scale:
                    return f"EXSetEffectSize 位于 MatScale 之后: {' -> '.join(ops)}"
    return None


def _resolve_model_x_length(model_path: str, resource_dir: Path, cache: Dict[str, float]) -> float:
    norm = (model_path or "").replace("\\", "/").lstrip("/")
    if norm in cache:
        return cache[norm]
    full = resource_dir / norm
    length = 760.0
    if full.is_file():
        try:
            parsed = parse_mdx_file(full, resource_dir)
            mx = float(parsed["stats"]["geomMax"][0])
            if mx > 10.0:
                length = mx
        except Exception:
            pass
    cache[norm] = length
    return length


def audit_skill_replay(
    recording: Dict[str, Any],
    resource_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run all 5 KKWE Skill Choreography red-line audits and compute 3D beam aim telemetry."""
    res_dir = Path(resource_dir) if resource_dir else (REPO_ROOT / "map" / "resource")
    issues: List[Dict[str, Any]] = []
    tel = recording.get("telemetry", {})
    frames: List[Dict[str, Any]] = recording.get("frames", [])

    # Lua runtime errors
    for err in recording.get("errors", []):
        issues.append(_issue("SKILL_LUA_ERROR", "error", "LuaSandbox", str(err), "修复技能或特效脚本运行期报错"))

    # Rule 1: SKILL_EFFECT_HANDLE_LEAK
    leaks = tel.get("leakedEffects", [])
    if leaks:
        sample = ", ".join(f"#{x['id']}:{Path(x['modelPath']).name}" for x in leaks[:4])
        issues.append(
            _issue(
                "SKILL_EFFECT_HANDLE_LEAK",
                "error",
                f"{len(leaks)} handles",
                f"技能结束宽限期后仍有 {len(leaks)} 个持久特效未销毁: {sample}",
                "检查定时器取消、结束/死亡/切房回调中是否全部调用 Bridge.Effect.destroy",
            )
        )

    # Rule 2: SKILL_BEAM_AIM_DRIFT (matrix call order + 3D pitched beam tip error vs paired impactFx)
    order_errors: List[str] = []
    for batch in tel.get("transformBatches", []):
        msg = _check_transform_op_order(batch)
        if msg:
            order_errors.append(f"t={batch.get('t')}s fx#{batch.get('fxId')} {msg}")
    if order_errors:
        issues.append(
            _issue(
                "SKILL_BEAM_AIM_DRIFT",
                "error",
                "MatrixOrder",
                f"发现 {len(order_errors)} 处 3D 变换矩阵调用顺序违规: {order_errors[0]}",
                "严格遵循 [Reset ->] Size(1.0) -> MatScale -> RotateY(+pitch) -> RotateZ(yaw)",
            )
        )

    xlen_cache: Dict[str, float] = {}
    beam_samples = 0
    max_tip_err = 0.0
    sum_tip_err = 0.0
    worst_t = 0.0
    worst_model = ""
    per_frame_aim_lines: List[List[Dict[str, Any]]] = []
    pitched_active_sec = 0.0
    dt = float(recording.get("dt", 0.05))

    for fr in frames:
        aim_lines: List[Dict[str, Any]] = []
        fxs = fr.get("effects", [])
        impacts = [e for e in fxs if "impact" in str(e.get("modelPath", "")).lower()]
        for e in fxs:
            # A free projectile can turn before it reaches a target. Its full matrix
            # is checked above, but it has no beam endpoint to hold between hits.
            if e.get("pitchDeg") is None or (
                (e.get("groundPlane") or e.get("movingProjectile")) and e.get("pathEnd") is None
            ):
                continue
            # One-shot ground paths and chained hits have their own endpoints.
            # A pitched transform alone does not make a path a channel.
            path_end = e.get("pathEnd")
            if path_end is None:
                pitched_active_sec += dt
            m = e.get("mat4")
            if not m or len(m) != 16:
                continue
            base_len = _resolve_model_x_length(e.get("modelPath", ""), res_dir, xlen_cache)
            # Column-major M * [base_len, 0, 0, 1]^T
            tip_x = m[0] * base_len + m[12]
            tip_y = m[1] * base_len + m[13]
            tip_z = m[2] * base_len + m[14]

            # Pair with dynamic impactFx on this frame (or fall back to nearest dummy if single-dummy)
            pair_pt: Optional[Tuple[float, float, float]] = None
            if path_end is not None:
                pair_pt = tuple(map(float, path_end))
            elif impacts:
                best_imp = min(
                    impacts,
                    key=lambda im: (im["x"] - tip_x) ** 2 + (im["y"] - tip_y) ** 2 + (im["z"] - tip_z) ** 2,
                )
                pair_pt = (float(best_imp["x"]), float(best_imp["y"]), float(best_imp["z"]))
            else:
                dummies = [u for u in fr.get("units", []) if u.get("role") == "dummy"]
                if len(dummies) == 1:
                    d0 = dummies[0]
                    pair_pt = (float(d0["x"]), float(d0["y"]), float(d0.get("terrainZ", 0.0)) + 16.0)

            if pair_pt is not None:
                err = math.sqrt(
                    (tip_x - pair_pt[0]) ** 2 + (tip_y - pair_pt[1]) ** 2 + (tip_z - pair_pt[2]) ** 2
                )
                beam_samples += 1
                sum_tip_err += err
                if err > max_tip_err:
                    max_tip_err = err
                    worst_t = float(fr.get("t", 0.0))
                    worst_model = str(e.get("modelPath", ""))
                aim_lines.append(
                    {
                        "fxId": e["id"],
                        "origin": [round(float(e["x"]), 1), round(float(e["y"]), 1), round(float(e["z"]), 1)],
                        "tip": [round(tip_x, 1), round(tip_y, 1), round(tip_z, 1)],
                        "target": [round(pair_pt[0], 1), round(pair_pt[1], 1), round(pair_pt[2], 1)],
                        "err": round(err, 2),
                    }
                )
        per_frame_aim_lines.append(aim_lines)

    if beam_samples > 0 and max_tip_err > 35.0:
        issues.append(
            _issue(
                "SKILL_BEAM_AIM_DRIFT",
                "error",
                Path(worst_model).name or "Beam3D",
                f"3D 俯仰光束末端与配对落点最大 3D 误差达 {max_tip_err:.1f}u (>35u, t={worst_t:.2f}s)",
                "核对 BEAM_BASE_LEN 常量、getTerrainZ 补正及 RotateY(+pitch)->RotateZ(yaw) 顺序",
            )
        )

    # Rule 3: SKILL_ANCL_ANIM_DROP (for flying / sustained channel skills > 0.35s)
    fly_frames = sum(
        1 for fr in frames for u in fr.get("units", []) if u.get("role") == "caster" and float(u.get("flyHeight", 0)) > 10.0
    )
    channel_dur = max(pitched_active_sec, fly_frames * dt)
    if channel_dur > 0.35:
        keep_alives = [
            ev
            for ev in tel.get("animEvents", [])
            if ev.get("role") == "caster"
            and float(ev.get("t", 0)) >= 0.18
            and ("channel" in str(ev.get("anim", "")).lower() or "spell" in str(ev.get("anim", "")).lower())
        ]
        if not keep_alives:
            issues.append(
                _issue(
                    "SKILL_ANCL_ANIM_DROP",
                    "warning",
                    "ANclAnim",
                    f"持续引导/飞空时长 {channel_dur:.2f}s，但 0.18s 后未检测到动画保活调用",
                    "在 0.20s 及后续周期调用 Bridge.Unit.setAnimation(unit, 'spell channel') 防止 ANcl 后摇打断姿态",
                )
            )

    # Rule 4: SKILL_SETUNITPOS_SWALLOW
    swallows = tel.get("setUnitPosSwallows", [])
    if swallows:
        issues.append(
            _issue(
                "SKILL_SETUNITPOS_SWALLOW",
                "error",
                "CasterPos",
                f"在施法同步回调内对施法者调用了 {len(swallows)} 次 SetUnitPosition (Bridge.Unit.setXY)，实机会吞掉 ANcl 原生冷却",
                "改用 Bridge.Unit.setXYKeepOrder (SetUnitX/Y)",
            )
        )

    # Rule 5: SKILL_DEDUP_COLLISION
    dedups = tel.get("dedupCollisions", [])
    if dedups:
        sample_m = sorted({Path(d["modelPath"]).name for d in dedups})
        issues.append(
            _issue(
                "SKILL_DEDUP_COLLISION",
                "warning",
                f"{len(dedups)} dropped",
                f"0.10s 同 128u 空间格内触发 {len(dedups)} 次非 core 特效去重丢弃 ({', '.join(sample_m[:3])})",
                "对核心组合特效在 Bridge.Effect.timed(..., { core = true }) 中显式绕过空间去重",
            )
        )

    err_cnt = sum(1 for x in issues if x["severity"] == "error")
    warn_cnt = sum(1 for x in issues if x["severity"] == "warning")

    return {
        "errors": err_cnt,
        "warnings": warn_cnt,
        "issues": issues,
        "beamMetrics": {
            "samples": beam_samples,
            "maxTipErr": round(max_tip_err, 2),
            "meanTipErr": round(sum_tip_err / beam_samples, 2) if beam_samples else 0.0,
            "worstT": round(worst_t, 2),
        },
        "aimLinesPerFrame": per_frame_aim_lines,
    }


class SkillReplayClient:
    """Thread-safe persistent Lua subprocess client for Live-Lua skill recording & auditing."""

    def __init__(self, resource_dir: Optional[Path] = None) -> None:
        self.resource_dir = Path(resource_dir).resolve() if resource_dir else (REPO_ROOT / "map" / "resource")
        self.lua_bin = find_lua_binary()
        self.script = STUDIO_DIR / "lua_vfx_sandbox.lua"
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None

    def _ensure_proc_locked(self) -> subprocess.Popen:
        if self._proc is None or self._proc.poll() is not None:
            self._kill_locked()
            self._proc = subprocess.Popen(
                [self.lua_bin, str(self.script)],
                cwd=str(REPO_ROOT),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
        return self._proc

    def _kill_locked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                if proc.stdin:
                    proc.stdin.close()
            except Exception:
                pass
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
            try:
                if proc.stderr:
                    proc.stderr.close()
            except Exception:
                pass
            try:
                proc.terminate()
                proc.wait(timeout=1.0)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass

    def _call_locked(self, req: Dict[str, Any]) -> Dict[str, Any]:
        proc = self._ensure_proc_locked()
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        if not line:
            err_txt = proc.stderr.read() if proc.stderr else ""
            self._kill_locked()
            raise RuntimeError(f"lua_vfx_sandbox exited unexpectedly: {err_txt.strip()}")
        resp = json.loads(line)
        if not resp.get("ok"):
            raise RuntimeError(str(resp.get("error", "sandbox error")))
        return resp

    def list_skills(self) -> Dict[str, Any]:
        with self._lock:
            return self._call_locked({"cmd": "list_skills"})

    def _native_fields(self, hero_id):
        # Isolated fitting archives contain only resources. Use the map's object
        # data in that case, just as the replay uses the map's Lua skill config.
        from add_astral_maiden_obj import parse_w3u, W3U_PATH
        local = self.resource_dir.parent / "map/war3map.w3u"
        _, tables = parse_w3u((local if local.is_file() else W3U_PATH).read_bytes())
        keys = {"usca","ucpt","udp1","ua1m","ua1z","uma1","ulpz"}
        return {key: round(value,6) if isinstance(value,float) else value
                for row in tables[1] if row["cust"] == hero_id
                for key,_,value,_ in row["mods"] if key in keys}

    def record_skill(
        self,
        hero_id: str,
        slot: str,
        *,
        target_x: float = 480.0,
        target_y: float = 220.0,
        terrain_mode: str = "flat",
        dummy_mode: str = "single",
        duration: Optional[float] = None,
        dt: float = 0.05,
        dragon_start: bool = False,
        direct_ai: bool = False,
    ) -> Dict[str, Any]:
        if dragon_start and hero_id != "H005":
            raise ValueError("Only H005 can start in dragon form")
        req: Dict[str, Any] = {
            "cmd": "record_skill",
            "native": self._native_fields("H006" if dragon_start else hero_id),
            "dragonStart": dragon_start,
            "directAI": direct_ai,
            "heroId": hero_id,
            "slot": slot.lower(),
            "targetX": float(target_x),
            "targetY": float(target_y),
            "terrainMode": terrain_mode,
            "dummyMode": dummy_mode,
            "dt": float(dt),
        }
        if duration is not None:
            req["duration"] = float(duration)
        with self._lock:
            rec = self._call_locked(req)
        audit = audit_skill_replay(rec, self.resource_dir)
        rec["audit"] = {
            "errors": audit["errors"],
            "warnings": audit["warnings"],
            "issues": audit["issues"],
            "beamMetrics": audit["beamMetrics"],
        }
        # Attach per-frame aim lines directly onto frames for WebGL2 & storyboard rendering
        aim_per = audit["aimLinesPerFrame"]
        for i, fr in enumerate(rec.get("frames", [])):
            fr["aimLines"] = aim_per[i] if i < len(aim_per) else []
        return rec

    def close(self) -> None:
        with self._lock:
            self._kill_locked()
