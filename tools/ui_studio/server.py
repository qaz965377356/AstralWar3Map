#!/usr/bin/env python3
"""Local HTTP server for War3 Live-Lua UI Studio (zero third-party web deps)."""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sys
import urllib.parse
import webbrowser
from typing import Any, Dict, Optional

STUDIO_DIR = Path(__file__).resolve().parent
WEB_DIR = STUDIO_DIR / "web"
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_resolver import BlpResolver  # noqa: E402
from layout_audit import audit_snapshot  # noqa: E402
from layout_writer import (  # noqa: E402
    generate_lua_snippet,
    list_bindings,
    read_current_customization,
    save_batch_layouts,
    save_frame_to_config,
    save_theme_config,
)
from render_preview import render_snapshot_to_png_bytes  # noqa: E402
from sandbox_client import SandboxClient  # noqa: E402


class StudioRuntime:
    """Shared backend state across HTTP request threads."""

    def __init__(self, initial_scene: str = "combat") -> None:
        self.resolver = BlpResolver()
        self.client = SandboxClient()
        self.overrides_cache: Dict[str, Dict[str, Any]] = {}
        self.client.set_scene(initial_scene)

    def enrich(self, snap: Dict[str, Any]) -> Dict[str, Any]:
        snap["audit"] = audit_snapshot(snap)
        snap["bindings"] = list_bindings()
        snap["overrides"] = dict(self.overrides_cache)
        return snap

    def close(self) -> None:
        self.client.close()


def make_handler(runtime: StudioRuntime):
    class StudioHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            # Keep terminal output quiet unless debugging
            pass

        def _send_bytes(
            self,
            data: bytes,
            content_type: str,
            status: int = HTTPStatus.OK,
            extra_headers: Optional[Dict[str, str]] = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def _send_json(self, obj: Any, status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self._send_bytes(raw, "application/json; charset=utf-8", status=status)

        def _read_json(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0:
                return {}
            body = self.rfile.read(length)
            return json.loads(body.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            try:
                if path == "/api/health":
                    self._send_json({"ok": True, "stale": runtime.client.is_stale()})
                    return

                if path == "/api/state":
                    snap = runtime.client.get_snapshot()
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/textures":
                    res_root = STUDIO_DIR.parents[1] / "map" / "resource"
                    tex_list = []
                    for sub in ("ui", "common/icons", "warlord/icons", "dragonknight/icons", "swordimmortal/icons", "astral/icons", "dafeiyu/icons"):
                        p = res_root / sub
                        if p.is_dir():
                            for fp in sorted(p.glob("*.blp")):
                                rel = str(fp.relative_to(res_root)).replace("/", "\\")
                                tex_list.append(rel)
                    self._send_json({"ok": True, "textures": tex_list})
                    return

                if path == "/api/custom_cfg":
                    self._send_json({"ok": True, **read_current_customization()})
                    return

                if path == "/api/spire_serif.ttf":
                    font = STUDIO_DIR.parents[1] / "map/resource/ui/spire_serif.ttf"
                    self._send_bytes(font.read_bytes(), "font/ttf")
                    return

                if path == "/api/tex":
                    raw_tex = (qs.get("path") or [""])[0]
                    _, png_bytes, is_ph = runtime.resolver.resolve(raw_tex)
                    self._send_bytes(
                        png_bytes,
                        "image/png",
                        extra_headers={"X-Is-Placeholder": "1" if is_ph else "0"},
                    )
                    return

                if path == "/api/export_png":
                    aspect = (qs.get("aspect") or ["4:3"])[0]
                    native_hud = (qs.get("nativeHud") or ["1"])[0] != "0"
                    debug_audit = (qs.get("debugAudit") or ["0"])[0] == "1"
                    snap = runtime.client.get_snapshot()
                    png_bytes = render_snapshot_to_png_bytes(
                        snap,
                        runtime.resolver,
                        aspect=aspect,
                        native_hud=native_hud,
                        debug_audit=debug_audit,
                    )
                    scene = snap.get("meta", {}).get("scene", "preview")
                    self._send_bytes(
                        png_bytes,
                        "image/png",
                        extra_headers={
                            "Content-Disposition": f'attachment; filename="war3_ui_{scene}.png"'
                        },
                    )
                    return

                # Static assets under tools/ui_studio/web/
                rel = "index.html" if path in ("/", "") else path.lstrip("/")
                target = (WEB_DIR / rel).resolve()
                if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
                    self._send_json({"ok": False, "error": "Not found"}, status=HTTPStatus.NOT_FOUND)
                    return
                ctype, _ = mimetypes.guess_type(str(target))
                if target.suffix == ".js":
                    ctype = "application/javascript; charset=utf-8"
                elif target.suffix == ".css":
                    ctype = "text/css; charset=utf-8"
                elif target.suffix == ".html":
                    ctype = "text/html; charset=utf-8"
                self._send_bytes(target.read_bytes(), ctype or "application/octet-stream")

            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path

            try:
                body = self._read_json()

                if path == "/api/scene":
                    scene = str(body.get("scene") or "lobby")
                    hero_id = body.get("heroId")
                    keep_ov = bool(body.get("keepOverrides"))
                    if not keep_ov:
                        runtime.overrides_cache.clear()
                    snap = runtime.client.set_scene(scene, hero_id=hero_id, keep_overrides=keep_ov)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/click":
                    snap = runtime.client.click(int(body["frameId"]))
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/hover":
                    fid = body.get("frameId")
                    snap = runtime.client.hover(int(fid) if fid is not None else None)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/override":
                    name = str(body.get("name") or "")
                    if not name:
                        self._send_json({"ok": False, "error": "missing frame name"}, status=HTTPStatus.BAD_REQUEST)
                        return
                    cur = runtime.overrides_cache.setdefault(name, {})
                    for k in ("x", "y", "w", "h", "alpha", "fontSize", "texture", "visible", "text", "align"):
                        if k in body and body[k] is not None:
                            cur[k] = body[k]
                    snap = runtime.client.set_override(name, **cur)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/clear_override":
                    if body.get("all"):
                        runtime.overrides_cache.clear()
                        snap = runtime.client.clear_overrides()
                    else:
                        name = str(body.get("name") or "")
                        runtime.overrides_cache.pop(name, None)
                        snap = runtime.client.clear_override(name)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/tick":
                    dt = float(body.get("dt") or 1.0)
                    snap = runtime.client.tick(dt)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/reload":
                    keep_ov = bool(body.get("keepOverrides"))
                    runtime.resolver.refresh_index()
                    if not keep_ov:
                        runtime.overrides_cache.clear()
                    snap = runtime.client.reload(overrides=runtime.overrides_cache if keep_ov else None)
                    self._send_json(runtime.enrich(snap))
                    return

                if path == "/api/save_layout":
                    frame_name = str(body.get("frameName") or "")
                    rect = body.get("rect")
                    if not frame_name or not isinstance(rect, dict):
                        self._send_json({"ok": False, "error": "missing frameName or rect"}, status=HTTPStatus.BAD_REQUEST)
                        return
                    res = save_frame_to_config(frame_name, rect)
                    runtime.overrides_cache.pop(frame_name, None)
                    snap = runtime.client.reload(overrides=runtime.overrides_cache or None)
                    res["snapshot"] = runtime.enrich(snap)
                    self._send_json(res)
                    return

                if path == "/api/save_all_layouts":
                    items = body.get("items") or []
                    res = save_batch_layouts(items)
                    for it in items:
                        runtime.overrides_cache.pop(str(it.get("frameName") or ""), None)
                    snap = runtime.client.reload(overrides=runtime.overrides_cache or None)
                    res["snapshot"] = runtime.enrich(snap)
                    self._send_json(res)
                    return

                if path == "/api/save_theme":
                    res = save_theme_config(
                        colors=body.get("colors"),
                        fonts=body.get("fonts"),
                        overhead=body.get("overheadBar"),
                        full_custom=body.get("fullCustomHud"),
                    )
                    snap = runtime.client.reload(overrides=runtime.overrides_cache or None)
                    res["snapshot"] = runtime.enrich(snap)
                    res["customCfg"] = read_current_customization()
                    self._send_json(res)
                    return

                if path == "/api/snippet":
                    frame = body.get("frame") or {}
                    rect = body.get("rect")
                    snippet = generate_lua_snippet(frame, rect)
                    self._send_json({"ok": True, "snippet": snippet})
                    return

                self._send_json({"ok": False, "error": f"Unknown endpoint: {path}"}, status=HTTPStatus.NOT_FOUND)

            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)

    return StudioHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Start War3 Live-Lua UI Studio local web server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--scene", default="combat", help="Initial scene preset (default: combat)")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args()

    runtime = StudioRuntime(initial_scene=args.scene)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(runtime))
    url = f"http://{args.host}:{args.port}/"
    print(f"[War3 UI Studio] Listening at {url} (initial scene: {args.scene})", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        runtime.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
