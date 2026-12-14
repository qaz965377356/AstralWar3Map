"""Persistent Lua damage sandbox subprocess client (JSON-line RPC)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SANDBOX_LUA = Path(__file__).resolve().parent / "lua_damage_sandbox.lua"

WATCH_GLOBS = (
    "scripts/config/*.lua",
    "scripts/core/damage_pipeline.lua",
    "scripts/core/element_system.lua",
    "scripts/core/attr_manager.lua",
    "scripts/core/buff_manager.lua",
    "scripts/modules/spire_skills.lua",
    "scripts/modules/spire_wave_skills.lua",
    "scripts/modules/spire_tactics.lua",
    "scripts/modules/spire_synergy.lua",
    "scripts/modules/spire_equip.lua",
    "scripts/modes/astral_spire.lua",
    "tools/damage_calc/lua_damage_sandbox.lua",
)


def resolve_lua_bin() -> str:
    env_lua = os.environ.get("LUA")
    if env_lua:
        hit = shutil.which(env_lua) or (env_lua if Path(env_lua).is_file() else None)
        if hit:
            return hit
    for cand in ("lua", "lua5.4", "lua5.3", "lua54", "lua53"):
        hit = shutil.which(cand)
        if hit:
            return hit
    w2l_lua = REPO_ROOT / "tools" / "w3x2lni" / "bin" / "w3x2lni-lua.exe"
    if w2l_lua.is_file():
        return str(w2l_lua)
    raise RuntimeError("Cannot locate lua interpreter (set LUA env var if needed)")


class DamageSandboxClient:
    """Thread-safe JSON-line RPC client managing tools/damage_calc/lua_damage_sandbox.lua."""

    def __init__(self, repo_root: Optional[Path] = None) -> None:
        self.repo_root = Path(repo_root) if repo_root else REPO_ROOT
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._last_loaded_mtime = self._scan_watched_mtime()
        self._catalog_cache: Optional[Dict[str, Any]] = None

    def _scan_watched_mtime(self) -> float:
        latest = 0.0
        for pattern in WATCH_GLOBS:
            for p in self.repo_root.glob(pattern):
                if p.is_file():
                    mt = p.stat().st_mtime
                    if mt > latest:
                        latest = mt
        return latest

    def is_stale(self) -> bool:
        return self._scan_watched_mtime() > self._last_loaded_mtime + 1e-6

    def _ensure_started(self) -> subprocess.Popen[str]:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        lua_bin = resolve_lua_bin()
        self._proc = subprocess.Popen(
            [lua_bin, str(SANDBOX_LUA)],
            cwd=str(self.repo_root),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._last_loaded_mtime = self._scan_watched_mtime()
        return self._proc

    def close(self) -> None:
        with self._lock:
            self._kill_locked()

    def _kill_locked(self) -> None:
        if self._proc is not None:
            for pipe in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if pipe is not None:
                    try:
                        pipe.close()
                    except Exception:
                        pass
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2.0)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
            self._proc = None

    def _call_locked(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        if self.is_stale():
            self._kill_locked()
            self._catalog_cache = None
        proc = self._ensure_started()
        assert proc.stdin is not None and proc.stdout is not None
        line = json.dumps(payload, ensure_ascii=False)
        try:
            proc.stdin.write(line + "\n")
            proc.stdin.flush()
            resp_line = proc.stdout.readline()
        except BrokenPipeError:
            self._kill_locked()
            proc = self._ensure_started()
            assert proc.stdin is not None and proc.stdout is not None
            proc.stdin.write(line + "\n")
            proc.stdin.flush()
            resp_line = proc.stdout.readline()

        if not resp_line:
            stderr_txt = proc.stderr.read() if proc.stderr else ""
            self._kill_locked()
            raise RuntimeError(f"Lua damage sandbox terminated unexpectedly: {stderr_txt.strip()}")

        resp = json.loads(resp_line)
        if not resp.get("ok"):
            raise RuntimeError(f"Lua damage sandbox error: {resp.get('error')}")
        return resp

    def ping(self) -> Dict[str, Any]:
        with self._lock:
            return self._call_locked({"action": "ping"})

    def get_catalog(self, force_refresh: bool = False) -> Dict[str, Any]:
        with self._lock:
            if self._catalog_cache is None or force_refresh or self.is_stale():
                resp = self._call_locked({"action": "catalog"})
                self._catalog_cache = resp["catalog"]
            return self._catalog_cache

    def simulate(self, req: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(req)
        payload["action"] = "simulate"
        with self._lock:
            resp = self._call_locked(payload)
            return resp["result"]

    def batch_simulate(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        with self._lock:
            resp = self._call_locked({"action": "batch_simulate", "items": items})
            return resp["results"]
