"""Local-only editor. All edits stay in the browser until the user downloads a file."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import sys
import webbrowser
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "docs/py"), str(HERE.parent)]

from terrain_studio import pipeline, render
from terrain_studio.terrain import check

EXAMPLE = ROOT / "docs/terrain/blueprint_stormwind.json"
RIVERLANDS = ROOT / "docs/terrain/blueprint_riverlands.json"


def respond(payload, export=False, game=None):
    bp = payload["blueprint"]
    check(bp.get("format") == "rpg-v1", "编辑器仅接受 rpg-v1 蓝图")
    t, report = pipeline.compile_scene(bp)
    if export:
        check(not report["issues"], "请先修复通行问题")
        bundle = io.BytesIO()
        with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("blueprint.json", pipeline.as_json(bp))
            archive.writestr("report.json", pipeline.as_json(report))
            for name, data in pipeline.native_files(t).items():
                archive.writestr(name, data)
            for name, data in pipeline.previews(t):
                archive.writestr(name, data)
        return "application/zip", bundle.getvalue()
    mode = payload["mode"]
    check(mode in ("terrain", "pathing", "height", "slope", "perspective", "shadow", "tiles", "district"), "预览模式无效")
    if mode == "district":
        check(game is not None, "请使用 --game 指定本机经典版游戏目录")
        from terrain_studio import render_districts as district
        from terrain_studio.terrain import pair
        centre = pair(bp["views"][payload["view"]])
        check(max(abs(n) for n in centre)<-t["ox"], "镜头位于地图外")
        check(set(t["ground_tiles"]) <= district.TILES.keys(), "近景暂未适配所选地砖")
        models, textures = district.prepare(game, district.grove.objects(t), t["ground_tiles"], bp.get("quality")=="lite")
        img = district.render(t,models,textures,centre,3280,2048)
        img.thumbnail((1024,640),district.Image.Resampling.LANCZOS)
    else:
        img = render.perspective(t) if mode == "perspective" else render.map_image(t, mode, 1024)
    return "application/json", pipeline.as_json(dict(report=report,
        image=base64.b64encode(pipeline.png(img)).decode("ascii"),
        elevation=t["elevation"].tolist(), tiles=t["gt"].tolist(),
        pathing=base64.b64encode(t["wpm"]).decode("ascii")))


class Editor(BaseHTTPRequestHandler):
    def send_data(self, mime, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        pages = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                 "/style.css": ("style.css", "text/css")}
        if self.path == "/capabilities":
            self.send_data("application/json",pipeline.as_json({"district": self.server.game is not None}))
        elif self.path == "/blueprint":
            self.send_data("application/json", self.server.initial)
        elif self.path in pages:
            name, mime = pages[self.path]
            self.send_data(mime+"; charset=utf-8", (HERE/"web"/name).read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path not in ("/preview", "/export", "/lite"):
            self.send_error(404)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            check(0 < size <= 2*1024*1024, "蓝图大小应小于 2 MB")
            check(self.headers.get_content_type() == "application/json", "需要 JSON")
            payload = json.loads(self.rfile.read(size))
            if self.path == "/lite":
                bp = pipeline.quality_profile(payload["blueprint"], True)
                self.send_data("application/json", pipeline.as_json(bp))
            else:
                self.send_data(*respond(payload, self.path == "/export", self.server.game))
        except (ValueError, KeyError, TypeError, IndexError, OSError, AttributeError, AssertionError, OverflowError) as exc:
            self.send_data("application/json", pipeline.as_json({"error": str(exc)}), 400)


def main():
    parser = argparse.ArgumentParser(description="分层地形编辑器")
    parser.add_argument("--blueprint", type=Path, default=EXAMPLE)
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--game", type=Path, help="本机 Warcraft III 1.27a 目录，启用建筑近景")
    parser.add_argument("--port", type=int, default=8973)
    args = parser.parse_args()
    bp = json.loads(args.blueprint.read_text(encoding="utf-8-sig"))
    check(bp.get("format") == "rpg-v1", "请选择 rpg-v1 蓝图")
    with HTTPServer(("127.0.0.1", args.port), Editor) as server:
        server.initial = pipeline.as_json(bp)
        server.game = args.game
        url = f"http://127.0.0.1:{server.server_port}/"
        print("Terrain Studio  " + url, flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    main()
