"""Zero-npm local Python HTTP server for War3 VFX & Hero Model Studio (default port 8776)."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import subprocess
from pathlib import Path
import sys
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import webbrowser

STUDIO_DIR = Path(__file__).resolve().parent
WEB_DIR = STUDIO_DIR / "web"
ARENA_SLOTS = (
    "silk", "share", "rescue", "chain", "meteor", "throne", "rift", "vow",
    "hold", "cores", "aid", "redmoon", "roses", "stars",
)
REPO_ROOT = STUDIO_DIR.parents[1]
VAULT_DIR = REPO_ROOT / "assets"
SOURCE_PREFIX = {"d7rsc": "d7rsc/", "vault": "vault/", "project": ""}
DEFAULT_D7RSC_DIR = (
    Path.home()
    / "Documents"
    / "Codex"
    / "MapReports"
    / "破晓の物语-506B2875"
    / "D7RSC001-Study"
    / "Extracted"
)
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

from blp_cache import BlpCache, normalize_rel_path  # noqa: E402
from catalog import LibraryCatalog, VAULT_EXTERNAL, project_summary, read_index  # noqa: E402
from fitting_export import build_fit_archive  # noqa: E402
from mdx_parser import MdxParseError, parse_mdx_bytes, serialize_for_web  # noqa: E402
from skill_replay import SkillReplayClient, find_lua_binary  # noqa: E402
from vfx_audit import audit_parsed_model  # noqa: E402


@dataclass(frozen=True)
class _ModelEntry:
    stamp: Tuple[int, int]
    dependencies: Dict[str, Tuple[int, int]]
    web: Dict[str, Any]
    audit: Dict[str, Any]

    @property
    def revision(self) -> str:
        # Use digests instead of max(mtimes): reverting or removing a file must reload too.
        hashes = [t["sha256"] for t in self.audit["textureAnalytics"].values()]
        return hashlib.sha256((self.web["sha256"] + "".join(hashes)).encode()).hexdigest()

    def current(self, stamp: Tuple[int, int], cache: BlpCache) -> bool:
        return self.stamp == stamp and all(
            cache.dependency_stamp(path) == expected for path, expected in self.dependencies.items()
        )


class VfxStudioBackend:
    """Thread-safe model, texture, audit, and Live-Lua skill replay backend."""

    def __init__(
        self,
        resource_dir: Optional[Path] = None,
        mpq_dir: Optional[Path] = None,
        d7rsc_dir: Optional[Path] = None,
        vault_dir: Optional[Path] = None,
    ) -> None:
        self.resource_dir = Path(resource_dir).resolve() if resource_dir else (REPO_ROOT / "map" / "resource")
        self.mpq_dir = Path(mpq_dir).resolve() if mpq_dir else None
        self.blp_cache = BlpCache(self.resource_dir, mpq_dir=self.mpq_dir)
        self.d7rsc_dir, self.d7rsc_assets_dir, self.d7rsc_indexes_dir = self._resolve_d7rsc_dirs(d7rsc_dir)
        self._d7rsc_blp_cache: Optional[BlpCache] = None
        self._lock = threading.Lock()
        self._model_cache: Dict[str, _ModelEntry] = {}
        self.vault_dir = (vault_dir or VAULT_DIR).resolve()
        self._vault_blp_cache: Optional[BlpCache] = None
        self.catalog = LibraryCatalog(self.d7rsc_assets_dir, self.d7rsc_indexes_dir, self.vault_dir)
        self._replay_client: Optional[SkillReplayClient] = None

    @staticmethod
    def _resolve_d7rsc_dirs(
        d7rsc_dir: Optional[Path],
    ) -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
        cand = Path(d7rsc_dir).resolve() if d7rsc_dir else DEFAULT_D7RSC_DIR
        if not cand.is_dir():
            return None, None, None
        assets_dir = cand / "assets"
        if assets_dir.is_dir():
            idx_dir = cand / "indexes"
            return cand, assets_dir.resolve(), (idx_dir.resolve() if idx_dir.is_dir() else None)
        return cand, cand.resolve(), None

    def _get_d7rsc_blp_cache(self) -> Optional[BlpCache]:
        if self.d7rsc_assets_dir is None:
            return None
        with self._lock:
            if self._d7rsc_blp_cache is None:
                external = {
                    normalize_rel_path(row["texture_canonical"]).lower()
                    for row in read_index(self.d7rsc_indexes_dir, "texture_closure.csv")
                    if row.get("source") == "war3_native_or_external" and row.get("texture_canonical")
                }
                self._d7rsc_blp_cache = BlpCache(
                    self.d7rsc_assets_dir, mpq_dir=self.mpq_dir, external_refs=external, max_images=64,
                )
            return self._d7rsc_blp_cache

    def _texture_cache(self, source: str) -> BlpCache:
        if source == "project":
            return self.blp_cache
        if source == "d7rsc":
            cache = self._get_d7rsc_blp_cache()
            if cache:
                return cache
        if source == "vault" and self.vault_dir.is_dir():
            with self._lock:
                if self._vault_blp_cache is None:
                    self._vault_blp_cache = BlpCache(
                        self.vault_dir, self.mpq_dir, external_refs=self.catalog.vault_external_refs(), max_images=48,
                    )
                return self._vault_blp_cache
        raise FileNotFoundError(f"Unknown or missing asset library: {source}")

    @staticmethod
    def _split_source_path(rel_path: str) -> Tuple[str, str]:
        norm = normalize_rel_path(rel_path)
        for source, prefix in SOURCE_PREFIX.items():
            if prefix and norm.lower().startswith(prefix):
                return source, norm[len(prefix):]
        return "project", norm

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
        dragon_start: bool = False,
        duration: Optional[float] = None,
    ) -> Dict[str, Any]:
        if hero_id == "ARENA":
            if slot not in ARENA_SLOTS:
                raise ValueError("Unknown arena scenario")
            if terrain_mode not in {"slope", "flat"}:
                raise ValueError("Unknown terrain")
            # An isolated fixture owns its Lua package cache, timers and state.
            # No player input is ever interpolated into a script or shell command.
            result = subprocess.run(
                [find_lua_binary(), str(STUDIO_DIR / "arena_capture.lua"), slot, terrain_mode],
                cwd=REPO_ROOT, capture_output=True, timeout=15, encoding="utf-8",
            )
            if result.returncode:
                raise ValueError("Arena replay: " + result.stderr.splitlines()[0][:300])
            return json.loads(result.stdout)
        return self._get_replay_client().record_skill(
            hero_id,
            slot,
            target_x=target_x,
            target_y=target_y,
            terrain_mode=terrain_mode,
            dummy_mode=dummy_mode,
            dragon_start=dragon_start,
            duration=duration,
        )

    def close(self) -> None:
        with self._lock:
            if self._replay_client is not None:
                self._replay_client.close()
                self._replay_client = None

    def _safe_resolve_mdx(self, rel_path: str) -> Tuple[str, Path, Path]:
        source, inner = self._split_source_path(rel_path)
        if source == "d7rsc":
            if self.d7rsc_assets_dir is None:
                raise FileNotFoundError("D7RSC001 asset directory is not configured")
            root = self.d7rsc_assets_dir
        elif source == "vault":
            root = self.vault_dir
        else:
            root = self.resource_dir
        target = (root / inner).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise ValueError("Path escapes resource root") from exc
        if not target.is_file() or target.suffix.lower() != ".mdx":
            raise FileNotFoundError(f"MDX not found: {rel_path}")
        return source, root, target

    def _load_model_entry(self, rel_path: str, *, verify: bool = False) -> _ModelEntry:
        source, root, target = self._safe_resolve_mdx(rel_path)
        stat = target.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        inner = target.relative_to(root).as_posix()
        cache_key = SOURCE_PREFIX[source] + inner
        blp_cache = self._texture_cache(source)
        with self._lock:
            cached = self._model_cache.get(cache_key)
        raw = None
        if cached and cached.current(stamp, blp_cache):
            if not verify:
                return cached
            # Catalog scans use cheap stamps. Verify content for the selected model
            # and every texture, even if the editor preserved filesystem times.
            raw = target.read_bytes()
            checks = [blp_cache.verify_digest(t["path"], t["sha256"]) for t in cached.web["textures"]]
            if all(checks) and cached.web["sha256"] == hashlib.sha256(raw).hexdigest():
                return cached
        if raw is None:
            raw = target.read_bytes()
        parsed = parse_mdx_bytes(raw, source_path=inner)
        if source != "project":
            category = self.catalog.category(cache_key, raw)
            # Embedded CAMS does not turn an unadapted hero without CLID into a portrait.
            if not target.stem.lower().endswith("portrait") and category in ("hero", "boss_unit"):
                parsed["assetType"] = "hero"
        web_payload = serialize_for_web(parsed)
        web_payload.update(sourcePath=cache_key, assetSource=source, sha256=hashlib.sha256(raw).hexdigest())
        dependencies = {}
        for tex in web_payload["textures"]:
            tex["source"] = source
            if tex["path"]:
                dependencies[tex["path"]] = blp_cache.dependency_stamp(tex["path"])
        audit_rep = audit_parsed_model(parsed, blp_cache, resource_root=root, strict_vfx=source != "project")
        for tex in web_payload["textures"]:
            info = audit_rep["textureAnalytics"][str(tex["id"])]
            tex.update(status=info["status"], sha256=info["sha256"])
        entry = _ModelEntry(stamp, dependencies, web_payload, audit_rep)
        with self._lock:
            self._model_cache[cache_key] = entry
            if source != "project":
                # External originals may have millions of vertices. Retain only recent selections.
                external = [k for k in self._model_cache if k.startswith(("d7rsc/", "vault/"))]
                if len(external) > 8:
                    self._model_cache.pop(external[0])
        return entry

    def list_models(self, full: bool = False) -> Dict[str, Any]:
        items = []
        counts = {"all": 0, "vfx": 0, "hero": 0, "boss_unit": 0, "portrait": 0, "prop": 0, "fm3": 0}
        # The original --resource-dir assets invocation must retain the vault's
        # lazy diagnostics and aliases, without parsing every master on startup.
        mdxs = [] if self.resource_dir == self.vault_dir else sorted(self.resource_dir.rglob("*.mdx"))
        for p in mdxs:
            rel = p.relative_to(self.resource_dir).as_posix()
            try:
                entry = self._load_model_entry(rel)
                item = project_summary(rel, entry.web, entry.audit, entry.stamp)
            except Exception as exc:
                item = {"path": rel, "name": p.stem, "folder": "error", "source": "project",
                        "assetType": "vfx", "errors": 1, "warnings": 0, "parseError": str(exc)}
            items.append(item)
            counts["all"] += 1
            counts[item["assetType"]] += 1
            counts["fm3"] += int(item.get("hasFilterMode3", False))

        ext_items, ext_counts = self.catalog.entries(full)
        for item in ext_items:
            with self._lock:
                entry = self._model_cache.get(item["path"])
            if entry and entry.web["sha256"] == item["sha256"] and entry.current(
                entry.stamp, self._texture_cache(item["source"])
            ):
                item.update(errors=entry.audit["errors"], warnings=entry.audit["warnings"])
        items.extend(ext_items)
        counts.update(ext_counts)
        return {
            "resourceDir": str(self.resource_dir),
            "d7rscDir": str(self.d7rsc_dir) if self.d7rsc_dir else "",
            "vaultDir": str(self.vault_dir) if self.vault_dir.is_dir() else "",
            "counts": counts, "models": items,
        }

    def get_model_payload(self, rel_path: str) -> Dict[str, Any]:
        source, root, target = self._safe_resolve_mdx(rel_path)
        entry = self._load_model_entry(rel_path, verify=True)
        web_payload, audit_rep = entry.web, entry.audit
        prefix = SOURCE_PREFIX[source]
        paired_portrait = None
        paired_hero = None
        if web_payload["assetType"] == "hero":
            cand = target.with_name(target.stem + "_Portrait.mdx")
            if cand.is_file():
                paired_portrait = prefix + cand.relative_to(root).as_posix()
        elif web_payload["assetType"] == "portrait" and target.stem.endswith("_Portrait"):
            cand = target.with_name(target.stem[: -len("_Portrait")] + ".mdx")
            if cand.is_file():
                paired_hero = prefix + cand.relative_to(root).as_posix()

        return {
            "mtime": entry.stamp[0] / 1e9,
            "revision": entry.revision,
            "source": source,
            "model": web_payload,
            "audit": audit_rep,
            "pairedPortrait": paired_portrait,
            "pairedHero": paired_hero,
        }

    def get_model_mtime_stamp(self, rel_path: str) -> Dict[str, Any]:
        entry = self._load_model_entry(rel_path, verify=True)
        return {"path": entry.web["sourcePath"], "stamp": entry.stamp[0] / 1e9, "revision": entry.revision}

    def get_texture_png(self, tex_path: str, repl_id: int = 0, source: str = "project") -> bytes:
        return self._texture_cache(source).resolve(tex_path, replaceable_id=repl_id)[1]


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

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/api/fitting/export":
                self._send_json({"error": "Not Found"}, status=404)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if self.headers.get_content_type() != "application/json" or not 0 < size <= 1024 * 1024:
                    raise ValueError("需要 1 MiB 以内的搭配 JSON")
                request = json.loads(self.rfile.read(size).decode("utf-8"))
                self._send_bytes(build_fit_archive(backend, request), "application/zip")
            except (OSError, ValueError, MdxParseError) as exc:
                self._send_json({"error": str(exc)}, status=400)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            try:
                if path == "/api/models":
                    self._send_json(backend.list_models(full=qs.get("full") == ["1"]))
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

                if path == "/api/court":
                    from court_tiles import court_json
                    try:
                        self._send_json(court_json(backend.resource_dir, backend.blp_cache))
                    except (ValueError, OSError) as exc:
                        self._send_json({"error": str(exc)}, status=400)
                    return

                if path == "/api/texture":
                    tex_path = (qs.get("path") or [""])[0]
                    repl = int((qs.get("repl") or ["0"])[0])
                    src_kind = (qs.get("source") or ["project"])[0]
                    if qs.get("format") == ["mips"]:
                        data = backend._texture_cache(src_kind).texture_bytes(tex_path, repl)
                        self._send_bytes(data, "application/octet-stream")
                        return
                    png_bytes = backend.get_texture_png(tex_path, repl_id=repl, source=src_kind)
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
                            dragon_start=hero == "H005" and qs.get("dragon") == ["1"],
                            duration=dur,
                        )
                    )
                    return

                # Static web files
                rel_web = "index.html" if path in ("/", "") else path.lstrip("/")
                file_path = (WEB_DIR / rel_web).resolve()
                if not file_path.is_relative_to(WEB_DIR.resolve()) or not file_path.is_file():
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


class _StudioServer(ThreadingHTTPServer):
    # WebGL material, inspector thumbnails and model prefetch issue simultaneous requests.
    request_queue_size = 64


def create_server(
    host: str = "127.0.0.1",
    port: int = 8776,
    resource_dir: Optional[Path] = None,
    mpq_dir: Optional[Path] = None,
    d7rsc_dir: Optional[Path] = None,
) -> Tuple[ThreadingHTTPServer, VfxStudioBackend]:
    backend = VfxStudioBackend(resource_dir=resource_dir, mpq_dir=mpq_dir, d7rsc_dir=d7rsc_dir)
    httpd = _StudioServer((host, port), _make_handler(backend))
    return httpd, backend


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="War3 1.27a VFX & Hero Model WebGL2 Studio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8776)
    parser.add_argument("--resource-dir", default=str(REPO_ROOT / "map" / "resource"))
    parser.add_argument("--mpq-dir", default="", help="Optional unpacked War3 MPQ texture folder")
    parser.add_argument(
        "--d7rsc-dir",
        default="",
        help="Optional extracted D7RSC001 folder (defaults to local D7RSC001-Study/Extracted if present)",
    )
    parser.add_argument("--open", action="store_true", help="Open browser automatically")
    args = parser.parse_args(argv)

    mpq = Path(args.mpq_dir).resolve() if args.mpq_dir else None
    d7 = Path(args.d7rsc_dir).resolve() if args.d7rsc_dir else None
    httpd, _backend = create_server(args.host, args.port, Path(args.resource_dir), mpq_dir=mpq, d7rsc_dir=d7)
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
