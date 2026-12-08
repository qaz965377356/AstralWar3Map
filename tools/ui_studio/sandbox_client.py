"""Persistent Lua sandbox subprocess client (JSON-line RPC)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
SANDBOX_LUA = Path(__file__).resolve().parent / "lua_sandbox.lua"

WATCH_GLOBS = (
    "scripts/config/ui_layout_cfg.lua",
    "scripts/ui_core/*.lua",
    "scripts/ui/*.lua",
)


def resolve_lua_bin() -> str:
    lua = shutil.which(os.environ.get("LUA", "lua"))
    if not lua:
        raise RuntimeError("Cannot locate lua interpreter (set LUA env var if needed)")
    return lua


class SandboxClient:
    """Thread-safe JSON-line RPC client managing tools/ui_studio/lua_sandbox.lua."""

    def __init__(self, repo_root: Optional[Path] = None) -> None:
        self.repo_root = Path(repo_root) if repo_root else REPO_ROOT
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._current_scene = "lobby"
        self._current_hero_id: Optional[str] = None
        self._last_loaded_mtime = self._scan_watched_mtime()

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
            stderr_txt = ""
            if proc.stderr:
                try:
                    stderr_txt = proc.stderr.read()
                except Exception:
                    pass
            self._kill_locked()
            raise RuntimeError(f"Lua sandbox exited unexpectedly. stderr={stderr_txt.strip()}")

        data = json.loads(resp_line)
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected sandbox response: {resp_line[:200]}")
        data["stale"] = self.is_stale()
        return data

    def call(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            return self._call_locked(payload)

    def set_scene(
        self,
        scene: str,
        hero_id: Optional[str] = None,
        keep_overrides: bool = False,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            self._current_scene = scene
            self._current_hero_id = hero_id
            req: Dict[str, Any] = {
                "cmd": "set_scene",
                "scene": scene,
                "keepOverrides": keep_overrides,
            }
            if hero_id:
                req["heroId"] = hero_id
            if seed is not None:
                req["seed"] = seed
            return self._call_locked(req)

    def get_snapshot(self) -> Dict[str, Any]:
        return self.call({"cmd": "get_snapshot"})

    def click(self, frame_id: int) -> Dict[str, Any]:
        return self.call({"cmd": "click", "frameId": int(frame_id)})

    def hover(self, frame_id: Optional[int]) -> Dict[str, Any]:
        return self.call({"cmd": "hover", "frameId": int(frame_id) if frame_id is not None else None})

    def set_override(self, name: str, **kwargs: Any) -> Dict[str, Any]:
        req: Dict[str, Any] = {"cmd": "set_override", "name": name}
        for k in ("x", "y", "w", "h", "alpha", "fontSize"):
            if k in kwargs and kwargs[k] is not None:
                req[k] = kwargs[k]
        return self.call(req)

    def clear_override(self, name: str) -> Dict[str, Any]:
        return self.call({"cmd": "clear_override", "name": name})

    def clear_overrides(self) -> Dict[str, Any]:
        return self.call({"cmd": "clear_overrides"})

    def tick(self, dt: float = 0.25) -> Dict[str, Any]:
        return self.call({"cmd": "tick", "dt": float(dt)})

    def reload(self, overrides: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
        with self._lock:
            scene = self._current_scene
            hero_id = self._current_hero_id
            self._kill_locked()
            req: Dict[str, Any] = {"cmd": "set_scene", "scene": scene}
            if hero_id:
                req["heroId"] = hero_id
            snap = self._call_locked(req)
            if overrides:
                for fname, ov in overrides.items():
                    ov_req: Dict[str, Any] = {"cmd": "set_override", "name": fname}
                    for k in ("x", "y", "w", "h", "alpha", "fontSize"):
                        if k in ov and ov[k] is not None:
                            ov_req[k] = ov[k]
                    snap = self._call_locked(ov_req)
            return snap
