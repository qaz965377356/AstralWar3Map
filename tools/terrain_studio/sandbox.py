"""Pack a standalone one-player terrain walk-through. Does not load Astral Spire."""
from pathlib import Path
import re
from . import landmarks
import subprocess
import tempfile

import build_map
import spire_terrain_baker as base
from .terrain import check, pair


def camera_views(bp, start, edge):
    views = {"home": start, **bp.get("views", {})}
    dispatch = ["function TerrainView takes nothing returns nothing",
                "    local string cmd = GetEventPlayerChatString()"]
    register = []
    for name, point in views.items():
        check(re.fullmatch("[a-z][a-z0-9_]{0,15}", name), f"镜头代号不合法 {name}")
        x, y = pair(point)
        check(max(abs(x), abs(y)) <= edge, f"镜头超出边界 {name}")
        dispatch += [f'    if cmd == "-{name}" then',
                     f'        call PanCameraToTimed({x:.4f}, {y:.4f}, 0.35)', "    endif"]
        register.append(f'    call TriggerRegisterPlayerChatEvent(views, Player(0), "-{name}", true)')
    dispatch.append("endfunction")
    register.append("    call TriggerAddAction(views, function TerrainView)")
    tips = "  ".join("-"+name for name in views)
    register.append(f'    call DisplayTimedTextToPlayer(Player(0), 0.0, 0.0, 12.0, "Camera   {tips}")')
    return "\n".join(dispatch), "\n".join(register)


def scene_files(t):
    grid = t["blueprint"]["grid"]
    n = grid["cells"]
    edge = n*64 - grid.get("margin", 512)
    start = next((r["center"] for r in t["blueprint"]["regions"] if r.get("playable", True)), None)
    check(start is not None, "试玩图需要至少一个可通行区域作为起点")
    x, y = start
    bp = t["blueprint"]
    buildings = t["buildings"]
    title = ("Stormwind Valley II - " if buildings else "Terrain Studio - ") + ("Lite" if bp.get("quality") == "lite" else
                                  "No SHD" if bp.get("shadows") == "off" else "Standard")
    dispatch, register = camera_views(bp, start, edge)
    coords = ", ".join(f"{v:.4f}" for v in (-edge, -edge, edge, edge, -edge, edge, edge, -edge))
    template = base.W3I_PATH.read_text(encoding="utf-8").split("[玩家]")[0]
    values = {"地图名称": f'"{title}"', "作者名字": '"Astral Spire"',
              "地图描述": '"RPG terrain preview"', "推荐玩家": '"1"',
              "地图宽度": str(n), "地图长度": str(n), "地形类型": '"L"'}
    for key, value in values.items():
        template = re.sub(rf"^{key}\s*=.*$", f"{key} = {value}", template, flags=re.M)
    template = re.sub(r"镜头范围\s*=\s*\{[^}]*\}", "镜头范围 = {"+coords+"}", template)
    template += f"""[玩家]
玩家数量 = 1

[玩家1]
玩家 = 0
类型 = 1
种族 = 1
修正出生点 = 1
名字 = "Player 1"
出生点 = {{{x:.4f}, {y:.4f}}}
低结盟优先权标记 = {{}}
高结盟优先权标记 = {{}}

[队伍]
队伍数量 = 1

[队伍1]
结盟 = 1
结盟胜利 = 0
共享视野 = 1
共享单位控制 = 0
共享高级单位设置 = 0
玩家列表 = {{1}}
队伍名称 = "Terrain"
"""
    spawn = "    call CreateTerrainLandmarks()" if buildings else ""
    blight = landmarks.blight_jass(t)
    apply_blight = "    call ApplyTerrainBlight()" if blight else ""
    script = rf"""{landmarks.jass(buildings)}
{blight}
{dispatch}

function main takes nothing returns nothing
    local unit scout
    local trigger views = CreateTrigger()
    call SetCameraBounds({coords})
    call SetDayNightModels("Environment\\DNC\\DNCLordaeron\\DNCLordaeronTerrain\\DNCLordaeronTerrain.mdl", "Environment\\DNC\\DNCLordaeron\\DNCLordaeronUnit\\DNCLordaeronUnit.mdl")
    call InitBlizzard()
    call SetFloatGameState(GAME_STATE_TIME_OF_DAY, 12.0)
    call SuspendTimeOfDay(true)
    call FogEnable(false)
    call FogMaskEnable(false)
{spawn}
{apply_blight}
    set scout = CreateUnit(Player(0), 'hpea', {x:.4f}, {y:.4f}, 90.0)
    call SetUnitMoveSpeed(scout, 450.0)
    call SelectUnit(scout, true)
    call SetCameraPosition({bp.get('views', {}).get('castle',start)[0]:.4f}, {bp.get('views', {}).get('castle',start)[1]:.4f})
    call SetCameraField(CAMERA_FIELD_TARGET_DISTANCE, 2250.0, 0.0)
{register}
    set views = null
    set scout = null
endfunction

function config takes nothing returns nothing
    call SetMapName("{title}")
    call SetMapDescription("RPG terrain preview")
    call SetPlayers(1)
    call SetTeams(1)
    call SetGamePlacement(MAP_PLACEMENT_TEAMS_TOGETHER)
    call DefineStartLocation(0, {x:.4f}, {y:.4f})
    call SetPlayerStartLocation(Player(0), 0)
    call ForcePlayerStartLocation(Player(0), 0)
    call SetPlayerTeam(Player(0), 0)
    call SetPlayerColor(Player(0), ConvertPlayerColor(0))
    call SetPlayerRacePreference(Player(0), RACE_PREF_HUMAN)
    call SetPlayerRaceSelectable(Player(0), false)
    call SetPlayerController(Player(0), MAP_CONTROL_USER)
endfunction
"""
    return {"table/w3i.ini": template.encode("utf-8"), "map/war3map.j": script.encode("ascii"),
            "map/war3mapUnits.doo": landmarks.units_doo(buildings)}


def source_files(t, native):
    """Produce a self-contained w3x2lni input directory on any authoring host."""
    files = {k: v for k,v in native.items() if k.startswith(("map/", "resource/"))}
    files.update(scene_files(t))
    files[".w3x"] = (base.ROOT/"map/.w3x").read_bytes()
    imports = sorted(key.removeprefix("resource/").replace("/", "\\\\")
                     for key in files if key.startswith("resource/") and key != "resource/war3mapMap.blp")
    if imports:
        entries = ['    "' + name + '",' for name in imports]
        files["table/imp.ini"] = "\n".join(["import = {", *entries, "}", ""]).encode("ascii")
    return files, imports


def pack(t, native):
    w2l = build_map.find_w2l_root()
    with tempfile.TemporaryDirectory(prefix="terrain_studio_") as tmp:
        stage = Path(tmp)/"scene"
        archive = Path(tmp)/"TerrainWalk.w3x"
        files, imports = source_files(t, native)
        for name, data in files.items():
            dst = stage/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
        build_map.run_w2l_obj(w2l, stage, archive)
        raw = archive.read_bytes()
        check(raw[:4] == b"HM3W", "试玩地图包头错误")
        # Verify the actual archive through the bundled StormLib, not the staging folder.
        verify = r"""
package.path = '?.lua;?/init.lua;' .. package.path
package.cpath = '../bin/?.dll;' .. package.cpath
local fs = require 'bee.filesystem'
package.loaded['backend.w2l_path'] = fs.current_path():parent_path()
local archive = assert(require('ffi.stormlib').open(fs.path([[ARCHIVE]]), true))
local info = assert(archive:load_file('war3map.w3i'))
local version, _, _, _, _, _, _, camera = string.unpack('<I4I4I4zzzz', info)
local width, height, _, tileset = string.unpack('<I4I4I4c1', info, camera+48)
assert(version == 25 and width == CELLS and height == CELLS and tileset == 'L', 'w3i')
local x, y = string.unpack('<ff',info,camera)
assert(math.abs(x+EDGE) < 0.01 and math.abs(y+EDGE) < 0.01, 'camera bounds')
assert(archive:load_file('war3map.j'):find('CreateUnit',1,true))
local function verify(entry, path)
    local f = assert(io.open(path,'rb'))
    assert(f:read('a') == archive:load_file(entry),entry)
    f:close()
end
"""
        grid = t["blueprint"]["grid"]
        verify = verify.replace("CELLS", str(grid["cells"])).replace("EDGE", str(grid["cells"]*64 - grid.get("margin", 512)))
        verify = verify.replace("ARCHIVE", str(archive))
        for name in files:
            if name.endswith((".w3e", ".wpm", ".doo", ".w3r", ".shd", ".blp", ".mdx")):
                entry = name.split("/", 1)[1].replace("/", "\\")
                verify += f"verify([[{entry}]], [[{(stage/name).as_posix()}]])\n"
        if "TerrainBlight.j" in native:
            verify += "assert(archive:load_file('war3map.j'):find('call SetBlightRect(',1,true))\n"
        if t["buildings"]:
            verify += "local script = archive:load_file('war3map.j')\n"
            for code in sorted({b["id"] for b in t["buildings"]}):
                verify += f"assert(script:find([['{code}']],1,true), '{code}')\n"
        if imports:
            verify += """local defs = assert(archive:load_file('war3map.w3d'))
local imp = assert(archive:load_file('war3map.imp'))
"""
            for path in imports:
                path = path.replace("\\\\", "\\")
                verify += f"assert(imp:find([[{path}]],1,true), [[{path}]])\n"
                if path.endswith(".mdx"):
                    verify += f"assert(defs:find([[{path[:-4]}.mdl]],1,true), [[{path}]])\n"
        subprocess.run([str(w2l/"bin/w3x2lni-lua.exe"), "-"], cwd=w2l/"script", check=True,
                       input=verify+"archive:close()\n", text=True, encoding="utf-8")
        return raw
