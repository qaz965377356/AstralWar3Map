"""Zero-npm local Python HTTP server for War3 VFX & Hero Model Studio (default port 8776)."""
from __future__ import annotations

import argparse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sys
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import webbrowser

STUDIO_DIR = Path(__file__).resolve().parent
WEB_DIR = STUDIO_DIR / "web"
REPO_ROOT = STUDIO_DIR.parents[1]
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_cache import BlpCache, normalize_rel_path  # noqa: E402
from mdx_parser import MdxParseError, parse_mdx_file, serialize_for_web  # noqa: E402
from skill_replay import SkillReplayClient  # noqa: E402
from vfx_audit import audit_parsed_model  # noqa: E402


class VfxStudioBackend:
    """Thread-safe model, texture, audit, and Live-Lua skill replay backend."""

    def __init__(
        self,
        resource_dir: Optional[Path] = None,
        mpq_dir: Optional[Path] = None,
    ) -> None:
        self.resource_dir = Path(resource_dir).resolve() if resource_dir else (REPO_ROOT / "map" / "resource")
        self.blp_cache = BlpCache(self.resource_dir, mpq_dir=mpq_dir)
        self._lock = threading.Lock()
        self._model_cache: Dict[str, Tuple[float, Dict[str, Any], Dict[str, Any], Dict[str, Any]]] = {}
        self._replay_client: Optional[SkillReplayClient] = None

    def _get_replay_client(self) -> SkillReplayClient:
        with self._lock:
            if self._replay_client is None:
                self._replay_client = SkillReplayClient(self.resource_dir)
            return self._replay_client

    def list_replay_skills(self) -> Dict[str, Any]:
        return self._get_replay_client().list_skills()

    def run_skill_replay(
        self,
        hero_id: str,
        slot: str,
        *,
        target_x: float = 480.0,
        target_y: float = 220.0,
        terrain_mode: str = "slope",
        dummy_mode: str = "single",
        duration: Optional[float] = None,
    ) -> Dict[str, Any]:
        return self._get_replay_client().record_skill(
            hero_id,
            slot,
            target_x=target_x,
            target_y=target_y,
            terrain_mode=terrain_mode,
            dummy_mode=dummy_mode,
            duration=duration,
        )

    def close(self) -> None:
        with self._lock:
            if self._replay_client is not None:
                self._replay_client.close()
                self._replay_client = None

    def _safe_resolve_mdx(self, rel_path: str) -> Path:
        norm = normalize_rel_path(rel_path)
        target = (self.resource_dir / norm).resolve()
        if not str(target).startswith(str(self.resource_dir)):
            raise ValueError("Path escapes resource root")
        if not target.is_file() or target.suffix.lower() != ".mdx":
            raise FileNotFoundError(f"MDX not found: {norm}")
        return target

    def _load_model_entry(self, rel_path: str) -> Tuple[float, Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
        target = self._safe_resolve_mdx(rel_path)
        mtime = target.stat().st_mtime
        norm = target.relative_to(self.resource_dir).as_posix()
        with self._lock:
            cached = self._model_cache.get(norm)
            if cached and cached[0] == mtime:
                return cached
        parsed = parse_mdx_file(target, self.resource_dir)
        web_payload = serialize_for_web(parsed)
        audit_rep = audit_parsed_model(parsed, self.blp_cache, resource_root=self.resource_dir)
        entry = (mtime, parsed, web_payload, audit_rep)
        with self._lock:
            self._model_cache[norm] = entry
        return entry

    def list_models(self) -> Dict[str, Any]:
        mdxs = sorted(self.resource_dir.rglob("*.mdx")) if self.resource_dir.is_dir() else []
        items: List[Dict[str, Any]] = []
        counts: Dict[str, int] = {"all": 0, "vfx": 0, "hero": 0, "portrait": 0, "prop": 0, "fm3": 0}
        for p in mdxs:
            rel = p.relative_to(self.resource_dir).as_posix()
            try:
                mtime, parsed, _web, audit_rep = self._load_model_entry(rel)
                st = parsed["stats"]
                has_fm3 = int(st["filterModes"].get("3", 0)) > 0
                atype = parsed["assetType"]
                items.append(
                    {
                        "path": rel,
                        "name": p.stem,
                        "folder": p.relative_to(self.resource_dir).parts[0] if len(p.relative_to(self.resource_dir).parts) > 1 else "root",
                        "assetType": atype,
                        "triangles": st["triangles"],
                        "emitters": st["emitters"],
                        "ribbons": st["ribbons"],
                        "fileSize": st["fileSize"],
                        "errors": audit_rep["errors"],
                        "warnings": audit_rep["warnings"],
                        "hasFilterMode3": has_fm3,
                        "mtime": mtime,
                    }
                )
                counts["all"] += 1
                counts[atype] = counts.get(atype, 0) + 1
                if has_fm3:
                    counts["fm3"] += 1
            except Exception as exc:
                items.append(
                    {
                        "path": rel,
                        "name": p.stem,
                        "folder": "error",
                        "assetType": "vfx",
                        "triangles": 0,
                        "emitters": 0,
                        "ribbons": 0,
                        "fileSize": p.stat().st_size,
                        "errors": 1,
                        "warnings": 0,
                        "hasFilterMode3": False,
                        "parseError": str(exc),
                        "mtime": p.stat().st_mtime,
                    }
                )
                counts["all"] += 1
        return {"resourceDir": str(self.resource_dir), "counts": counts, "models": items}

    def get_model_payload(self, rel_path: str) -> Dict[str, Any]:
        mtime, parsed, web_payload, audit_rep = self._load_model_entry(rel_path)
        src = self.resource_dir / parsed["sourcePath"]
        paired_portrait = None
        paired_hero = None
        if parsed["assetType"] == "hero":
            cand = src.with_name(src.stem + "_Portrait.mdx")
            if cand.is_file():
                paired_portrait = cand.relative_to(self.resource_dir).as_posix()
        elif parsed["assetType"] == "portrait" and src.stem.endswith("_Portrait"):
            cand = src.with_name(src.stem[: -len("_Portrait")] + ".mdx")
            if cand.is_file():
                paired_hero = cand.relative_to(self.resource_dir).as_posix()

        return {
            "mtime": mtime,
            "model": web_payload,
            "audit": audit_rep,
            "pairedPortrait": paired_portrait,
            "pairedHero": paired_hero,
        }

    def get_model_mtime_stamp(self, rel_path: str) -> Dict[str, Any]:
        target = self._safe_resolve_mdx(rel_path)
        max_mtime = target.stat().st_mtime
        _, parsed, _, _ = self._load_model_entry(rel_path)
        for tex in parsed.get("textures", []):
            tp = tex.get("path", "")
            if tp:
                hit = self.blp_cache.lookup(tp)
                if hit and hit.is_file():
                    tm = hit.stat().st_mtime
                    if tm > max_mtime:
                        max_mtime = tm
        return {"path": parsed["sourcePath"], "stamp": max_mtime}

    def get_texture_png(self, tex_path: str, repl_id: int = 0) -> bytes:
        _im, png_bytes, _arr, _is_real, _valid = self.blp_cache.resolve(tex_path, replaceable_id=repl_id)
        return png_bytes


def _make_handler(backend: VfxStudioBackend):
    class VfxStudioHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send_json(self, data: Any, status: int = 200) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, body: bytes, content_type: str, status: int = 200) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            try:
                if path == "/api/models":
                    self._send_json(backend.list_models())
                    return

                if path == "/api/model":
                    rel = (qs.get("path") or [""])[0]
                    if not rel:
                        self._send_json({"error": "missing path parameter"}, status=400)
                        return
                    self._send_json(backend.get_model_payload(rel))
                    return

                if path == "/api/audit":
                    rel = (qs.get("path") or [""])[0]
                    if not rel:
                        self._send_json({"error": "missing path parameter"}, status=400)
                        return
                    payload = backend.get_model_payload(rel)
                    self._send_json(payload["audit"])
                    return

                if path == "/api/mtime":
                    rel = (qs.get("path") or [""])[0]
                    if not rel:
                        self._send_json({"error": "missing path parameter"}, status=400)
                        return
                    self._send_json(backend.get_model_mtime_stamp(rel))
                    return

                if path == "/api/texture":
                    tex_path = (qs.get("path") or [""])[0]
                    repl = int((qs.get("repl") or ["0"])[0])
                    png_bytes = backend.get_texture_png(tex_path, repl_id=repl)
                    self._send_bytes(png_bytes, "image/png")
                    return

                if path == "/api/replay/skills":
                    self._send_json(backend.list_replay_skills())
                    return

                if path == "/api/replay/run":
                    hero = (qs.get("hero") or ["H009"])[0]
                    slot = (qs.get("slot") or ["r"])[0]
                    tx = float((qs.get("tx") or ["480"])[0])
                    ty = float((qs.get("ty") or ["220"])[0])
                    terrain = (qs.get("terrain") or ["slope"])[0]
                    dummy = (qs.get("dummy") or ["single"])[0]
                    dur_raw = (qs.get("duration") or [""])[0]
                    dur = float(dur_raw) if dur_raw else None
                    self._send_json(
                        backend.run_skill_replay(
                            hero, slot,
                            target_x=tx, target_y=ty,
                            terrain_mode=terrain, dummy_mode=dummy,
                            duration=dur,
                        )
                    )
                    return

                # Static web files
                rel_web = "index.html" if path in ("/", "") else path.lstrip("/")
                file_path = (WEB_DIR / rel_web).resolve()
                if not str(file_path).startswith(str(WEB_DIR.resolve())) or not file_path.is_file():
                    self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)
                    return
                ctype, _ = mimetypes.guess_type(str(file_path))
                if file_path.suffix == ".js":
                    ctype = "application/javascript; charset=utf-8"
                elif file_path.suffix == ".css":
                    ctype = "text/css; charset=utf-8"
                elif file_path.suffix == ".html":
                    ctype = "text/html; charset=utf-8"
                self._send_bytes(file_path.read_bytes(), ctype or "application/octet-stream")
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=404)
            except (ValueError, MdxParseError) as exc:
                self._send_json({"error": str(exc)}, status=400)
            except Exception as exc:
                self._send_json({"error": f"Internal error: {exc}"}, status=500)

    return VfxStudioHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8776,
    resource_dir: Optional[Path] = None,
    mpq_dir: Optional[Path] = None,
) -> Tuple[ThreadingHTTPServer, VfxStudioBackend]:
    backend = VfxStudioBackend(resource_dir=resource_dir, mpq_dir=mpq_dir)
    httpd = ThreadingHTTPServer((host, port), _make_handler(backend))
    return httpd, backend


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="War3 1.27a VFX & Hero Model WebGL2 Studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8776)
    parser.add_argument("--resource-dir", default=str(REPO_ROOT / "map" / "resource"))
    parser.add_argument("--mpq-dir", default="", help="Optional unpacked War3 MPQ texture folder")
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args(argv)

    mpq = Path(args.mpq_dir).resolve() if args.mpq_dir else None
    httpd, _backend = create_server(args.host, args.port, Path(args.resource_dir), mpq_dir=mpq)
    actual_port = httpd.server_address[1]
    url = f"http://{args.host}:{actual_port}/"
    print(f"[vfx_studio] WebGL2 Studio running at {url}  (Ctrl+C to stop)")
    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        _backend.close()
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
