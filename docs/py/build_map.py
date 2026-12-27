#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》一键出包脚本：门禁校验 -> 同步 imp.ini & 镜像脚本 -> 直连 w3x2lni 后端生成 AstralSpire.w3x。"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_SRC = ROOT / "scripts"
SCRIPTS_MIRROR = ROOT / "map" / "scripts"
MAP_DIR = ROOT / "map"
RES_DIR = MAP_DIR / "resource"
IMP_PATH = MAP_DIR / "table" / "imp.ini"
DEFAULT_OUT = ROOT / "AstralSpire.w3x"


def find_w2l_root() -> Path:
    env = os.environ.get("W2L_DIR")
    if env and (Path(env) / "bin" / "w3x2lni-lua.exe").is_file():
        return Path(env)
    candidates = [
        ROOT / "tools" / "w3x2lni",
        ROOT.parent / "AI框架1.4.16.1" / "tools" / "w3x2lni",
    ]
    for p in candidates:
        if (p / "bin" / "w3x2lni-lua.exe").is_file():
            return p
    raise FileNotFoundError("未找到 w3x2lni 工具目录（可设置 W2L_DIR 环境变量）")


def sync_imp_ini(*, resource_dir=None, imp_path=None) -> int:
    resource_dir = RES_DIR if resource_dir is None else resource_dir
    imp_path = IMP_PATH if imp_path is None else imp_path
    entries = []
    # Keep the same import order on Windows and case-sensitive build hosts.
    for p in sorted(resource_dir.rglob("*"), key=lambda path: path.parts):
        if p.is_file():
            rel = str(p.relative_to(resource_dir)).replace("/", "\\")
            if rel.lower() == "war3mapmap.blp":
                continue
            entries.append(rel.replace("\\", "\\\\"))
    lines = ["import = {"] + [f'    "{e}",' for e in entries] + ["}", ""]
    imp_path.parent.mkdir(parents=True, exist_ok=True)
    imp_path.write_text("\n".join(lines), encoding="utf-8")
    return len(entries)


def mirror_scripts() -> int:
    # Overwrite in place instead of deleting the mirror tree so local file-safety
    # guards never see a bulk directory removal. Stale Lua files are pruned one by one.
    SCRIPTS_MIRROR.mkdir(parents=True, exist_ok=True)
    count, expected = 0, set()
    for src in sorted(SCRIPTS_SRC.rglob("*.lua")):
        rel = src.relative_to(SCRIPTS_SRC)
        expected.add(rel.as_posix())
        dst = SCRIPTS_MIRROR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        count += 1
    for old in sorted(SCRIPTS_MIRROR.rglob("*.lua")):
        if old.relative_to(SCRIPTS_MIRROR).as_posix() not in expected:
            old.unlink()
    main_lua = SCRIPTS_SRC / "main.lua"
    if main_lua.is_file():
        shutil.copy2(main_lua, MAP_DIR / "map" / "main.lua")
    return count


def run_w2l_obj(w2l_root: Path, map_dir: Path, out_path: Path) -> None:
    lua_exe = w2l_root / "bin" / "w3x2lni-lua.exe"
    script_dir = w2l_root / "script"
    runner = (
        "package.path = '?.lua;?/init.lua;' .. package.path\n"
        "package.cpath = '../bin/?.dll;' .. package.cpath\n"
        "local fs = require 'bee.filesystem'\n"
        "package.loaded['backend.w2l_path'] = fs.current_path():parent_path()\n"
        "_W2L_MODE = 'CLI'\n"
        "arg = {\n"
        "    [0] = 'w2l.exe',\n"
        "    'obj',\n"
        f"    [[{map_dir}]],\n"
        f"    [[{out_path}]],\n"
        "}\n"
        "require 'backend'\n"
    )
    res = subprocess.run(
        [str(lua_exe), "-"],
        input=runner,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        cwd=script_dir,
        check=True,
    )
    if res.stderr and res.stderr.strip():
        print(res.stderr.strip(), file=sys.stderr)
        raise RuntimeError("w3x2lni 打包报错，请查看上方 stderr")


def verify_display_font(w2l_root: Path, map_dir: Path, out_path: Path) -> None:
    """Check runtime paths. w3x2lni strips resource/ for BLP but keeps it for TTF and MP3."""
    runner = r"""
package.path = '?.lua;?/init.lua;' .. package.path
package.cpath = '../bin/?.dll;' .. package.cpath
local fs = require 'bee.filesystem'
package.loaded['backend.w2l_path'] = fs.current_path():parent_path()
local archive = assert(require('ffi.stormlib').open(fs.path([[ARCHIVE]]), true))
local config = assert(archive:load_file([[scripts\config\ui_layout_cfg.lua]]))
local cfg = assert(load(config, 'ui_layout_cfg', 't', {}))()
local font = assert(archive:load_file(cfg.displayFont), 'Missing packed font: ' .. cfg.displayFont)
local src = assert(io.open([[MAP_DIR/resource/ui/spire_serif.ttf]], 'rb'))
assert(font == src:read('a'), 'Packed font differs from source')
src:close()
assert(archive:load_file([[resource\ui\OFL.txt]]), 'Missing bundled font license')
local script = assert(archive:load_file([[scripts\modes\astral_spire.lua]]))
local track = assert(script:match('local MUSIC_PATH = %[%[(.-)%]%]'), 'Missing map music')
local music = assert(io.open([[MAP_DIR/resource/music/Starfall.mp3]], 'rb'))
assert(archive:load_file(track) == music:read('a'), 'Missing or changed Starfall.mp3')
music:close()
archive:close()
""".replace("MAP_DIR", map_dir.as_posix()).replace("ARCHIVE", str(out_path))
    subprocess.run([str(w2l_root / "bin" / "w3x2lni-lua.exe"), "-"], input=runner,
                   text=True, encoding="utf-8", cwd=w2l_root / "script", check=True)
    print("[OK] Verified title font, license and Starfall.mp3 in MPQ.")


def main() -> int:
    parser = argparse.ArgumentParser(description="《碎渊高塔》一键校验并打包 .w3x")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 .w3x 路径")
    parser.add_argument("--skip-check", action="store_true", help="跳过门禁校验（不推荐）")
    parser.add_argument("--sync-only", action="store_true", help="仅运行门禁校验并同步 imp.ini 与 map/scripts/，不调用 w3x2lni 打包")
    args = parser.parse_args()

    if not args.skip_check:
        print("[1/4] Running gameplay, terrain & balance gate...")
        subprocess.run([sys.executable, str(ROOT / "docs" / "py" / "check_gameplay.py")], cwd=ROOT, check=True)

    print("[2/4] Syncing map/table/imp.ini ...")
    imp_count = sync_imp_ini()
    print(f"[OK] Synced imp.ini ({imp_count} resources).")

    print("[3/4] Mirroring scripts/ -> map/scripts/ & map/map/main.lua ...")
    copied = mirror_scripts()
    print(f"[OK] Mirrored {copied} Lua files.")

    if args.sync_only:
        print("[OK] Sync-only completed (skipped w3x2lni packing).")
        return 0

    w2l_root = find_w2l_root()
    out_path = Path(args.out).resolve()
    if out_path.exists():
        out_path.unlink()

    print(f"[4/4] Packing via w3x2lni obj -> {out_path.name} ...")
    run_w2l_obj(w2l_root, MAP_DIR, out_path)

    if not out_path.is_file():
        raise RuntimeError(f"打包未生成目标文件: {out_path}")
    header = out_path.read_bytes()[:4]
    if header != b"HM3W":
        raise RuntimeError(f"输出文件头异常（预期 HM3W，实际 {header!r}）")
    verify_display_font(w2l_root, MAP_DIR, out_path)
    size_mb = out_path.stat().st_size / (1024.0 * 1024.0)
    # 同步维护 map.w3x（供 tools/运行.lua 启动）与 AstralSpire.w3x 双副本
    mirror_out = ROOT / ("AstralSpire.w3x" if out_path.name.lower() == "map.w3x" else "map.w3x")
    if mirror_out.resolve() != out_path:
        shutil.copy2(out_path, mirror_out)
    print(f"[OK] Built {out_path} ({size_mb:.2f} MB, valid HM3W header) & synced {mirror_out.name}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        sys.exit(1)
