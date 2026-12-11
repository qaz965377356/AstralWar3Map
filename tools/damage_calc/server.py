#!/usr/bin/env python3
"""Zero-dependency local HTTP server for Astral Spire Damage Calculator Studio (default port 8777)."""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sys
from typing import Any, Dict, Optional
import webbrowser

CALC_DIR = Path(__file__).resolve().parent
WEB_DIR = CALC_DIR / "web"
if str(CALC_DIR) not in sys.path:
    sys.path.insert(0, str(CALC_DIR))

from damage_audit import collect_system_diagnostics, run_cross_verification, run_hero_parity_matrix  # noqa: E402
from formula_engine import calculate_damage, cross_verify  # noqa: E402
from sandbox_client import DamageSandboxClient  # noqa: E402


class DamageStudioRuntime:
    """Shared backend state across HTTP request threads."""

    def __init__(self) -> None:
        self.client = DamageSandboxClient()

    def get_catalog(self) -> Dict[str, Any]:
        cat = self.client.get_catalog()
        return {
            "catalog": cat,
            "diagnostics": collect_system_diagnostics(cat),
        }

    def calc(self, req: Dict[str, Any]) -> Dict[str, Any]:
        cat = self.client.get_catalog()
        formula_res = calculate_damage(cat, req)
        lua_res = self.client.simulate(req)
        cmp_res = cross_verify(formula_res, lua_res)
        return {
            "formula": formula_res,
            "lua": lua_res,
            "crossVerify": cmp_res,
        }

    def compare(self, req: Dict[str, Any]) -> Dict[str, Any]:
        return run_hero_parity_matrix(
            self.client,
            floor_num=int(req.get("floor") or 10),
            difficulty=int(req.get("difficulty") or 1),
            human_count=int(req.get("humanCount") or 1),
            has_ai=bool(req.get("hasAI", True)),
            target_kind=req.get("targetKind"),
        )

    def verify(self) -> Dict[str, Any]:
        cat = self.client.get_catalog()
        return {
            "crossVerify": run_cross_verification(self.client),
            "diagnostics": collect_system_diagnostics(cat),
        }

    def close(self) -> None:
        self.client.close()


def make_handler(runtime: DamageStudioRuntime):
    class DamageHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            pass

        def _send_bytes(self, data: bytes, content_type: str, status: int = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, obj: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_bytes(raw, "application/json; charset=utf-8", status=status)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                if path == "/api/catalog":
                    self._send_json({"ok": True, **runtime.get_catalog()})
                    return
                if path == "/api/verify":
                    self._send_json({"ok": True, **runtime.verify()})
                    return
                if path == "/":
                    path = "/index.html"
                rel = path.lstrip("/")
                target = (WEB_DIR / rel).resolve()
                if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
                    self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                ctype, _ = mimetypes.guess_type(str(target))
                self._send_bytes(target.read_bytes(), ctype or "application/octet-stream")
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
                if path == "/api/calc":
                    self._send_json({"ok": True, **runtime.calc(body)})
                    return
                if path == "/api/compare":
                    self._send_json({"ok": True, **runtime.compare(body)})
                    return
                self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    return DamageHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Astral Spire Damage Calculator Web Studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8777)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()

    runtime = DamageStudioRuntime()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(runtime))
    url = f"http://{args.host}:{args.port}/"
    print(f"[Damage Studio] Running at {url}")
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Damage Studio] Shutting down...")
    finally:
        server.server_close()
        runtime.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
