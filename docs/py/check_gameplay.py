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
    'terrain_native_spec.lua',
    'archive_meta_spec.lua',
    'astral_spire_spec.lua',
    'spire_balance_spec.lua',
    'spire_coop_boss_spec.lua',
    'spire_ui_world_spec.lua',
    'spire_survival_spec.lua',
    'spire_simulation_spec.lua',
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


def kk_release_errors(root: Path) -> list:
    issues = []
    war3map_j = root / 'map' / 'map' / 'war3map.j'
    w3i_ini = root / 'map' / 'table' / 'w3i.ini'
    if war3map_j.is_file():
        j_txt = war3map_j.read_text(encoding='utf-8', errors='replace')
        for token in (
            'SetPlayers(5)',
            'SetTeams(2)',
            'SetPlayerController(Player(0), MAP_CONTROL_USER)',
            'SetPlayerController(Player(1), MAP_CONTROL_USER)',
            'SetPlayerController(Player(2), MAP_CONTROL_USER)',
            'SetPlayerController(Player(3), MAP_CONTROL_USER)',
            'SetPlayerController(Player(11), MAP_CONTROL_COMPUTER)',
            'Cheat("exec-lua:main")',
        ):
            if token not in j_txt:
                issues.append(f"map/map/war3map.j 缺少 KK 联机/入口配置: {token}")
    if w3i_ini.is_file():
        w3i_txt = w3i_ini.read_text(encoding='utf-8', errors='replace')
        if '玩家数量 = 5' not in w3i_txt or '队伍数量 = 2' not in w3i_txt:
            issues.append("map/table/w3i.ini 玩家数量/队伍数量必须与 war3map.j 一致（5 玩家 / 2 队伍）")

    xg_init = root / 'scripts' / 'xg' / 'init.lua'
    if xg_init.is_file():
        init_txt = xg_init.read_text(encoding='utf-8', errors='replace')
        if re.search(r'Log\.init\s*\(\s*true\s*\)', init_txt):
            issues.append("scripts/xg/init.lua 禁止默认开启 Log.init(true) 调试控制台")

    bridge_path = root / 'scripts' / 'bridge' / 'engine_bridge.lua'
    if bridge_path.is_file():
        b_txt = bridge_path.read_text(encoding='utf-8', errors='replace')
        if not re.search(r'^\s*Bridge\.DEBUG_MODE\s*=\s*false\b', b_txt, re.MULTILINE):
            issues.append("scripts/bridge/engine_bridge.lua 必须默认保持 Bridge.DEBUG_MODE = false")
    return issues


def strip_comments_and_strings(text: str) -> str:
    out = []
    for m in TOKEN.finditer(text):
        if m.group('comment') is None and m.group('quoted') is None and m.group('long') is None:
            out.append(m.group())
        else:
            out.append(' ')
    return ''.join(out)


def main():
    scripts = ROOT / 'scripts'
    issues = layer_errors(scripts)
    if issues:
        raise ValueError('违反共享层边界：\n' + '\n'.join(issues))

    kk_issues = kk_release_errors(ROOT)
    if kk_issues:
        raise ValueError('KK 平台发布门禁未通过：\n' + '\n'.join(kk_issues))

    # Lua 5.3.6 禁用语法扫描（覆盖全部自研脚本的非注释/非字符串代码，排除第三方引擎适配表）
    for path in sorted(scripts.rglob('*.lua')):
        rel_posix = path.relative_to(scripts).as_posix()
        if rel_posix.startswith('xg/engine/'):
            continue
        code_only = strip_comments_and_strings(path.read_text(encoding='utf-8'))
        m = LUA53_FORBIDDEN.search(code_only)
        if m:
            raise ValueError(f"{path.relative_to(ROOT)} 包含 KKWE Lua 5.3.6 禁用语法: {m.group()}")

    # 物编与技能预瞄只读校验。不能在门禁里回写地图。
    aim_check = ROOT / "docs" / "py" / "sync_skill_aim.py"
    if aim_check.is_file():
        subprocess.run([sys.executable, str(aim_check), "--check"], cwd=ROOT, check=True)

    # 地形只读审计
    baker = ROOT / 'docs' / 'py' / 'spire_terrain_baker.py'
    if baker.is_file():
        subprocess.run([sys.executable, str(baker), '--verify-only'], cwd=ROOT, check=True)

    terrain_test = ROOT / 'tools/terrain_studio/test_terrain_studio.py'
    if terrain_test.is_file():
        try:
            import numpy
            import PIL
        except ImportError:
            print("[SKIP] terrain_studio (Pillow/NumPy not installed)")
        else:
            subprocess.run([sys.executable, str(terrain_test)], cwd=ROOT, check=True)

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

    # 伪实机 UI Studio 自动化体检（需 Pillow；覆盖 13 场景 Lua 零报错 + 0 布局越界/遮挡/溢出 + 交互与写回）
    ui_studio_test = ROOT / 'tools' / 'ui_studio' / 'test_ui_studio.py'
    if ui_studio_test.is_file():
        try:
            import PIL  # noqa: F401
            has_pil = True
        except ImportError:
            has_pil = False
        if has_pil:
            print("[RUN] tools/ui_studio/test_ui_studio.py")
            subprocess.run([sys.executable, str(ui_studio_test)], cwd=ROOT, check=True)
        else:
            print("[SKIP] tools/ui_studio/test_ui_studio.py (Pillow not installed)")

    # 伪实机 VFX & Hero Studio 自动化体检（需 Pillow + NumPy；覆盖 78 个 MDX800 解析、DX9 混合数学、英雄/头像规范与离屏渲染）
    vfx_studio_test = ROOT / 'tools' / 'vfx_studio' / 'test_vfx_studio.py'
    if vfx_studio_test.is_file():
        try:
            import PIL  # noqa: F401
            import numpy  # noqa: F401
            has_vfx_deps = True
        except ImportError:
            has_vfx_deps = False
        if has_vfx_deps:
            print("[RUN] tools/vfx_studio/test_vfx_studio.py")
            subprocess.run([sys.executable, str(vfx_studio_test)], cwd=ROOT, check=True)
        else:
            print("[SKIP] tools/vfx_studio/test_vfx_studio.py (Pillow/NumPy not installed)")

    # 伤害计算器与 Live-Lua 双向交叉验算体检（零外部依赖；覆盖 75 场景 0 漂移 + 8 英雄 1-15F 数值对比 + CLI/HTTP）
    damage_calc_test = ROOT / 'tools' / 'damage_calc' / 'test_damage_calc.py'
    if damage_calc_test.is_file():
        print("[RUN] tools/damage_calc/test_damage_calc.py")
        subprocess.run([sys.executable, str(damage_calc_test)], cwd=ROOT, check=True)

    print(f"[OK] {len(lua_files)} Lua files & {len(found)} suites passed.")


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f'[FAIL] {exc}', file=sys.stderr)
        sys.exit(1)
