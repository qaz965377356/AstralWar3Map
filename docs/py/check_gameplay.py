#!/usr/bin/env python3
"""《碎渊高塔 / Astral Spire》全自动只读门禁：五层边界 + Lua5.3.6 兼容 + 地形审计 + 全套测试。"""
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_SUITES = {
    'framework_core_spec.lua',
    'archive_meta_spec.lua',
    'astral_spire_spec.lua',
    'spire_balance_spec.lua',
    'spire_ui_world_spec.lua',
}
TOKEN = re.compile(r'''(?P<comment>--\[(?P<ce>=*)\[.*?\](?P=ce)\]|--[^\r\n]*)
    |(?P<space>\s+)|(?P<quoted>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')
    |(?P<long>\[(?P<se>=*)\[.*?\](?P=se)\])|(?P<word>[A-Za-z_][A-Za-z_0-9]*)|(?P<symbol>.)''',
    re.DOTALL | re.VERBOSE)
LAYER_FORBIDDEN = {
    'xg': {'bridge', 'core', 'systems', 'ui_core', 'modules', 'modes', 'ui', 'config'},
    'bridge': {'core', 'systems', 'ui_core', 'modules', 'modes', 'ui', 'config'},
    'core': {'systems', 'ui_core', 'modules', 'modes', 'ui', 'config'},
    'systems': {'modules', 'modes', 'ui'},
    'ui_core': {'modules', 'modes', 'ui'},
}
LUA53_FORBIDDEN = re.compile(r'<\s*(?:const|close)\s*>|\bbit32\b|\bsetfenv\b')


def literal_imports(text):
    tokens = []
    line = 1
    for m in TOKEN.finditer(text):
        raw = m.group()
        if m.group('comment') is None and m.group('space') is None:
            if m.group('quoted') is not None:
                token = ('string', raw[1:-1])
            elif m.group('long') is not None:
                width = len(m.group('se')) + 2
                token = ('string', raw[width:-width])
            else:
                token = ('code', raw)
            tokens.append((*token, line))
        line += raw.count('\n')
    for i, (kind, value, lineno) in enumerate(tokens):
        if (kind, value) != ('code', 'require'):
            continue
        j = i + 1
        if j < len(tokens) and tokens[j][:2] == ('code', '('):
            j += 1
        if j < len(tokens) and tokens[j][0] == 'string':
            yield lineno, tokens[j][1].replace('/', '.')


def layer_errors(scripts):
    issues = []
    for layer, forbidden in LAYER_FORBIDDEN.items():
        layer_dir = scripts / layer
        if not layer_dir.exists():
            continue
        for path in sorted(layer_dir.rglob('*.lua')):
            for line, name in literal_imports(path.read_text(encoding='utf-8')):
                if name.split('.', 1)[0] in forbidden:
                    issues.append(f"{path.relative_to(scripts).as_posix()}:{line}: {layer} 不得导入 {name}")
    modes_dir = scripts / 'modes'
    if modes_dir.exists():
        for path in sorted(modes_dir.rglob('*.lua')):
            rel = path.relative_to(modes_dir)
            owner = path.stem if len(rel.parts) == 1 else rel.parts[0]
            for line, name in literal_imports(path.read_text(encoding='utf-8')):
                parts = name.split('.')
                if len(parts) >= 2 and parts[0] == 'modes' and parts[1] != owner:
                    issues.append(f"{path.relative_to(scripts).as_posix()}:{line}: mode({owner}) 不得跨模式导入 {name}")
    return issues


def resolve_lua_tools():
    lua = shutil.which(os.environ.get('LUA', 'lua'))
    luac = shutil.which(os.environ.get('LUAC', 'luac'))
    if not lua:
        local_lua = ROOT / 'tools' / 'w3x2lni' / 'bin' / 'w3x2lni-lua.exe'
        sibling = ROOT.parent / 'AI框架1.4.16.1' / 'tools' / 'w3x2lni' / 'bin' / 'w3x2lni-lua.exe'
        if local_lua.is_file():
            lua = str(local_lua)
        elif sibling.is_file():
            lua = str(sibling)
    if not lua:
        raise ValueError('未找到 lua 解释器（可设置 LUA 环境变量）')
    return lua, luac


def main():
    scripts = ROOT / 'scripts'
    issues = layer_errors(scripts)
    if issues:
        raise ValueError('违反共享层边界：\n' + '\n'.join(issues))

    # Lua 5.3.6 禁用语法扫描（针对新图 L3 业务代码）
    for folder in (scripts / 'modes', scripts / 'modules', scripts / 'config'):
        if folder.exists():
            for path in sorted(folder.rglob('*.lua')):
                text = path.read_text(encoding='utf-8')
                m = LUA53_FORBIDDEN.search(text)
                if m:
                    raise ValueError(f"{path.relative_to(ROOT)} 包含 KKWE Lua 5.3.6 禁用语法: {m.group()}")

    # 地形只读审计
    baker = ROOT / 'docs' / 'py' / 'spire_terrain_baker.py'
    if baker.is_file():
        subprocess.run([sys.executable, str(baker), '--verify-only'], cwd=ROOT, check=True)

    tests = ROOT / 'tests'
    found = sorted(tests.glob('*_spec.lua'))
    missing = REQUIRED_SUITES - {p.name for p in found}
    if missing:
        raise ValueError('未找到必跑套件：' + ', '.join(sorted(missing)))

    lua, luac = resolve_lua_tools()
    ver = subprocess.run([lua, '-v'], capture_output=True, text=True)
    print(f"[INFO] Lua: {(ver.stdout or ver.stderr).strip()}")

    lua_files = sorted(scripts.rglob('*.lua')) + sorted(tests.rglob('*.lua'))
    if luac:
        for path in lua_files:
            subprocess.run([luac, '-p', str(path)], cwd=ROOT, check=True)
    else:
        # 使用 loadfile 对全部文件做严格语法编译检查（加 os.exit(0) 防止 Lua 执行首个位置参数脚本）
        check_code = "for i=1,#arg do local f,e=loadfile(arg[i]); if not f then io.stderr:write(e..'\\n'); os.exit(1) end end; os.exit(0)"
        subprocess.run([lua, '-e', check_code, '--'] + [str(p) for p in lua_files], cwd=ROOT, check=True)

    for path in found:
        print(f"[RUN] {path.name}")
        subprocess.run([lua, str(path)], cwd=ROOT, check=True)

    print(f"[OK] {len(lua_files)} Lua files & {len(found)} suites passed.")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'[FAIL] {exc}', file=sys.stderr)
        sys.exit(1)
